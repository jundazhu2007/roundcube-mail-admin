#!/usr/bin/env bash
# Regenerates docs/screenshots from a FICTIONAL demo environment: a throwaway MariaDB, the real API and the
# real frontend, with every log, cache and command output replaced by invented data (demo_data.py, shims/).
# Nothing from the machine it runs on is shown, and nothing outside a temp directory is modified.
#
#   bash tests/screenshots/run.sh                       # writes docs/screenshots/*.png
# Needs: mariadbd, doveadm, Node.js 20+, a Python venv with requirements.txt (PYTHON=...), and a Chromium for
# playwright-core (CHROMIUM_PATH=..., or run `npx playwright-core install chromium-headless-shell` first).
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
PYTHON="${PYTHON:-python3}"
DB_PORT="${DEMO_DB_PORT:-33421}"; API_PORT="${DEMO_API_PORT:-18721}"; UI_PORT="${DEMO_UI_PORT:-15721}"
OUT="${SHOTS_OUT:-$ROOT/docs/screenshots}"
ADMIN_PW="demo-admin-Passw0rd"

for t in mariadbd mariadb-install-db mariadb doveadm node npm; do command -v "$t" >/dev/null 2>&1 || { echo "missing: $t"; exit 1; }; done

T="$(mktemp -d)"; PIDS=()
cleanup() { for p in "${PIDS[@]}"; do kill "$p" 2>/dev/null; done; [ -f "$T/mdb.pid" ] && kill "$(cat "$T/mdb.pid")" 2>/dev/null; sleep 1; rm -rf "$T"; }
trap cleanup EXIT

echo "== database"
mariadb-install-db --no-defaults --datadir="$T/data" --auth-root-authentication-method=normal --skip-test-db >"$T/install.log" 2>&1 || { cat "$T/install.log"; exit 1; }
mariadbd --no-defaults --datadir="$T/data" --socket="$T/sock" --port="$DB_PORT" --bind-address=127.0.0.1 --pid-file="$T/mdb.pid" \
         --skip-name-resolve --log-error="$T/err.log" >/dev/null 2>&1 &
for _ in $(seq 1 40); do mariadb -S "$T/sock" -uroot -e 'select 1' >/dev/null 2>&1 && break; sleep 1; done
mkdir -p "$T/bin"
printf '#!/bin/sh\nexec /usr/bin/mariadb -S "%s" -uroot "$@"\n' "$T/sock" > "$T/bin/mariadb"
printf '#!/bin/sh\nexit 0\n' > "$T/bin/systemctl-installer"; chmod +x "$T/bin/"*
DBPW="Demo$(date +%s)"
( PATH="$T/bin:$PATH"; ln -sf systemctl-installer "$T/bin/systemctl"
  . "$ROOT/deploy/installer/main.sh"; set +eE; trap - ERR
  reset_options; MODE=full; MAIL_HOSTNAME=mail.example.com; MAIL_DOMAIN=example.com; TLS_MODE=selfsigned; ADMIN_ALLOW=127.0.0.1
  apply_defaults; WEBMAIL=1; DB_MAILUSER_PASS="$DBPW"; RC_DB_PASS="unused$DBPW"; DRY_RUN=0; setup_database_full >/dev/null ) || exit 1

echo "== fictional data"
R="$T/root"; mkdir -p "$R/var/vmail/homes" "$R/etc/mail-admin"
printf 'MAIL_ADMIN_MAILDATA_PATH=/var/vmail/homes\nMAIL_ADMIN_MANAGED_SERVICES=postfix,dovecot,amavis,clamav-daemon,opendkim,apache2,fail2ban,mariadb\n' > "$R/etc/mail-admin/mail-admin.env"
rm -rf "$T/app" && mkdir -p "$T/app" && cp -R "$ROOT/api" "$T/app/api" && cp "$ROOT/VERSION" "$T/app/VERSION" && rm -rf "$T/app/api/data" && mkdir -p "$T/app/api/data"
"$PYTHON" "$HERE/demo_data.py" --root "$R" --data "$T/app/api/data" || exit 1

