import asyncio
import os

import pytest

from kurooto.app import App
from tests.fakes.openai import FakeOpenAI
from tests.fakes.telegram import FakeTelegram


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("KUROOTO_HOME", str(tmp_path))
    tg_fake, ai = FakeTelegram(), FakeOpenAI()
    app = App()
    app.settings.set("telegram.api_base", tg_fake.base)
    tg = app.modules["telegram"]
    link = tg.pair_start(tg_fake.token)
    tg_fake.message(f"/start {link['code']}")
    tg.pair_poll(wait=0)
    app.enable("telegram")
    app.secrets.set("custom.api_key", ai.key)
    app.settings.set("brain.base_urls", {"custom": ai.base})
    app.settings.set("brain.models", {"custom": {"low": "fast", "medium": "smart", "high": "smart"}})
    app.settings.set("brain.main", "custom")
    yield app, tg, tg_fake, ai
    tg_fake.close()
    ai.close()
    app.close()


def test_chat_needs_a_brain(tmp_path, monkeypatch):
    monkeypatch.setenv("KUROOTO_HOME", str(tmp_path))
    app = App()
    try:
        assert app.enable("chat") == (False, "pick an AI model first")
    finally:
        app.close()


def test_question_to_answer_on_telegram(env):
    app, tg, fake, ai = env
    assert app.enable("chat") == (True, "Chat with your AI is on")
    tg._update(tg.api(), {"update_id": 50, "message": fake.message("what's the capital of France?")}, {7})
    assert fake.texts()[-1] == "On it."
    assert app.jobs.run_next() is not None
    answer = fake.texts()[-1]
    assert answer.startswith("[Another OpenAI-compatible service · medium] what's the capital") and answer.endswith(
        "Paris."
    )
    sent = [p for m, p in fake.sent if m == "sendMessage"][-1]
    assert sent["reply_parameters"]["message_id"]  # it answers the question it was asked
    assert "running unattended" in ai.requests[-1]["messages"][0]["content"]


def test_fallback_on_rate_limit_and_one_warning(env):
    app, tg, fake, ai = env
    fb = FakeOpenAI(key="sk-other")
    try:
        app.secrets.set("ollama.api_key", fb.key)
        app.settings.set("brain.base_urls", {"custom": ai.base, "ollama": fb.base})
        app.settings.set("brain.models", {"custom": {"medium": "smart"}, "ollama": {"medium": "qwen3:4b"}})
        app.settings.set("brain.fallback", "ollama")
        ai.mode, fb.answer = "429", "from the fallback"
        for _ in range(2):
            app.jobs.submit("hello")
            app.jobs.run_next()
        texts = fake.texts()
        assert sum("usage limit" in t for t in texts) == 1  # told once, not every time
        assert texts[-1].endswith("from the fallback") and "Ollama on this computer" in texts[-1]
    finally:
        fb.close()


def test_failures_are_explained_not_dumped(env):
    app, tg, fake, ai = env
    ai.mode = "401"
    app.jobs.submit("hello")
    app.jobs.run_next()
    texts = fake.texts()
    assert any("isn't signed in any more" in t for t in texts)
    assert "invalid api key" not in " ".join(texts)
    job = app.jobs.recent(1)[0]
    assert job.status == "failed" and job.verdict == "auth"


def test_long_answers_come_as_a_document(env):
    app, tg, fake, ai = env
    ai.answer = "word " * 3000
    app.jobs.submit("write a lot", effort="high")
    app.jobs.run_next()
    assert any(m == "sendDocument" for m, p in fake.sent)
    assert "[…the full answer is attached]" in fake.texts()[-1]


def test_interrupted_jobs_run_again_after_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("KUROOTO_HOME", str(tmp_path))
    app = App()
    jid = app.jobs.submit("x")
    assert app.jobs._claim() == jid  # it was running when the computer shut down
    app.jobs._db.execute("update jobs set runner=? where id=?", (f"{os.getpid()}:1.00", jid))  # that process is gone
    app.close()
    app2 = App()
    try:
        assert app2.jobs.get(jid).status == "running"  # opening the queue changes nothing
        stop = asyncio.Event()
        stop.set()
        asyncio.run(app2.jobs.worker(stop))  # the daemon's worker starts: it runs again
        assert app2.jobs.get(jid).status == "queued"
    finally:
        app2.close()


def test_doctor_leaves_a_running_job_alone(tmp_path, monkeypatch, capsys):
    from kurooto import cli

    monkeypatch.setenv("KUROOTO_HOME", str(tmp_path))
    app = App()  # the daemon, in the middle of a request
    try:
        jid = app.jobs.submit("a long request")
        assert app.jobs._claim() == jid
        cli.doctor(as_json=True)  # builds its own App while the job runs
        other = App()
        assert other.jobs.recover() == 0  # even a second worker leaves a live runner's job alone
        other.close()
        assert app.jobs.get(jid).status == "running"
        app.jobs._db.execute("update jobs set runner=NULL where id=?", (jid,))  # from before runners were noted
        assert app.jobs.recover() == 1 and app.jobs.get(jid).status == "queued"
    finally:
        app.close()


