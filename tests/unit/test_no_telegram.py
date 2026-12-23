# ruff: noqa: F811 (the shared fixtures are imported by name)
"""Kurooto works without Telegram (0.10.8): with Telegram off and Phone calls on, the phone app's chat stands in for it.
Every feature turns on, its commands answer there, what it sends arrives there and your reply or tap gets back to it.
Changed-in-place messages, what you send while paused, and files from the dashboard work too."""

from __future__ import annotations

import uuid

from kurooto.app import met
from kurooto.core import layout, places
from kurooto.core.notify import Message
from tests.unit.test_app_first import nobot  # noqa: F401 (the shared fixture)
from tests.unit.test_phone import phone  # noqa: F401 (which it is built on)
from tests.unit.test_phone_chat import body, said

# commands that would change how the rest of this test runs, or start the whole night's work
NOT_HERE = {"pause", "run", "off"}


def mid() -> str:
    return uuid.uuid4().hex[:16]


def send(env, text: str, **fields) -> dict:
    code, out = env.calls.chat.take(body(env.app, mid(), text=text, **fields))
    assert code == 200, (text, out)
    return out


def enable_all(env, monkeypatch) -> list[str]:
    app = env.app
    ids = [i for i in app.modules if i not in ("telegram", "fakeq")]
    for i in ids:
        monkeypatch.setattr(app.modules[i], "ready", lambda: (True, ""))
    failed = {}
    for i in sorted(ids, key=lambda i: len(app.modules[i].requires)):
        for need in (*app.modules[i].requires, i):
            if need != "telegram" and need in app.modules and not app.is_on(need):
                ok, why = app.enable(need)
                if not ok:
                    failed[need] = why
    assert not failed, failed
    assert app.app_main(), "turning features on brought Telegram back"
    return ids


def test_every_feature_turns_on_without_telegram_and_its_commands_answer_in_the_app(nobot, monkeypatch):
    app = nobot.app
    ids = enable_all(nobot, monkeypatch)
    on = set(app.settings.get("modules.enabled"))
    unmet = {i: n for i in ids for n in app.modules[i].requires if not met(n, on, app.modules[i])}
    assert not unmet

    jobs: list = []
    monkeypatch.setattr(app.jobs, "submit", lambda *a, **kw: jobs.append(a) or f"j{len(jobs)}")
    silent = []
    for m in [*app.enabled(), *app.basics()]:
        for c in m.commands():
            if c.name in NOT_HERE:
                continue
            before = (len(said(nobot)), len(jobs))
            send(nobot, f"/{c.name}")
            if (len(said(nobot)), len(jobs)) == before:
                silent.append(f"{m.id}: /{c.name}")
    assert not silent, silent


def test_what_every_feature_sends_reaches_the_chat_and_your_answer_gets_back(nobot, monkeypatch):
    app = nobot.app
    enable_all(nobot, monkeypatch)
    n_tg = len(nobot.fake.texts())
    lost, deaf = [], []
    for m in app.enabled():
        for kind in m.replies():
            got: list = []
            monkeypatch.setattr(m, "replies", lambda kind=kind, got=got: {kind: lambda msg, ref: got.append(ref)})
            text = f"from {m.id} ({kind})"
            app.notify(text, kind="info", map_kind=kind, map_ref="ref7", why="asked")
            there = [x for x in said(nobot) if x["text"] == text]
            if not there or not there[-1]["reply"]:
                lost.append(f"{m.id}: {kind}")
                continue
            send(nobot, "yes", to=there[-1]["id"])
            if got != ["ref7"]:
                deaf.append(f"{m.id}: {kind}")
        for prefix in m.callbacks():
            got = []
            monkeypatch.setattr(m, "callbacks", lambda prefix=prefix, got=got: {prefix: lambda r, a: got.append(a)})
            text = f"a button of {m.id} ({prefix})"
            app.notify(text, kind="info", buttons=[[("Go", f"{prefix}:r:go")]], why="asked")
            there = [x for x in said(nobot) if x["text"] == text]
            if not there:
                lost.append(f"{m.id}: {prefix}")
                continue
            code, _ = nobot.calls.chat.take(body(app, mid(), button=0, msg=there[-1]["id"]))
            if code != 200 or got != ["go"]:
                deaf.append(f"{m.id}: {prefix}")
    assert not lost, lost
    assert not deaf, deaf
    assert len(nobot.fake.texts()) == n_tg  # none of it went to Telegram


def test_the_slash_list_in_the_app_has_pause_and_focus_without_telegram(nobot):
    names = [c["command"] for c in nobot.app.modules["telegram"].menu()]
    assert {"pause", "resume", "focus", "status", "hold", "calls"} <= set(names)


# ------------------------------------------------------------------------------------- changed in place
def test_a_settled_question_changes_its_message_in_the_app(nobot):
    app = nobot.app
    app.settings.set("notify.app_kinds", ["call"])  # else a question is a "Waiting for you" item, taken back instead
    qid = app.ask.ask("Lunch at one?", choices=["Yes", "No"], why="asked")
    ref = app.ask.get(qid)["msg"]
    assert ref.startswith("app:")
    app.ask.answer(qid, "Yes", "app")
    m = [x for x in said(nobot) if "app:" + x["id"] == ref][-1]
    assert "**Answered:** Yes" in m["text"] and m["buttons"] == []
    op, kw = [o for o in nobot.ops if o[0] == "chat-say" and o[1]["msg"]["id"] == m["id"]][-1]
    assert kw["update"] is True  # a change, not a second message


