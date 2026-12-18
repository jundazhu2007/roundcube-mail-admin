import ipaddress
import json
import os
import re
import socket
import subprocess
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from enum import Enum

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.auth import require_permission, verify_token
from api.config import IP_LISTS_FILE, IP_WHITELIST_SYNC_FILE, IP_BLACKLIST_SYNC_FILE, HELPER
from api.routers.security import (
    _parse_fail2ban, _geo_lookup, _cached_geo, _fill_geoip_cache, _is_private,
    _iter_all_lines, BAN_RE, MAIL_LOG, FAIL2BAN_LOG,
)
from api.routers.notifications import add_notification, add_notification_once

router = APIRouter()

# 攻擊次數太頻繁的判斷門檻：歷史上被 fail2ban 真正 Ban 過 3 次（含）以上，
# 視為「反覆重犯」，自動加入永久黑名單（fail2ban 的封鎖是有時效的，時間到就解封，
# 永久黑名單則是持續生效，靠 deploy/ 內的 mail-ip-lists-sync.path（systemd path unit）同步進防火牆）。
AUTO_BLACKLIST_THRESHOLD = 3

# 2026-10-29（架構文件 §62）：25 port 的垃圾信機器人（fail2ban [postfix] 監獄）第一次被封鎖就永久封鎖，
# 但只限「沒有正確反向解析」的 IP——正常郵件伺服器（銀行、政府、寄驗證碼的服務）都會有，
# 有反向解析的 IP 一律回到上面的 3 次規則。
FIRST_BAN_JAILS = {"postfix"}

# 永遠不自動加入永久黑名單（不論哪條規則）的寄件方，比對「正查確認過的反向解析」主機名稱（FCrDNS，
# 攻擊者自己設的假 PTR 會在正查時對不上）。另外，曾經成功寄信進來的 IP 也一律不自動封鎖。
PROTECTED_HOST_SUFFIXES = (
    # 大型郵件服務
    "google.com", "googlemail.com", "1e100.net", "outlook.com", "hotmail.com", "microsoft.com",
    "yahoo.com", "yahoo.net", "yahoodns.net", "aol.com", "icloud.com", "apple.com", "me.com",
    "zoho.com", "protonmail.ch", "proton.me", "naver.com", "qq.com", "163.com", "126.com",
    # 驗證碼、通知信常用的寄信服務
    "amazonses.com", "sendgrid.net", "mailgun.net", "mailgun.org", "sparkpostmail.com",
    "mandrillapp.com", "mcsv.net", "rsgsv.net", "mcdlv.net", "sailthru.com", "postmarkapp.com",
    "mailjet.com", "sendinblue.com", "brevo.com", "exacttarget.com", "salesforce.com",
    "messagelabs.com", "pphosted.com", "mimecast.com", "barracudanetworks.com",
    "cuenote.jp", "repica.jp", "mpse.jp", "fbmta.com", "facebookmail.com", "linkedin.com",
    "github.com",
)
# 各國政府、軍方、學術網域（.gov、.gov.uk、.go.jp、.gob.mx、.gouv.fr、.govt.nz、.gc.ca、.mil、.edu、.ac.jp …）
PROTECTED_HOST_PATTERNS = (
    re.compile(r"\.(gov|gob|gouv|govt|go|gv|mil|edu|ac)(\.[a-z]{2})?$"),
    re.compile(r"\.gc\.ca$"),
    re.compile(r"\.admin\.ch$"),
    re.compile(r"\.bund\.de$"),
)
_FCRDNS_TTL = 24 * 3600
_fcrdns_cache = {}       # ip -> (time, hostname or None)
# 因為保護名單而沒有自動封鎖的 IP 記在這裡，之後每 5 分鐘的檢查直接略過，不會重複查 DNS、重複發通知
AUTO_BLACKLIST_SKIPPED_FILE = os.path.join(os.path.dirname(IP_LISTS_FILE), "auto_blacklist_skipped.json")
_known_sender_cache = {}  # ip -> (time, bool)


def _fcrdns(ip: str):
    """反查 PTR 再正查，正查結果包含原 IP 才算數；查不到或對不上回傳 None。結果快取 24 小時。"""
    hit = _fcrdns_cache.get(ip)
    if hit and time.time() - hit[0] < _FCRDNS_TTL:
        return hit[1]

    def lookup():
        host = socket.gethostbyaddr(ip)[0].rstrip(".").lower()
        addrs = {a[4][0] for a in socket.getaddrinfo(host, None)}
        return host if ip in addrs else None

    try:
        with ThreadPoolExecutor(1) as ex:
            host = ex.submit(lookup).result(timeout=8)
    except Exception:
        host = None
    _fcrdns_cache[ip] = (time.time(), host)
    return host


