"""Routines answer in their chat (0.10.3; modules/skills.py /every, calls/chat.py scheduled): a request set up in an
app chat runs in that chat when it fires; one set up in Kurooto's own chat runs as before. The AI is faked."""

from __future__ import annotations

from tests.unit.test_chat_sessions import S1, chat, send  # noqa: F401, F811 (the shared fixture)
from tests.unit.test_phone import phone  # noqa: F401 (the chat fixture's own)


def test_a_routine_made_in_an_app_chat_runs_there(chat):  # noqa: F811
    app = chat.app
    app.settings.set("modules.enabled", [*app.settings.get("modules.enabled"), "skills"])
    sm = app.modules["skills"]
    send(chat, op="session.new", args={"session": S1, "title": "Papers"})
    send(chat, text="/every monday 9:00 summarise the new papers on stochastic forcing", session=S1)
    (r,) = sm.routines()
    assert r["session"] == S1
    n = len(chat.prompts)
    import kurooto.modules.skills as skills_mod

    skills_mod.now = lambda: __import__("datetime").datetime(2026, 12, 14, 9, 0)  # a Monday
    try:
        assert sm._routine({"id": r["id"]}) == "asked in its chat"
    finally:
        from kurooto.core.clock import now

        skills_mod.now = now
    assert len(chat.prompts) == n + 1 and "stochastic forcing" in chat.prompts[-1][1]
    quiet = [kw["msg"] for op, kw in chat.ops if op == "chat-say" and kw["msg"].get("quiet")]
    assert quiet[-1]["session"] == S1 and "summarise the new papers" in quiet[-1]["text"]
    send(chat, text="/every monday 9:00 summarise my week")  # Kurooto's own chat: no session kept
    assert "session" not in sm.routines()[-1]