def test_q_in_the_app_answers_by_replying_to_it(nobot):
    app = nobot.app
    qid = app.ask.ask("Which book did you mean?", deliver=False)
    out = send(nobot, "/q")
    copy = out["said"][0]
    send(nobot, "the green one", to=copy["id"])
    assert app.ask.get(qid)["answer"] == "the green one" and app.ask.get(qid)["via"] == "app"


def test_the_chat_edits_only_what_it_safely_can(nobot):
    app = nobot.app
    ref = app.notify("one", kind="info", why="asked", buttons=[[("Go", "fq:r:go")]])
    assert ref.startswith("app:")
    assert app.notifier.edit(ref, Message("two", buttons=[[("Go", "fq:r:gone")]]))  # same button, new data
    assert not app.notifier.edit(ref, Message("three", buttons=[[("Other", "fq:r:x")]]))  # a new message instead
    assert app.notifier.edit(ref, Message("done"))  # buttons taken away
    assert said(nobot)[-1]["text"] == "done" and said(nobot)[-1]["buttons"] == []
    assert not app.notifier.edit("app:nothing", Message("x"))


def test_run_all_keeps_one_progress_message_in_the_app(nobot):
    import types

    from kurooto.core import runall

    app = nobot.app
    first = app.notify("Run all: starting", kind="result", why="asked")
    replies: list = []
    msg = types.SimpleNamespace(via="app", reply=lambda t, **kw: replies.append(t))
    watch = runall._telegram(app, msg, first)
    run = types.SimpleNamespace(finished=False, text=lambda: "1 of 3 done", results=[("x", "ok")])
    watch(run, True)
    assert said(nobot)[-1]["text"] == "**Run all**\n1 of 3 done" and "app:" + said(nobot)[-1]["id"] == first
    assert not replies


# ------------------------------------------------------------------------------------------ paused
def test_paused_from_the_app_you_can_still_resume_from_it(nobot):
    app = nobot.app
    calls = app.modules["calls"]
    got: list = []
    nobot.fake_mod.commands = lambda: []
    send(nobot, "/pause")
    app.power.apply()
    assert app.power.current == "paused" and app.power.listens(calls)  # or /resume would never arrive
    handle = app.handle
    app.handle = lambda msg: got.append(msg.text) if not msg.text.startswith("/") else handle(msg)
    out = send(nobot, "note: buy chalk")
    assert "paused" in out["said"][0]["text"] and not got
    send(nobot, "/resume")
    app.power.apply()
    assert app.power.current != "paused"
    calls.chat.replay_paused()  # apply() starts it on a thread; either takes the queue once
    from tests.unit.test_app_first import wait_for

    assert wait_for(lambda: got == ["note: buy chalk"]), got


# ------------------------------------------------------------------------------------- files and voice
def test_files_into_notes_and_voice_notes_work_from_the_app_and_the_dashboard(nobot, monkeypatch):
    app = nobot.app
    for i in ("chat", "files", "voice_notes"):
        monkeypatch.setattr(app.modules[i], "ready", lambda: (True, ""))
        ok, why = app.enable(i)
        assert ok, why
    assert app.app_main()
    jobs: list = []
    monkeypatch.setattr(app.jobs, "submit", lambda prompt, **kw: jobs.append(prompt) or "j1")
    # a file attached on the dashboard waits in Kurooto's own state: what's filed is a copy in the inbox
    held = places.chat_files(app)
    held.mkdir(parents=True, exist_ok=True)
    f = held / "2026-01-05-101010-0123456789abcdef-syllabus.pdf"
    f.write_bytes(b"%PDF-1.4 made up")
    files = app.modules["files"]
    files._remember([f])
    out = send(nobot, "/file")
    assert out["said"][0]["text"].startswith("Filing it")
    inbox = layout.file_dir(app, "inbox")
    assert (inbox / f.name).read_bytes() == f.read_bytes()
    assert f.name in jobs[-1] and "chat-files" not in jobs[-1]


def test_a_file_shared_from_the_phone_is_one_file_can_find(nobot, monkeypatch):
    app = nobot.app
    monkeypatch.setattr(app.modules["files"], "ready", lambda: (True, ""))
    assert app.enable("files")[0]
    monkeypatch.setattr(app.jobs, "submit", lambda prompt, **kw: "j1")
    code, out = nobot.calls._upload({"name": ["notes.pdf"]}, b"%PDF-1.4 made up")
    assert code == 200, out
    assert [p.name.endswith("notes.pdf") for p in app.modules["files"]._recent()] == [True]


def test_kurooto_notify_prints_an_id_you_can_answer_without_telegram(nobot):
    from kurooto.web.tools_api import notify_from_program

    code, first = notify_from_program(nobot.app, {"text": "build started"})
    assert code == 200 and first["id"].startswith("app:")
    code, _ = notify_from_program(nobot.app, {"text": "build done", "reply_to": first["id"]})
    assert code == 200
    assert said(nobot)[-1]["re"] == first["id"][4:]


def test_new_installs_start_with_the_phone_app_and_telegram_is_the_other_way():
    from pathlib import Path

    import kurooto.web
    from kurooto.web.api import STARTER

    assert "telegram" not in STARTER and "chat" in STARTER
    page = (Path(kurooto.web.__file__).parent / "static" / "setup.html").read_text(encoding="utf-8")
    assert page.index('data-channel="app"') < page.index("Other ways") < page.index('data-channel="telegram"')
