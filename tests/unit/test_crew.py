"""Projects with threads (0.13.0, kurooto/crew, modules/threads.py): converting and back, the main chat's tools and
card, threads at work and what comes back, steering and ending, schedules, limits, the project's agent, the Agent chat,
and every switch. The AI is faked; the chats are the phone app's real ones."""

from __future__ import annotations

import datetime as dt
import re
import time

import pytest

from kurooto import crew
from kurooto.core import projectspace as ps
from kurooto.core import tools as T
from kurooto.crew import ALL, acts, agent, convert, threads, view
from kurooto.modules import projects as pm
from kurooto.modules.base import Incoming
from kurooto.providers.base import Result, Task, Verdict
from kurooto.web.api import Api
from tests.unit.test_chat_sessions import S1, S2, chat, opened, send  # noqa: F401 (the shared fixture)
from tests.unit.test_phone import phone  # noqa: F401 (the chat fixture's own)


class AI:
    id, label, kind = "main", "A fake AI", "api"

    def __init__(self):
        self.tasks: list[Task] = []
        self.says = "All read.\nIn short: twelve papers fit."

    def available(self):
        return True, ""

    def run(self, task: Task):
        self.tasks.append(task)
        said = self.says(task) if callable(self.says) else self.says
        return said if isinstance(said, Result) else Result(Verdict.OK, said, 1.0)


class World:
    def __init__(self, env, ai):
        self.env = env
        self.app, self.pc, self.ss, self.ai = env.app, env.calls.chat, env.calls.sessions, ai
        self.slug = ps.create(env.app, "Glacier Flow")[0]["slug"]

    @property
    def main(self):
        return crew.load(self.app, self.slug)["main"]

    def run(self):
        for _ in range(12):
            if not any(self.app.jobs.run_next(lane) for lane in ("you", "thread", "bg")):
                return

    def said(self, sid):
        return [m["text"] for m in self.pc.thread(sid)]

    def buttons(self, sid):
        """The last message with buttons there: what each one sends."""
        m = next(m for m in reversed(self.pc._load()) if m.get("session") == sid and m.get("_data"))
        return m["_data"]

    def tap(self, data):
        return self.app.callback(data)

    def cmd(self, name, arg="", sid="main"):
        c = next(c for c in self.app.modules["threads"].commands() if c.name == name)
        return c.handler(Incoming(f"/{name} {arg}", via="app", session=sid), arg)

    def write(self, sid, text):
        """You, typing in that chat."""
        self.pc._yours("f" * 16, sid, text, "")

    def job_in(self, sid, prompt="hello"):
        """A request made in that chat, not run: what it's told and which tools it has."""
        inc = Incoming(prompt, via="app", session=sid, respond=lambda t, buttons=None: "app:x")
        self.app.modules["chat"].ask(inc)
        return self.app.jobs.get(inc.job)

    def tools(self, sid, prompt="hello"):
        j = self.job_in(sid, prompt)
        return {t.name: t for t in T._tools_for(self.app, j.id)}, j

    def states(self):
        return {r["title"]: r["state"] for r in view.rows(self.app, self.slug)}


@pytest.fixture
def w(chat, monkeypatch):  # noqa: F811
    from kurooto import providers

    ai = AI()
    monkeypatch.setattr(providers, "build", lambda app, bid: ai if bid == "main" else None)
    app = chat.app
    del app.jobs.submit  # the real queue
    app.settings.set("brain.main", "main")
    app.settings.set("modules.enabled", [*app.settings.get("modules.enabled"), "chat", "threads", "projects"])
    app.settings.set("threads.new_projects", False)
    app.modules["threads"].start()
    yield World(chat, ai)
    app.modules["threads"].stop()


def converted(w):
    assert "main chat now" in convert.do(w.app, w.slug)
    return w.main


# ------------------------------------------------------------------------------------------------------- converting
def test_converting_keeps_every_chat_and_back_is_the_old_way_with_everything(w):
    w.ss.new(S1, "Reading list", w.slug)
    w.ss.new(S2, "Not in it")
    w.pc.say("a line", session=S1)
    p = convert.preview(w.app, w.slug)
    assert p["chats"] == ["Reading list"] and not p["on"]
    assert "Reading list" in convert.text(w.app, w.slug)
    boss = converted(w)
    assert crew.where(w.app, S1) == (w.slug, "thread") and crew.where(w.app, boss) == (w.slug, "main")
    assert crew.where(w.app, S2) is None and crew.where(w.app, "main") is None
    roles = {r["id"]: r["role"] for r in w.ss.listing()}
    assert roles[boss] == "main" and roles[S1] == "thread" and roles[S2] == ""
    assert "old way" in convert.back(w.app, w.slug)
    assert crew.where(w.app, S1) is None and w.said(S1) == ["a line"] and w.ss.get(boss)
    converted(w)
    assert w.main == boss  # the same main chat again


