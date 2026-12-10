"""Push-to-talk on the dashboard's Chat page (0.10.3, dashboard.chat_voice, dashboard.chat_speak; web/chat_api.py,
calls/chat.py typed, static/chat.js): the page offers the microphone only with Voice notes on and attaching on; a WAV
sent with voice is heard as a voice note ("Heard: …") and the words go to the AI; off, it's a plain attachment again;
the page's code asks for on-device voices only. Voice notes' hearing is faked."""

from __future__ import annotations

import struct
from pathlib import Path

from tests.unit.test_chat_attach import page, up  # noqa: F401 (the fixture)
from tests.unit.test_phone import phone  # noqa: F401 (the fixture's own)

WAV = (
    b"RIFF"
    + struct.pack("<I", 36 + 4)
    + b"WAVEfmt "
    + struct.pack("<IHHIIHH", 16, 1, 1, 16000, 32000, 2, 16)
    + b"data"
    + struct.pack("<I", 4)
    + b"\x00\x00\x01\x00"
)
JS = Path(__file__).resolve().parents[2] / "src" / "kurooto" / "web" / "static" / "chat.js"


def voice_on(app, monkeypatch):
    app.settings.set("modules.enabled", [*app.settings.get("modules.enabled"), "voice_notes"])
    vn = app.modules["voice_notes"]
    monkeypatch.setattr(vn, "transcribe", lambda path, timeout=120: f"what is a compact set ({Path(path).suffix})")


def test_the_microphone_is_offered_with_voice_notes_and_attaching(page, monkeypatch):  # noqa: F811
    app, api = page.app, page.api
    assert api.get("chat")[1]["tools"]["voice"] is False  # Voice notes off: it couldn't hear
    voice_on(app, monkeypatch)
    tools = api.get("chat")[1]["tools"]
    assert tools["voice"] is True and tools["speak"] is True
    app.settings.set("dashboard.chat_voice", False)
    assert api.get("chat")[1]["tools"]["voice"] is False


def test_what_you_say_is_heard_and_goes_to_the_ai(page, monkeypatch):  # noqa: F811
    app, api = page.app, page.api
    voice_on(app, monkeypatch)
    code, out = up(api, WAV, "talk-1.wav")
    assert code == 200, out
    code, sent = api.post("chat/send", {"session": "main", "text": "", "voice": True, "files": [out["file"]["id"]]})
    assert code == 200 and sent["ok"]
    assert sent["said"][0]["text"] == "Heard: what is a compact set (.wav)"
    prompt, _kw = page.jobs[-1]
    assert "what is a compact set" in prompt and "Files they sent" not in prompt  # the words, not a file
    app.settings.set("dashboard.chat_voice", False)  # off: the same upload is a plain attachment again
    code, out = up(api, WAV, "talk-2.wav")
    api.post("chat/send", {"session": "main", "text": "", "voice": True, "files": [out["file"]["id"]]})
    assert "talk-2" in page.jobs[-1][0] or "Files they sent" in page.jobs[-1][0]


def test_the_page_only_uses_on_device_voices_and_stops_the_microphone():
    js = JS.read_text(encoding="utf-8")
    assert "filter((v) => v.localService)" in js  # an online voice would send the answer's words away
    assert "for (const t of rec.stream.getTracks()) t.stop();" in js  # the microphone is let go after each message
