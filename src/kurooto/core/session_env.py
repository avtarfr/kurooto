"""The graphical session's environment, found when Kurooto started without it.

A systemd user service started at boot runs before anyone logs in to the desktop, so it has no
HYPRLAND_INSTANCE_SIGNATURE, WAYLAND_DISPLAY or DISPLAY, and hyprctl, swaymsg, xdotool and xdg-open fail for as long
as it runs. This looks for them, in order:

    1. this process's own variables, when the sockets they name are still there;
    2. `systemctl --user show-environment` (Linux with systemd: the desktop imports them there at login);
    3. the newest live Hyprland folder under $XDG_RUNTIME_DIR/hypr that is yours.

Only the variables in VARS are taken. os.environ is never changed: env() gives a copy to hand to the one program that
needs it, or None when there's nothing to change (another system, the process's own variables are fine, or nothing was
found). Nothing here raises.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import sys
import threading
import time
from collections.abc import Callable, Mapping
from pathlib import Path

from kurooto.core import proc

VARS = (
    "HYPRLAND_INSTANCE_SIGNATURE",
    "WAYLAND_DISPLAY",
    "SWAYSOCK",
    "DISPLAY",
    "XAUTHORITY",  # what an X11 program needs beside DISPLAY
    "XDG_CURRENT_DESKTOP",  # what xdg-open picks its opener by
)
NAMES = VARS[:4]  # these name a socket, so whether they're still good can be checked
TTL_S = 60.0  # how long an answer is used before looking again
X11 = "/tmp/.X11-unix"  # noqa: S108 (where X puts its sockets; only looked at)

_lock = threading.Lock()
_memo: tuple[tuple, float, dict] | None = None  # (this process's variables, when, what was found)


def _run(args: list[str]) -> str:
    try:
        r = proc.run(args, timeout=5)
    except Exception:
        return ""
    return r.out if r.ok else ""


def _socket(path: str | Path) -> bool:
    try:
        return stat.S_ISSOCK(os.stat(path).st_mode)
    except (OSError, ValueError):
        return False


def _runtime(own: Mapping) -> Path:
    uid = os.getuid() if hasattr(os, "getuid") else 0
    return Path(own.get("XDG_RUNTIME_DIR") or f"/run/user/{uid}")


def _lock_file(folder: Path) -> tuple[int, str]:
    """Hyprland's own note in its folder: its process id and its Wayland socket's name; (0, "") without one."""
    try:
        lines = (folder / "hyprland.lock").read_text(encoding="utf-8").split()
        return int(lines[0]), lines[1] if len(lines) > 1 else ""
    except (OSError, ValueError, IndexError):
        return 0, ""


def _hypr_live(folder: Path) -> bool:
    if not _socket(folder / ".socket.sock"):
        return False
    pid, _ = _lock_file(folder)
    if not pid:
        return True
    import psutil

    return psutil.pid_exists(pid)  # a crashed compositor leaves its folder behind


def _alive(name: str, value: str, runtime: Path, x11: str) -> bool:
    """Is what this variable names still there?"""
    if name == "HYPRLAND_INSTANCE_SIGNATURE":
        return _hypr_live(runtime / "hypr" / value)
    if name == "WAYLAND_DISPLAY":
        return _socket(runtime / value)  # (an absolute value stands for itself)
    if name == "SWAYSOCK":
        return _socket(value)
    m = re.match(r"(?:unix)?:(\d+)", value)
    return os.path.exists(f"{x11}/X{m[1]}") if m else True  # another machine's display: taken as given


def _from_systemd(text: str) -> dict:
    out = {}
    for line in text.splitlines():
        k, sep, v = line.partition("=")
        if sep and k in VARS:
            if v.startswith("$'") and v.endswith("'"):
                v = v[2:-1]
            if v:
                out[k] = v
    return out


def _from_folders(runtime: Path) -> dict:
    """The newest running Hyprland of yours."""
    found: list[tuple[float, Path]] = []
    try:
        for d in (runtime / "hypr").iterdir():
            st = d.stat()
            if hasattr(os, "getuid") and st.st_uid != os.getuid():
                continue
            if _hypr_live(d):
                found.append((st.st_mtime, d))
    except OSError:
        return {}
    if not found:
        return {}
    d = max(found)[1]
    out = {"HYPRLAND_INSTANCE_SIGNATURE": d.name, "XDG_CURRENT_DESKTOP": "Hyprland"}
    wayland = _lock_file(d)[1]
    if wayland and _socket(runtime / wayland):
        out["WAYLAND_DISPLAY"] = wayland
    return out


def find(
    own: Mapping,
    *,
    run: Callable[[list[str]], str] = _run,
    which: Callable[[str], str | None] = shutil.which,
    x11: str = X11,
) -> dict:
    """The variables to lay over `own`; {} when its own are fine, or nothing better was found."""
    runtime = _runtime(own)
    named = [n for n in NAMES if own.get(n)]
    if named and all(_alive(n, own[n], runtime, x11) for n in named):
        return {}
    if which("systemctl"):
        got = _from_systemd(run(["systemctl", "--user", "show-environment"]))
        got = {k: v for k, v in got.items() if k not in NAMES or _alive(k, v, runtime, x11)}  # an old login's
        if any(n in got for n in NAMES):
            return got
    return _from_folders(runtime)


def _still(found: dict, runtime: Path) -> bool:
    return all(_alive(n, found[n], runtime, X11) for n in NAMES if n in found)


def session() -> dict:
    """find() for this process, remembered for a minute and looked up again once what it found has gone."""
    global _memo
    if not sys.platform.startswith("linux"):
        return {}
    try:
        key = tuple(os.environ.get(v) for v in (*VARS, "XDG_RUNTIME_DIR"))
        with _lock:
            now = time.monotonic()
            if _memo and _memo[0] == key and now - _memo[1] < TTL_S and _still(_memo[2], _runtime(os.environ)):
                return dict(_memo[2])
            found = find(os.environ)
            _memo = (key, now, found)
            return dict(found)
    except Exception:
        return {}


def forget() -> None:
    """A program that needed the session failed: look again next time (a new login has a new signature)."""
    global _memo
    with _lock:
        _memo = None


def env() -> dict | None:
    """The environment to start a session's program with; None: this process's own will do."""
    found = session()
    if not found:
        return None
    try:
        runtime = _runtime(os.environ)
        out = dict(os.environ)
        for n in NAMES:  # an old login's, that nothing replaced
            if out.get(n) and n not in found and not _alive(n, out[n], runtime, X11):
                del out[n]
        out.update(found)
        return out
    except Exception:
        return None


def effective() -> Mapping:
    """env(), or this process's own: for asking which desktop this is."""
    return env() or os.environ