def test_the_project_command_converts_after_a_yes_and_converts_all(w):
    ps.create(w.app, "Thesis")
    a = pm.command(w.app, None, "convert Glacier Flow")
    assert not crew.active(w.app, w.slug) and a.buttons[0][0][1] == f"ptc:{w.slug}:go"
    w.tap(a.buttons[0][0][1])
    assert crew.active(w.app, w.slug)
    a = pm.command(w.app, None, "convert all")
    assert "Thesis" in w.tap(a.buttons[0][0][1]) and len(crew.spaces(w.app)) == 2
    assert "old way" in pm.command(w.app, None, "back Thesis")
    assert crew.spaces(w.app) == [w.slug]


def test_a_new_project_starts_with_threads_unless_thats_off(w):
    assert not crew.active(w.app, w.slug)
    w.app.settings.set("threads.new_projects", True)
    assert crew.active(w.app, ps.create(w.app, "Monsoon")[0]["slug"])


def test_with_the_feature_off_its_chats_are_plain(w):
    converted(w)
    w.app.settings.set("modules.enabled", [m for m in w.app.settings.get("modules.enabled") if m != "threads"])
    assert crew.where(w.app, w.main) is None and all(r["role"] == "" for r in w.ss.listing())
    assert acts.act(w.app, {"act": "page", "project": w.slug})["off"]
    assert "Features" in pm.command(w.app, None, "convert Glacier Flow")


def test_removing_the_project_leaves_plain_chats(w):
    boss = converted(w)
    ps.delete_project(w.app, ps.find(w.app, "Glacier Flow"))
    assert crew.spaces(w.app) == [] and w.ss.get(boss)


# ------------------------------------------------------------------------------------------------- a thread at work
def test_a_thread_works_and_its_line_comes_back_to_the_main_chat(w):
    boss = converted(w)
    sid, said = threads.start(w.app, w.slug, "Read the papers on basal sliding", "Sliding papers")
    assert "Started" in said and w.states() == {"Sliding papers": "working"}
    w.run()
    told = w.ai.tasks[-1]
    assert "Read the papers on basal sliding" in told.prompt
    assert 'one thread of their work, "Sliding papers"' in told.context and "Glacier Flow" in told.context
    assert "All read." in w.said(sid)[-1]
    assert w.said(boss)[-1] == "Sliding papers is done: twelve papers fit."
    assert w.states() == {"Sliding papers": "ready"}
    w.ss.read(sid, w.pc.thread(sid)[-1]["id"])
    assert w.states() == {"Sliding papers": "idle"}


def test_a_thread_that_needs_you_waits_and_your_answer_moves_it_on(w):
    boss = converted(w)
    w.ai.says = "I looked.\nNeed: which of the two datasets to use"
    sid, _ = threads.start(w.app, w.slug, "Fit the sliding law", "Fit")
    w.run()
    assert w.states() == {"Fit": "waiting"} and "needs you: which of the two datasets" in w.said(boss)[-1]
    n, w.ai.says = len(w.said(boss)), "Done.\nIn short: fitted."
    w.write(sid, "the first one")
    assert w.states() == {"Fit": "working"}
    w.run()
    assert w.states()["Fit"] != "waiting" and len(w.said(boss)) == n  # you're in that chat: not told twice


def test_a_thread_whose_ai_fails_says_so(w):
    boss = converted(w)
    w.ai.says = Result(Verdict.ERROR, "", 1.0, detail="no model")
    threads.start(w.app, w.slug, "Read the papers", "Papers")
    w.run()
    assert "Papers stopped: It couldn't finish" in w.said(boss)[-1]


def test_what_an_ai_writes_for_a_thread_is_never_a_command(w, monkeypatch):
    converted(w)
    monkeypatch.setattr(w.app, "handle", lambda *a, **k: pytest.fail("a thread's task went through the commands"))
    threads.start(w.app, w.slug, "/project delete Glacier Flow", "Tidy")
    w.run()
    assert "/project delete" in w.ai.tasks[-1].prompt and ps.find(w.app, "Glacier Flow")


