#!/usr/bin/env python3
"""Generate completely fictional data for the demo / screenshot environment.

Nothing here comes from a real server: domains are example.*, public addresses come from the documentation
ranges (RFC 5737: 192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24), people are alice/bob/carol, organisations are
made up. The files are laid out the way the panel expects them, below a fake root directory, so the real API can be
pointed at them with environment variables (see run.sh).

  demo_data.py --root DIR --data DIR [--seed N]
"""
import argparse
import json
import os
import random
import time
from datetime import datetime, timedelta, timezone

ap = argparse.ArgumentParser()
ap.add_argument("--root", required=True, help="fake filesystem root (var/log, var/lib, ...)")
ap.add_argument("--data", required=True, help="the API's data directory (api/data)")
ap.add_argument("--seed", type=int, default=20261218)
args = ap.parse_args()

rnd = random.Random(args.seed)
NOW = datetime.now(timezone.utc).replace(microsecond=0)
ROOT, DATA = args.root, args.data


def path(*p):
    full = os.path.join(ROOT, *p)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    return full


def iso(dt):  # rsyslog RFC 3339 timestamps (the panel reads the first 10 characters as the day)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{rnd.randint(0, 999999):06d}+00:00"


# ------------------------------------------------------------------ fictional people, hosts and networks
USERS = ["alice@example.com", "bob@example.com", "carol@example.com", "dave@example.com", "support@example.com",
         "billing@example.com", "info@example.org", "hello@example.org"]
PEERS = ["partner@example.net", "orders@shop.example", "noreply@news.example", "ceo@acme.example", "ops@cloud.example",
         "team@startup.example", "invoice@vendor.example", "friend@example.net"]
LAN = ["192.168.1.20", "192.168.1.34", "192.168.1.52"]

# (country code, country, region, city, ISP, AS, registry)
PLACES = [
    ("US", "United States", "Virginia", "Ashburn", "Example Cloud Hosting", "AS64500 Example Cloud", "ARIN"),
    ("CN", "China", "Guangdong", "Guangzhou", "Demo Telecom Co.", "AS64501 Demo Telecom", "APNIC"),
    ("RU", "Russia", "Moscow", "Moscow", "Sample Networks LLC", "AS64502 Sample Networks", "RIPE"),
    ("BR", "Brazil", "Sao Paulo", "Sao Paulo", "Teste Provedor Ltda", "AS64503 Teste Provedor", "LACNIC"),
    ("IN", "India", "Maharashtra", "Mumbai", "Sample Broadband Pvt", "AS64504 Sample Broadband", "APNIC"),
    ("DE", "Germany", "Hesse", "Frankfurt", "Beispiel Hosting GmbH", "AS64505 Beispiel Hosting", "RIPE"),
    ("NL", "Netherlands", "North Holland", "Amsterdam", "Voorbeeld Servers BV", "AS64506 Voorbeeld Servers", "RIPE"),
    ("VN", "Vietnam", "Hanoi", "Hanoi", "Mau Internet JSC", "AS64507 Mau Internet", "APNIC"),
    ("ID", "Indonesia", "Jakarta", "Jakarta", "Contoh Net PT", "AS64508 Contoh Net", "APNIC"),
    ("TW", "Taiwan", "Taipei City", "Taipei", "Demo Broadband Taiwan", "AS64509 Demo Broadband", "APNIC"),
    ("JP", "Japan", "Tokyo", "Tokyo", "Sample Communications KK", "AS64510 Sample Communications", "APNIC"),
    ("KR", "South Korea", "Seoul", "Seoul", "Yesi Telecom", "AS64511 Yesi Telecom", "APNIC"),
    ("FR", "France", "Ile-de-France", "Paris", "Exemple Reseau SAS", "AS64512 Exemple Reseau", "RIPE"),
]
WEIGHTS = [18, 22, 14, 6, 8, 6, 7, 6, 5, 2, 2, 2, 2]

ATTACKERS = []
for n, base in enumerate(["203.0.113.", "198.51.100.", "192.0.2."]):
    for host in range(2, 70, 1 if n < 2 else 2):
        ATTACKERS.append(base + str(host))
rnd.shuffle(ATTACKERS)
PLACE_OF = {ip: rnd.choices(PLACES, WEIGHTS)[0] for ip in ATTACKERS}
TRUSTED_PUBLIC = {"203.0.113.250": PLACES[9], "203.0.113.251": PLACES[10]}   # admins connecting from home / an office
PLACE_OF.update(TRUSTED_PUBLIC)
HEAVY = ATTACKERS[:14]          # repeat offenders: banned several times -> auto blacklist
ATTACKERS_RECENT = ATTACKERS[14:40]

