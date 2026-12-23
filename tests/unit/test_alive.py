"""Alive (kurooto/alive/): what happens is brought up the right way once, promises are done, one current thing, the
hello, its character, and its own thinking."""

from __future__ import annotations

import datetime as dt
import json
from types import SimpleNamespace as NS

import pytest

from kurooto.alive import character, current, follow, hello, loop, state, think
from kurooto.alive.loop import Thing
from kurooto.core.clock import now
from kurooto.core.jobs import Job
from kurooto.mind import feelings, promises
from kurooto.providers.base import Result, Verdict


@pytest.fixture
def at(env, monkeypatch):
    """Alive on, messages caught, and where you are set by hand: at["where"] = "out"."""
    env.on("mind", "alive")
    s = {"where": "on_phone", "said": [], "sent": [], "called": [], "voice": True}
    monkeypatch.setattr(state, "name", lambda app: s["where"])
    monkeypatch.setattr(env.app, "notify", lambda text, **kw: s["sent"].append((text, kw)))
    monkeypatch.setattr(loop, "_say", lambda app, text: s["voice"] and (s["said"].append(text) or True))
    monkeypatch.setattr(loop, "_call", lambda app, thing: s["called"].append(thing.text) or True)
    return s


BIG = dict(stake=0.9, urgency=0.9)


# ------------------------------------------------------------------------------------------------ bringing it up
def test_each_thing_is_raised_once_and_the_choice_is_written_down(env, at):
    at["where"] = "at_desk"
    assert loop.bring_up(env.app, Thing("x:1", "Something", **BIG)) == "say"
    assert loop.bring_up(env.app, Thing("x:1", "Something", **BIG)) == ""
    assert at["said"] == ["Something"] and not at["sent"]
    row = loop.log(env.app)[0]
    assert row["way"] == "say" and "at the desk" in row["why"]


def test_a_way_that_cannot_be_used_becomes_a_message(env, at):
    at.update(where="at_desk", voice=False)
    assert loop.bring_up(env.app, Thing("x:1", "Something", **BIG)) == "message"
    text, kw = at["sent"][0]
    assert text == "Something" and kw["why"] == "alive.event" and kw["bid"] == {"stake": 0.9, "urgency": 0.9}
    assert "it couldn't be" in loop.log(env.app)[0]["why"]


def test_kept_while_you_sleep_and_brought_up_when_you_are_up(env, at):
    at["where"] = "asleep"
    assert loop.bring_up(env.app, Thing("x:1", "Something", 0.8, 0.8)) == "save"
    assert loop.look_again(env.app) == 0 and [k["text"] for k in loop.kept(env.app)] == ["Something"]
    at["where"] = "on_phone"
    assert loop.look_again(env.app) == 1 and at["sent"][0][0] == "Something" and not loop.kept(env.app)


def test_kept_things_end_when_they_are_over(env, at):
    at["where"] = "asleep"
    past, soon = (now() - dt.timedelta(minutes=1)).isoformat(), (now() + dt.timedelta(hours=5)).isoformat()
    loop.bring_up(env.app, Thing("x:1", "Over", 0.8, 0.8, due=past))
    loop.bring_up(env.app, Thing("x:2", "Not over", 0.8, 0.8, due=soon))
    assert [k["text"] for k in loop.kept(env.app, take=True)] == ["Not over"]
    assert loop.kept(env.app) == []


def test_off_does_nothing(env, at):
    env.app.settings.set("alive.events", False)
    assert loop.bring_up(env.app, Thing("x:1", "Something", **BIG)) == "" and not at["sent"]


def test_a_deadline_its_source_moved_is_told_and_your_own_change_is_not(env, at):
    env.on("deadlines")
    m = env.app.modules["deadlines"]
    due = (now() + dt.timedelta(days=5)).replace(second=0)
    m.add("Problem set 3", due)
    i = next(iter(m.items()))
    loop._remember_dues(env.app)
    items = m.items()
    items[i]["due"] = (due - dt.timedelta(days=4)).isoformat()
    m.items = lambda: items
    assert loop.moved(env.app, i, "") == ""
    assert loop.moved(env.app, i, "classroom") in ("message", "call")
    text = (at["called"] + [t for t, _ in at["sent"]])[0]
    assert text.startswith("Problem set 3 moved forward: it's due") and "not" in text


