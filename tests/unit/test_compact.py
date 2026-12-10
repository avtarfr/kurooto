"""Long chats keep their beginning (0.10.3; core/compact.py, modules/chat.py, providers/openai_compat.py): turns that
fall out of a chat's window are folded into a summary (the helper here, else one quiet text-only request), the
summary goes before the latest turns, /new forgets it, chat.compact off stops it; and an API brain's long tool loop
shortens its oldest tool results (jobs.compact_tools). The AI is faked."""

from __future__ import annotations

import time

from kurooto.core import compact
from kurooto.core.state import jload, jsave
from kurooto.modules.chat import SESSION_CHARS
from kurooto.providers import openai_compat
from tests.unit.test_chat_sessions import S1, chat, send  # noqa: F401, F811 (the shared fixture)
from tests.unit.test_phone import phone  # noqa: F401 (the chat fixture's own)


def long_chat(env, n=30, size=1000):
    t = time.time() - 3600
    rows = [{"user": f"question {i} " + "q" * size, "assistant": f"answer {i} " + "a" * size, "at": t + i}
            for i in range(n)]  # fmt: skip
    jsave(env.app.modules["chat"].session_file(S1), rows)
    return rows


def capture(app, monkeypatch) -> list[dict]:
    got: list[dict] = []

    def submit(prompt, **kw):
        got.append({"prompt": prompt, **kw})
        return f"j{len(got)}"

    monkeypatch.setattr(app.jobs, "submit", submit)
    return got


def test_what_falls_out_of_the_window_is_summed_up_and_goes_first(chat, monkeypatch):  # noqa: F811
    app, ai = chat.app, chat.app.modules["chat"]
    send(chat, op="session.new", args={"session": S1, "title": "Thesis"})
    rows = long_chat(chat)
    sent = capture(app, monkeypatch)
    ai.session_turn(S1, "and now?", "Now this.")
    (req,) = sent
    assert req["text_only"] and req["quiet"] and req["lane"] == "chk" and req["then"] == compact.THEN
    start = compact.window(jload(ai.session_file(S1), []), SESSION_CHARS)
    assert "question 0 " in req["prompt"] and "question 10 " in req["prompt"]  # the oldest that fit one fold
    assert "question 11 " not in req["prompt"] and f"question {start + 1} " not in req["prompt"]
    ai.session_turn(S1, "more?", "More.")
    assert len(sent) == 1  # asked once while it's out
    ok = type("R", (), {"ok": True, "text": "They chose 36 sites and the AR(1) scheme."})()
    compact.compacted(app, None, ok, req["then_payload"])
    assert compact.summary(ai, S1)["text"].startswith("They chose 36 sites")
    ai.session_turn(S1, "and?", "And.")  # the rest that fell out: the next fold, with the summary so far
    assert len(sent) == 2 and "question 11 " in sent[1]["prompt"] and "36 sites" in sent[1]["prompt"]
    assert "question 0 " not in sent[1]["prompt"]
    # the next request: the summary, then the latest turns in full
    got = []
    monkeypatch.setattr(app.jobs, "submit", lambda prompt, **kw: got.append(prompt) or "jx")
    send(chat, text="where were we?", session=S1)
    p = got[-1]
    assert p.index("Earlier in this chat") < p.index("Previous conversation:") < p.index("where were we?")
    assert "36 sites" in p and "question 0 " not in p
    assert rows  # (the fixture's turns)


def test_the_helper_sums_up_here_and_new_forgets_it(chat, monkeypatch):  # noqa: F811
    app, ai = chat.app, chat.app.modules["chat"]
    send(chat, op="session.new", args={"session": S1})
    long_chat(chat)
    sent = capture(app, monkeypatch)
    monkeypatch.setattr(app.helper, "ready", lambda: True)
    monkeypatch.setattr(app.helper, "text", lambda prompt, tokens=240, timeout=60.0: "A short summary.")
    ai.session_turn(S1, "x", "y")
    assert sent == [] and compact.summary(ai, S1)["text"] == "A short summary."
    ai.clear_history(S1)
    assert compact.summary(ai, S1) == {}


def test_off_nothing_is_summed_up_or_sent_and_a_short_chat_needs_none(chat, monkeypatch):  # noqa: F811
    app, ai = chat.app, chat.app.modules["chat"]
    send(chat, op="session.new", args={"session": S1})
    sent = capture(app, monkeypatch)
    long_chat(chat, n=4)  # all of it fits
    ai.session_turn(S1, "x", "y")
    assert sent == []
    long_chat(chat)
    app.settings.set("chat.compact", False)
    ai.session_turn(S1, "x", "y")
    assert sent == []
    compact.save(ai, S1, "Old summary.", time.time())
    whole = jload(ai.session_file(S1), [])
    assert compact.line(ai, S1, whole, 5) == ""  # one made earlier isn't sent while it's off
    app.settings.set("chat.compact", True)
    assert "Old summary." in compact.line(ai, S1, whole, 5)
    assert compact.line(ai, S1, whole, 0) == ""  # nothing cut: no summary needed


def test_a_failed_summary_is_asked_again_later(chat, monkeypatch):  # noqa: F811
    app, ai = chat.app, chat.app.modules["chat"]
    send(chat, op="session.new", args={"session": S1})
    long_chat(chat)
    sent = capture(app, monkeypatch)
    ai.session_turn(S1, "x", "y")
    bad = type("R", (), {"ok": False, "text": ""})()
    compact.compacted(app, None, bad, sent[0]["then_payload"])
    ai.session_turn(S1, "x2", "y2")
    assert len(sent) == 2


def test_a_long_tool_loop_shortens_its_oldest_results():
    msgs = [{"role": "system", "content": "rules"}, {"role": "user", "content": "go"}]
    for i in range(8):
        msgs.append({"role": "assistant", "content": None, "tool_calls": [{"id": f"c{i}"}]})
        msgs.append({"role": "tool", "tool_call_id": f"c{i}", "content": str(i) * 20000})
    n = openai_compat.compact(msgs, 100000)
    tools = [m["content"] for m in msgs if m.get("role") == "tool"]
    assert n >= 1 and all(len(t) == 20000 for t in tools[-openai_compat.KEEP_WHOLE :])
    assert tools[0].startswith("0" * 1000) and tools[0].endswith(openai_compat.TRIMMED_END)
    assert sum(len(m["content"]) for m in msgs if isinstance(m.get("content"), str)) <= 100000
    assert openai_compat.compact(msgs, 0) == 0  # 0: never
