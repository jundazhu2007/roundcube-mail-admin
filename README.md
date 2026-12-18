# NannanCat Mail Admin

A self-hosted mail server **with a web admin panel**, installed with one command.

It sets up Postfix, Dovecot, MariaDB, Amavis (ClamAV + SpamAssassin), OpenDKIM and Roundcube webmail on a
fresh Ubuntu server, and gives you an admin panel (FastAPI + React) to run it: mailboxes, domains, aliases,
IP allow/deny lists with GeoIP, webmail and admin login history, service control, one-click system updates,
virus scans and Roundcube upgrades, a security overview, passkey (WebAuthn) logins and a 3-language UI
(English, 繁體中文, 日本語).

[繁體中文說明 → docs/SETUP.zh-TW.md](docs/SETUP.zh-TW.md)

![Dashboard](docs/screenshots/dashboard.png)

## The admin panel

Everything below is the real panel running against **fictional demo data** (example.com mailboxes, documentation
IP ranges) – see [`tests/screenshots`](tests/screenshots) to regenerate them.

| | |
|---|---|
| ![Security Center](docs/screenshots/security.png) | ![IP whitelist / blacklist](docs/screenshots/ip-lists.png) |
| **Security Center** – attack trend, bans per jail, source countries, currently banned IPs with RDAP/GeoIP details | **IP whitelist / blacklist** – search, bulk add/delete, auto-blacklist for repeat offenders, blocked ranges |
| ![System updates](docs/screenshots/system-updates-software.png) | ![Restart needed](docs/screenshots/system-updates-restart.png) |
| **System updates** – tracked software with current/latest version and source, Roundcube, PHP, pending packages | **Restart needed** – kernel and services still running old libraries after an upgrade |
| ![Webmail logins](docs/screenshots/webmail-logins.png) | ![Services](docs/screenshots/services.png) |
| **Webmail login history** – source, device and country of every login, failures highlighted | **Services** – status and restart of every mail service, power controls |
| ![Live monitor](docs/screenshots/monitor.png) | ![Notifications](docs/screenshots/notifications.png) |
| **Live monitor** – CPU, memory, network and disk I/O in real time | **Notifications** – service down, security updates, auto-blacklisted IPs, reboot needed |

<details>
<summary>More screenshots: users, domains, aliases, logs, settings, admin accounts, dark theme, other languages</summary>

| | |
|---|---|
| ![Users](docs/screenshots/users.png) | ![Domains](docs/screenshots/domains.png) |
| ![Aliases](docs/screenshots/aliases.png) | ![Mail logs](docs/screenshots/logs.png) |
| ![Admin login history](docs/screenshots/admin-logins.png) | ![Admin accounts](docs/screenshots/admins.png) |
| ![Settings](docs/screenshots/settings.png) | ![Statistics](docs/screenshots/stats.png) |
| ![System updates overview](docs/screenshots/system-updates.png) | ![Login](docs/screenshots/login.png) |
| ![Dark theme](docs/screenshots/dashboard-dark.png) | ![Traditional Chinese UI](docs/screenshots/dashboard-zh-TW.png) |

</details>

