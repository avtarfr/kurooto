"""Pictures from the Gemini key (0.10.3, images.on; core/images.py): off by default and without a key; on, one
generateContent request with the image model and TEXT+IMAGE, the key in a header, the picture saved in the files
folder's inbox and sent to you; a picture to change goes along only from a folder the AI may read; errors say why.
Gemini and sending are faked."""

from __future__ import annotations

import base64
import io
import json
import urllib.error

from kurooto.core import egress, images
from kurooto.core.tools import agent_tools

PNG = base64.b64encode(b"\x89PNG\r\n\x1a\nfake").decode()


class Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def turn_on(app, monkeypatch, payload=None, error=None):
    app.settings.set("images.on", True)
    app.secrets.set("gemini.api_key", "k-9")
    sent, delivered = [], []

    def urlopen(req, feature, timeout=30, own=False, opener=None):
        sent.append(req)
        if error:
            raise error
        return Answer(json.dumps(payload).encode())

    monkeypatch.setattr(egress, "urlopen", urlopen)
    monkeypatch.setattr(
        "kurooto.modules.skills.send_file", lambda app, p, c="", **k: delivered.append((p, c)) or (True, "sent")
    )
    return sent, delivered


def test_off_by_default(env):
    assert "make_image" not in {t.name for t in agent_tools(env.app)}
    assert "off" in images.make(env.app, "a cat")[1]


def test_a_picture_is_made_saved_and_sent(env, monkeypatch):
    app = env.app
    parts = [{"text": "A ring of points."}, {"inlineData": {"mimeType": "image/png", "data": PNG}}]
    payload = {"candidates": [{"content": {"parts": parts}}]}
    sent, delivered = turn_on(app, monkeypatch, payload)
    assert "make_image" in {t.name for t in agent_tools(app)}
    out = images.make_and_send(app, "a ring of 36 points")
    ((path, caption),) = delivered
    assert path.read_bytes().startswith(b"\x89PNG") and path.name.startswith("made-") and path.suffix == ".png"
    assert caption == "A ring of points." and "sent it to them" in out
    body = json.loads(sent[0].data)
    assert body["generationConfig"]["responseModalities"] == ["TEXT", "IMAGE"]
    assert sent[0].full_url.endswith("/gemini-2.5-flash-image:generateContent") and "k-9" not in sent[0].full_url


def test_editing_only_a_readable_picture_and_errors(env, monkeypatch, tmp_path):
    app = env.app
    turn_on(app, monkeypatch, {"candidates": [{"content": {"parts": [{"text": "I can't draw that."}]}}]})
    outside = tmp_path / "x.png"
    outside.write_bytes(b"\x89PNG")
    assert "from your notes, files" in images.make(app, "whiter", str(outside))[1]
    assert images.make(app, "a cat") == (None, "No picture came back: I can't draw that.")
    turn_on(app, monkeypatch, error=urllib.error.HTTPError("u", 429, "x", {}, None))
    assert "small free limits" in images.make(app, "a cat")[1]