echo "== API"
HASH="$("$PYTHON" -c 'import bcrypt,sys; print(bcrypt.hashpw(sys.argv[1].encode(), bcrypt.gensalt(4)).decode())' "$ADMIN_PW")"
(
  cd "$T/app"
  export PATH="$HERE/shims:$PATH" PYTHONPATH="$HERE/demo_sitecustomize:$T/app" PYTHONDONTWRITEBYTECODE=1
  export MAIL_ADMIN_JWT_SECRET="demo-secret" MAIL_ADMIN_USER=admin MAIL_ADMIN_PASS_HASH="$HASH"
  export MAIL_ADMIN_DB_PORT="$DB_PORT" MAIL_ADMIN_DB_PASS="$DBPW" MAIL_ADMIN_DEFAULT_DOMAIN=example.com
  export MAIL_ADMIN_MAILDATA_PATH="$R/var/vmail/homes" MAIL_ADMIN_SUDO="" MAIL_ADMIN_HELPER_PATH="$ROOT/deploy/sbin/mail-admin-helper" MAIL_ADMIN_HELPER_TESTROOT="$R"
  export MAIL_ADMIN_LOG_PATH="$R/var/log/mail.log" MAIL_ADMIN_AUTH_LOG="$R/var/log/auth.log" MAIL_ADMIN_FAIL2BAN_LOG="$R/var/log/fail2ban.log"
  export MAIL_ADMIN_ROUNDCUBE_LOGINS_LOG="$R/var/log/roundcube/userlogins.log" MAIL_ADMIN_APACHE_ACCESS_LOG="$R/var/log/apache2/other_vhosts_access.log"
  export MAIL_ADMIN_STATE_DIR="$R/var/lib" MAIL_ADMIN_ROUNDCUBE_DIR="$R/var/www/roundcube" MAIL_ADMIN_CLAMAV_DB="$R/var/lib/clamav/daily.cld"
  export MAIL_ADMIN_APT_HISTORY_LOG="$R/var/log/apt/history.log" MAIL_ADMIN_REBOOT_REQUIRED_FILE="$R/var/run/reboot-required"
  export WEBAUTHN_RP_ID=localhost WEBAUTHN_ORIGIN="http://localhost:$UI_PORT"
  exec "$PYTHON" -m uvicorn api.main:app --host 127.0.0.1 --port "$API_PORT" --log-level warning
) >"$T/api.log" 2>&1 &
PIDS+=($!)
for _ in $(seq 1 40); do curl -fsS "http://127.0.0.1:$API_PORT/api/health" >/dev/null 2>&1 && break; sleep 0.5; done
curl -fsS "http://127.0.0.1:$API_PORT/api/health" >/dev/null || { echo "API did not start"; cat "$T/api.log"; exit 1; }
"$PYTHON" "$HERE/seed_api.py" --api "http://127.0.0.1:$API_PORT" --user admin --password "$ADMIN_PW" --root "$R" || { cat "$T/api.log"; exit 1; }

echo "== frontend"
[ -d "$ROOT/frontend/node_modules" ] || (cd "$ROOT/frontend" && npm ci --no-audit --no-fund >/dev/null)
(cd "$ROOT/frontend" && MAIL_ADMIN_API_URL="http://127.0.0.1:$API_PORT" exec npx vite --host 127.0.0.1 --port "$UI_PORT" --strictPort) >"$T/ui.log" 2>&1 &
PIDS+=($!)
for _ in $(seq 1 60); do curl -fsS "http://127.0.0.1:$UI_PORT/admin/" >/dev/null 2>&1 && break; sleep 0.5; done
[ -d "$HERE/node_modules/playwright-core" ] || (cd "$HERE" && npm install --no-audit --no-fund >/dev/null)

echo "== screenshots -> $OUT"
(cd "$HERE" && PANEL_USER=admin PANEL_PASS="$ADMIN_PW" node shots.mjs "http://127.0.0.1:$UI_PORT/admin" "$OUT")
echo "done"
