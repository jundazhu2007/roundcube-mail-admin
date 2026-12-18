"""Integration test: drives the FastAPI app (in-process, no network) against a real MariaDB and the real
privileged helper. Run through tests/integration/run.sh, which prepares the environment."""
import os
import re
import subprocess
import sys

from fastapi.testclient import TestClient

from api.main import app

TMP = os.environ["TEST_TMP"]
ROOT = os.path.join(TMP, "root")   # the helper runs in test mode with every system path under here
HOME_DIR = os.path.join(ROOT, "var", "vmail", "homes")
HELPER = os.environ["MAIL_ADMIN_HELPER_PATH"]
passed = failed = 0


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  PASS {name}")
    else:
        failed += 1
        print(f"  FAIL {name} {extra}")


# no `with` block: background loops (which poll apt, GitHub, logs) are not started
c = TestClient(app, raise_server_exceptions=False)

r = c.get("/api/health")
check("health reports the version", r.status_code == 200 and r.json().get("version") == open(os.path.join(os.getcwd(), "VERSION")).read().strip(), r.text)

r = c.post("/api/login", json={"username": "tester", "password": "wrong"})
check("wrong password is rejected", r.status_code == 401)
r = c.post("/api/login", json={"username": "tester", "password": "integration-test-pw"})
check("login with the bootstrap admin works", r.status_code == 200 and "access_token" in r.json(), r.text)
H = {"Authorization": "Bearer " + r.json()["access_token"]}

# ---- domains / users / aliases against the schema the installer created
r = c.post("/api/domains/", json={"name": "test.example"}, headers=H)
check("create domain", r.status_code == 200, r.text)
r = c.post("/api/domains/", json={"name": "test.example"}, headers=H)
check("duplicate domain rejected", r.status_code == 400)

pw = "correct horse battery staple"
r = c.post("/api/users/", json={"username": "alice", "password": pw, "domain": "test.example", "quota_mb": 1024}, headers=H)
check("create mailbox", r.status_code == 200 and r.json().get("email") == "alice@test.example", r.text)

for sub in ("new", "cur", "tmp"):
    check(f"Maildir/{sub} created", os.path.isdir(os.path.join(HOME_DIR, "test.example", "alice", "Maildir", sub)))
mode = oct(os.stat(os.path.join(HOME_DIR, "test.example", "alice", "Maildir")).st_mode & 0o777)
check("mailbox directory is private (0700)", mode == "0o700", mode)
mode = oct(os.stat(os.path.join(HOME_DIR, "test.example")).st_mode & 0o777)
check("domain directory is private too (0700)", mode == "0o700", mode)

vu = open(os.path.join(ROOT, "etc", "dovecot", "virtual-users")).read().strip().splitlines()
check("virtual-users has exactly the new mailbox", len(vu) == 1 and vu[0].startswith("alice@test.example:{SHA512-CRYPT}$6$"), repr(vu))
h = vu[0].split(":", 1)[1]
ok = subprocess.run(["doveadm", "pw", "-t", h, "-p", pw], capture_output=True, text=True)
check("the stored hash verifies with doveadm", ok.returncode == 0, ok.stdout + ok.stderr)
bad = subprocess.run(["doveadm", "pw", "-t", h, "-p", "not the password"], capture_output=True, text=True)
check("...and rejects a wrong password", bad.returncode != 0)
check("virtual-users is not world-readable (0640)", oct(os.stat(os.path.join(ROOT, "etc", "dovecot", "virtual-users")).st_mode & 0o777) == "0o640")

r = c.get("/api/users/", headers=H)
check("list users includes size from the helper", r.status_code == 200 and r.json()[0]["maildir_size_mb"] in ("0", "1"), r.text)

for bad_name in ("..", ".", ".hidden", "a..b", "trailing.", "a/b", "x" * 65):
    r = c.post("/api/users/", json={"username": bad_name, "password": pw, "domain": "test.example"}, headers=H)
    check(f"username {bad_name[:12]!r} rejected", r.status_code == 400, r.text)
