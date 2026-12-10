"""Checkpoints and rewind for AI requests (0.10.3, jobs.checkpoints): every note or file an AI request changes through
Kurooto's tools is kept as it was, step by step, so the run can be wound back, to before it or to any step of it.

    a step       one tool call of the request (core/tools.py run_tool numbers them from 1)
    kept         the first time a step writes a file (core/tools.py write_note_file, the one writer every note tool
                 and feature uses): the file as it was, or "it didn't exist", under <state>/checkpoints/<job>/
    /rewind                    the recent requests that changed files, with their steps
    /rewind <job> [<step>]     every file changed after that step back as it was (no step: before the whole run); a
                               file the run made goes to <state>/checkpoints/<job>/trash/, never deleted. What the
                               files were just before the rewind is kept too: /rewind undo <job> puts them back.

Only what goes through Kurooto's own writer: an API AI's every change, and an agent program's changes made with
Kurooto's tools; what agy or Claude Code write by themselves in their own folders is theirs (a change request works in a
scratch folder and comes back as a proposal anyway). Kept KEEP_DAYS days. Nothing leaves this computer."""

from __future__ import annotations

import contextvars
import hashlib
import shutil
import time
from pathlib import Path
from typing import TYPE_CHECKING

from kurooto.core.state import jload, jsave

if TYPE_CHECKING:
    from kurooto.app import App

KEEP_DAYS = 14
FILE_MAX = 5 * 1024 * 1024  # a file bigger than this isn't kept (it's said in the listing)
_ctx: contextvars.ContextVar = contextvars.ContextVar("kurooto_checkpoint", default=None)


def on(app: App) -> bool:
    return app.settings.get("jobs.checkpoints") is not False


def _dir(app: App, job: str = "") -> Path:
    d = app.paths.state / "checkpoints"
    return d / job if job else d


def begin(app: App, job: str | None, tool: str):
    """Before a tool call of a request: its step number, and where its writes are kept. A token for end()."""
    if not job or not on(app):
        return None
    d = _dir(app, job)
    meta = jload(d / "steps.json", {}) or {}
    steps = meta.get("steps") or []
    n = len(steps) + 1
    steps.append({"n": n, "tool": tool, "at": time.time()})
    jsave(d / "steps.json", {**meta, "job": job, "steps": steps[-500:]})
    return _ctx.set((app, job, n))


def end(token) -> None:
    if token is not None:
        _ctx.reset(token)


def before_write(path: Path) -> None:
    """Called by write_note_file before it writes: inside a request's tool call, the file as it was is kept, once per
    step. Never raises: keeping a checkpoint never stops a write."""
    cur = _ctx.get()
    if cur is None:
        return
    app, job, n = cur
    try:
        p = Path(path).resolve()
        key = hashlib.sha1(str(p).encode(), usedforsecurity=False).hexdigest()[:16]
        d = _dir(app, job) / "files"
        meta = d / f"{n:04d}-{key}.json"
        if meta.exists():
            return
        d.mkdir(parents=True, exist_ok=True)
        row: dict = {"path": str(p), "n": n, "existed": p.exists(), "at": time.time()}
        if p.exists():
            if p.stat().st_size > FILE_MAX:
                row["too_big"] = True
            else:
                shutil.copy2(p, d / f"{n:04d}-{key}.bin")
        jsave(meta, row)
    except OSError as e:
        app.events.emit("checkpoint_failed", error=f"{type(e).__name__}"[:60])


def changes(app: App, job: str) -> list[dict]:
    d = _dir(app, job) / "files"
    rows = [jload(m, {}) for m in sorted(d.glob("*.json"))] if d.is_dir() else []
    return [r for r in rows if r.get("path")]


def recent(app: App, n: int = 8) -> list[dict]:
    """The latest requests that changed files: {job, title, steps, files, at}."""
    base = _dir(app)
    out = []
    for d in sorted(base.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True) if base.is_dir() else []:
        if not d.is_dir() or d.name == "undo":
            continue
        ch = changes(app, d.name)
        if not ch:
            continue
        j = app.jobs.get(d.name) if hasattr(app, "jobs") else None
        out.append({"job": d.name, "title": getattr(j, "title", "") or "", "files": len({c["path"] for c in ch}),
                    "steps": sorted({c["n"] for c in ch}), "at": max(c["at"] for c in ch)})  # fmt: skip
        if len(out) >= n:
            break
    return out


