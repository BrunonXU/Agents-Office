"""Local Codex quota snapshots from a bounded set of recent rollout tails."""
from contextlib import contextmanager, ExitStack
from datetime import datetime
from itertools import islice
import json
import math
import os
from pathlib import Path
import re
import stat
import time


_DAYS = 14
_CANDIDATES = 1536
_FILES = 12
_TAIL = 192 * 1024
_LINE = 32 * 1024
_WINDOWS = os.name == "nt"
_ROLLOUT = re.compile(r"rollout-[\w.+:-]{1,192}\.jsonl")
_READ = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0)


def _is_link(info):
    # Include Windows junctions and other reparse points, even on Python 3.10.
    return (stat.S_ISLNK(info.st_mode) or
            bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT))


def _local_home(home):
    if not home.is_absolute() or not home.name or ".." in home.parts:
        return False
    if _WINDOWS:
        # No UID or dir_fd support on Windows. Stay under this user's local
        # profile, excluding UNC/device namespaces, ADS and path aliases.
        return (bool(re.fullmatch(r"[A-Za-z]:", home.drive))
                and home.is_relative_to(Path.home())
                and all(":" not in part and not part.endswith((" ", "."))
                        for part in home.parts[1:]))
    return os.getuid() == os.geteuid()


@contextmanager
def _directory(parent, *parts, owned=True):
    """Use anchored directory descriptors on POSIX and checked paths on Windows."""
    with ExitStack() as stack:
        for part in parts:
            if _WINDOWS:
                parent = Path(part) if parent is None else parent / part
                info = parent.lstat()
                if _is_link(info) or not stat.S_ISDIR(info.st_mode):
                    raise PermissionError
            else:
                parent = os.open(part, _READ | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
                stack.callback(os.close, parent)
                if owned and os.fstat(parent).st_uid != os.getuid():
                    raise PermissionError
        yield parent


def _days(root):
    scans = iter(range(128))

    def walk(folder, parts):
        if len(parts) == 3:
            yield parts, folder
            return
        if next(scans, None) is None:
            return
        width = 2 if parts else 4
        with os.scandir(folder) as entries:
            names = [e.name for e in islice(entries, 64)
                     if len(e.name) == width and e.name.isascii() and e.name.isdigit()]
        for name in sorted(names, reverse=True):
            try:
                with _directory(folder, name) as child:
                    yield from walk(child, parts + (name,))
            except OSError:
                continue

    return islice(walk(root, ()), _DAYS)


def _regular(info):
    return (stat.S_ISREG(info.st_mode) and not _is_link(info) and info.st_nlink == 1
            and info.st_size > 0 and (_WINDOWS or info.st_uid == os.getuid()))


def _recent(root):
    # An older conversation can still be active. Choose files by modification
    # time, then compare timestamps of the individual observations.
    candidates = []
    budget = _CANDIDATES
    for parts, folder in _days(root):
        with os.scandir(folder) as entries:
            for entry in islice(entries, budget):
                budget -= 1
                name = entry.name
                if not _ROLLOUT.fullmatch(name) or (_WINDOWS and ":" in name):
                    continue
                try:
                    # On Windows DirEntry.stat() may report zero for inode and link count.
                    info = (folder / name).lstat() if _WINDOWS else entry.stat(follow_symlinks=False)
                except OSError:
                    continue
                if _regular(info):
                    candidates.append((info.st_mtime_ns, parts, name, info))
        if not budget:
            break
    return sorted(candidates, reverse=True)[:_FILES]


def _tail(root, parts, name, expected):
    with _directory(root, *parts) as folder:
        if _WINDOWS:
            path = folder / name
            if any(_is_link(p.lstat()) for p in reversed(path.parents)) or _is_link(path.lstat()):
                return b""
            fd = os.open(path, _READ)
        else:
            fd = os.open(name, _READ | os.O_NOFOLLOW, dir_fd=folder)
        try:
            info = os.fstat(fd)
            if not _regular(info) or not os.path.samestat(info, expected):
                return b""
            start = max(0, info.st_size - _TAIL)
            os.lseek(fd, start, os.SEEK_SET)
            data = os.read(fd, _TAIL)
            return data.partition(b"\n")[2] if start else data
        finally:
            os.close(fd)


def _observation(line, now):
    if len(line) > _LINE or b'"token_count"' not in line or b'"rate_limits"' not in line:
        return None
    try:
        event = json.loads(line)
        if not isinstance(event, dict) or event.get("type") != "event_msg":
            return None
        payload = event.get("payload")
        if not isinstance(payload, dict) or payload.get("type") != "token_count":
            return None
        limits = payload.get("rate_limits")
        if not isinstance(limits, dict) or limits.get("limit_id") not in (None, "codex"):
            return None
        stamp = event.get("timestamp")
        if not isinstance(stamp, str):
            return None
        # Python 3.10 requires exactly three or six fractional digits.
        stamp = re.sub(r"\.([0-9]+)", lambda m: "." + m[1][:6].ljust(6, "0"), stamp, count=1)
        dt = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        if dt.tzinfo is None or not 0 < (at := dt.timestamp()) <= now + 5:
            return None
    except (ValueError, OverflowError, RecursionError, OSError):
        return None

    rows = []
    for field in ("primary", "secondary"):
        window = limits.get(field)
        if not isinstance(window, dict):
            continue
        minutes = window.get("window_minutes")
        used = window.get("used_percent")
        reset = window.get("resets_at")
        if reset is None:
            reset = 0
        if (type(minutes) is not int or not 0 < minutes <= 525600
                or type(reset) is not int or not 0 <= reset <= 253402300799
                or type(used) not in (float, int)
                or isinstance(used, float) and not math.isfinite(used)):
            continue
        rows.append({"label": "Codex", "minutes": minutes,
                     "remaining": min(100, max(0, 100 - used)), "reset": reset})
    return (at, rows) if rows else None


def quota(agent, codex_home, now=None):
    """Return only observed percentages and times. Unsupported providers return {}."""
    if agent != "codex":
        return {}
    now = time.time() if now is None else now
    latest = None
    try:
        home = Path(codex_home)
        if not _local_home(home):
            return {}
        with _directory(None, *home.parts[:-1], owned=False) as parent, \
                _directory(parent, home.name, "sessions") as root:
            for _, parts, name, expected in _recent(root):
                try:
                    tail = _tail(root, parts, name, expected)
                except OSError:
                    continue
                for line in reversed(tail.split(b"\n")):
                    observation = _observation(line, now)
                    if observation and (not latest or observation[0] > latest[0]):
                        latest = observation
    except (OSError, ValueError, TypeError, RuntimeError):
        return {}
    if not latest:
        return {}
    # Expiration applies to the newest observation. Don't revive an older one.
    at, rows = latest
    rows = [row for row in rows if not row["reset"] or row["reset"] > now]
    return {"at": int(at), "rows": rows, "source": "session"} if rows else {}