r = c.post("/api/users/", json={"username": "bob", "password": "short", "domain": "test.example"}, headers=H)
check("short password rejected", r.status_code == 400)

r = c.post("/api/aliases/", json={"alias_prefix": "info", "domain": "test.example", "destination_email": "alice@test.example"}, headers=H)
check("create alias", r.status_code == 200, r.text)
r = c.post("/api/aliases/", json={"alias_prefix": "ghost", "domain": "test.example", "destination_email": "nobody@test.example"}, headers=H)
check("alias to a non-existent mailbox rejected", r.status_code == 400)
r = c.get("/api/aliases/", headers=H)
check("list aliases", r.status_code == 200 and r.json()[0]["alias"] == "info@test.example", r.text)

# ---- settings -> Amavis override through the helper
r = c.post("/api/settings/", json={"spamassassin_threshold": 6.5, "default_quota_mb": 2048}, headers=H)
check("update spam threshold", r.status_code == 200, r.text)
amavis = open(os.path.join(ROOT, "etc", "amavis", "conf.d", "50-user")).read()
check("Amavis override written with the new threshold", "$sa_tag2_level_deflt = 6.5;" in amavis and "$sa_kill_level_deflt = 6.5;" in amavis, amavis)
syslog = open(os.path.join(ROOT, "systemctl.log")).read()
check("amavis was restarted through the helper", "restart amavis" in syslog, syslog)

# ---- IP lists -> helper
r = c.post("/api/ip-lists/whitelist", json={"ip": "203.0.113.9", "note": "test"}, headers=H)
check("add whitelist entry", r.status_code == 200, r.text)
r = c.post("/api/ip-lists/blacklist", json={"ip": "198.51.100.77", "note": "test"}, headers=H)
check("add blacklist entry", r.status_code == 200, r.text)
check("whitelist file written", open(os.path.join(ROOT, "etc", "mail-admin", "whitelist-ips.txt")).read() == "203.0.113.9\n")
check("blacklist file written", open(os.path.join(ROOT, "etc", "mail-admin", "blacklist-ips.txt")).read() == "198.51.100.77\n")
check("ip-list sync unit was started through the helper", "start mail-ip-lists-sync.service" in open(os.path.join(ROOT, "systemctl.log")).read())
r = c.post("/api/ip-lists/blacklist", json={"ip": "not-an-ip"}, headers=H)
check("invalid IP rejected by the API", r.status_code == 400)

# ---- bulk add / delete (IP lists page)
r = c.post("/api/ip-lists/blacklist/bulk", json={"ips": ["198.51.100.1", "198.51.100.2", "198.51.100.77", "bogus", " "], "note": "bulk"}, headers=H)
check("bulk add reports added / duplicate / invalid", r.status_code == 200 and r.json() == {"added": ["198.51.100.1", "198.51.100.2"], "duplicates": ["198.51.100.77"], "invalid": ["bogus"]}, r.text)
bl = open(os.path.join(ROOT, "etc", "mail-admin", "blacklist-ips.txt")).read().split()
check("bulk add is written to the sync file once, validated", sorted(bl) == ["198.51.100.1", "198.51.100.2", "198.51.100.77"], str(bl))
r = c.post("/api/ip-lists/nonsense/bulk", json={"ips": ["198.51.100.9"]}, headers=H)
check("unknown list name rejected", r.status_code == 422)
r = c.post("/api/ip-lists/blacklist/bulk-delete", json={"ips": ["198.51.100.1", "198.51.100.2", "203.0.113.200"]}, headers=H)
check("bulk delete removes only existing entries", r.status_code == 200 and r.json() == {"removed": 2}, r.text)
check("blacklist file updated after bulk delete", open(os.path.join(ROOT, "etc", "mail-admin", "blacklist-ips.txt")).read() == "198.51.100.77\n")