> **Status: 1.2 (beta).** The pieces are validated against the real Postfix 3.10, Dovecot 2.4, Apache 2.4,
> PHP 8.5 and MariaDB 11.8 that Ubuntu 26.04 ships (see [Testing](#testing)), but the installer has not yet been
> run end-to-end on a large number of clean servers. Try it on a fresh VM first and
> [open an issue](https://github.com/jundazhu2007/roundcube-mail-admin/issues) if anything misbehaves.

## Install

On a **fresh Ubuntu 26.04 LTS** server, as root:

```bash
curl -fsSL https://raw.githubusercontent.com/jundazhu2007/roundcube-mail-admin/main/install.sh | sudo bash
```

In a terminal it asks a handful of questions (hostname, certificates, Cloudflare, storage, …) with sensible
defaults and shows a plan before it changes anything. For unattended installs pass everything as flags:

```bash
curl -fsSL https://raw.githubusercontent.com/jundazhu2007/roundcube-mail-admin/main/install.sh | sudo bash -s -- \
  --yes --hostname mail.example.com --email you@example.com --admin-allow 203.0.113.7
```

Prefer to read before you run? Download it first, then run it:

```bash
curl -fsSLO https://raw.githubusercontent.com/jundazhu2007/roundcube-mail-admin/main/install.sh
less install.sh && sudo bash install.sh --help
```

`install.sh` only downloads the release tarball, verifies its SHA-256 against the published `SHA256SUMS`, and
runs the real installer ([`deploy/installer/`](deploy/installer)) from it. `--dry-run` prints every action
without changing anything (and needs no root).

When it finishes you get a summary with the admin URL and password, the first mailbox, and **the exact DNS
records to create** (A, MX, SPF, DKIM, DMARC, PTR).

### What you need

| | |
|---|---|
| OS | Ubuntu **26.04 LTS** or newer (x86-64 or arm64). 24.04 is not supported: it ships Dovecot 2.3, this release configures Dovecot 2.4. |
| Resources | 2 GB RAM (4 GB if you enable antivirus), 10 GB disk plus mail storage |
| Network | a public IP, a DNS name for the server, inbound ports 25 · 465 · 993 · 443 (and 80 for HTTP certificate issuance) |
| Good to know | many ISPs and clouds block outbound port 25 – use `--relayhost` with a smarthost if so |

### Choices you can make

Everything has a default, everything can be set with a flag (`install.sh --help`), a `--config` file, or in the
wizard. The ones people ask about first:

| Question | Options |
|---|---|
| **Cloudflare** (optional, two independent pieces) | **Tunnel**: publish the web UI through `cloudflared` (`--cloudflare-tunnel-token`). **DNS-01 certificates**: get Let's Encrypt certificates through the Cloudflare API, no open port 80 needed (`--tls cloudflare-dns --cloudflare-dns-token`). Mail itself (SMTP/IMAP) can never go through a tunnel – keep the mail host *DNS-only*. |
| **Mail storage** | local disk (default) or an **NFS share / NAS** (`--nfs-server host:/export`): the installer mounts it, writes `/etc/fstab`, and makes Postfix and Dovecot wait for the mount at boot |
| **Certificates** | Let's Encrypt over HTTP · Let's Encrypt over Cloudflare DNS · your own certificate files · self-signed (testing) |
| **Who can open the panel** | `--admin-allow` networks (default: this server's LAN + the IP you run the installer from). Webmail can be public or restricted to the same networks (`--webmail-access`) |
| **Components** | webmail (Roundcube version/plugins/skin/language), antivirus, spam filter, DKIM, fail2ban, firewall (ufw), IPv6 |
| **Attach to an existing server** | `--mode admin-only` installs only the panel and points it at your database |
| **Mail relaying** | `--relayhost [smtp.example.net]:587 --relay-user … --relay-pass …` |

Full reference with examples: **[docs/INSTALL.md](docs/INSTALL.md)**.

### Upgrade, change settings, add a domain

```bash
sudo mail-admin-install --yes --webmail-language ja_JP     # re-run with changed options; secrets and mail are kept
# upgrade just the panel to a newer release (never touches mail, config or data):
curl -fsSL https://raw.githubusercontent.com/jundazhu2007/roundcube-mail-admin/main/install.sh | sudo bash -s -- --upgrade
sudo mail-admin-dkim-add-domain example.org                # DKIM key + the DNS record to publish
```

Domains, mailboxes and aliases are managed in the panel; Roundcube and the OS can be updated from the panel's
**System updates** page.

## How it works

```mermaid
flowchart TB
    MTA["other mail servers<br/>SMTP :25"] --> Postfix
    Phone["mail apps<br/>IMAPS :993 / SMTPS :465"] --> Dovecot & Postfix
    Browser["browser"] --> Apache
    CF["Cloudflare Tunnel<br/>(optional)"] -.-> Apache

    subgraph host["your server"]
        Apache["Apache :443<br/>TLS, reverse proxy"]
        Postfix["Postfix"] --> Amavis["Amavis<br/>ClamAV + SpamAssassin"] --> Postfix
        Postfix -. "DKIM milter" .- DKIM["OpenDKIM"]
        Postfix -->|lookups| DB[("MariaDB<br/>domains · users · aliases")]
        Postfix -->|deliver| Maildir[("Maildir<br/>local disk or NFS")]
        Dovecot["Dovecot IMAP"] --> Maildir
        Dovecot -->|"auth: /etc/dovecot/virtual-users"| VU["password file"]
        Roundcube["Roundcube"] -->|IMAP / SMTP on localhost| Dovecot
        Apache -->|/roundcube| Roundcube
        Apache -->|"/admin  (allowed networks only)"| UI["admin panel UI"]
        Apache -->|"/api"| API["admin API<br/>FastAPI :8000"]
        API --> DB
        API -->|"sudo → one validated helper"| Helper["mail-admin-helper (root)"]
        Helper --> Maildir
        Helper --> VU
    end
```

* **MariaDB is the source of truth** for domains, mailboxes and aliases; Postfix queries it live. Dovecot never
  talks to the database – it authenticates against a password file that the panel regenerates from the
  database on every change.
* **Least privilege**: the API runs as an unprivileged account. It may run exactly one root program through
  sudo – `mail-admin-helper` – which validates every argument and input line (mailbox paths cannot escape the
  mail directory, the password file only accepts well-formed entries, services and power actions are limited to
  a fixed list, …) and **logs every call** to `/var/log/mail-admin/helper.log`, plus four fixed maintenance
  scripts. No blanket `sudo rm/tee/chown/systemctl`.
* **Admin access is network-restricted** by Apache (`/admin`, `/api`) and protected by bcrypt passwords,
  JWTs, login lockout and optional passkeys.

Details and file locations: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Testing

What is automatically checked (run in CI, and runnable locally):

* `bash deploy/installer/tests/render-check.sh` – renders every template for six option combinations and has
  the **real tools** judge the result: `postconf` (Postfix settings and `master.cf`), `doveconf` (Dovecot 2.4),
  `apache2 -t`, `visudo -cf`, `php -l`, `systemd-analyze verify`, and `nft -c` where the runner allows it.
* `bash tests/integration/run.sh` – starts a throwaway MariaDB, runs the installer's real database setup, then
  drives the API (domains, mailboxes, aliases, settings, IP lists, deletion) through the real privileged
  helper and verifies Dovecot password hashes with `doveadm`; also attacks the helper (path traversal,
  symlinks, injected password-file lines, injected Perl) and checks that it refuses and that the audit log
  never contains a password hash.
* `install.sh --dry-run` walks the complete installation and prints each command.

What has **not** been done yet: a full unattended run on a clean machine with real DNS and certificates.

## Development

```bash
./dev-setup.sh         # venv + frontend build + .env (does not touch the system)
bash tests/screenshots/run.sh   # rebuild docs/screenshots from a fictional demo environment
```

Backend: FastAPI in [`api/`](api). Frontend: React + Vite in [`frontend/`](frontend). Installer, templates and
maintenance scripts: [`deploy/`](deploy). Configuration is by environment variables – see
[`.env.example`](.env.example). `api/data/` holds runtime state and is never committed.

## License

MIT – see [LICENSE](LICENSE).
