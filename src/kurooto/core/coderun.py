"""Running code for the AI (0.10.3, code.on, off): a `run_python` tool, so an API AI (a Gemini key, Ollama) can work
out numbers, analyse a CSV you sent or draw a plot, as agent programs do in their own sandboxes.

The sandbox (Linux, bubblewrap; elsewhere the tool isn't offered):
    sees      the system's programs and libraries (/usr, the /bin and /lib links), a few files of /etc (fonts,
              certificates, the time zone, the user list), the Python it runs (code.python, and a conda base it comes
              from), and the folders the AI may read anyway (core/places.py read_roots: your notes, files, chat
              uploads), all read-only
    writes    only its own folder, <state>/code-runs/<id>/ (kept CODE_KEEP_DAYS days), which is also its home
    never     the network (its own empty one), the rest of your home folder, Kurooto's settings, secrets and state,
              other programs (its own process list)
    limits    code.timeout_s (60) of time; 2 GB of memory; output clipped

What comes back to the AI: what it printed (and its errors), and the files it made, with their paths (send_file can
send you one). Nothing leaves this computer."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import TYPE_CHECKING

from kurooto.modules.calls.tools import Tool, arg

if TYPE_CHECKING:
    from kurooto.app import App

OUT_MAX = 8000
CODE_MAX = 60000
MEM_BYTES = 2 * 1024**3
KEEP_DAYS = 7
ETC = ("/etc/fonts", "/etc/ssl", "/etc/ca-certificates", "/etc/pki", "/etc/ld.so.cache", "/etc/localtime",
       "/etc/passwd", "/etc/group", "/etc/nsswitch.conf", "/etc/matplotlibrc")  # fmt: skip


def bwrap() -> str | None:
    return shutil.which("bwrap") if platform.system() == "Linux" else None


def on(app: App) -> bool:
    return bool(app.settings.get("code.on")) and bwrap() is not None


def python(app: App) -> str:
    return str(app.settings.get("code.python") or "") or shutil.which("python3") or "python3"


def _prefixes(py: str) -> list[str]:
    """The Python's install to see: its prefix (bin/..), and a conda base when it's one of its envs."""
    given = Path(os.path.abspath(shutil.which(py) or py))
    chain = [given]  # every step of its links (a venv's python -> uv's cpython-3.12 -> cpython-3.12.14)
    while chain[-1].is_symlink() and len(chain) < 8:
        chain.append(Path(os.path.normpath(chain[-1].parent / os.readlink(chain[-1]))))
    chain.append(Path(os.path.realpath(given)))
    out: list[str] = []
    for prefix in (p.parent.parent for p in chain):  # a venv's own folder, and the Pythons it links to
        if not str(prefix).startswith("/usr") and str(prefix) not in out:
            out.append(str(prefix))
        if prefix.parent.name == "envs" and str(prefix.parent.parent) not in out:
            out.append(str(prefix.parent.parent))
    return out


def argv(app: App, work: Path, py: str) -> list[str]:
    from kurooto.core import places

    a = [bwrap() or "bwrap", "--die-with-parent", "--new-session", "--unshare-all", "--clearenv",
         "--ro-bind", "/usr", "/usr", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]  # noqa: S108  # fmt: skip
    for d in ("/bin", "/sbin", "/lib", "/lib64"):
        p = Path(d)
        if p.is_symlink():
            a += ["--symlink", os.readlink(d), d]
        elif p.is_dir():
            a += ["--ro-bind", d, d]
    for f in ETC:
        a += ["--ro-bind-try", f, f]
    for d in _prefixes(py):
        a += ["--ro-bind-try", d, d]
    for r in places.read_roots(app):
        r = str(r)
        if Path(r).is_dir():
            a += ["--ro-bind-try", r, r]
    a += ["--bind", str(work), str(work), "--chdir", str(work)]
    a += ["--setenv", "HOME", str(work), "--setenv", "PATH", "/usr/local/bin:/usr/bin:/bin", "--setenv", "LANG",
          "C.UTF-8", "--setenv", "MPLBACKEND", "Agg", "--setenv", "PYTHONDONTWRITEBYTECODE", "1"]  # fmt: skip
    return [*a, py, "-I", "main.py"]


def _limit() -> None:  # pragma: no cover (in the child)
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (MEM_BYTES, MEM_BYTES))


def _clip(s: str) -> str:
    s = s or ""
    return (
        s
        if len(s) <= OUT_MAX
        else s[: OUT_MAX // 2] + f"\n[… {len(s) - OUT_MAX} characters left out …]\n" + s[-OUT_MAX // 2 :]
    )


def run(app: App, code: str) -> str:
    if not on(app):
        return "Running code is off (Settings: code.on), or this computer has no sandbox for it (bubblewrap, Linux)."
    code = str(code or "")
    if not code.strip():
        return "No code given."
    if len(code) > CODE_MAX:
        return f"That's more than {CODE_MAX} characters of code; split it."
    base = app.paths.state / "code-runs"
    _sweep(base)
    work = base / f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    work.mkdir(parents=True)
    (work / "main.py").write_text(code, encoding="utf-8")
    t = float(app.settings.get("code.timeout_s") or 60)
    t0 = time.monotonic()
    try:
        r = subprocess.run(  # noqa: S603 (bubblewrap, with the arguments above)
            argv(app, work, python(app)),
            capture_output=True,
            text=True,
            timeout=t,
            preexec_fn=_limit,  # noqa: PLW1509
        )
        code_, out, err = r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired as e:
        code_, out, err = -9, str(e.stdout or ""), f"Stopped after {t:.0f} s (code.timeout_s)."
    except OSError as e:
        return f"The sandbox couldn't start: {e.strerror or e}"
    app.events.emit("code_run", ok=code_ == 0, seconds=round(time.monotonic() - t0, 1))
    made = sorted(p for p in work.rglob("*") if p.is_file() and p.name != "main.py")
    parts = [f"Exit code {code_}" + (" (it worked)" if code_ == 0 else "")]
    if out.strip():
        parts.append("Printed:\n" + _clip(out))
    if err.strip():
        parts.append("Errors:\n" + _clip(err))
    if made:
        parts.append("Files it made (send_file can send one to them):\n" + "\n".join(
            f"- {p} ({p.stat().st_size} bytes)" for p in made[:30]))  # fmt: skip
    return "\n\n".join(parts)


def _sweep(base: Path) -> None:
    """Runs older than KEEP_DAYS go."""
    if not base.is_dir():
        return
    cutoff = time.time() - KEEP_DAYS * 86400
    for d in base.iterdir():
        try:
            if d.is_dir() and d.stat().st_mtime < cutoff:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


def tools(app: App) -> list[Tool]:
    if not on(app):
        return []
    return [
        Tool(
            "run_python",
            "Run a Python program in a sandbox on their computer and get what it printed and the files it made: for "
            "calculations, analysing a data file of theirs (their notes, files and uploads can be read, by full "
            "path), or drawing a plot (save it with savefig into the current folder). No internet; only the current "
            "folder can be written. Print what you need to see.",
            lambda a: run(app, str(a.get("code") or "")),
            {"code": arg("the whole Python program")},
            ("code",),
            writes=True,
            hint="For numbers, data or plots, run_python rather than working them out in your head.",
        )
    ]