UA = {
    "mac": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36",
    "win": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:140.0) Gecko/20100101 Firefox/140.0",
    "iphone": "Mozilla/5.0 (iPhone; CPU iPhone OS 19_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/19.1 Mobile/15E148 Safari/604.1",
    "android": "Mozilla/5.0 (Linux; Android 16; Pixel 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Mobile Safari/537.36",
    "linux": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36",
}


def rand_time(days_back, hour_weights=None):
    day = NOW - timedelta(days=rnd.uniform(0, days_back))
    return day.replace(minute=rnd.randint(0, 59), second=rnd.randint(0, 59))


def qid():
    return "".join(rnd.choices("0123456789ABCDEF", k=10))


# ------------------------------------------------------------------ mail.log (postfix / amavis)
lines = []
for d in range(30, -1, -1):
    day = (NOW - timedelta(days=d)).replace(hour=0, minute=0, second=0)
    is_today = d == 0
    cap = NOW if is_today else day + timedelta(days=1)
    spike = rnd.random() < 0.12
    counts = dict(sent=rnd.randint(30, 90), blocked=rnd.randint(8, 30) * (3 if spike else 1), spam=rnd.randint(2, 12),
                  virus=1 if rnd.random() < 0.15 else 0, sasl=rnd.randint(4, 25) * (4 if spike else 1))
    if is_today:
        counts = {k: max(1, v // 2) for k, v in counts.items()}
    span = max(60, int((cap - day).total_seconds()))

    def at():
        return day + timedelta(seconds=rnd.randint(0, span - 1))

    for _ in range(counts["sent"]):
        t, rcpt, sender = at(), rnd.choice(PEERS), rnd.choice(USERS)
        lines.append((t, f"{iso(t)} mail postfix/smtp[{rnd.randint(1000, 9999)}]: {qid()}: to=<{rcpt}>, relay=mx.example.net[198.51.100.{rnd.randint(2, 30)}]:25, "
                         f"delay={rnd.uniform(0.2, 3):.1f}, delays=0.1/0/0.6/0.4, dsn=2.0.0, status=sent (250 2.0.0 Ok: queued as {qid()})"))
    for _ in range(counts["blocked"]):
        t, ip = at(), rnd.choice(ATTACKERS)
        lines.append((t, f"{iso(t)} mail postfix/postscreen[{rnd.randint(1000, 9999)}]: BLOCKED [{ip}]:{rnd.randint(1024, 65000)} "
                         f"(DNSBL rank {rnd.randint(2, 6)}) for example.invalid"))
    for _ in range(counts["spam"]):
        t = at()
        lines.append((t, f"{iso(t)} mail amavis[{rnd.randint(1000, 9999)}]: (0{rnd.randint(1000, 9999)}-01) Spam: score={rnd.uniform(5.2, 14):.2f} "
                         f"from=<{rnd.choice(PEERS)}> to=<{rnd.choice(USERS)}> tagged ***SPAM***"))
    for _ in range(counts["virus"]):
        t = at()
        lines.append((t, f"{iso(t)} mail amavis[{rnd.randint(1000, 9999)}]: (0{rnd.randint(1000, 9999)}-02) Blocked INFECTED (Win.Test.EICAR_HDB-1) "
                         f"{{DiscardedInbound,Quarantined}}, from=<{rnd.choice(PEERS)}> -> <{rnd.choice(USERS)}>"))
    for _ in range(counts["sasl"]):
        t, ip = at(), rnd.choice(ATTACKERS)
        lines.append((t, f"{iso(t)} mail postfix/submissions/smtpd[{rnd.randint(1000, 9999)}]: warning: unknown[{ip}]: SASL LOGIN authentication failed: authentication failure"))
    for _ in range(rnd.randint(3, 10)):
        t = at()
        lines.append((t, f"{iso(t)} mail dovecot[{rnd.randint(1000, 9999)}]: imap-login: Login: user=<{rnd.choice(USERS)}>, method=PLAIN, rip={rnd.choice(LAN)}, lip=192.168.1.10, TLS"))
lines.sort(key=lambda x: x[0])
with open(path("var/log/mail.log"), "w") as f:
    f.write("\n".join(l for _, l in lines) + "\n")

# ------------------------------------------------------------------ auth.log (ssh)
with open(path("var/log/auth.log"), "w") as f:
    out = []
    for _ in range(420):
        t, ip = rand_time(30), rnd.choice(ATTACKERS)
        user = rnd.choice(["root", "admin", "ubuntu", "test", "oracle", "git", "postgres"])
        word = "Invalid user" if user != "root" else "Failed password for"
        out.append((t, f"{iso(t)} mail sshd[{rnd.randint(1000, 9999)}]: {word} {user} from {ip} port {rnd.randint(30000, 60000)}"
                       + (" ssh2" if word.startswith("Failed") else "")))
    out.sort(key=lambda x: x[0])
    f.write("\n".join(l for _, l in out) + "\n")

# ------------------------------------------------------------------ fail2ban.log
events = []
jails = ["postfix", "postfix-sasl", "dovecot", "sshd"]
for ip in HEAVY:
    jail = rnd.choice(jails)
    for _ in range(rnd.randint(3, 6)):
        t = rand_time(28)
        events.append((t, "Ban", jail, ip))
        events.append((t + timedelta(hours=1), "Unban", jail, ip))
for ip in ATTACKERS[14:]:
    for _ in range(rnd.randint(1, 2)):
        t = rand_time(30)
        events.append((t, "Ban", rnd.choice(jails), ip))
        events.append((t + timedelta(hours=1), "Unban", events[-1][2], ip))
for ip in ATTACKERS_RECENT[:7]:          # banned right now
    jail = rnd.choice(jails)
    events.append((NOW - timedelta(minutes=rnd.randint(3, 50)), "Ban", jail, ip))
events.sort(key=lambda e: e[0])
with open(path("var/log/fail2ban.log"), "w") as f:
    for t, action, jail, ip in events:
        f.write(f"{t.strftime('%Y-%m-%d %H:%M:%S')},{rnd.randint(100, 999)} fail2ban.actions        [{rnd.randint(500, 900)}]: NOTICE  [{jail}] {action} {ip}\n")

# ------------------------------------------------------------------ Roundcube + Apache (webmail logins)
rc, ap_lines = [], []
for _ in range(360):
    t = rand_time(30)
    user = rnd.choice(USERS)
    ok = rnd.random() < 0.9
    ip = rnd.choice(LAN) if rnd.random() < 0.55 else rnd.choice(list(TRUSTED_PUBLIC) + ATTACKERS[:20])
    if ip in ATTACKERS:
        ok = rnd.random() < 0.05
    ua = UA[rnd.choice(["mac", "win", "iphone", "android", "linux"])]
    word = "Successful" if ok else "Failed"
    rc.append((t, f"[{t.strftime('%d-%b-%Y %H:%M:%S')} +0000]: <{''.join(rnd.choices('0123456789abcdef', k=8))}> {word} login for {user} (ID: {rnd.randint(1, 9)}) "
                  f"from {ip} (X-Forwarded-For: {ip}) in session {''.join(rnd.choices('0123456789abcdef', k=16))}"))
    at = t - timedelta(seconds=rnd.randint(1, 3))
    ap_lines.append((at, f"mail.example.com:443 {ip} - - [{at.strftime('%d/%b/%Y:%H:%M:%S')} +0000] \"POST /roundcube/?_task=login HTTP/1.1\" "
                         f"{302 if ok else 401} 3515 \"https://mail.example.com/roundcube/\" \"{ua}\" \"h={ip}\""))
rc.sort(key=lambda x: x[0]); ap_lines.sort(key=lambda x: x[0])
with open(path("var/log/roundcube/userlogins.log"), "w") as f:
    f.write("\n".join(l for _, l in rc) + "\n")
with open(path("var/log/apache2/other_vhosts_access.log"), "w") as f:
    f.write("\n".join(l for _, l in ap_lines) + "\n")

# ------------------------------------------------------------------ admin panel login history (api/data)
os.makedirs(DATA, exist_ok=True)
admin_users = ["admin", "operator", "auditor"]
with open(os.path.join(DATA, "admin_logins.log"), "w") as f:
    rows = []
    for _ in range(120):
        t = rand_time(30)
        who = rnd.choice(admin_users)
        ok = rnd.random() < 0.92
        ip = rnd.choice(LAN + ["203.0.113.250"]) if ok else rnd.choice(ATTACKERS[:12] + LAN)
        rows.append((t, {"time": t.isoformat(), "username": who if ok or rnd.random() < 0.5 else rnd.choice(["root", "administrator", who]),
                         "success": ok, "ip": ip, "user_agent": UA[rnd.choice(["mac", "win", "iphone", "linux"])]}))
    rows.sort(key=lambda x: x[0])
    f.write("\n".join(json.dumps(r) for _, r in rows) + "\n")

# ------------------------------------------------------------------ GeoIP / RDAP cache for every public address above
cache = {}
future = time.time() + 30 * 86400      # always "fresh": the demo must never call out to a lookup service
for ip, place in PLACE_OF.items():
    cc, country, region, city, isp, asn, registry = place
    cache[ip] = {"_cached_at": future, "data": {
        "is_private": False, "queried_at": NOW.isoformat(),
        "geoip": {"country": country, "country_code": cc, "isp": isp, "city": city, "region": region, "as": asn},
        "rdap": {"registry": registry, "netname": "EXAMPLE-" + cc + "-NET", "registrant_org": isp, "registered_country": cc},
    }}
with open(os.path.join(DATA, "geoip_cache.json"), "w") as f:
    json.dump(cache, f)

# ------------------------------------------------------------------ notifications
def note(type_, minutes_ago, read=False, **extra):
    t = NOW - timedelta(minutes=minutes_ago)
    sev = {"auto_blacklist": "warning", "reboot_required": "warning", "apt_security_updates": "warning",
           "roundcube_security_update": "danger", "clamav_infected": "danger", "rkhunter_warning": "warning",
           "service_down": "danger"}.get(type_, "info")
    return {"id": "".join(rnd.choices("0123456789abcdef", k=12)), "type": type_, "dedup_key": None, "severity": sev,
            "created_at": t.isoformat(), "read": read, **extra}


notes = [
    note("service_down", 12, service="opendkim", status="inactive"),
    note("apt_security_updates", 95, count=3),
    note("auto_blacklist", 140, ip=HEAVY[0], banned_count=5),
    note("auto_blacklist", 260, ip=HEAVY[1], banned_count=3),
    note("auto_blacklist_skipped", 400, ip="198.51.100.8", host="mail-out.example.net", reason="ever_delivered_mail"),
    note("reboot_required", 900, packages=["linux-image-generic", "libc6"]),
    note("roundcube_security_update", 2200, read=True, current="1.7.3", latest="1.7.4"),
    note("rkhunter_warning", 3000, read=True, count=2, finished_at=(NOW - timedelta(days=2)).isoformat()),
    note("auto_blacklist", 4300, read=True, ip=HEAVY[2], banned_count=4),
]
with open(os.path.join(DATA, "notifications.json"), "w") as f:
    json.dump(notes, f, indent=2)

# ------------------------------------------------------------------ one-click maintenance state, ClamAV db, Roundcube, apt history
def state(dirname, status, finished_ago_h, log="", **extra):
    d = path("var/lib", dirname, "status")
    with open(d, "w") as f:
        f.write(status + "\n")
    with open(path("var/lib", dirname, "finished_at"), "w") as f:
        f.write((NOW - timedelta(hours=finished_ago_h)).isoformat() + "\n")
    for name, content in dict(log=log, **extra).items():
        if name == "log":
            continue
        with open(path("var/lib", dirname, name), "w") as f:
            f.write(str(content) + "\n")
    return d


state("mail-admin-apt-upgrade", "success", 30)
open(path("var/lib/mail-admin-apt-upgrade/upgrade.log"), "w").write("== apt-get update\nHit:1 http://archive.example/ubuntu resolute InRelease\n== apt-get upgrade\n12 upgraded, 0 newly installed, 0 to remove and 0 not upgraded.\n")
state("mail-admin-clamav-scan", "clean", 9)
open(path("var/lib/mail-admin-clamav-scan/scan.log"), "w").write("\n----------- SCAN SUMMARY -----------\nScanned files: 184233\nInfected files: 0\nTime: 412.3 sec\n")
state("mail-admin-rkhunter", "clean", 5, warning_count=0)
open(path("var/lib/mail-admin-rkhunter/check.log"), "w").write("")
with open(path("var/lib/clamav/daily.cld"), "w") as f:
    f.write("demo")
os.utime(path("var/lib/clamav/daily.cld"), (time.time() - 3 * 3600, time.time() - 3 * 3600))
with open(path("var/www/roundcube/program/include/iniset.php"), "w") as f:
    f.write("<?php\ndefine('RCMAIL_VERSION', '1.7.4');\n")
with open(path("var/log/apt/history.log"), "w") as f:
    for d_ago in (9, 3, 1):
        t = NOW - timedelta(days=d_ago, hours=2)
        f.write(f"Start-Date: {t:%Y-%m-%d  %H:%M:%S}\nCommandline: apt-get upgrade\nEnd-Date: {(t + timedelta(minutes=3)):%Y-%m-%d  %H:%M:%S}\n\n")

with open(path("demo-ips.json"), "w") as f:       # shared with seed_api.py
    json.dump({"heavy": HEAVY, "recent": ATTACKERS_RECENT, "trusted": list(TRUSTED_PUBLIC), "lan": LAN}, f)

print(f"demo data written: {len(lines)} mail.log lines, {len(events)} fail2ban events, {len(cache)} geo entries")
