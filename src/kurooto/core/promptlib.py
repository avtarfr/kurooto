"""(0.10.0, chat.prompts.on) Your prompt library: reusable prompts kept as Markdown files in a folder of your notes
(chat.prompts.folder, "prompts" by default), one prompt per file, picked by name.

A file's optional frontmatter gives `title`, `description` and `skill`; its name is the `skill`, else the file's name.
`$ARGUMENTS` in the text takes what you type after the name; `<like this>` marks are left for you to fill in.

Where you use it: `/prompts` lists them and `/p <name> [text]` sends one (modules/chat.py), anywhere you talk to
Kurooto; on the dashboard's Chat page, `/` in the message box offers them (web/chat_api.py `chat/prompts`). Read only:
nothing here writes the folder, and nothing leaves the computer until you send the prompt to your AI."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import TYPE_CHECKING

from kurooto.core import places
from kurooto.core.config import register_defaults

if TYPE_CHECKING:
    from kurooto.app import App

register_defaults("chat", {"prompts.on": True, "prompts.folder": "prompts"})

MAX_FILES = 300  # files read from the folder, at most
MAX_BYTES = 64_000  # a prompt file bigger than this is skipped
NAME = re.compile(r"[^a-z0-9]+")
FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.S)


def on(app: App) -> bool:
    return app.settings.get("chat.prompts.on") is not False


def folder(app: App) -> Path | None:
    """The prompts folder: chat.prompts.folder inside the notes, or an absolute folder inside what the AI may read.
    None when it's outside those or doesn't exist."""
    raw = str(app.settings.get("chat.prompts.folder") or "prompts").strip()
    root = places.notes_root(app)
    p = Path(os.path.abspath(os.path.expanduser(raw) if os.path.isabs(os.path.expanduser(raw)) else root / raw))
    if not any(p == r or r in p.parents for r in places.read_roots(app)):
        return None
    return p if p.is_dir() else None


def slug(text: str) -> str:
    return NAME.sub("-", str(text or "").lower()).strip("-")[:60]


def _parse(text: str) -> tuple[dict, str]:
    meta: dict[str, str] = {}
    m = FRONT.match(text)
    if not m:
        return meta, text.strip()
    for line in m.group(1).splitlines():
        k, sep, v = line.partition(":")
        if sep and k.strip() in ("title", "description", "skill"):
            meta[k.strip()] = v.strip().strip("\"'")
    return meta, text[m.end() :].strip()


def _files(base: Path) -> list[Path]:
    out: list[Path] = []
    for dirpath, dirs, names in os.walk(base):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for n in sorted(names):
            if n.endswith(".md") and not n.startswith(".") and n.lower() != "readme.md":
                p = Path(dirpath) / n
                if not p.is_symlink():
                    out.append(p)
            if len(out) >= MAX_FILES:
                return out
    return out


def listing(app: App) -> list[dict]:
    """Every prompt: {name, title, description, where (its path in the folder), args (it takes $ARGUMENTS)}, by
    name. Two files with one name: the first (by path) wins."""
    base = folder(app) if on(app) else None
    if base is None:
        return []
    seen: dict[str, dict] = {}
    for p in _files(base):
        try:
            if p.stat().st_size > MAX_BYTES:
                continue
            meta, body = _parse(p.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        name = slug(meta.get("skill") or p.stem)
        if not name or name in seen or not body:
            continue
        seen[name] = {
            "name": name,
            "title": (meta.get("title") or p.stem.replace("-", " "))[:80],
            "description": (meta.get("description") or body.splitlines()[0])[:160],
            "where": str(p.relative_to(base)),
            "args": "$ARGUMENTS" in body,
        }
    return sorted(seen.values(), key=lambda r: r["name"])


def text(app: App, name: str, args: str = "") -> str | None:
    """The prompt called `name`, with `args` in place of $ARGUMENTS (or after it, when there's no $ARGUMENTS and
    something was typed). None when there's no such prompt."""
    base = folder(app) if on(app) else None
    row = next((r for r in listing(app) if r["name"] == slug(name)), None)
    if base is None or row is None:
        return None
    try:
        _, body = _parse((base / row["where"]).read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None
    args = str(args or "").strip()
    if "$ARGUMENTS" in body:
        return body.replace("$ARGUMENTS", args)
    return f"{body}\n\n{args}" if args else body