def test_when_to_leave(env, at, monkeypatch):
    env.app.settings.set("modules.enabled", [*env.app.settings.get("modules.enabled"), "calendar"])
    t = dt.datetime.now().astimezone()
    e = {"title": "Dentist", "location": "Main Street 4", "start": "s", "all_day": False,
         "start_dt": t + dt.timedelta(minutes=28)}  # fmt: skip
    online = {**e, "title": "Call", "location": "https://meet.example.org/x", "start": "o"}
    monkeypatch.setattr(env.app.modules["calendar"], "events", lambda a, b: [online, e])
    assert loop.leave(env.app) == 0  # leave_min 0: never
    env.app.settings.set("alive.leave_min", 20)
    assert loop.leave(env.app) == 1 and at["called"][0].startswith("You need to leave in 8 minutes: Dentist at")
    at["where"] = "out"
    assert loop.leave(env.app) == 0  # on the way already


def test_a_deadline_that_no_longer_fits(env, at, monkeypatch):
    env.on("deadlines", "startby")
    due = now() + dt.timedelta(hours=30)
    row = {"id": "a", "title": "Report", "due": due, "kind": "assignment", "hours": 9.0, "free": 4.0, "short": 5.0}
    monkeypatch.setattr(env.app.modules["startby"], "plan", lambda t0=None: [row, {**row, "id": "b", "short": 0.0}])
    assert loop.wont_fit(env.app) == 1
    assert (at["called"] + [t for t, _ in at["sent"]])[0].startswith("Report won't fit any more: about 9 hours of work")


# --------------------------------------------------------------------------------------------- a failed request
def _job(app, **kw):
    jid = app.jobs.submit("look this up", title="Look this up", **kw)
    app.jobs._db.execute("update jobs set status='failed', seconds=20 where id=?", (jid,))
    return app.jobs.get(jid)


def test_a_failed_request_is_started_again_once(env, at):
    job = _job(env.app)
    bad = Result(Verdict.TIMEOUT)
    env.app.jobs._after(job, bad)
    assert env.app.jobs.get(job.id).status == "queued"
    assert len(at["sent"]) == 1 and "ran out of time, so I've started it again" in at["sent"][0][0]
    env.app.jobs._db.execute("update jobs set status='failed' where id=?", (job.id,))
    env.app.jobs._after(env.app.jobs.get(job.id), bad)
    assert env.app.jobs.get(job.id).status == "failed" and len(at["sent"]) == 2  # said as before


@pytest.mark.parametrize("case", ["used a tool", "limit", "off"])
def test_a_failed_request_that_may_not_run_twice(env, at, case):
    job = _job(env.app)
    verdict = Verdict.RATE_LIMITED if case == "limit" else Verdict.ERROR
    if case == "used a tool":
        env.app.jobs.steps[job.id] = [{"name": "add_reminder"}]
    if case == "off":
        env.app.settings.set("alive.restart", False)
    env.app.jobs._after(job, Result(verdict))
    assert env.app.jobs.get(job.id).status == "failed"


# ---------------------------------------------------------------------------------------------- follow-through
def test_a_promise_becomes_a_task_and_the_result_comes_back(env, at):
    promises.said(env.app, "Good question. I'll check the exam rules tomorrow at 9.", "answer")
    row = promises._state(env.app)["rows"][-1]
    key = f"alive:follow:{row['id']}"
    assert env.app.scheduler.get(key) is not None and follow.waiting(env.app) == [row["text"]]
    jid = follow.run(env.app, {"id": row["id"]})
    job = env.app.jobs.get(jid)
    assert job.quiet and job.background and "exam rules" in job.prompt and "Good question" in job.prompt
    follow.done(env.app, job, Result(Verdict.OK, "The exam rules allow one page of notes."), {"id": row["id"]})
    assert at["sent"][-1][0] == "The exam rules allow one page of notes."
    assert promises._state(env.app)["rows"][-1]["state"] == "kept" and not follow.waiting(env.app)