def test_reads_from_other_threads_never_lose_a_job(tmp_path, monkeypatch):
    """The web page polls a job (`kurooto ask`) while the worker runs it, on one shared connection."""
    import threading

    from kurooto import providers
    from kurooto.providers.base import Result, Verdict

    class Quick:
        id, label, kind = "quick", "Quick", "api"

        def available(self):
            return True, ""

        def run(self, task):
            return Result(Verdict.OK, "done")

    monkeypatch.setenv("KUROOTO_HOME", str(tmp_path))
    monkeypatch.setattr(providers, "build", lambda a, w: Quick() if w == "quick" else None)
    app = App()
    try:
        app.settings.set("brain.main", "quick")
        ids = [app.jobs.submit(f"job {i}", quiet=True, effort="low") for i in range(40)]
        stop, missing = threading.Event(), []

        def poll():
            while not stop.is_set():
                for jid in ids:
                    if app.jobs.get(jid) is None:
                        missing.append(jid)
                app.jobs.recent(20)
                app.jobs.usage(7)

        threads = [threading.Thread(target=poll) for _ in range(4)]
        for t in threads:
            t.start()
        try:
            while app.jobs.run_next():
                pass
        finally:
            stop.set()
            for t in threads:
                t.join()
        assert missing == [] and all(app.jobs.get(j).status == "ok" for j in ids)
    finally:
        app.close()


def test_the_context_inspector_shows_what_a_request_was_sent(env):
    """(0.10.0, jobs.inspect) The exact context, its parts, tools and the AIs, kept in memory for the last SENT_KEEP
    requests, and found from the message it answered; the switch turns it off and keeps nothing."""
    from kurooto.core import jobs as jobs_mod
    from kurooto.web.api import Api

    app, tg, fake, ai = env
    app.enable("chat")
    tg._update(tg.api(), {"update_id": 60, "message": fake.message("what's the capital of France?")}, {7})
    jid = app.jobs.run_next()
    got = app.jobs.inspect(jid)
    assert got["kept"] and got["brain"] == "custom" and got["effort"] == "medium"
    assert "capital of France" in got["prompt"] and "running unattended" in got["context"]
    assert got["context"] == ai.requests[-1]["messages"][0]["content"]  # exactly what the AI got
    assert got["order"][0] == "custom" and got["tries"][0]["brain"] == "custom" and got["tools"]
    assert got["tokens_about"] == got["chars"] // 4 > 0
    job = app.jobs.get(jid)
    assert app.jobs.for_reply(job.reply_to, job.created + 5) == jid
    code, out = Api(app).get("jobs/inspect", {"id": jid})
    assert code == 200 and out["id"] == jid
    for i in range(jobs_mod.SENT_KEEP + 1):  # only the last SENT_KEEP are kept
        app.jobs._sent(f"x{i}", {})
    assert jid not in app.jobs.sent and app.jobs.inspect(jid)["kept"] is False
    app.settings.set("jobs.inspect", False)
    assert Api(app).get("jobs/inspect", {"id": jid})[0] == 403
    tg._update(tg.api(), {"update_id": 61, "message": fake.message("and of Spain?")}, {7})
    assert app.jobs.run_next() not in app.jobs.sent


def test_an_instruction_added_mid_run_rides_on_the_next_tool_result(env):
    """(0.10.0, jobs.nudge, jobs.live_steps) "Add to it" on the AI jobs page: kept for a running request and handed
    over once, with its next tool use's result; refused for one that isn't running; the steps show as they happen."""
    import threading

    from kurooto.core.tools import Tool, run_tool
    from kurooto.web.api import Api

    app = env[0]
    jid = app.jobs.submit("tidy my notes", title="tidy")
    ok, note = app.jobs.nudge(jid, "also fix the links")
    assert not ok and "isn't running" in note  # queued, not running
    with app.jobs._lock:
        app.jobs._db.execute("update jobs set status='running' where id=?", (jid,))
    app.jobs._stops[jid] = threading.Event()
    code, out = Api(app).post("jobs/nudge", {"id": jid, "text": "also fix the links"})
    assert code == 200 and out["ok"]
    tools = [Tool("look", "looks", lambda a: "looked")]
    first = run_tool(app, "look", {}, tools, job=jid)
    assert first.startswith("looked") and "also fix the links" in first
    assert run_tool(app, "look", {}, tools, job=jid) == "looked"  # handed over once
    steps = app.jobs.live_steps(jid)
    assert [s["name"] for s in steps] == ["look", "look"] and all(s["at"] > 0 for s in steps)  # (0.10.1) step times
    app.settings.set("jobs.live_steps", False)
    assert app.jobs.live_steps(jid) == []
    app.settings.set("jobs.nudge", False)
    assert Api(app).post("jobs/nudge", {"id": jid, "text": "x"})[0] == 400


