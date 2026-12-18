# Screenshot harness

Regenerates `docs/screenshots/*.png` from a **fictional** environment, so the pictures never contain real mail
addresses, IPs, logs or host details.

```bash
bash tests/screenshots/run.sh                 # → docs/screenshots/
SHOTS_OUT=/tmp/shots bash tests/screenshots/run.sh
SHOTS_ZH=1 …                                  # also the Traditional Chinese dashboard (needs a CJK font)
```

Needs `mariadbd`, `doveadm`, Node.js 20+, a Python environment with `requirements.txt` (`PYTHON=…`), and a
Chromium for `playwright-core` (`CHROMIUM_PATH=…`, or `npx playwright-core install chromium-headless-shell`).
Install `fonts-noto-color-emoji` (flags) and, for `SHOTS_ZH=1`, `fonts-noto-cjk`.

What is real and what is invented:

| Real | Invented |
|---|---|
| the API, the frontend, a throwaway MariaDB created by the installer's own database setup, the privileged helper (in its test mode) | domains, mailboxes, aliases, admins, IP lists (seeded through the API by `seed_api.py`) |
| | mail / auth / fail2ban / Roundcube / Apache logs, GeoIP + RDAP cache, notifications, login history (`demo_data.py`) |
| | `apt`, `apt-cache`, `dpkg-query`, `systemctl`, `top`, `ss` output (`shims/`); CPU, memory, disk, network counters and uptime (`demo_sitecustomize/`) |

All addresses are from the documentation ranges (192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24, 192.168.1.0/24)
and `example.*` names. `demo_sitecustomize/` makes Python treat the documentation ranges as public so the
geolocation views are populated; it is only put on `PYTHONPATH` by `run.sh` and never installed.

The one thing that is not simulated is the Roundcube release lookup on the System updates page, which queries
GitHub (public data). **Look at every picture before committing** – the harness is careful, not magic.