def test_threads_work_side_by_side_up_to_the_limit(w):
    converted(w)
    w.app.settings.set("threads.at_once", 2)
    assert w.app.jobs.parallel("thread") == 2 and w.app.jobs.parallel("you") == 1
    for i in range(3):
        threads.start(w.app, w.slug, f"Part number {i}", f"Part {i}")
    assert {j.lane for j in w.app.jobs.active()} == {"thread"}


def test_steer_stop_done_and_open_again(w):
    converted(w)
    sid, _ = threads.start(w.app, w.slug, "Read the papers", "Papers")
    assert threads.done(w.app, w.slug, sid) == "It's still at work. Stop it first."
    assert threads.stop(w.app, w.slug, sid) == "Stopped."
    assert "at work on it" in threads.tell(w.app, w.slug, sid, "only the ones after 2015")
    w.run()
    assert "only the ones after 2015" in w.ai.tasks[-1].prompt and "Read the papers" in w.ai.tasks[-1].context
    assert "Marked done." == w.cmd("thread", "done Papers", w.main)
    assert w.states() == {"Papers": "done"} and w.ss.get(sid)["archived"]
    w.cmd("thread", "open Papers", w.main)
    assert w.states()["Papers"] != "done" and not w.ss.get(sid).get("archived")


# ----------------------------------------------------------------------------------------------- the main chat decides
def test_the_main_chat_proposes_threads_and_start_starts_them(w):
    boss = converted(w)
    tools, job = w.tools(boss)
    ctx = threads.for_request(w.app, job)
    assert "the project's main chat" in ctx and "wait for their tap" in ctx
    said = tools["start_threads"].run({"threads": [{"title": "A", "task": "Read A"}, {"title": "B", "task": "Read B"}]})
    assert "tap" in said and w.states() == {}
    card = w.buttons(boss)
    assert w.tap(card[1].replace(":no", ":go")).startswith("Started: A")
    assert set(w.states()) == {"A", "B"}
    assert "already" in w.tap(card[0])  # once
    assert "- " in threads.for_request(w.app, job) and " A: working" in threads.for_request(w.app, job)


def test_right_away_starts_them_but_a_big_batch_is_shown_first(w):
    boss = converted(w)
    acts.act(w.app, {"act": "set", "project": w.slug, "key": "ask_first", "on": False})
    tools, _ = w.tools(boss)
    assert tools["start_threads"].run({"threads": '[{"title": "A", "task": "Read A"}]'}).startswith("Started: A")
    many = [{"title": f"T{i}", "task": f"Read {i}"} for i in range(4)]
    assert "Proposed" in tools["start_threads"].run({"threads": many})
    assert "3 work at a time" in w.said(boss)[-1] and set(w.states()) == {"A"}


def test_it_reads_steers_and_ends_a_thread_with_its_tools(w):
    boss = converted(w)
    sid, _ = threads.start(w.app, w.slug, "Read the papers", "Papers")
    w.run()
    tools, _ = w.tools(boss)
    assert "All read." in tools["read_thread"].run({"thread": sid[:4]})
    assert "at work" in tools["tell_thread"].run({"thread": "papers", "text": "and the newest one"})
    w.run()
    assert tools["finish_thread"].run({"thread": "Papers"}) == "Marked done."
    assert "no such thread" in tools["read_thread"].run({"thread": "nope"})
    assert "start_threads" not in w.tools(sid)[0]  # a thread starts none


def test_starting_and_suggesting_have_their_switches(w):
    boss = converted(w)
    w.app.settings.set("threads.suggest", False)
    assert "start_threads" not in w.tools(boss, "read the papers")[0]
    assert "start_threads" in w.tools(boss, "read the papers in a thread")[0]
    w.app.settings.set("threads.start", False)
    tools, job = w.tools(boss, "read the papers in a thread")
    assert "start_threads" not in tools and "Don't start threads" in threads.for_request(w.app, job)


def test_a_plain_chat_is_told_nothing_of_threads(w):
    converted(w)
    w.ss.new(S2, "Elsewhere")
    tools, job = w.tools(S2)
    assert not {"start_threads", "tell_thread"} & set(tools) and threads.for_request(w.app, job) == ""


