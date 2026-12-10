"""Prompts on a schedule (0.10.3; core/every.py, modules/chat.py /every, calls/chat.py scheduled): the times parse
into the scheduler's specs, a prompt made in an app chat is asked in that chat when it fires, one made on Telegram
comes as Kurooto's own message (Calm's reason chat.every), stop and the switch work. The AI is faked."""

from __future__ import annotations

from kurooto.core import every
from tests.unit.test_chat_sessions import S1, chat, send  # noqa: F401, F811 (the shared fixture)
from tests.unit.test_phone import phone  # noqa: F401 (the chat fixture's own)


def test_when_parses_into_specs():
    assert every.parse("day 08:00 news") == (["daily 08:00"], "news", "every day at 08:00")
    assert every.parse("mon 9:05 papers please")[0] == ["weekly mon 09:05"]
    assert every.parse("weekday 07:30 plan")[0] == [f"weekly {d} 07:30" for d in ("mon", "tue", "wed", "thu", "fri")]
    assert every.parse("6h check the build") == (["every 6h"], "check the build", "every 6 h")
    assert "Every 1 to 24" in every.parse("30h x")
    assert "No such time" in every.parse("day 25:00 x")
    assert "Say when" in every.parse("tomorrow at nine x")


def test_in_an_app_chat_it_is_asked_there(chat, monkeypatch):  # noqa: F811
    app = chat.app
    send(chat, op="session.new", args={"session": S1, "title": "Papers"})
    code, out, _ = send(chat, text="/every mon 09:00 summarise the new papers on stochastic forcing", session=S1)
    said = [kw["msg"]["text"] for op, kw in chat.ops if op == "chat-say"]
    assert any("Done: every mon at 09:00" in t for t in said)
    (r,) = every.rows(app)
    assert r["session"] == S1 and app.scheduler.get(f"chat:every:{r['id']}:0").spec == "weekly mon 09:00"
    n = len(chat.prompts)
    assert every.fire(app, r["id"]) == "asked in its chat"
    assert len(chat.prompts) == n + 1 and "stochastic forcing" in chat.prompts[-1][1]
    quiet = [kw["msg"] for op, kw in chat.ops if op == "chat-say" and kw["msg"].get("quiet")]
    assert quiet and quiet[-1]["session"] == S1 and quiet[-1]["text"].startswith("Every mon at 09:00: summarise")
    assert "1. every mon at 09:00" in every.listing(app)
    assert every.stop(app, "1").startswith("Stopped") and every.rows(app) == []
    assert app.scheduler.get(f"chat:every:{r['id']}:0") is None


def test_from_telegram_it_comes_as_kuroutos_own_message_and_the_switch_stops_it(env, monkeypatch):
    from kurooto import providers

    app = env.app

    class Up:
        def available(self):
            return True, ""

    monkeypatch.setattr(providers, "build", lambda a, w: Up())
    app.settings.set("brain.main", "main")
    env.on("chat")
    got = []
    monkeypatch.setattr(app.jobs, "submit", lambda prompt, **kw: got.append((prompt, kw)) or "j1")
    env.say("/every day 08:00 what's on today?")
    (r,) = every.rows(app)
    assert r["session"] == "main"
    every.fire(app, r["id"])
    assert got[-1][0] == "what's on today?" and got[-1][1]["why"] == "chat.every"
    app.settings.set("chat.every", False)
    assert every.fire(app, r["id"]) == "skipped" and len(got) == 1
    assert "off" in env.say("/every stop 1")
