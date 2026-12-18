"""Demo/screenshot environment only (put on PYTHONPATH by run.sh; never installed).

The demo data uses the RFC 5737 documentation ranges so that no real address is ever shown. Python's `ipaddress`
treats those ranges as private, which would make the panel label every demo attacker "Internal Network". Report them
as public so the screenshots show the geolocation view (the lookup results come from the invented cache file)."""
import ipaddress

_DOC = [ipaddress.ip_network(n) for n in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")]
_orig = ipaddress.IPv4Address.is_private


def _is_private(self):
    if any(self in n for n in _DOC):
        return False
    return _orig.fget(self) if isinstance(_orig, property) else _orig.__get__(self)


ipaddress.IPv4Address.is_private = property(_is_private)


# --------------------------------------------------------------------------------------------------------------
# Host metrics. The panel reads CPU / memory / disk / network counters from /proc, /sys and statvfs. In the demo these
# are replaced by invented values that move over time, so the screenshots never show the numbers (or the uptime) of
# the machine that happens to be taking them.
import builtins
import io
import math
import os
import time
import types

_NOW = time.time
_BOOT = _NOW() - (19 * 86400 + 5 * 3600 + 1234)      # "last rebooted" ~19 days ago


def _stat():
    t = _NOW() - _BOOT
    total = int(t * 100 * 4)                                   # 4 CPUs, 100 jiffies/s each
    busy = int(400 * (0.17 * t - 0.14 * 2.5 * math.cos(t / 2.5)) + 400 * 0.35)   # ~3-31 % busy, never decreasing
    busy = min(busy, total)
    user, system = int(busy * 0.7), busy - int(busy * 0.7)
    idle = total - busy
    return (f"cpu  {user} 0 {system} {idle} 0 0 0 0 0 0\ncpu0 {user//4} 0 {system//4} {idle//4} 0 0 0 0 0 0\n"
            f"btime {int(_BOOT)}\n")


def _meminfo():
    total = 8 * 1024 * 1024
    avail = int(total * (0.43 + 0.03 * math.sin(_NOW() / 40)))
    return f"MemTotal:       {total} kB\nMemFree:        {avail // 2} kB\nMemAvailable:   {avail} kB\n"


def _diskstats():
    t = _NOW() - _BOOT
    rd = int(t * 60 - 700 * 4 * math.cos(t / 4))
    wr = int(t * 300 - 1500 * 5 * math.cos(t / 5))
    return f"   8       0 sda 100 0 {rd + 2_000_000} 10 100 0 {wr + 9_000_000} 10 0 10 20\n"


def _net(name):
    t = _NOW() - _BOOT
    base = 41_000_000_000 if name.startswith("rx") else 12_000_000_000
    return str(int(base + t * 9000 - 7000 * 3 * math.cos(t / 3 + (1 if name.startswith('rx') else 0)))) + "\n"


_FAKE = {
    "/proc/stat": _stat, "/proc/meminfo": _meminfo, "/proc/diskstats": _diskstats,
    "/proc/net/route": lambda: "Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\n"
                               "eth0\t00000000\t0101A8C0\t0003\t0\t0\t100\t00000000\n",
}
_real_open = builtins.open


def _open(file, *a, **kw):
    f = os.fspath(file) if isinstance(file, (str, bytes, os.PathLike)) else file
    if isinstance(f, str):
        if f in _FAKE:
            return io.StringIO(_FAKE[f]())
        if f.startswith("/sys/class/net/") and "/statistics/" in f:
            return io.StringIO(_net(f.rsplit("/", 1)[1]))
    return _real_open(file, *a, **kw)


builtins.open = _open

_real_statvfs = os.statvfs


def _statvfs(path):
    p = os.fspath(path)
    if p == "/":
        size, used = 97 * 2**30, 0.27
    elif "vmail" in p or "maildata" in p or "mail" in p:
        size, used = 2000 * 2**30, 0.12
    else:
        return _real_statvfs(path)
    bs = 4096
    blocks = size // bs
    free = int(blocks * (1 - used))
    return types.SimpleNamespace(f_blocks=blocks, f_frsize=bs, f_bfree=free, f_bavail=free, f_bsize=bs)


os.statvfs = _statvfs
