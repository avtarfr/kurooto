"""A fresh chat (0.12.1, chat.fresh): the AI gets that chat's own messages and nothing else of yours, nothing learns
from what's said in it, and it's kept apart from the other chats. The AI is a stand-in; the request goes through the
real core/jobs.py for the sealed half."""

from __future__ import annotations

import pytest

import kurooto.providers as providers
from kurooto.core import retention, tools
from kurooto.modules.base import Incoming
from kurooto.modules.chat import fresh_files, history_files
from kurooto.providers.base import TEXT_ONLY, WEB_ONLY
from tests.unit.test_chat_sessions import S1, S2, answer, chat, send  # noqa: F401 (chat: the shared fixture)
from tests.unit.test_guest import Spy, boom
from tests.unit.test_phone import phone  # noqa: F401 (the shared fixture)

SECRET = "the owner breeds axolotls"


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("KUROOTO_HOME", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    from kurooto.app import App

    a = App()
    a.settings.set("you.name", "Robin Vale")
    a.settings.set("modules.enabled", ["chat"])
    a.spy, orig = Spy(), providers.build
    monkeypatch.setattr(providers, "build", lambda ap, w: a.spy if w == "spy" else orig(ap, w))
    a.settings.set("brain.main", "spy")
    a.told = []
    monkeypatch.setattr(a, "notify", lambda text, **kw: a.told.append(text))
    yield a
    a.close()


def test_the_ai_gets_nothing_of_yours(app, monkeypatch):
    from kurooto.core import assembler

    monkeypatch.setattr(assembler, "recall", boom, raising=False)
    jid = app.modules["chat"].ask_fresh(Incoming(text="What is a limit?")) and app.jobs.recent(1)[0].id
    app.jobs.run_sync(jid) if hasattr(app.jobs, "run_sync") else app.jobs._run(jid)
    t = app.spy.tasks[-1]
    everything = f"{t.prompt}\n{t.context}\n{t.title}"
    assert "What is a limit?" in t.prompt and "Robin" not in everything
    assert t.text_only and t.web and t.mcp is None and not t.session
    assert {x.name for x in t.tools} <= {"web_search"}
    assert list(t.cwd.iterdir()) == []


def test_its_words_dont_stay_in_the_request_list(app, monkeypatch):
    from kurooto.core import jobs

    app.jobs.watchers.append(boom)
    jid = app.jobs.submit(SECRET, title="Fresh chat", audience="fresh", quiet=True)
    assert app.jobs._claim("you") == jid
    app.jobs._run(jid)
    j = app.jobs.get(jid)
    assert j.prompt == "" and j.result  # a terminal is still waiting for the answer
    assert app.jobs.finished_since(0) == []
    later = jobs.time.time() + jobs.FRESH_KEEP_S + 5
    monkeypatch.setattr(jobs.time, "time", lambda: later)
    app.jobs._tick()
    assert not app.jobs.get(jid).result


def test_it_gets_no_tool_by_any_route_but_the_web_search(app):
    jid = app.jobs.submit("hello", title="Fresh chat", audience="fresh", quiet=True)
    assert {t.name for t in tools.tools_for(app, jid)} <= {"web_search"}
    assert "no remember tool" in str(tools.run_tool(app, "remember", {"text": "x"}, job=jid)).lower()


def test_agent_programs_are_told_they_may_only_search(app):
    assert WEB_ONLY != TEXT_ONLY and "search the web" in WEB_ONLY


# ------------------------------------------------------------------------------------------------------- the chat
def fresh(env, sid=S1):
    return env.calls.sessions.new(sid, fresh=True)


def test_a_fresh_chat_remembers_itself_and_no_other_chat_sees_it(chat):  # noqa: F811
    env = chat
    assert fresh(env)[0]
    _, _, m = send(env, session=S1, text=f"Remember for now: {SECRET}")
    jid, prompt = env.prompts[-1]
    assert prompt == f"Remember for now: {SECRET}"  # nothing added to it
    answer(env, jid, prompt, "Noted.", m)
    send(env, session=S1, text="What do they breed?")
    assert SECRET in env.prompts[-1][1] and "Noted." in env.prompts[-1][1]
    assert env.calls.sessions.new(S2)[0]
    send(env, session=S2, text="What do I breed?")
    assert SECRET not in env.prompts[-1][1]
    assert [f.stem for f in fresh_files(env.app)] == [S1]
    assert not any(SECRET in f.read_text() for f in history_files(env.app) if f.exists())


def test_words_in_a_fresh_chat_never_become_a_reminder_or_get_learned(chat, monkeypatch):  # noqa: F811
    from kurooto.core import infer, threads, tuning
    from kurooto.mind import pest, tone

    for mod, name in ((tone, "seen"), (pest, "heard"), (infer, "observe"), (threads, "observe"), (tuning, "heard")):
        monkeypatch.setattr(mod, name, boom)
    fresh(chat)
    n = len(chat.prompts)
    send(chat, session=S1, text="remind me at 9 to call mum")
    assert len(chat.prompts) == n + 1  # a question for the AI, not a reminder


def test_forgetting_and_deleting_reach_it(chat):  # noqa: F811
    fresh(chat)
    _, _, m = send(chat, session=S1, text=SECRET)
    answer(chat, *chat.prompts[-1], "Noted.", m)
    f = fresh_files(chat.app)[0]
    assert SECRET in f.read_text()
    retention._chats(chat.app, 0, 9e12)
    assert SECRET not in f.read_text()
    chat.ai.forget_session(S1)
    assert fresh_files(chat.app) == []


def test_no_project_and_a_switch(chat):  # noqa: F811
    assert chat.calls.sessions.new(S1, project="thesis", fresh=True)[0] is False
    chat.app.settings.set("chat.fresh", False)
    ok, why = fresh(chat)
    assert not ok and "chat.fresh" in why
    assert "off" in chat.ai._cmd_fresh(Incoming(text="/fresh hi"), "hi")
