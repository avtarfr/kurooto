"""Pictures from your Gemini key (0.10.3, images.on, off): make or edit an image from words, as the AI chat apps do.

    /image <what to draw>      a picture now, sent to you (Telegram and the phone app's chat, as `kurooto send` does)
    make_image(prompt, from?)  the same as a tool for every AI; `from`: a picture of yours (a path the AI may read)
                               to change ("make the background white")

One request to Gemini's generateContent with the image model (images.model) and responseModalities TEXT and IMAGE;
the first picture in the answer is saved in your files folder's inbox as made-<time>.png (or .jpg, .webp) and sent to
you. What leaves: the description (and the picture to edit, when there is one) goes to Google with your Gemini key;
image models have small free limits, and some keys have none (the error says so). Off by default."""

from __future__ import annotations

import base64
import json
import mimetypes
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING

from kurooto.core import egress
from kurooto.modules.calls.tools import Tool, arg

if TYPE_CHECKING:
    from kurooto.app import App

BASE = "https://generativelanguage.googleapis.com/v1beta/models"
EDIT_MAX = 15 * 1024 * 1024
EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}


def on(app: App) -> bool:
    return bool(app.settings.get("images.on")) and bool(app.secrets.get("gemini.api_key"))


def folder(app: App) -> Path:
    from kurooto.core import layout

    return layout.file_dir(app, "inbox")


def make(app: App, prompt: str, source: str = "", timeout: float = 120.0) -> tuple[Path | None, str]:
    """(the saved picture, what to say) or (None, why not)."""
    prompt = " ".join(str(prompt or "").split())[:2000]
    if not prompt:
        return None, "Say what to draw: /image a watercolour of a ring of 36 points."
    if not on(app):
        return None, "Pictures are off (Settings: images.on), or there's no Gemini key."
    parts: list[dict] = [{"text": prompt}]
    if source:
        from kurooto.core import places

        p = Path(source).expanduser()
        try:
            p = p.resolve(strict=True)
        except OSError:
            return None, f"There's no picture {source}."
        mime = mimetypes.guess_type(p.name)[0] or ""
        if not places.inside(p, places.read_roots(app)) or not mime.startswith("image/") or p.stat().st_size > EDIT_MAX:
            return None, "I can only change a picture (up to 15 MB) from your notes, files or what you sent."
        parts.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(p.read_bytes()).decode()}})
    model = str(app.settings.get("images.model") or "gemini-2.5-flash-image")
    body = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
    }
    req = urllib.request.Request(  # noqa: S310 (a fixed https address)
        f"{BASE}/{model}:generateContent", json.dumps(body).encode(),
        {"Content-Type": "application/json", "x-goog-api-key": app.secrets.get("gemini.api_key") or ""}, method="POST",
    )  # fmt: skip
    try:
        with egress.urlopen(req, "pictures", timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        why = {
            429: "its limit for now (image models have small free limits; some keys have none)",
            404: f"no model {model} (Settings: images.model)",
            400: "it refused that request",
        }.get(e.code, str(e.code))
        return None, f"No picture: Gemini said {why}."
    except (OSError, ValueError) as e:
        return None, f"No picture: {type(e).__name__}."
    said, pic = [], None
    for c in data.get("candidates") or []:
        for part in (c.get("content") or {}).get("parts") or []:
            blob = part.get("inlineData") or part.get("inline_data")
            if isinstance(blob, dict) and blob.get("data") and pic is None:
                pic = blob
            elif part.get("text"):
                said.append(str(part["text"]).strip())
    if pic is None:
        return None, "No picture came back" + (f": {' '.join(said)[:300]}" if said else ".")
    mime = str(pic.get("mimeType") or pic.get("mime_type") or "image/png")
    out = folder(app) / f"made-{time.strftime('%Y%m%d-%H%M%S')}{EXT.get(mime, '.png')}"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(base64.b64decode(pic["data"]))
    app.events.emit("image_made", edit=bool(source), bytes=out.stat().st_size)
    return out, (" ".join(said)[:500] or "Here it is.")


def make_and_send(app: App, prompt: str, source: str = "") -> str:
    path, said = make(app, prompt, source)
    if path is None:
        return said
    from kurooto.modules.skills import send_file

    ok, how = send_file(app, path, said[:900])
    return f"Made it: {path}" + (" and sent it to them." if ok else f" (sending it failed: {how})")


def tools(app: App) -> list[Tool]:
    if not on(app):
        return []
    return [
        Tool(
            "make_image",
            "Make a picture from a description with their Gemini key and send it to them (it's also saved in their "
            "files). To change one of their pictures instead, give its path as from_image.",
            lambda a: make_and_send(app, str(a.get("prompt") or ""), str(a.get("from_image") or "")),
            {"prompt": arg("what to draw, or what to change"), "from_image": arg("a picture of theirs to change")},
            ("prompt",),
            writes=True,
        )
    ]
