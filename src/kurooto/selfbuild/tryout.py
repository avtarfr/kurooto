"""Trying a plugin before it's added (selfbuild): run() starts this file inside a sandbox, on a copy of the plugin,
and reads the JSON it prints last.

What it does there: loads the plugin in a pretend Kurooto (testing.py), runs its tests, and sends your example. The
sandbox (bubblewrap on Linux, macOS's own) sees the system's programs, the Python Kurooto runs on and the copy; not
your files, your settings or your keys. It has no network unless the plugin's card names sites, and then the card's
fence holds it to those. On a computer with no sandbox nothing is run, and the card says it wasn't tried.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from kurooto.app import App

MARK = "@@kurooto-tryout@@"
TIMEOUT_S = 240
TESTS_S = 150
OUT = 4000


def _run_tests(folder: Path) -> dict:
    if not any((folder / "tests").glob("test*.py")):
        return {"n": 0, "ok": False, "out": "it has no tests (tests/test_*.py)"}
    try:
        r = subprocess.run(  # noqa: S603 (this Python, on the copy, in the sandbox)
            [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
            cwd=folder, capture_output=True, text=True, timeout=TESTS_S, check=False,
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        return {"n": 0, "ok": False, "out": f"its tests took more than {TESTS_S} seconds"}
    m = re.search(r"Ran (\d+) test", r.stderr)
    n = int(m[1]) if m else 0
    out = (r.stdout + "\n" + r.stderr).strip()[-OUT:]
    return {"n": n, "ok": r.returncode == 0 and n > 0, "out": out}


def main(argv: list[str]) -> int:
    """In the sandbox: <folder> [message]."""
    folder, say = Path(argv[0]), (argv[1] if len(argv) > 1 else "")
    out: dict = {"features": [], "errors": [], "tests": {"n": 0, "ok": False, "out": ""}, "say": say, "reply": ""}
    try:
        from kurooto.selfbuild.testing import Plugin

        with Plugin(folder) as k:
            out["features"] = k.features
            if say and not k.problems:
                out["reply"] = k.say(say)[:OUT]
                out["sent"] = [s[:600] for s in k.sent[:5]]
            out["errors"] = k.errors()
    except Exception as e:
        out["errors"].append(f"{type(e).__name__}: {e}"[:600])
    out["tests"] = _run_tests(folder)
    print("\n" + MARK + json.dumps(out))
    return 0


# --------------------------------------------------------------------------------------- from Kurooto's side
def _linux(work: Path, online: bool, cmd: list[str], boxed: bool = False) -> list[str] | None:
    import kurooto
    from kurooto.core import coderun

    exe = shutil.which("bwrap")
    if not exe:
        return None
    a = [exe, "--die-with-parent", "--new-session", "--unshare-all", *(["--share-net"] if online else []),
         "--clearenv", "--ro-bind", "/usr", "/usr", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]  # noqa: S108  # fmt: skip
    for d in ("/bin", "/sbin", "/lib", "/lib64"):
        p = Path(d)
        if p.is_symlink():
            a += ["--symlink", os.readlink(d), d]
        elif p.is_dir():
            a += ["--ro-bind", d, d]
    for f in (*coderun.ETC, *(("/etc/hosts",) if online else ())):
        a += ["--ro-bind-try", f, f]
    if online:  # often a link into /run
        a += ["--ro-bind-try", os.path.realpath("/etc/resolv.conf"), "/etc/resolv.conf"]
    code = str(Path(kurooto.__file__).resolve().parent.parent)
    for d in dict.fromkeys([*coderun._prefixes(sys.executable), code]):
        a += ["--ro-bind-try", d, d]
    a += ["--bind", str(work), str(work), "--chdir", str(work), "--setenv", "HOME", "/tmp", "--setenv", "PATH",  # noqa: S108
          "/usr/local/bin:/usr/bin:/bin", "--setenv", "LANG", "C.UTF-8", "--setenv", "PYTHONPATH", code, "--setenv",
          "PYTHONDONTWRITEBYTECODE", "1", *(["--setenv", "KUROOTO_BOXED", "1"] if boxed else [])]  # fmt: skip
    return [*a, *cmd]


def _mac(app: App, work: Path, cmd: list[str]) -> list[str] | None:  # pragma: no cover (macOS)
    from kurooto.core import scratch

    pre = scratch.sandbox(work, [app.paths.config, app.paths.state])
    return [*pre, *cmd] if pre else None


def available() -> bool:
    if sys.platform.startswith("linux"):
        return shutil.which("bwrap") is not None
    return sys.platform == "darwin" and shutil.which("sandbox-exec") is not None


def run(app: App, folder: Path, say: str = "", online: bool = False, boxed: bool = False) -> dict:
    """{"ran": False, "why"} or {"ran": True, "features", "errors", "tests": {n, ok, out}, "say", "reply", "sent"}.
    boxed: only what a plugin in its box may use works (box.py)."""
    from kurooto.core import proc
    from kurooto.selfbuild.testing import SKIP

    if not available():
        return {"ran": False, "why": "this computer has no sandbox to try it in (bubblewrap on Linux)"}
    base = app.paths.state / "builds-try"
    base.mkdir(parents=True, exist_ok=True)
    top = Path(tempfile.mkdtemp(dir=base))
    work = top / "plugin"
    try:
        shutil.copytree(folder, work, ignore=SKIP)
        cmd = [sys.executable, "-m", "kurooto.selfbuild.tryout", str(work), say]
        argv = _linux(work, online, cmd, boxed) if sys.platform.startswith("linux") else _mac(app, work, cmd)
        if argv is None:
            return {"ran": False, "why": "this computer has no sandbox to try it in"}
        r = proc.run(argv, cwd=work, timeout=TIMEOUT_S)
        line = next((x for x in reversed((r.out or "").splitlines()) if x.startswith(MARK)), "")
        if not line:
            said = ((r.out or "") + "\n" + (r.err or "")).strip()[-OUT:]
            why = f"it took more than {TIMEOUT_S} seconds" if r.code is None else said or "it ended without a word"
            return {"ran": True, "features": [], "errors": [why], "tests": {"n": 0, "ok": False, "out": ""},
                    "say": say, "reply": ""}  # fmt: skip
        return {"ran": True, **json.loads(line[len(MARK) :])}
    finally:
        shutil.rmtree(top, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
