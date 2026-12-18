# Changelog

## [1.2.0] – 2026-12-18

### Added
- **Screenshots** of the admin panel in the README and `docs/screenshots/`, taken from a fictional demo
  environment (example.com data, documentation IP ranges, invented logs and command output).
  `bash tests/screenshots/run.sh` rebuilds them; nothing from the machine running it is shown.
- **System updates page** reworked:
  - *Check for updates now*: re-runs every check on demand (apt index refresh via a new
    `mail-admin-apt-refresh.service`, Roundcube, PHP, ClamAV database) without installing anything;
  - *Key software versions* with source, current and latest version for Apache, MariaDB, Postfix, Dovecot, OpenSSL,
    Roundcube and PHP; pending packages split into Ubuntu system / software, security updates marked;
  - *Restart needed* tab: kernel running vs. installed, and services still using libraries an upgrade replaced
    (core components such as dbus are flagged "wait for next reboot"; detection runs in the helper because
    only root can read `/proc/<pid>/maps`);
  - Ubuntu PHP card (version, Apache module, last Ubuntu patch);
  - **One-click update** is now a chain: `apt upgrade`, then the Roundcube update, in a single run.
- **Notifications**: bell with unread count, All/Unread tabs, mark-all-read and dismiss; the panel raises notices for services that are down,
  pending security updates, a reboot being required, new Roundcube releases, rkhunter warnings, ClamAV detections
  and IPs that were automatically blacklisted (or deliberately skipped, e.g. because they ever delivered mail).
- **Privileged helper audit log**: every call (allowed, failed, refused) is recorded in
  `/var/log/mail-admin/helper.log` and syslog, rotated by logrotate. Written content is logged as line count and
  SHA-256 prefix only. Previous versions of every file the helper replaces are kept in `/var/backups/mail-admin`.
- New integration tests: service/power actions, audit log contents (no password hashes), more helper attacks.

### Changed
- **Privilege model simplified**: sudoers now allows only `mail-admin-helper` and the four maintenance scripts.
  Service restarts, reboot/power-off and starting the sync/refresh units moved into the helper (`service-restart`,
  `service-start`, `power`), each restricted to a fixed list. The helper's actions are renamed
  (`users-file-write`, `ip-list-write`, `amavis-threshold`, …) and the old `api/privileged.py` is gone.
- The **Dovecot password file is now `640 root:dovecot`** (was `644 root:root`, readable by every local user);
  `--upgrade` tightens an existing file immediately.
- **Roundcube upgrades stay inside the installed release series** (1.7.x → 1.7.y); a new series is reported as
  "manual upgrade required". The release is chosen from the GitHub releases list and its published SHA-256
  digest is verified before anything is replaced.
- Auto-blacklist notes are written in English (the filter uses the `added_by` field, not the text).
- More paths are configurable by environment variable (`MAIL_ADMIN_FAIL2BAN_LOG`, `MAIL_ADMIN_AUTH_LOG`,
  `MAIL_ADMIN_STATE_DIR`, `MAIL_ADMIN_APT_HISTORY_LOG`, `MAIL_ADMIN_REBOOT_REQUIRED_FILE`, `MAIL_ADMIN_CLAMAV_DB`,
  `MAIL_ADMIN_HELPER_PATH`, `MAIL_ADMIN_SUDO`); the Vite dev proxy target is `MAIL_ADMIN_API_URL`.

### Fixed
- Untranslated text in the English and Japanese UI: the Mail logs and Statistics pages and the mobile menu label
  were hard-coded Chinese; the *Reset password* button on the Admin accounts page showed its raw key
  (`admins.resetPasswordButton`) in every language.
- English badges used a full-width colon (`apt：…`).

### Upgrade notes
- `sudo mail-admin-install --upgrade` (see [docs/INSTALL.md](docs/INSTALL.md)) replaces the helper, sudoers rules,
  systemd units and logrotate config together – do not copy single files by hand, the API and the helper must be
  the same release.
- Not included in this open-source release: features that only make sense on the maintainer's own server
  (building PHP from the official sources, a third-party PHP repository watcher, an updater for developer
  tools).