# ------------------------------------------------------------------------------------------------- the project's files
def test_a_thread_that_changes_files_works_in_a_copy_and_proposes(w, tmp_path):
    from kurooto.core import proposals

    folder = tmp_path / "glacier"
    folder.mkdir()
    (folder / "main.tex").write_text("old\n", encoding="utf-8")
    w.app.settings.set("projects.folders", {"Glacier Flow": str(folder)})
    boss = converted(w)
    sid, _ = threads.start(w.app, w.slug, "Fix the title", "Title", files=True)
    assert any("may not work on Glacier Flow's files" in t for t in w.said(sid))  # not until you let it
    w.run()
    w.app.settings.set("projects.help", ["Glacier Flow"])

    def write(task):
        from kurooto.core import scratch

        sc = next(s for s in scratch.every(w.app) if not s.lazy)
        (sc.work / "main.tex").write_text("new\n", encoding="utf-8")
        return "A better title\nChanged one line."

    w.ai.says = write
    sid, _ = threads.start(w.app, w.slug, "Fix the title again", "Title two", files=True)
    w.run()
    p = proposals.waiting(w.app)
    assert len(p) == 1 and (folder / "main.tex").read_text(encoding="utf-8") == "old\n"
    assert w.states()["Title two"] == "waiting" and "needs you: a change to look at: " in w.said(boss)[-1]
    assert any("A better title" in t for t in w.said(sid))
    assert proposals.discard(w.app, p[0]["id"]) and w.states()["Title two"] != "waiting"  # dealt with


# ------------------------------------------------------------------------------------------------------------- limits
def test_the_days_limits_hold_and_are_said(w):
    boss = converted(w)
    w.app.settings.set("threads.a_day", 1)
    threads.start(w.app, w.slug, "Read one", "One")
    assert "over the 1 threads a day" in threads.start(w.app, w.slug, "Read two", "Two")[1]
    assert "over 1 threads a day" in w.tools(boss)[0]["start_threads"].run(
        {"threads": [{"title": "x", "task": "Read"}]}
    )
    w.app.settings.set("threads.ai_a_day", 1)
    sid = next(iter(crew.sessions(w.app, w.slug)))
    w.run()
    assert "used its 1 AI requests" in threads.tell(w.app, w.slug, sid, "go on")


# ------------------------------------------------------------------------------------------------ commands and schedule
def test_the_thread_command_in_the_projects_chat_and_by_name(w):
    boss = converted(w)
    assert "Started a thread" in w.cmd("thread", "read the papers", boss)
    assert "Started a thread" in w.cmd("thread", "in glacier flow: check the units")
    assert len(w.states()) == 2
    text = w.cmd("thread", "", boss)
    text = getattr(text, "text", text)
    assert "Working" in text and "2 of 20 threads" in text
    m = Incoming("start a thread in glacier flow: compare the two fits", via="app", session="main")
    i = w.app.modules["threads"].intents()[0]
    assert "Started" in i.run(m, i.match(m.text)) and i.match("start a thread in nothing: do it") is None


def test_a_scheduled_thread_runs_again_in_the_same_chat_until_its_off(w):
    boss = converted(w)
    assert "Every day at 09:00" in w.cmd("thread", "every day 9:00 look for new papers", boss)
    r = crew.load(w.app, w.slug)["every"][0]
    assert w.app.scheduler.get(f"threads:every:{r['id']}")
    p = {"slug": w.slug, "id": r["id"]}
    assert threads.scheduled(w.app, p) == "ran"
    w.run()
    threads.scheduled(w.app, p)
    w.run()
    assert len(w.states()) == 1 and len(w.ai.tasks) == 2
    acts.act(w.app, {"act": "set", "project": w.slug, "key": "scheduled", "on": False})
    assert threads.scheduled(w.app, p) == "off"
    w.tap(f"pte:{r['id']}:x")
    assert not crew.load(w.app, w.slug)["every"] and not w.app.scheduler.get(f"threads:every:{r['id']}")


def test_a_chat_can_be_brought_in_as_a_copy(w):
    converted(w)
    w.ss.new(S2, "Old talk")
    w.write(S2, "hello")
    w.pc.say("something said", session=S2)
    sid, said = threads.bring_in(w.app, w.slug, S2)
    assert sid and "stays" in said and w.said(sid) == w.said(S2)
    assert not w.ss.get(S2).get("project") and "Old talk" in w.states()


