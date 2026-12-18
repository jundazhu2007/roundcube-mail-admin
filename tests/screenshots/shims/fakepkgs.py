"""Fictional package / service data shared by the command shims (never read from the real system)."""
import datetime

# name, version, section, summary, automatic, upgrade_to (None = current), security
_P = [
    ("apache2", "2.4.66-2ubuntu2.6", "web", "Apache HTTP Server", False, "2.4.66-2ubuntu2.7", False),
    ("apache2-utils", "2.4.66-2ubuntu2.6", "web", "Apache HTTP Server (utility programs for web servers)", True, "2.4.66-2ubuntu2.7", False),
    ("libapache2-mod-php8.5", "8.5.4-1ubuntu1", "php", "server-side, HTML-embedded scripting language (Apache 2 module)", True, None, False),
    ("php8.5-common", "8.5.4-1ubuntu1", "php", "documentation, examples and common module for PHP", True, None, False),
    ("php8.5-cli", "8.5.4-1ubuntu1", "php", "command-line interpreter for the PHP scripting language", True, None, False),
    ("php8.5-mysql", "8.5.4-1ubuntu1", "php", "MySQL module for PHP", True, None, False),
    ("mariadb-server", "1:11.8.6-5ubuntu0.1", "database", "MariaDB database server binaries", False, None, False),
    ("mariadb-client", "1:11.8.6-5ubuntu0.1", "database", "MariaDB database client binaries", True, None, False),
    ("libmariadb3", "1:11.8.6-5ubuntu0.1", "libs", "MariaDB database client library", True, None, False),
    ("postfix", "3.10.6-4ubuntu2.2", "mail", "High-performance mail transport agent", False, None, False),
    ("postfix-mysql", "3.10.6-4ubuntu2.2", "mail", "MySQL map support for Postfix", False, None, False),
    ("dovecot-core", "1:2.4.2+dfsg1-3ubuntu2.1", "mail", "secure POP3/IMAP server - core files", False, None, False),
    ("dovecot-imapd", "1:2.4.2+dfsg1-3ubuntu2.1", "mail", "secure POP3/IMAP server - IMAP daemon", False, None, False),
    ("amavisd-new", "1:2.13.0-7ubuntu2", "mail", "Interface between MTA and virus scanner/content filters", False, None, False),
    ("spamassassin", "4.0.2-3", "mail", "Perl-based spam filter using text analysis", False, None, False),
    ("opendkim", "2.11.0~beta2-9.2build1", "mail", "Milter implementation of DKIM", False, None, False),
    ("opendkim-tools", "2.11.0~beta2-9.2build1", "mail", "Command line tools for OpenDKIM", False, None, False),
    ("clamav", "1.5.4+dfsg-0ubuntu0.26.04.1", "utils", "anti-virus utility for Unix - command-line interface", False, "1.5.4+dfsg-0ubuntu0.26.04.2", True),
    ("clamav-daemon", "1.5.4+dfsg-0ubuntu0.26.04.1", "utils", "anti-virus utility for Unix - scanner daemon", False, "1.5.4+dfsg-0ubuntu0.26.04.2", True),
    ("clamav-freshclam", "1.5.4+dfsg-0ubuntu0.26.04.1", "utils", "anti-virus utility for Unix - virus database update utility", True, "1.5.4+dfsg-0ubuntu0.26.04.2", True),
    ("fail2ban", "1.1.0-9", "net", "ban hosts that cause multiple authentication errors", False, None, False),
    ("nftables", "1.1.6-1", "net", "Netfilter nf_tables userspace tools", True, None, False),
    ("ufw", "0.36.2-9build1", "net", "program for managing a Netfilter firewall", False, None, False),
    ("certbot", "4.0.0-4", "web", "automatically configure HTTPS using Let's Encrypt", False, None, False),
    ("python3", "3.14.3-0ubuntu2", "python", "interactive high-level object-oriented language", False, None, False),
    ("python3-venv", "3.14.3-0ubuntu2", "python", "pyvenv-style virtual environment support", False, None, False),
    ("python3-cryptography", "46.0.3-1ubuntu1", "python", "Python library exposing cryptographic recipes and primitives", True, None, False),
    ("perl", "5.40.1-6ubuntu0.1", "perl", "Larry Wall's Practical Extraction and Report Language", False, None, False),
    ("libwww-perl", "6.77-1", "perl", "simple and consistent interface to the world-wide web", True, None, False),
    ("openssl", "3.5.5-1ubuntu3.7", "utils", "Secure Sockets Layer toolkit - cryptographic utility", False, "3.5.5-1ubuntu3.8", True),
    ("libssl3t64", "3.5.5-1ubuntu3.7", "libs", "Secure Sockets Layer toolkit - shared libraries", True, "3.5.5-1ubuntu3.8", True),
    ("curl", "8.18.0-1ubuntu2.8", "web", "command line tool for transferring data with URL syntax", False, "8.18.0-1ubuntu2.9", True),
    ("libcurl4t64", "8.18.0-1ubuntu2.8", "libs", "easy-to-use client-side URL transfer library (OpenSSL flavour)", True, "8.18.0-1ubuntu2.9", True),
    ("libc6", "2.43-0ubuntu3", "libs", "GNU C Library: Shared libraries", True, None, False),
    ("systemd", "259-1ubuntu4", "admin", "system and service manager", False, None, False),
    ("systemd-timesyncd", "259-1ubuntu4", "admin", "minimalistic service to synchronize local time with NTP servers", False, None, False),
    ("openssh-server", "10.0p1-5ubuntu5", "net", "secure shell (SSH) server, for secure access from remote machines", False, None, False),
    ("sudo", "1.9.17p2-1ubuntu3.2", "admin", "Provide limited super user privileges to specific users", False, None, False),
    ("bash", "5.3-1ubuntu1", "shells", "GNU Bourne Again SHell", False, None, False),
    ("coreutils", "9.7-3ubuntu2", "utils", "GNU core utilities", False, None, False),
    ("cron", "3.0pl1-200ubuntu1", "admin", "process scheduling daemon", False, None, False),
    ("rsyslog", "8.2512.0-1ubuntu4.2", "admin", "reliable system and kernel logging daemon", False, None, False),
    ("rsync", "3.4.1-0ubuntu1", "net", "fast, versatile, remote (and local) file-copying tool", False, None, False),
    ("git", "1:2.51.0-1ubuntu1", "vcs", "fast, scalable, distributed revision control system", False, None, False),
    ("vim-tiny", "2:9.1.1500-1ubuntu1", "editors", "Vi IMproved - enhanced vi editor - compact version", False, None, False),
    ("htop", "3.4.1-1", "utils", "interactive processes viewer", False, None, False),
    ("tzdata", "2026b-0ubuntu1", "localization", "time zone and daylight-saving time data", False, "2026c-0ubuntu1", False),
    ("ca-certificates", "20260601~26.04.1", "misc", "Common CA certificates", False, None, False),
    ("gnupg", "2.4.8-4ubuntu3.1", "utils", "GNU privacy guard - a free PGP replacement", False, None, False),
    ("linux-image-7.0.0-48-generic", "7.0.0-48.48", "kernel", "Signed kernel image generic", True, None, False),
    ("linux-image-generic", "7.0.0.48.49", "kernel", "Generic Linux kernel image", False, "7.0.0.52.53", True),
    ("linux-headers-generic", "7.0.0.48.49", "kernel", "Generic Linux kernel headers", False, "7.0.0.52.53", True),
    ("libpython3.14", "3.14.3-0ubuntu2", "libs", "Shared Python runtime library (version 3.14)", True, None, False),
    ("libc-dev-bin", "2.43-0ubuntu3", "libdevel", "GNU C Library: Development binaries", True, None, False),
    ("build-essential", "12.12ubuntu2", "devel", "Informational list of build-essential packages", False, None, False),
    ("nodejs", "22.22.1+dfsg+~cs22.19.15-1ubuntu1", "javascript", "evented I/O for V8 javascript - runtime executable", False, None, False),
    ("ruby3.4", "3.4.4-1ubuntu1", "ruby", "Interpreter of object-oriented scripting language Ruby", True, None, False),
    ("libglib2.0-0t64", "2.86.0-2ubuntu1", "libs", "GLib library of C routines", True, None, False),
    ("libxml2", "2.14.5+dfsg-0.1ubuntu1", "libs", "GNOME XML library", True, None, False),
]

PACKAGES = [dict(zip(("name", "version", "section", "summary", "auto", "upgrade_to", "security"), row)) for row in _P]
BY_NAME = {p["name"]: p for p in PACKAGES}


def suite(p):
    return "resolute-security" if p["security"] else "resolute-updates"


def utc_ts(days_ago, hour=3):
    d = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days_ago)
    return d.replace(hour=hour, minute=12, second=0).strftime("%a %Y-%m-%d %H:%M:%S UTC")


# unit -> (ActiveState, days since it started, enabled)
SERVICES = {
    "postfix": ("active", 11, "enabled"), "dovecot": ("active", 11, "enabled"), "amavis": ("active", 11, "enabled"),
    "clamav-daemon": ("active", 11, "enabled"), "clamav-freshclam": ("active", 11, "enabled"),
    "opendkim": ("inactive", 0, "enabled"),        # one red entry so the screenshot shows what a problem looks like
    "apache2": ("active", 11, "enabled"), "fail2ban": ("active", 11, "enabled"), "mariadb": ("active", 11, "enabled"),
    "unattended-upgrades": ("active", 11, "enabled"), "mail-admin": ("active", 4, "enabled"),
}