## [1.1.1] – 2026-10-20

### Added
- Every admin page has its own URL (`/admin/<page>`): reload, bookmarks, the browser's back/forward buttons and
  "open in new tab" now work; the tab title shows the current page.
- IP lists page rebuilt: search and paging, filters (source, jail), select-all, **bulk add** (paste many
  addresses at once) and **bulk delete**, separate tabs for fail2ban bans and blocked ranges. Blacklist GeoIP
  details are filled in by a background job and fetched on demand (`GET /api/ip-lists/geo/{ip}`), so the page no
  longer stalls on large blacklists.

### Fixed
- After the session expires the panel reloads into the login page instead of redirecting to a non-existent
  `/login` (404); a failed passkey login no longer triggers a reload.

## [1.1.0] – 2026-10-15

### Added
- **One-command installer** (`install.sh`): installs and configures Postfix, Dovecot 2.4, MariaDB, Amavis
  (ClamAV + SpamAssassin), OpenDKIM, Roundcube 1.7, Apache, certbot, fail2ban and the admin panel on Ubuntu
  26.04 LTS. Interactive wizard, fully scriptable with flags or a config file, `--dry-run`, idempotent re-runs,
  `--upgrade`, `--mode admin-only` for existing servers. Prints the DNS records to create.
- Optional **Cloudflare** support: Tunnel (`cloudflared`) for the web UI and Let's Encrypt via the Cloudflare
  DNS API – independent of each other.
- Optional **NFS** mail storage (fstab entry + systemd `RequiresMountsFor`), or the local disk.
- Many more choices: certificate source, who may reach the panel, webmail access/plugins/skin/language,
  antivirus/antispam/DKIM on or off, smarthost relay, message size, IPv6, firewall, fail2ban, log retention.
- `mail-admin-dkim-add-domain` (DKIM for more than one domain), maintenance scripts the panel's update/scan
  buttons call, nftables/fail2ban sync of the panel's IP lists.
- Tests: template validation against the real Postfix/Dovecot/Apache/sudoers/systemd/PHP tools; API
  integration test against a real MariaDB and the real privileged helper. CI and release workflows.
- Panel: `/api/health` reports the version; `MAIL_ADMIN_DB_PORT`, `MAIL_ADMIN_MAILDATA_MOUNT`,
  `MAIL_ADMIN_INTERNAL_NETWORKS`, `MAIL_ADMIN_MANAGED_SERVICES` and other settings are configurable.

### Security
- **Login lockout could be bypassed** by sending a forged `X-Forwarded-For` header; the lockout now uses the
  address Apache observed (fixed in the running deployment earlier, now in the open-source tree).
- **Mailbox names `.` / `..`** were accepted and could make a later mailbox deletion remove the whole mail
  directory. Rejected now (API and helper).
- The API no longer has blanket `sudo rm/tee/chown/mkdir/du`: all privileged file operations go through
  `mail-admin-helper`, which validates its inputs. sudo is invoked with `-n` so a missing rule fails fast.
- Dovecot password file, Amavis override and IP list writes are validated before they reach disk; mailbox
  directories are created `0700` (domain level `0750`).

### Changed
- Dovecot configuration is now **2.4 syntax** (the 2.3-style snippets in the old guide did not work with the
  Dovecot that Ubuntu 26.04 ships). Ubuntu 24.04 (Dovecot 2.3) is not supported by this release.
- The Roundcube `country_gate` plugin and the "Webmail country policy" page were removed (the feature was
  retired in the running deployment).
- Dashboard "NAS/NFS" labels now read "Mail storage / Available" so local-disk installs do not look broken.
- Disk I/O graph sums all physical disks unless `MAIL_ADMIN_DISK_DEVICE` is set; the network interface is
  detected from the default route.
- `install.sh` is now the production installer; the old developer script is `dev-setup.sh`.

### Fixed
- Real internal network details that were hardcoded in 1.0 (subnet, interface, disk) are configurable.

## 1.0.0
Initial open-source release of the admin panel.