def rewind(app: App, job: str, to_step: int = 0) -> tuple[bool, str]:
    """Every file the request changed after `to_step` back as it was then. What the files are now is kept first (as
    the request's undo), so the rewind itself can be undone."""
    later = [c for c in changes(app, job) if int(c["n"]) > to_step]
    if not later:
        return False, "Nothing to wind back: that request changed no files after that step."
    first: dict[str, dict] = {}
    for c in sorted(later, key=lambda c: int(c["n"])):
        first.setdefault(c["path"], c)
    undo = _dir(app, job) / "undo"
    if undo.exists():
        shutil.rmtree(undo)
    undo.mkdir(parents=True)
    restored, moved, skipped = [], [], []
    for i, (path, c) in enumerate(first.items()):
        p = Path(path)
        key = hashlib.sha1(path.encode(), usedforsecurity=False).hexdigest()[:16]
        jsave(undo / f"{i:04d}.json", {"path": path, "existed": p.exists()})
        if p.exists():
            shutil.copy2(p, undo / f"{i:04d}.bin")
        if c.get("too_big"):
            skipped.append(p.name)
            continue
        if c.get("existed"):
            src = _dir(app, job) / "files" / f"{int(c['n']):04d}-{key}.bin"
            p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, p)
            restored.append(p.name)
        elif p.exists():
            trash = _dir(app, job) / "trash"
            trash.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(trash / f"{i:04d}-{p.name}"))
            moved.append(p.name)
    app.events.emit("checkpoint_rewind", files=len(restored) + len(moved))
    said = f"Wound back to {'before the request' if to_step == 0 else f'after step {to_step}'}: "
    bits = []
    if restored:
        bits.append(f"{len(restored)} file(s) as they were ({', '.join(restored[:5])})")
    if moved:
        bits.append(f"{len(moved)} it made moved aside ({', '.join(moved[:5])})")
    if skipped:
        bits.append(f"{len(skipped)} too big to have been kept ({', '.join(skipped[:3])})")
    return True, said + "; ".join(bits) + f". /rewind undo {job} puts them back."


def undo(app: App, job: str) -> tuple[bool, str]:
    d = _dir(app, job) / "undo"
    rows = sorted(d.glob("*.json")) if d.is_dir() else []
    if not rows:
        return False, "There's no rewind of that request to undo."
    for m in rows:
        r = jload(m, {})
        p = Path(r["path"])
        b = m.with_suffix(".bin")
        if r.get("existed") and b.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(b, p)
    shutil.rmtree(d)
    return True, f"Put back {len(rows)} file(s) as they were before the rewind."


def start(app: App) -> None:
    """Old checkpoints go, daily."""
    app.scheduler.action("checkpoints.sweep", lambda p: sweep(app))
    app.scheduler.every("core:checkpoints_sweep", "daily 04:10", "checkpoints.sweep", None)


def sweep(app: App) -> int:
    base, n = _dir(app), 0
    cutoff = time.time() - KEEP_DAYS * 86400
    for d in base.iterdir() if base.is_dir() else []:
        try:
            if d.is_dir() and d.stat().st_mtime < cutoff:
                shutil.rmtree(d, ignore_errors=True)
                n += 1
        except OSError:
            pass
    return n


def command(app: App, arg: str) -> str:
    words = arg.split()
    if not on(app):
        return "Checkpoints are off (Settings: jobs.checkpoints)."
    if not words:
        rows = recent(app)
        if not rows:
            return "No AI request has changed files lately (or none since checkpoints came in)."
        lines = []
        for r in rows:
            steps = ", ".join(map(str, r["steps"][:12]))
            lines.append(f"- {r['job']}: {r['title'][:60] or 'a request'}: {r['files']} file(s), steps {steps}")
        return "Requests that changed files (/rewind <id> [<step>]):\n" + "\n".join(lines)
    if words[0] == "undo" and len(words) > 1:
        return undo(app, words[1])[1]
    try:
        step = int(words[1]) if len(words) > 1 else 0
    except ValueError:
        return "The step is a number: /rewind <id> 3 keeps steps 1 to 3 and winds back the rest."
    if not _dir(app, words[0]).is_dir():
        return f"No checkpoints for {words[0]} (/rewind lists them)."
    return rewind(app, words[0], step)[1]