# ---- delete path
r = c.delete("/api/users/alice@test.example", headers=H)
check("delete mailbox", r.status_code == 200, r.text)
check("mailbox directory removed", not os.path.exists(os.path.join(HOME_DIR, "test.example", "alice")))
check("...but the base directory survives", os.path.isdir(HOME_DIR))
check("virtual-users emptied", open(os.path.join(ROOT, "etc", "dovecot", "virtual-users")).read() == "")


# ---- services page: restart / power go through the helper too
r = c.post("/api/services/restart/postfix", headers=H)
check("restart an allowed service", r.status_code == 200 and "restart postfix.service" in open(os.path.join(ROOT, "systemctl.log")).read(), r.text)
r = c.post("/api/services/restart/sshd", headers=H)
check("restart of a service outside the list is refused by the API", r.json().get("error", {}).get("code") == "service_not_allowed", r.text)
r = c.post("/api/services/power/reboot", headers=H)
check("reboot goes through the helper", r.status_code == 200, r.text)


# ---- the helper refuses anything it should not do (called directly, as the API would through sudo)
def helper(*args, stdin=None):
    return subprocess.run([HELPER, *args], input=stdin, capture_output=True, text=True)


def denied(name, *args, stdin=None):
    r = helper(*args, stdin=stdin)
    check(name, r.returncode != 0, r.stdout + r.stderr)
    return r


denied("helper: domain with .. refused", "maildir-create", "../etc", "root")
denied("helper: user .. refused", "maildir-create", "test.example", "..")
denied("helper: user a..b refused", "maildir-create", "test.example", "a..b")
denied("helper: delete user .. refused", "maildir-delete", "test.example", "..")
check("helper: nothing outside the mail dir was touched", os.path.isdir(HOME_DIR))
os.makedirs(os.path.join(HOME_DIR, "test.example"), exist_ok=True)
victim = os.path.join(TMP, "victim"); os.makedirs(victim)
open(os.path.join(victim, "keep.txt"), "w").write("x")
os.symlink(victim, os.path.join(HOME_DIR, "test.example", "evil"))
r = denied("helper: refuses to follow a symlink on delete", "maildir-delete", "test.example", "evil")
check("helper: ...and the target survived", os.path.exists(os.path.join(victim, "keep.txt")))
denied("helper: rejects a passwd-file line with extra fields", "users-file-write", stdin="evil@x.example:{PLAIN}secret::0:0::/:/bin/sh\n")
denied("helper: rejects duplicate users", "users-file-write",
       stdin="a@x.example:{SHA512-CRYPT}$6$abcdefgh$ijklmnopqrstuvwxyz0123\na@x.example:{SHA512-CRYPT}$6$abcdefgh$zzzzzzzzzzzzzzzzzzzzzz\n")
denied("helper: amavis score must be a number", "amavis-threshold", '5; system("id")')
denied("helper: amavis score out of range", "amavis-threshold", "99")
denied("helper: rejects non-IP lines", "ip-list-write", "blacklist", stdin="203.0.113.1\n; rm -rf /\n")
denied("helper: rejects an unknown list name", "ip-list-write", "../../etc/passwd", stdin="")
denied("helper: restart of an unlisted service refused", "service-restart", "ssh")
denied("helper: start of a non-oneshot service refused", "service-start", "postfix")
denied("helper: power accepts only reboot/poweroff", "power", "halt")
denied("helper: unknown action refused", "rm-everything")
denied("helper: wrong argument count refused", "maildir-size", "test.example")

# ---- every call is audit-logged, and no password hash ever reaches the log
audit = open(os.path.join(ROOT, "var", "log", "mail-admin", "helper.log")).read()
check("audit log records allowed calls", "result=ok" in audit and "maildir-create" in audit)
check("audit log records refused calls", "result=denied" in audit)
check("audit log never contains a password hash", "$6$" not in audit)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
