"""A chat in a project (0.10.0; calls/sessions.py, calls/chat.py, modules/chat.py, web/chat_api.py): the session's
`project` field round-trips through the ops the phone and the dashboard send (and the list the call line gets), a
message in such a chat is made in that project, a normal chat's request has no project parts, and with
projects.chat.on off the chat is a normal one again. The AI is faked."""

from __future__ import annotations

from kurooto import providers
from kurooto.core import projectspace as ps
from kurooto.providers.base import Result, Task, Verdict
from kurooto.web.api import Api
from tests.unit.test_chat_sessions import S1, S2, chat, ops, send  # noqa: F401, F811 (the shared fixture)
from tests.unit.test_phone import phone  # noqa: F401 (the chat fixture's own)


class Writer:
    id, label, kind = "main", "A fake AI", "api"

    def __init__(self):
        self.tasks: list[Task] = []

    def available(self):
        return True, ""

    def run(self, task: Task):
        self.tasks.append(task)
        return Result(Verdict.OK, "Done.", 1.0)


def project(chat_env, name="Ring Model") -> dict:
    rec, _ = ps.create(chat_env.app, name)
    return rec


def run_all(app):
    for _ in range(5):
        if app.jobs.run_next() is None and app.jobs.run_next("bg") is None:
            return


def test_the_project_field_round_trips_through_the_session_ops_and_the_list(chat):  # noqa: F811
    app, ss = chat.app, chat.calls.sessions
    project(chat)
    code, out, _ = send(chat, op="session.new", args={"session": S1, "title": "Ring talk", "project": "ring"})
    assert code == 200 and out["ok"]
    row = next(r for r in out["sessions"] if r["id"] == S1)
    assert row["project"] == "ring-model" and row["project_title"] == "Ring Model"  # the list the phone gets
    pushed = next(r for r in ops(chat, "chat-sessions")[-1]["sessions"] if r["id"] == S1)
    assert pushed["project"] == "ring-model" and pushed["project_title"] == "Ring Model"  # and the call line
    assert ss.get(S1)["project"] == "ring-model"
    main = next(r for r in out["sessions"] if r["id"] == "main")
    assert main["project"] == "" and main["project_title"] == ""  # a chat in none says so
    # a chat made without one, then put in one and out of it
    send(chat, op="session.new", args={"session": S2, "title": "Other"})
    assert next(r for r in ss.listing() if r["id"] == S2)["project"] == ""
    code, out, _ = send(chat, op="session.project", args={"session": S2, "project": "Ring Model"})
    assert out["ok"] and ss.get(S2)["project"] == "ring-model"
    code, out, _ = send(chat, op="session.project", args={"session": S2, "project": ""})
    assert out["ok"] and not ss.get(S2).get("project")
    # refusals
    assert "There's no project" in send(chat, op="session.project", args={"session": S2, "project": "nope"})[1]["note"]
    assert (
        "scoped with /project use"
        in send(chat, op="session.project", args={"session": "main", "project": "ring"})[1]["note"]
    )
    assert (
        "There's no project" in send(chat, op="session.new", args={"session": "3" * 16, "project": "nope"})[1]["note"]
    )
    assert not send(chat, op="session.project", args={"session": "f" * 16, "project": "ring"})[1]["ok"]
    # a project that's gone: the chat is in none
    ps.delete_project(app, ps.find(app, "ring"))
    assert next(r for r in ss.listing() if r["id"] == S1)["project"] == ""


def test_a_message_in_a_project_chat_is_made_in_the_project_and_a_normal_chat_is_not(chat, monkeypatch):  # noqa: F811
    app = chat.app
    del app.jobs.submit  # the real queue: the fixture's fake keeps no project
    brain = Writer()
    monkeypatch.setattr(providers, "build", lambda a, w: brain if w == "main" else None)
    app.settings.set("brain.main", "main")
    rec = project(chat)
    ps.set_instructions(app, rec, "Answer in LaTeX.")
    send(chat, op="session.new", args={"session": S1, "project": "ring"})
    send(chat, op="session.new", args={"session": S2})
    send(chat, text="what forcing?", session=S1)
    send(chat, text="what is a sphere?", session=S2)
    send(chat, text="and main?")
    run_all(app)
    inside, plain, main = brain.tasks
    assert "[Project: Ring Model]" in inside.context and "Answer in LaTeX." in inside.context
    assert {"search_project", "read_project_file"} <= {t.name for t in inside.tools}
    for t in (plain, main):
        assert "[Project:" not in t.context and "search_project" not in {x.name for x in t.tools}
    assert "(project:" not in "".join(m["text"] for m in chat.calls.chat._load())  # only /project use adds that line


def test_with_the_feature_off_the_chat_is_a_normal_chat_and_the_ops_say_so(chat, monkeypatch):  # noqa: F811
    app = chat.app
    del app.jobs.submit
    brain = Writer()
    monkeypatch.setattr(providers, "build", lambda a, w: brain if w == "main" else None)
    app.settings.set("brain.main", "main")
    project(chat)
    send(chat, op="session.new", args={"session": S1, "project": "ring"})
    app.settings.set("projects.chat.on", False)
    assert next(r for r in chat.calls.sessions.listing() if r["id"] == S1)["project"] == ""  # hidden from the apps
    assert "Projects are off" in send(chat, op="session.project", args={"session": S1, "project": "ring"})[1]["note"]
    send(chat, text="what forcing?", session=S1)
    run_all(app)
    assert "[Project:" not in brain.tasks[-1].context
    app.settings.set("projects.chat.on", True)  # back on: the chat is in its project again
    assert next(r for r in chat.calls.sessions.listing() if r["id"] == S1)["project"] == "ring-model"


def test_the_chat_page_lists_the_projects_and_starts_a_chat_in_one(chat):  # noqa: F811
    app, api = chat.app, Api(chat.app)
    assert api.get("chat")[1]["projects"] == []
    project(chat)
    out = api.get("chat")[1]
    assert out["projects"] == [{"slug": "ring-model", "title": "Ring Model", "threads": False}]
    code, made = api.post("chat/op", {"op": "session.new", "session": S1, "project": "ring"})
    assert code == 200 and made["ok"]
    row = next(r for r in api.get("chat")[1]["sessions"] if r["id"] == S1)
    assert row["project"] == "ring-model" and row["project_title"] == "Ring Model"
    code, new = api.post("projects/chat", {"project": "ring"})  # the Projects page's "New chat here"
    assert code == 200 and new["ok"] and chat.calls.sessions.get(new["session"])["project"] == "ring-model"
    one = api.get("projects/one", {"project": "ring"})[1]["project"]
    assert {c["id"] for c in one["chats"]} == {S1, new["session"]}
    app.settings.set("projects.chat.on", False)
    assert api.get("chat")[1]["projects"] == []