def _protected_reason(host):
    if not host:
        return None
    for suf in PROTECTED_HOST_SUFFIXES:
        if host == suf or host.endswith("." + suf):
            return suf
    for pat in PROTECTED_HOST_PATTERNS:
        if pat.search(host):
            return "gov_edu_mil_domain"
    return None


def _ever_delivered_mail(ip: str) -> bool:
    """這個 IP 是否曾經成功把信送進來（mail.log 的 smtpd `client=` 紀錄，含所有輪替檔）。結果快取 24 小時。"""
    hit = _known_sender_cache.get(ip)
    if hit and time.time() - hit[0] < _FCRDNS_TTL:
        return hit[1]
    needle = f"[{ip}]"
    found = False
    for line in _iter_all_lines(MAIL_LOG):
        if needle in line and "postfix/smtpd" in line and ": client=" in line:
            found = True
            break
    _known_sender_cache[ip] = (time.time(), found)
    return found


def _load_skipped():
    try:
        with open(AUTO_BLACKLIST_SKIPPED_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


def _save_skipped(skipped):
    with open(AUTO_BLACKLIST_SKIPPED_FILE, "w") as f:
        json.dump(skipped, f, indent=2, ensure_ascii=False)


def _ban_counts_by_jail():
    """每個 IP 在各監獄真正被 Ban 過幾次（不含 Restore/Increase Ban），{ip: {jail: count}}。"""
    counts = defaultdict(lambda: defaultdict(int))
    for line in _iter_all_lines(FAIL2BAN_LOG):
        m = BAN_RE.match(line)
        if m and m.group(3) == "Ban":
            counts[m.group(4)][m.group(2)] += 1
    return counts


def _validate_ip(ip: str):
    try:
        ipaddress.ip_address(ip)
    except ValueError:
        raise HTTPException(status_code=400, detail={"code": "invalid_ip_format"})


def _validate_cidr(cidr: str):
    try:
        ipaddress.ip_network(cidr, strict=False)
    except ValueError:
        raise HTTPException(status_code=400, detail={"code": "invalid_cidr_format"})


def _load():
    if os.path.exists(IP_LISTS_FILE):
        try:
            with open(IP_LISTS_FILE) as f:
                data = json.load(f)
                data.setdefault("blocked_ranges", [])
                return data
        except (json.JSONDecodeError, OSError):
            pass
    return {"whitelist": [], "blacklist": [], "blocked_ranges": []}


def _save(data):
    os.makedirs(os.path.dirname(IP_LISTS_FILE), exist_ok=True)
    with open(IP_LISTS_FILE, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    _sync_to_disk(data)


def _write_sync_file(kind: str, ips: list):
    """把目前的 IP 清單交給 mail-admin-helper 寫到 /etc/mail-admin/<種類>-ips.txt（每行驗證是 IP/CIDR，§82）。
    真正套用到防火牆/fail2ban 的動作交給 root 自己的 mail-ip-lists-sync.service。"""
    content = "\n".join(ips) + ("\n" if ips else "")
    try:
        subprocess.run([*HELPER, "ip-list-write", kind], input=content, capture_output=True, text=True, timeout=10)
    except subprocess.TimeoutExpired:
        pass


def _sync_to_disk(data):
    _write_sync_file("whitelist", [e["ip"] for e in data["whitelist"]])
    _write_sync_file("blacklist", [e["ip"] for e in data["blacklist"]])
    # 如果 fix-ip-lists.sh 已經裝好對應的 systemd path unit，這裡觸發立即套用；
    # 還沒裝的話這行單純失敗（unit not found），不影響資料本身已經存好。
    try:
        subprocess.run([*HELPER, "service-start", "mail-ip-lists-sync"], capture_output=True, timeout=30)
    except subprocess.TimeoutExpired:
        pass


def _check_auto_blacklist():
    """每次讀取 IP 清單時順便檢查一次：有沒有 IP 歷史上被 fail2ban 真正封鎖過
    AUTO_BLACKLIST_THRESHOLD 次（含）以上，且還不在白名單/黑名單裡——有的話自動加入永久黑名單，
    並寫一筆通知（見 notifications.py），讓通知中心能顯示「哪個 IP 多久前被自動封鎖」。
    這個函式也會被 main.py 的背景排程週期性呼叫，不需要有人打開後台頁面才會觸發。"""
    data = _load()
    blacklisted_ips = {e["ip"] for e in data["blacklist"]}
    whitelisted_ips = {e["ip"] for e in data["whitelist"]}
    skipped = _load_skipped()
    skipped_changed = False
    changed = False
    for ip, by_jail in _ban_counts_by_jail().items():
        # 內網 IP 永遠不自動加入永久黑名單：fail2ban 監控的 dovecot/postfix-sasl 認證失敗
        # 也可能來自內網合法使用者打錯密碼的郵件客戶端，自動封鎖內網 IP 會有把管理員自己鎖在
        # 後台/IMAP 之外的風險，這個機制只處理外部攻擊來源。
        if _is_private(ip) or ip in blacklisted_ips or ip in whitelisted_ips or ip in skipped:
            continue
        count = sum(by_jail.values())
        first_ban_jails = [j for j in by_jail if j in FIRST_BAN_JAILS]
        if count < AUTO_BLACKLIST_THRESHOLD and not first_ban_jails:
            continue

        # 到這裡代表這個 IP 符合其中一條規則，先排除不能自動封鎖的寄件方
        host = _fcrdns(ip)
        reason = _protected_reason(host)
        if not reason and _ever_delivered_mail(ip):
            reason = "ever_delivered_mail"
        if reason:
            skipped[ip] = {"host": host or "", "reason": reason, "banned_count": count,
                           "jails": dict(by_jail), "at": datetime.now(timezone.utc).isoformat()}
            skipped_changed = True
            add_notification_once("auto_blacklist_skipped", ip, ip=ip, host=host or "", reason=reason,
                                  banned_count=count)
            continue

        if count >= AUTO_BLACKLIST_THRESHOLD:
            note = f"Auto-added: banned {count} times by fail2ban"
        elif host is None:
            note = f"Auto-added: port-25 spam bot (banned {count} times in {', '.join(first_ban_jails)}, no reverse DNS)"
        else:
            # 有正確反向解析的 IP 不套用「第一次就永久封鎖」，等累計 3 次
            continue
        data["blacklist"].append({
            "ip": ip,
            "note": note,
            "added_by": "system-auto",
            "added_at": datetime.now(timezone.utc).isoformat(),
        })
        blacklisted_ips.add(ip)
        changed = True
        add_notification("auto_blacklist", ip, ip=ip, banned_count=count)
    if skipped_changed:
        _save_skipped(skipped)
    if changed:
        _save(data)
    return data


def fill_blacklist_geo():
    """main.py 背景排程呼叫：每輪幫永久黑名單補最多 100 個 IP 的國家/ISP（只查 GeoIP），
    清單頁面本身不再即時查黑名單的地理位置，靠這裡慢慢補齊。"""
    return _fill_geoip_cache([e["ip"] for e in _load()["blacklist"]])


class ListKind(str, Enum):
    whitelist = "whitelist"
    blacklist = "blacklist"


class IPEntryCreate(BaseModel):
    ip: str
    note: str = ""


class BulkIPCreate(BaseModel):
    ips: list[str] = Field(max_length=5000)
    note: str = ""


class BulkIPDelete(BaseModel):
    ips: list[str] = Field(max_length=5000)


class CIDREntryCreate(BaseModel):
    cidr: str
    note: str = ""


@router.get("/", dependencies=[Depends(require_permission("ip_lists", "view"))])
def get_ip_lists():
    data = _check_auto_blacklist()
    banned, _events = _parse_fail2ban()

    # 白名單跟 fail2ban 封鎖中的 IP 通常只有個位數，維持即時查詢；永久黑名單動輒上百筆，
    # 全部即時查 RDAP 會讓這頁卡 30 秒以上，所以只用快取（背景排程 fill_blacklist_geo 會慢慢補齊），
    # 完整的即時資料等點開單筆詳情時再查（GET /geo/{ip}）。
    geo = _geo_lookup(list({e["ip"] for e in data["whitelist"]} | {b["ip"] for b in banned}))
    geo = {**_cached_geo([e["ip"] for e in data["blacklist"] if e["ip"] not in geo]), **geo}
    for e in data["whitelist"]:
        e["geo"] = geo.get(e["ip"], {})
    for e in data["blacklist"]:
        e["geo"] = geo.get(e["ip"], {})
    for b in banned:
        b["geo"] = geo.get(b["ip"], {})

    return {
        "whitelist": data["whitelist"],
        "blacklist": data["blacklist"],
        "blocked_ranges": data["blocked_ranges"],
        "fail2ban_banned": banned,
    }


@router.get("/geo/{ip}", dependencies=[Depends(require_permission("ip_lists", "view"))])
def get_ip_geo(ip: str):
    _validate_ip(ip)
    return _geo_lookup([ip])[ip]


@router.post("/{kind}/bulk", dependencies=[Depends(require_permission("ip_lists", "modify"))])
def bulk_add(kind: ListKind, req: BulkIPCreate, admin: dict = Depends(verify_token)):
    """一次加入多個 IP（後台「新增」視窗可以直接貼上一整串）：格式錯誤、已經在清單裡的分別回報，
    其餘全部加入後只存檔＋同步防火牆一次。"""
    data = _load()
    entries = data[kind.value]
    existing = {e["ip"] for e in entries}
    added, duplicates, invalid = [], [], []
    added_at = datetime.now(timezone.utc).isoformat()
    for raw in req.ips:
        raw = raw.strip()
        if not raw:
            continue
        try:
            ip = str(ipaddress.ip_address(raw))
        except ValueError:
            invalid.append(raw)
            continue
        if ip in existing:
            duplicates.append(ip)
            continue
        existing.add(ip)
        entries.append({"ip": ip, "note": req.note, "added_by": admin["username"], "added_at": added_at})
        added.append(ip)
    if added:
        _save(data)
    return {"added": added, "duplicates": duplicates, "invalid": invalid}


@router.post("/{kind}/bulk-delete", dependencies=[Depends(require_permission("ip_lists", "modify"))])
def bulk_delete(kind: ListKind, req: BulkIPDelete):
    data = _load()
    targets = set(req.ips)
    remaining = [e for e in data[kind.value] if e["ip"] not in targets]
    removed = len(data[kind.value]) - len(remaining)
    if removed:
        data[kind.value] = remaining
        _save(data)
    return {"removed": removed}


@router.post("/whitelist", dependencies=[Depends(require_permission("ip_lists", "modify"))])
def add_whitelist(req: IPEntryCreate, admin: dict = Depends(verify_token)):
    _validate_ip(req.ip)
    data = _load()
    if any(e["ip"] == req.ip for e in data["whitelist"]):
        raise HTTPException(status_code=400, detail={"code": "ip_already_listed"})
    data["whitelist"].append({
        "ip": req.ip, "note": req.note, "added_by": admin["username"],
        "added_at": datetime.now(timezone.utc).isoformat(),
    })
    _save(data)
    return {"status": "ok"}


@router.delete("/whitelist/{ip}", dependencies=[Depends(require_permission("ip_lists", "modify"))])
def delete_whitelist(ip: str):
    data = _load()
    remaining = [e for e in data["whitelist"] if e["ip"] != ip]
    if len(remaining) == len(data["whitelist"]):
        raise HTTPException(status_code=404, detail={"code": "ip_not_found"})
    data["whitelist"] = remaining
    _save(data)
    return {"status": "ok"}


@router.post("/blacklist", dependencies=[Depends(require_permission("ip_lists", "modify"))])
def add_blacklist(req: IPEntryCreate, admin: dict = Depends(verify_token)):
    _validate_ip(req.ip)
    data = _load()
    if any(e["ip"] == req.ip for e in data["blacklist"]):
        raise HTTPException(status_code=400, detail={"code": "ip_already_listed"})
    data["blacklist"].append({
        "ip": req.ip, "note": req.note, "added_by": admin["username"],
        "added_at": datetime.now(timezone.utc).isoformat(),
    })
    _save(data)
    return {"status": "ok"}


@router.delete("/blacklist/{ip}", dependencies=[Depends(require_permission("ip_lists", "modify"))])
def delete_blacklist(ip: str):
    data = _load()
    remaining = [e for e in data["blacklist"] if e["ip"] != ip]
    if len(remaining) == len(data["blacklist"]):
        raise HTTPException(status_code=404, detail={"code": "ip_not_found"})
    data["blacklist"] = remaining
    _save(data)
    return {"status": "ok"}


# CIDR 網段封鎖：純紀錄／顯示用，不會被同步進 whitelist/blacklist-ips.txt 或觸發
# mail-ip-lists-sync.service（那條管線只認單一 IP，見 _write_sync_file/_sync_to_disk）。
# 實際生效的封鎖是管理員自己在伺服器上用 ufw 下的，這裡只是讓後台看得到、記錄誰在什麼
# 時候因為什麼理由封鎖了哪個網段，避免只留在 shell 歷史紀錄裡沒人看得到。
@router.post("/blocked-ranges", dependencies=[Depends(require_permission("ip_lists", "modify"))])
def add_blocked_range(req: CIDREntryCreate, admin: dict = Depends(verify_token)):
    _validate_cidr(req.cidr)
    data = _load()
    if any(e["cidr"] == req.cidr for e in data["blocked_ranges"]):
        raise HTTPException(status_code=400, detail={"code": "ip_already_listed"})
    data["blocked_ranges"].append({
        "cidr": req.cidr, "note": req.note, "added_by": admin["username"],
        "added_at": datetime.now(timezone.utc).isoformat(),
    })
    _save(data)
    return {"status": "ok"}


@router.delete("/blocked-ranges/{cidr:path}", dependencies=[Depends(require_permission("ip_lists", "modify"))])
def delete_blocked_range(cidr: str):
    data = _load()
    remaining = [e for e in data["blocked_ranges"] if e["cidr"] != cidr]
    if len(remaining) == len(data["blocked_ranges"]):
        raise HTTPException(status_code=404, detail={"code": "ip_not_found"})
    data["blocked_ranges"] = remaining
    _save(data)
    return {"status": "ok"}
