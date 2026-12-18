#!/usr/bin/env python3
"""Fill the demo panel through its own API: domains, mailboxes, aliases, admins, IP lists, and some mail in the boxes.

  seed_api.py --api http://127.0.0.1:18700 --user admin --password ... --root DIR
Only fictional data (see demo_data.py). Uses nothing but the standard library.
"""
import argparse
import json
import os
import urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--api", required=True)
ap.add_argument("--user", default="admin")
ap.add_argument("--password", required=True)
ap.add_argument("--root", required=True)
args = ap.parse_args()
PW = "demo-Passw0rd-123"


def call(method, path, body=None, token=None):
    req = urllib.request.Request(args.api + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + token} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} -> {e.code} {e.read().decode()[:200]}")


tok = call("POST", "/api/login", {"username": args.user, "password": args.password})["access_token"]
ips = json.load(open(os.path.join(args.root, "demo-ips.json")))

for d in ("example.com", "example.org", "acme.example"):
    call("POST", "/api/domains/", {"name": d}, tok)

boxes = [("alice", "example.com", 10240, 148), ("bob", "example.com", 5120, 61), ("carol", "example.com", 5120, 23),
         ("dave", "example.com", 2048, 8), ("support", "example.com", 20480, 212), ("billing", "example.com", 5120, 35),
         ("info", "example.org", 10240, 17), ("hello", "example.org", 2048, 2), ("team", "acme.example", 10240, 44)]
for user, dom, quota, _mb in boxes:
    call("POST", "/api/users/", {"username": user, "password": PW, "domain": dom, "quota_mb": quota}, tok)

for prefix, dom, dest in [("sales", "example.com", "alice@example.com"), ("postmaster", "example.com", "alice@example.com"),
                          ("abuse", "example.com", "alice@example.com"), ("press", "example.com", "bob@example.com"),
                          ("contact", "example.org", "info@example.org"), ("jobs", "acme.example", "team@acme.example")]:
    call("POST", "/api/aliases/", {"alias_prefix": prefix, "domain": dom, "destination_email": dest}, tok)

# mail in the boxes (the panel only shows sizes)
for user, dom, _q, mb in boxes:
    cur = os.path.join(args.root, "var/vmail/homes", dom, user, "Maildir", "cur")
    for i in range(max(1, mb // 4)):
        with open(os.path.join(cur, f"{1760000000 + i}.M{i}P1.mail:2,S"), "wb") as f:
            f.truncate(0)
            f.write(os.urandom(4 * 1024 * 1024) if mb > 4 else os.urandom(max(1, mb) * 1024 * 1024))

def perms(modify_modules):
    mods_mod = ["users", "domains", "aliases", "services", "settings", "ip_lists"]
    view_only = ["logs", "stats", "security", "webmail_logins", "admin_logins"]
    return {**{m: {"view": True, "modify": m in modify_modules} for m in mods_mod}, **{m: {"view": True} for m in view_only}}


call("POST", "/api/admins/", {"username": "operator", "password": PW, "display_name": "Olivia Operator",
                              "permissions": perms({"users", "domains", "aliases"})}, tok)
call("POST", "/api/admins/", {"username": "auditor", "password": PW, "display_name": "Adam Auditor", "permissions": perms(set())}, tok)

call("POST", "/api/ip-lists/whitelist/bulk", {"ips": ["192.168.1.1", ips["trusted"][0], ips["trusted"][1]], "note": "office / admin home"}, tok)
call("POST", "/api/ip-lists/blacklist/bulk", {"ips": ips["heavy"], "note": "repeated SASL / SSH failures"}, tok)
call("POST", "/api/ip-lists/blacklist/bulk", {"ips": ips["recent"][:10], "note": "port-25 scanner"}, tok)
call("POST", "/api/ip-lists/blocked-ranges", {"cidr": "198.51.100.0/25", "note": "abusive hosting network"}, tok)
call("POST", "/api/ip-lists/blocked-ranges", {"cidr": "192.0.2.0/26", "note": "credential-stuffing botnet"}, tok)
print("seeded: 3 domains,", len(boxes), "mailboxes, 6 aliases, 2 extra admins, IP lists")

# The auto-blacklist background task (the real feature) raises one notification per repeat offender in the fake logs.
# Wait for it to settle, then keep only a handful so the bell/panel screenshots are readable.
import time
last = -1
for _ in range(40):
    items = call("GET", "/api/notifications/", token=tok)
    items = items.get("items", items) if isinstance(items, dict) else items
    if len(items) == last:
        break
    last = len(items)
    time.sleep(2)
keep = 0
for n in items:
    if n.get("type") == "auto_blacklist":
        keep += 1
        if keep > 3:
            call("DELETE", "/api/notifications/" + n["id"], token=tok)
print("notifications kept:", call("GET", "/api/notifications/", token=tok)["total_count"])