def test_a_remembered_item_a_request_was_sent_can_be_forgotten_from_the_context_panel(env, monkeypatch):
    """(0.10.0, jobs.inspect) The recall block's rows are kept with what was sent; "forget" on one forgets that row
    (as /memory forget), and only for a row that request got."""
    from kurooto.core import assembler, ledger
    from kurooto.web.api import Api

    app = env[0]
    app.settings.set("memory.recall", True)
    rid = ledger.of(app).add("gist", "We agreed the baseline forcing is F=20.")
    row = ledger.of(app).get(rid)
    monkeypatch.setattr(assembler, "pick", lambda app_, text, **kw: [(f"- {row['text']}", row)])
    used: list = []
    block, n = assembler.build(app, "what forcing did we agree?", used)
    assert n == 1 and "F=20" in block and [r["id"] for r in used] == [rid]
    app.jobs._sent("j1", {"items": [{"id": rid, "kind": "gist", "text": row["text"]}]})
    api = Api(app)
    assert api.post("jobs/forget", {"id": "j1", "item": 999})[0] == 400  # not one it was sent
    code, out = api.post("jobs/forget", {"id": "j1", "item": rid})
    assert code == 200 and out["message"].startswith("Forgot it")
    assert ledger.of(app).get(rid) is None and app.jobs.sent["j1"]["items"] == []


def test_a_requested_model_reaches_the_ai_it_is_pinned_to(env):
    """(0.10.1) submit(model=) with a brain: that AI runs with that model instead of the effort's."""
    app, tg, fake, ai = env
    jid = app.jobs.submit("hello", brain="custom", model="special-1", effort="medium")
    app.jobs.run_next()
    assert ai.requests[-1]["model"] == "special-1" and app.jobs.get(jid).model == "special-1"
    app.jobs.submit("hello again", brain="custom", effort="medium")
    app.jobs.run_next()
    assert ai.requests[-1]["model"] == "smart"  # the effort's own


def test_agy_and_claude_code_take_a_tasks_model():
    from kurooto.providers.agy import Agy
    from kurooto.providers.base import Task
    from kurooto.providers.claude import ClaudeCode

    a = Agy(exe=["agy"])
    args = a._args("p", "medium", 5, "gemini-x")
    assert args[args.index("--model") + 1] == "gemini-x"
    assert a._args("p", "medium", 5)[a._args("p", "medium", 5).index("--model") + 1] == a.model("medium")
    c = ClaudeCode(models={"medium": "sonnet"})
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp:
        got = c.args(Task(prompt="p", effort="medium", model="opus"), Path(tmp))
        assert got[got.index("--model") + 1] == "opus"
        got = c.args(Task(prompt="p", effort="medium"), Path(tmp))
        assert got[got.index("--model") + 1] == "sonnet"


def test_run_next_moves_a_waiting_request_first(env):
    """(0.10.1) "run next" on the AI jobs page: that waiting request is claimed before older ones."""
    from kurooto.web.api import Api

    app = env[0]
    a = app.jobs.submit("first in", title="a")
    b = app.jobs.submit("second in", title="b")
    assert Api(app).post("jobs/first", {"id": b})[1]["ok"]
    assert app.jobs._claim("you") == b and app.jobs._claim("you") == a
    assert Api(app).post("jobs/first", {"id": a})[0] == 400  # running, not waiting


def test_a_lane_runs_as_many_as_jobs_parallel_and_an_ai_no_more_than_its_limit(env):
    """(0.10.1, jobs.parallel, jobs.per_brain) Two of your requests at once with parallel 2; one AI capped at 1."""
    app = env[0]
    jobs = app.jobs
    assert jobs.parallel("you") == 1 and not jobs._busy("you")
    app.settings.set("jobs.parallel", {"you": 2, "bg": 9})
    assert jobs.parallel("you") == 2 and jobs.parallel("bg") == 4  # at most PARALLEL_MAX
    ids = [jobs.submit(f"q{i}", brain="custom") for i in range(3)]
    jobs.run_next = None  # not used: _tick starts threads
    jobs._tick()
    running = [t for _, t in jobs._lanes["you"]]
    assert len(running) == 2  # the third waits
    for t in running:
        t.join(timeout=30)
    assert all(jobs.get(j).status in ("ok", "failed") for j in ids[:2]) and jobs.get(ids[2]).status == "queued"
    app.settings.set("jobs.per_brain", {"custom": 1})
    with jobs._lock:
        jobs._db.execute("update jobs set status='running', brain='custom' where id=?", (ids[0],))
        assert jobs._brains_full() == {"custom"}
    assert jobs._claim("you") is None  # custom is at its limit
    app.settings.set("jobs.per_brain", {})
    assert jobs._claim("you") == ids[2]


def test_usage_lists_an_ai_sitting_out_a_limit(env):
    """(0.10.1) GET usage carries the AIs skipped for a usage limit and until when, for the AI jobs page's meter."""
    import time as time_

    from kurooto import providers
    from kurooto.core.state import jsave
    from kurooto.web.api import Api

    app = env[0]
    until = time_.time() + 3600
    jsave(providers.fallback._file(app), {"custom": {"until": until, "src": "test", "hits": 1, "at": time_.time()}})
    code, out = Api(app).get("usage", {"days": "1"})
    assert code == 200 and [(x["id"], round(x["until"])) for x in out["limited"]] == [("custom", round(until))]