def test_a_promise_whose_work_failed_is_owned_up_to_once(env, at):
    promises.said(env.app, "I'll check the exam rules tomorrow at 9.", "answer")
    row = promises._state(env.app)["rows"][-1]
    jid = follow.run(env.app, {"id": row["id"]})
    p = {"id": row["id"], "promise": row["text"]}
    follow.done(env.app, env.app.jobs.get(jid), Result(Verdict.ERROR), p)
    assert len(at["sent"]) == 1 and at["sent"][0][0].startswith("I said I'd check the exam rules")
    promises.review(env.app)
    assert len(at["sent"]) == 1


def test_a_promise_to_remind_needs_no_task(env, at):
    promises.said(env.app, "I'll remind you tomorrow at 9.", "answer")
    assert not follow.waiting(env.app)


def test_nothing_to_do_is_silent(env, at):
    promises.said(env.app, "I'll look at it tomorrow at 9.", "answer")
    row = promises._state(env.app)["rows"][-1]
    jid = follow.run(env.app, {"id": row["id"]})
    follow.done(env.app, env.app.jobs.get(jid), Result(Verdict.OK, "NOTHING TO DO."), {"id": row["id"]})
    assert not at["sent"]


# ------------------------------------------------------------------------------------------------ current thing
def test_that_file_works_from_anywhere(env, at):
    current.note(env.app, "file", "notes.pdf", "/srv/notes.pdf", "app")
    said = current.line(env.app, "summarise that file")
    assert "/srv/notes.pdf" in said and "from the phone app" in said
    assert current.line(env.app, "what's the capital of France") == ""
    assert "notes.pdf" in env.app.modules["alive"].call_brief()["what you two were last on"]
    env.app.settings.set("alive.current", False)
    assert current.line(env.app, "summarise that file") == ""


def test_a_chat_turn_carries_what_was_kept_and_its_history_does_not(env, at):
    env.app.settings.set("brain.main", "agy")
    at["where"] = "asleep"
    loop.bring_up(env.app, Thing("x:1", "The report moved", 0.8, 0.8))
    chat = env.app.modules["chat"]
    msg = NS(text="how do I sort a list in Python", via="telegram", files=[])
    lines = chat._alive_lines(msg)
    assert len(lines) == 1 and "- The report moved" in lines[0] and not loop.kept(env.app)
    chat.record_turn("how do I sort a list\n\n" + lines[0], "Use sorted().")
    assert json.loads(chat.history_file.read_text())[-1]["user"] == "how do I sort a list"


# -------------------------------------------------------------------------------------------------------- hello
def test_the_hello_says_one_thing(env, at):
    t = now().replace(hour=9, minute=0)
    loop._change(env.app, lambda d: d.update(kept=[{**vars(Thing("x:1", "The report moved.", 0.8, 0.8)), "at": 9e9}]))
    env.app.settings.set("persona.call_me", "Sam")
    text, parts = hello.compose(env.app, t)
    assert text == "Morning, Sam. The report moved." and parts == ["kept"] and not loop.kept(env.app)
    hello.said(env.app, t)
    assert hello.compose(env.app, t) is None  # nothing that matters, and it isn't the first one today
    assert hello.compose(env.app, t, others=True) == ("Welcome back.", [])


