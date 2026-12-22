"""Keys and personal details in a plugin's files (selfbuild). Nothing made here is added or pushed while it finds any:
a private repository can be made public later, and a public one is read by everyone at once.

find(app, folder) -> [{"file", "line", "what"}]: what kind of thing and where, never the value itself."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from kurooto.app import App

MAX_FILE = 2_000_000
SKIP = {".git", "__pycache__", ".venv", ".pytest_cache"}
MADE_UP = re.compile(r"(?i)@(?:[\w-]+\.)*(?:example\.(?:com|org|net)|[\w-]+\.(?:example|invalid|test)|localhost)\b")
SITE = re.compile(r"(?i)(?:git@[\w.-]+:)|(?:users\.noreply\.github\.com)")
KINDS = (
    ("a private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY")),
    ("a password or key", re.compile(
        r"(?i)\b(?:api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|secret|password|passwd)\b[\"']?\s*[:=]"
        r"\s*[\"'][A-Za-z0-9+/_=.-]{16,}[\"']")),
    ("a phone number", re.compile(r"(?<![\w.+])\+\d{1,3}[ -]?\d{2,5}[ -]?\d{3,5}[ -]?\d{3,5}(?!\w|\.\d)")),
    ("an address on your home network", re.compile(
        r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b")),
    ("a path in someone's home folder", re.compile(
        r"(?i)(?:/home/|/Users/|[A-Z]:\\Users\\)(?!you\b|me\b|user\b)[\w.-]+")),
)  # fmt: skip


def _yours(app: App) -> list[tuple[str, re.Pattern]]:
    """Your own details, as Kurooto knows them: each word on its own, whatever its case."""
    from kurooto.diagnostics import KNOWN_SECRETS

    out = []

    def add(what: str, value: str, least: int = 4) -> None:
        v = str(value or "").strip()
        if len(v) >= least:
            out.append((what, re.compile(rf"(?i)(?<![\w]){re.escape(v)}(?![\w])")))

    name = str(app.settings.get("you.name") or "")
    add("your name", name, 3)
    for part in name.split():
        add("your name", part)
    add("your home folder", str(Path.home()), 5)
    add("your notes folder", str(app.settings.get("you.workspace") or ""), 6)
    add("your login name", os.environ.get("USER") or os.environ.get("USERNAME") or "")
    for k in KNOWN_SECRETS:
        try:
            v = app.secrets.get(k)
        except Exception:  # noqa: S112 (a locked keychain has nothing to compare with)
            continue
        if isinstance(v, str):
            add("one of your keys", v, 8)
    return out


def find(app: App, folder: Path) -> list[dict]:
    from kurooto.core.scratch import secret
    from kurooto.diagnostics import PATTERNS

    kinds = [("a key", rx) for rx, sub in PATTERNS if sub == "[secret]"]
    kinds += [("an email address", rx) for rx, sub in PATTERNS if sub == "[email]"]
    kinds += [*KINDS, *_yours(app)]
    out = []
    for top, dirs, names in os.walk(folder, followlinks=False):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for n in sorted(names):
            f = Path(top) / n
            rel = f.relative_to(folder).as_posix()
            if rel == ".git":  # a worktree's pointer to its repository, never part of it
                continue
            if secret(rel):
                out.append({"file": rel, "line": 0, "what": "a file of keys or passwords, by its name"})
                continue
            if f.is_symlink() or f.stat().st_size > MAX_FILE:
                out.append({"file": rel, "line": 0, "what": "a link or a file too big to look through"})
                continue
            text = f.read_text(encoding="utf-8", errors="replace")
            for i, line in enumerate(text.splitlines(), 1):
                for what, rx in kinds:
                    m = rx.search(line)
                    if m and not (what == "an email address" and (MADE_UP.search(m[0]) or SITE.search(m[0]))):
                        out.append({"file": rel, "line": i, "what": what})
                        break
    return out


def text(found: list[dict], n: int = 6) -> str:
    rows = [f"- {x['file']}{':' + str(x['line']) if x['line'] else ''}: {x['what']}" for x in found[:n]]
    more = [f"- and {len(found) - n} more"] if len(found) > n else []
    return "\n".join([*rows, *more])