# ------------------------------------------------------------------------------------------------------ the agent
def morning(monkeypatch, app, h=9):
    t = dt.datetime.now().astimezone().replace(hour=h, minute=0)
    monkeypatch.setattr(agent, "now", lambda: t)


def test_the_agent_is_silent_until_its_on_and_briefs_only_with_something_to_say(w, monkeypatch):
    boss = converted(w)
    told = []
    monkeypatch.setattr(agent, "raise_", lambda app, tid, text, u, s: told.append(text))
    morning(monkeypatch, w.app)
    w.ai.says = "Need: the dataset"
    threads.start(w.app, w.slug, "Fit it", "Fit")
    w.run()
    agent.tick(w.app)
    assert told == []
    assert "on" in pm.command(w.app, None, "agent Glacier Flow on")
    agent.tick(w.app)
    assert len(told) == 1 and "Fit needs you: the dataset" in told[0] and "This morning" in "".join(w.said(boss))
    agent.tick(w.app)
    assert len(told) == 1  # once a day


def test_it_picks_up_whats_open_once_and_only_when_something_changed(w, monkeypatch):
    boss = converted(w)
    acts.switch(w.app, w.slug, "agent", True)
    threads.start(w.app, w.slug, "Fit it", "Fit")
    w.run()
    n = len(w.ai.tasks)
    jid = agent.look(w.app, w.slug)
    assert "start_threads" in {t.name for t in T._tools_for(w.app, jid)}
    w.ai.says = "I asked Fit to go on."
    w.run()
    assert len(w.ai.tasks) == n + 1 and w.said(boss)[-1] == "I asked Fit to go on."
    crew.change(w.app, w.slug, lambda d: d["agent"].update(looked=time.time() + 5))
    assert agent.look(w.app, w.slug) == "nothing new"
    crew.change(w.app, w.slug, lambda d: d["agent"].update(looked=0))
    w.ai.says, before = "NOTHING", w.said(boss)
    agent.look(w.app, w.slug)
    w.run()
    assert w.said(boss) == before


def test_at_max_it_looks_after_the_project_through_the_day(w, monkeypatch):
    converted(w)
    acts.switch(w.app, w.slug, "agent", True)
    morning(monkeypatch, w.app, 16)  # long after the briefing
    looks = []
    monkeypatch.setattr(agent, "look", lambda app, slug: looks.append(slug))
    crew.change(w.app, w.slug, lambda d: d["agent"].update(looked=time.time() - 5 * 3600))
    agent.tick(w.app)
    assert looks == []  # once a day, in the morning
    w.app.settings.set("modules.enabled", [*w.app.settings.get("modules.enabled"), "mind", "alive"])
    w.app.settings.set("alive.level", "max")
    agent.tick(w.app)
    assert looks == [w.slug]
    crew.change(w.app, w.slug, lambda d: d["agent"].update(looked=time.time() - 3600))
    agent.tick(w.app)
    assert looks == [w.slug]


def test_a_thread_that_waits_too_long_is_brought_up_once(w, monkeypatch):
    converted(w)
    acts.switch(w.app, w.slug, "agent", True)
    told = []
    monkeypatch.setattr(agent, "raise_", lambda app, tid, text, u, s: told.append(text))
    w.ai.says = "Need: the dataset"
    sid, _ = threads.start(w.app, w.slug, "Fit it", "Fit")
    w.run()
    assert agent.remind(w.app) == 0
    with w.ss._lock():
        d = w.ss._load()
        d["sessions"][sid]["updated"] = int(time.time()) - 90000
        w.ss._save(d)
    assert agent.remind(w.app) == 1 and agent.remind(w.app) == 0
    assert "Fit in Glacier Flow still waits for you: the dataset" in told[0]


# ------------------------------------------------------------------------------------------ the Agent chat, voice
def test_the_agent_chat_works_across_projects(w):
    converted(w)
    boss = crew.load(w.app, ALL)["main"]
    assert w.ss.get(boss)["title"] == "Agent" and w.ss.get(boss)["pinned"]
    tools, job = w.tools(boss)
    assert "across all their projects" in threads.for_request(w.app, job)
    assert "Glacier Flow" in tools["list_projects"].run({})
    tools["start_threads"].run({"threads": [{"title": "A", "task": "Read A", "project": "glacier flow"},
                                            {"title": "B", "task": "Read B"}]})  # fmt: skip
    w.tap(w.buttons(boss)[0])
    assert w.states() == {"A": "working"} and [r["title"] for r in view.rows(w.app, ALL)] == ["B"]
    w.app.settings.set("threads.everything", False)
    assert crew.where(w.app, boss) is None