def test_the_hello_picks_the_nearest_thing(env, at, monkeypatch):
    t = now().replace(hour=9, minute=0, second=0)
    items = [{"state": "next", "kind": "class", "what": "Linear Algebra", "at": "09:20"}]
    monkeypatch.setattr("kurooto.web.live.today_items", lambda app, sched=None: {"items": items})
    monkeypatch.setattr(hello, "_deadline", lambda app, t: (0.6, "Problem set 3 is due at 18:00 today."))
    assert hello.compose(env.app, t)[0].endswith("Linear Algebra is in 20 minutes.")
    items[0]["at"] = "14:00"
    assert hello.compose(env.app, t)[0].endswith("Problem set 3 is due at 18:00 today.")


def test_a_long_hello_ends_at_a_sentence():
    text = "One short sentence. " + "word " * 60 + "."
    assert hello._shorten(text, 200) == "One short sentence."
    assert len(hello._shorten("word " * 90, 200)) <= 200


# ---------------------------------------------------------------------------------------------------- character
def test_feelings_show_in_how_it_talks_and_send_no_message(env, at):
    from kurooto.providers.context import headless_context

    env.app.settings.set("persona.tone", "wry")
    env.app.settings.set("mind.feelings.express", True)
    said = headless_context(env.app)
    assert "not a help desk" in said and said.index("not a help desk") < said.index("wry")  # your card comes last
    assert "not a help desk" not in headless_context(env.app, lane="bg")
    assert feelings.say(env.app) is False and feelings.shown_not_said(env.app)
    env.app.settings.set("alive.character", False)
    assert character.prompt(env.app) == "" and not feelings.shown_not_said(env.app)


# ----------------------------------------------------------------------------------------------------- thinking
def _answer(app, payload, **got):
    think.answered(app, NS(id="j", title="t"), Result(Verdict.OK, json.dumps(got)), payload)


@pytest.fixture
def thinking(env, at, monkeypatch):
    env.app.settings.set("alive.think", True)
    env.app.settings.set("brain.main", "agy")
    for part in ("walk", "obsession", "argue", "bench", "bets", "looked"):  # its other pastimes: test_own_time.py
        env.app.settings.set(f"alive.{part}", False)
    out = []
    monkeypatch.setattr(think, "brains", lambda app: ["agy", "claude"])

    def submit(prompt, **kw):
        out.append((prompt, kw))
        return f"j{len(out)}"

    monkeypatch.setattr(env.app.jobs, "submit", submit)
    monkeypatch.setattr(env.app.power, "current", "normal")

    def tick():
        think._change(env.app, lambda d: d.update(last=0))
        return think.tick(env.app)

    return NS(app=env.app, out=out, tick=tick, at=at)


def test_a_thought_from_question_to_conclusion(thinking):
    a = thinking.app
    assert thinking.tick() == "ask" and thinking.tick() == ""  # one at a time
    assert thinking.out[0][1]["background"] and thinking.out[0][1]["quiet"]
    qs = [{"q": "Why do cicadas use prime cycles?", "from": "curiosity", "why": "odd"}, {"q": "How much money is it?"}]
    _answer(a, thinking.out[0][1]["then_payload"], questions=qs)
    assert [t["q"] for t in think.view(a)["open"]] == ["Why do cicadas use prime cycles?"]  # the money one is dropped
    assert thinking.tick() == "step"
    p = thinking.out[-1][1]["then_payload"]
    _answer(a, p, found="Predators.", new=True, done=True, conclusion="Prime cycles avoid predators.", today="")
    assert thinking.tick() == "check"
    prompt, kw = thinking.out[-1]
    assert "try to break it" in prompt and kw["brain"] == "claude" != p["brain"]  # another AI reads it
    _answer(a, kw["then_payload"], holds=True)
    v = think.view(a)
    assert not v["open"] and v["done"][0]["state"] == "settled" and not thinking.at["sent"]  # nothing for today: silent
    assert "avoid predators" in think.line(a, "what have you been thinking about?")
    assert think.line(a, "what are the exam rules") == "" and "avoid predators" in think.text(a)


def _fail(app, payload, verdict=Verdict.OK, text="Sorry, here is some prose."):
    think.answered(app, NS(id="j", title="t"), Result(verdict, text), payload)


