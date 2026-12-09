"""(0.10.0, dashboard.chat_prompts) The dashboard Chat page's prompt picker: `/` and a few letters in an empty message
box offers your prompt library, the same one /prompts and /prompt use (modules/library.py: <notes>/prompts, and your
add-ons' prompts), and Enter puts the chosen prompt in the box. Read only, and nothing leaves the computer until you
send it. web/chat_api.py serves it as `chat/prompts` and `chat/prompt`."""

from __future__ import annotations

from typing import TYPE_CHECKING

from kurooto.core import overlay

if TYPE_CHECKING:
    from kurooto.app import App


def on(app: App) -> bool:
    return app.settings.get("dashboard.chat_prompts") is not False


def _items(app: App) -> list[dict]:
    from kurooto.modules import library

    return library.prompts(app, overlay.dirs(app, "prompts"))


def listing(app: App) -> list[dict]:
    """Every prompt: {name (its path in the prompts folder, without .md), title, description (its first line),
    args (it takes $ARGUMENTS), skill (its own command, or "")}, as /prompts lists them."""
    if not on(app):
        return []
    out = []
    for p in _items(app):
        body = p["body"] or ""
        first = next((ln.strip() for ln in body.splitlines() if ln.strip()), "")
        out.append(
            {
                "name": p["name"],
                "title": p["title"][:80],
                "description": first[:160],
                "args": "$ARGUMENTS" in body,
                "skill": p["skill"] or "",
            }
        )
    return out


def text(app: App, name: str, args: str = "") -> str | None:
    """The prompt called `name` (as /prompt finds it), with `args` in place of $ARGUMENTS. None when there's no
    such prompt, or more than one matches."""
    from kurooto.modules import library

    if not on(app) or not str(name or "").strip():
        return None
    hit = library.find_prompt(_items(app), str(name))
    if not isinstance(hit, dict):
        return None
    body = hit["body"] or ""
    args = str(args or "").strip()
    return body.replace("$ARGUMENTS", args) if args or "$ARGUMENTS" in body else body