def test_by_voice_it_has_its_switch(w):
    converted(w)
    mod = w.app.modules["threads"]
    start = next(t for t in mod.call_tools() if t.name == "start_thread")
    assert "Started" in start.run({"project": "Glacier Flow", "task": "check the references"})
    w.app.settings.set("threads.voice", False)
    assert mod.call_tools() == []


# ---------------------------------------------------------------------------------------- the page and the phone
def test_the_page_and_the_phone_use_the_same_door(w):
    converted(w)
    code, out = Api(w.app).post("projects/threads", {"act": "start", "project": w.slug, "text": "Read the papers"})
    assert code == 200 and out["ok"] and out["session"] in crew.sessions(w.app, w.slug)
    asked = {"act": "stop", "project": w.slug, "thread": out["session"]}
    code, out, _ = send(w.env, op="project.threads", args=asked)
    assert code == 200 and "page" not in out and ("k1" in out or "s1" in out)  # the call line can't read it
    out = opened(w.env, out)
    assert out["ok"] and out["note"] == "Stopped."
    assert send(w.env, sealed=False, op="project.threads", args=asked)[0] == 403  # only the paired phone
    page = out["page"]
    assert [g["id"] for g in page["groups"]] == ["waiting", "working", "ready", "idle", "done"]
    assert {s["key"] for s in page["settings"]} == set(crew.OWN)
    assert not acts.act(w.app, {"act": "stop", "project": w.slug, "thread": S2})["ok"]
    assert not acts.act(w.app, {"act": "wipe", "project": w.slug})["ok"]


@pytest.mark.parametrize("key", [k for k in crew.OWN if k != "ask_first"])
def test_every_part_is_off_for_one_project_or_for_all(w, key):
    converted(w)
    acts.switch(w.app, w.slug, key, True)
    assert crew.opt(w.app, w.slug, key)
    w.app.settings.set(f"threads.{key}", False)
    assert not crew.opt(w.app, w.slug, key) and "off for every project" in acts.switch(w.app, w.slug, key, True)
    w.app.settings.set(f"threads.{key}", True)
    assert "off" in pm.command(w.app, None, f"threads Glacier Flow {key} off") and not crew.opt(w.app, w.slug, key)
    assert re.search(rf"- {key}: off", pm.command(w.app, None, "threads Glacier Flow"))


@pytest.mark.parametrize(
    ("said", "at"),
    [
        ("weekdays at 9: look for new papers", "9:00"),
        ("every monday 9:30 look for new papers", "9:30"),
        ("mon and thu at 6 pm, look for new papers", "18:00"),
        ("daily 07:15 look for new papers", "7:15"),
    ],
)
def test_a_schedule_is_read_as_people_write_it(w, said, at):
    converted(w)
    threads.every(w.app, w.slug, said)
    (r,) = crew.load(w.app, w.slug)["every"]
    assert r["what"] == "look for new papers" and at in f"{r['spec']} {r['label']}"


def test_a_schedule_that_cant_be_read_says_how(w):
    converted(w)
    with pytest.raises(ValueError, match="weekdays at 9"):
        threads.every(w.app, w.slug, "sometimes look for new papers")


def test_the_agent_chat_sees_and_acts_on_every_projects_threads(w):
    converted(w)
    sid, _ = threads.start(w.app, w.slug, "Read the papers", "Papers")
    w.run()
    w.app.settings.set("threads.everything", True)
    p = view.page(w.app, ALL)
    ready = next(g for g in p["groups"] if g["id"] == "ready")["threads"]
    assert [(t["title"], t["project"], t["slug"]) for t in ready] == [("Papers", "Glacier Flow", w.slug)]
    out = acts.act(w.app, {"act": "done", "project": w.slug, "thread": sid, "all": True})
    assert out["page"]["slug"] == ALL and out["page"]["groups"][-1]["threads"][0]["id"] == sid
    boss = threads.main(w.app, ALL)
    w.write(boss, "how do they stand?")
    w.run()
    assert "Papers: done" in w.ai.tasks[-1].context and "without looking for files" in w.ai.tasks[-1].context