def _open(a, q="Does the method converge?", **kw):
    think._change(a, lambda d: think._add(d, [{"q": q, "why": "it matters"}]))
    think._change(a, lambda d: d["open"][-1].update(**kw))
    return think.view(a)["open"][-1]["id"]


def test_two_steps_with_nothing_new_end_it(thinking):
    a, tid = thinking.app, _open(thinking.app)
    for _ in range(2):
        _answer(a, {"do": "step", "id": tid}, found="Same as before.", new=False, done=False)
    assert think.view(a)["done"][0]["state"] == "stopped"


def test_a_broken_conclusion_goes_on_once_then_stays_open(thinking):
    a = thinking.app
    tid = _open(a, conclusion="Yes.", today="Change it.", steps=[{"at": 0, "found": "f"}])
    _answer(a, {"do": "check", "id": tid}, holds=False, flaw="Not for stiff ones.")
    t = think.view(a)["open"][0]
    assert "conclusion" not in t and "Not for stiff ones." in t["steps"][-1]["found"]
    think._change(a, lambda d: d["open"][0].update(conclusion="Mostly."))
    _answer(a, {"do": "check", "id": tid}, holds=False, flaw="Still not.")
    assert think.view(a)["done"][0]["state"] == "open question" and not thinking.at["sent"]


def test_it_interrupts_only_when_today_changes(thinking):
    a = thinking.app
    tid = _open(a, conclusion="Yes.", today="Lower the step size today.", steps=[{"at": 0, "found": "f"}])
    _answer(a, {"do": "check", "id": tid}, holds=True)
    assert "Lower the step size" in thinking.at["sent"][0][0]


def test_what_keeps_it_from_thinking(thinking, monkeypatch):
    a = thinking.app
    monkeypatch.setattr(a.jobs, "active", lambda: [NS(lane="you")])
    assert thinking.tick() == "" and "yours goes first" in think.busy(a)
    monkeypatch.setattr(a.jobs, "active", lambda: [])
    monkeypatch.setattr(a.power, "current", "saver")
    assert thinking.tick() == ""
    monkeypatch.setattr(a.power, "current", "normal")
    a.settings.set("alive.think", False)
    assert thinking.tick() == "" and not thinking.out


def test_an_answer_that_cannot_be_read_goes_to_the_back_and_waits_longer(thinking):
    """(0.14.1) It used to ask the same question again every slot, forever."""
    a = thinking.app
    first, second = _open(a, "One?"), _open(a, "Two?")
    think._change(a, lambda d: d.update(asked=10**11, own=True))
    assert thinking.tick() == "step" and thinking.out[-1][1]["then_payload"]["id"] == first
    _fail(a, thinking.out[-1][1]["then_payload"])
    think._change(a, lambda d: d.update(last=think.time.time() - 25 * 60))
    assert think.tick(a) == "" and "waiting a while" in think.busy(a)  # 40 minutes now, not 20
    assert thinking.tick() == "step" and thinking.out[-1][1]["then_payload"]["id"] == second
    _answer(a, thinking.out[-1][1]["then_payload"], found="Something.", new=True)
    assert "fails" not in think._load(a)  # an answer ends the wait


def test_a_question_that_never_gets_a_usable_answer_ends_but_a_limit_is_not_its_fault(thinking):
    a, tid = thinking.app, _open(thinking.app)
    for _ in range(6):
        _fail(a, {"do": "step", "id": tid}, Verdict.RATE_LIMITED, "")
    assert think.view(a)["open"][0]["id"] == tid
    for _ in range(think.MISS_MAX):
        _fail(a, {"do": "step", "id": tid})
    assert not think.view(a)["open"] and think.view(a)["done"][0]["state"] == "stopped"


def test_a_check_that_fails_no_longer_blocks_the_rest(thinking):
    a = thinking.app
    done = _open(a, "One?", conclusion="Yes.", brain="agy", steps=[{"at": 0, "found": "f"}])
    other = _open(a, "Two?")
    think._change(a, lambda d: d.update(asked=10**11, own=True))
    assert thinking.tick() == "check" and thinking.out[-1][1]["brain"] == "claude"
    _fail(a, thinking.out[-1][1]["then_payload"], Verdict.TIMEOUT, "")
    assert thinking.tick() == "step" and thinking.out[-1][1]["then_payload"]["id"] == other
    _answer(a, thinking.out[-1][1]["then_payload"], found="x", new=True)
    assert thinking.tick() == "check" and "brain" not in thinking.out[-1][1]  # any AI that answers may do it
    _fail(a, thinking.out[-1][1]["then_payload"])
    _fail(a, {"do": "check", "id": done})
    t = think.view(a)["done"][0]
    assert t["state"] == "open question" and "managed to check" in t["flaw"]


def test_a_step_whose_answer_never_came_does_not_keep_its_turn(thinking):
    a = thinking.app
    first, second = _open(a, "One?"), _open(a, "Two?")
    think._change(a, lambda d: d.update(asked=10**11, own=True, busy={"job": "x", "at": 1, "id": first}))
    assert thinking.tick() == "step" and thinking.out[-1][1]["then_payload"]["id"] == second


def test_its_questions_are_its_own(thinking, monkeypatch):
    """(0.14.1) The world first; one at most around your work; never what's due or what went wrong here."""
    from kurooto.core import projectspace

    a = thinking.app
    monkeypatch.setattr(projectspace, "projects", lambda app: {"a": {"title": "Ring model"}})
    a.events.emit("deadline_moved", id="d")
    assert thinking.tick() == "ask"
    prompt, kw = thinking.out[-1]
    assert "Ring model" in prompt and "At most one of them may be around their work" in prompt
    assert "deadline's date" not in prompt and "due soon" not in prompt
    assert sum(s in prompt for s in think.SPARKS) >= 4  # dealt by code, so it doesn't always pick the same things
    qs = [{"q": f"Work {i}?", "from": "project"} for i in range(2)] + [{"q": "Who names winds?", "from": "curiosity"}]
    _answer(a, kw["then_payload"], questions=qs)
    assert [t["q"] for t in think.view(a)["open"]] == ["Work 0?", "Who names winds?"]
    think._change(a, lambda d: d.update(asked=0))
    assert thinking.tick() == "ask" and "Ring model" not in thinking.out[-1][0]  # it has one of those


def test_chores_picked_before_0_14_1_go_once(thinking):
    a = thinking.app
    base = {"why": "", "born": 0, "at": 0, "idle": 0, "broken": 0}
    rows = [
        {**base, "id": "a", "q": "Did the installer change?", "from": "project", "steps": []},
        {**base, "id": "b", "q": "Why did the date move?", "from": "surprise", "steps": []},
        {**base, "id": "c", "q": "Begun?", "from": "project", "steps": [{"at": 1, "found": "f"}]},
    ]
    think._change(a, lambda d: d.update(open=rows))
    assert thinking.tick() == "ask" and [t["id"] for t in think.view(a)["open"]] == ["c"]


# ----------------------------------------------------------------------------------------- on its mind (0.14.1)
def _thought(a):
    tid = _open(a, "Why do bells go out of tune?")
    _answer(a, {"do": "step", "id": tid}, found="Metal is shaved off.", take="You can't put any back.", new=True)
    return tid


def test_its_thoughts_go_along_to_chats_and_calls(thinking):
    from kurooto.providers.context import headless_context

    a = thinking.app
    calls, mod = a.modules["calls"], a.modules["alive"]
    assert "On your mind" not in headless_context(a) and "Nothing yet" in think.told(a)
    _thought(a)
    assert "You can't put any back." in headless_context(a)
    assert "You can't put any back." not in headless_context(a, lane="bg")
    assert "You can't put any back." in calls.config_template()["systemInstruction"]  # there for the whole call
    tool = next(t for t in mod.call_tools() if t.name == "my_thoughts")
    assert tool.writes is False and tool.offline == "brief"
    assert "You can't put any back." in tool.run({})
    si = calls.config_template()["systemInstruction"]
    assert "my_thoughts" in si and "'how are you?' or 'why do you feel low?', call brain_feelings" in si
    a.settings.set("alive.think", False)
    assert think.on_mind(a)  # it did think it
    a.settings.set("alive.share", False)
    assert not think.on_mind(a) and "my_thoughts" not in [t.name for t in mod.call_tools()]
    assert "On your mind" not in headless_context(a)
    assert (
        "'what are you thinking?' or 'why do you feel low?', call brain" in calls.config_template()["systemInstruction"]
    )


def test_a_call_knows_who_it_is_before_anything_else(env, at):
    a = env.app
    a.settings.set("you.name", "Sam")
    a.settings.set("persona.tone", "dry")
    lines = a.modules["calls"].config_template()["systemInstruction"].split("\n")
    assert lines[0].endswith("on a live voice call.") and "Calm, dry, and warm" in lines[1]
    text = "\n".join(lines)
    assert "Sam's days" in text and "personal assistant" not in lines[0] and "- Tone: dry" in text
    assert "backstory or life of your own to claim" not in text and "Never claim a human past" in text
    a.settings.set("alive.character", False)
    text = a.modules["calls"].config_template()["systemInstruction"]
    assert "Sam's personal assistant, on a live voice call." in text and "Calm, dry" not in text
    assert "backstory or life of your own to claim" in text


@pytest.mark.parametrize("text", ["my salary", "their mood lately", "is Sam's diet ok", "the WhatsApp export", ""])
def test_private_things_never_go_in(text):
    assert not think.clean(text)


def test_private_titles_stay_out_of_what_it_starts_from(thinking, monkeypatch):
    from kurooto.core import projectspace

    rows = {"a": {"title": "Ring model"}, "b": {"title": "Salary tracker"}}
    monkeypatch.setattr(projectspace, "projects", lambda app: rows)
    assert "Ring model" in think.ground(thinking.app) and "Salary" not in think.ground(thinking.app)


# ------------------------------------------------------------------------------------------------- the feature
def test_your_courses_reach_its_walks_and_its_thinking(env, at, monkeypatch):
    """0.16.1: the list of courses was read as if it were a table by name, so both failed without a word."""
    from kurooto.alive import cards

    env.app.settings.set("subjects.list", [{"slug": "mt3104", "name": "MT3104 Ring Theory", "aliases": []}])
    env.on("subjects")
    assert "Ring Theory" in cards.topics(env.app)["words"]
    assert "Ring Theory" in think.ground(env.app)
    monkeypatch.setattr(cards, "_wiki_search", lambda w: [cards._card(w, "", f"https://en.wikipedia.org/{w}", "W")])
    monkeypatch.setattr(cards, "_hn", lambda w="": [])
    rows, near = cards._field(env.app)
    assert rows[0]["title"] == "Ring Theory" and near == "their field"


def test_the_level_the_page_and_the_commands(env, at):
    assert env.app.modules["alive"].page()["level"] == "normal"
    assert "MAX" in env.app.modules["alive"]._cmd(None, "max") and loop.level(env.app) == "max"
    assert set(env.app.modules["alive"].page()) >= {"state", "log", "kept", "promised", "thoughts"}
    m = env.app.modules["alive"].intents()[0]
    assert m.match("go to MAX") == {"to": "max"} and m.match("go to max volume") is None


def test_turning_it_off_takes_its_hooks_back(env):
    env.on("mind", "alive")
    n = len(promises.MADE)
    assert env.app.jobs.rescue is not None
    env.app.disable("alive")
    assert env.app.jobs.rescue is None and len(promises.MADE) == n - 1


def test_jobs_row_type_is_what_the_rescue_reads():
    assert {"seconds", "quiet", "title"} <= set(Job.__dataclass_fields__)
