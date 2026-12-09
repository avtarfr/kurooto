"""The dashboard's Chat page (0.8.14; web/chat_api.py, static/chat.js): the phone app's chat on this computer, without
a call line. The same chats and messages as the app with unread counts, a message written on the page handled exactly
as one typed in the app, buttons and Waiting for you answered the same way as a tap in the app (so they settle
everywhere), the {"t": "chat"} live messages, the read mark shared with the app, the switch (look.chat_page), and the
dashboard's key in front of all of it."""

from __future__ import annotations

import json
import shutil
import subprocess
from importlib import resources

import pytest

from kurooto.modules.base import Command
from kurooto.web.api import Api
from tests.unit.test_chat_sessions import S1, ops, send
from tests.unit.test_dashboard import call, web  # noqa: F401 (the server fixture)
from tests.unit.test_phone import phone  # noqa: F401 (the shared fixture)
from tests.unit.test_phone_chat import said


class Live:
    """The dashboard's stream (web/live.py), recording what it would send to open pages."""

    def __init__(self):
        self.sent: list[dict] = []

    def push(self, msg, only=None):
        self.sent.append(json.loads(json.dumps(msg, default=str)))

    def chat(self, kind: str | None = None) -> list[dict]:
        return [m for m in self.sent if m.get("t") == "chat" and (kind is None or m.get("kind") == kind)]


@pytest.fixture
def page(phone):  # noqa: F811
    """Phone calls paired, a fake feature that answers /ping with buttons, the dashboard's API and stream."""

    def ping(msg, arg):
        msg.reply("pong", buttons=[[("Again", "fq:p1:again"), ("Docs", {"url": "https://example.com/d"})]])

    phone.fake_mod.commands = lambda: [Command("ping", "answers pong", ping)]
    phone.api = Api(phone.app)
    phone.live = Live()
    phone.app.live = phone.live
    phone.pc = phone.calls.chat
    phone.n = 0
    return phone


def test_the_page_lists_the_apps_chats_and_threads_with_unread(page):
    app, api = page.app, page.api
    app.handle = lambda msg: msg.reply("hi there")
    assert send(page, text="hello", session=S1)[0] == 200  # typed in the app, in a chat of its own
    app.settings.set("notify.app_chat", True)
    app.notify("Your train leaves at 9.", kind="reminder")  # Kurooto's own message: in "main"
    code, out = api.get("chat")
    assert code == 200 and out["on"] and out["name"]
    rows = {r["id"]: r for r in out["sessions"]}
    assert list(rows) == ["main", S1] and rows["main"]["unread"] == 1 and rows[S1]["unread"] == 1
    assert out["switches"]["chat_sessions"] is True and out["waiting"] == [] and out["working"] == []
    code, th = api.get("chat/thread", {"session": S1})
    assert code == 200 and [(m["from"], m["text"]) for m in th["msgs"]] == [("you", "hello"), ("kurooto", "hi there")]
    assert not any(k.startswith("_") or k == "pushed" for m in th["msgs"] for k in m)  # buttons' data stays here
    assert api.get("chat/thread", {"session": "f" * 16})[0] == 404
    # read on the page: the computer's mark moves, and the phones hear it quietly (as the app's own read mark)
    last = th["msgs"][-1]["id"]
    code, r = api.post("chat/op", {"op": "read", "session": S1, "upto": last})
    assert code == 200 and r["ok"] and page.calls.sessions.get(S1)["read"] == last
    assert ops(page, "chat-sessions")[-1]["quiet"] is True
    assert {r["id"]: r for r in api.get("chat")[1]["sessions"]}[S1]["unread"] == 0
    # read in the app: the page's count follows
    newest = api.get("chat/thread", {"session": "main"})[1]["msgs"][-1]["id"]
    send(page, op="read", args={"session": "main", "upto": newest})
    assert api.get("chat")[1]["sessions"][0]["unread"] == 0


def test_writing_on_the_page_is_handled_as_in_the_app(page):
    app, api = page.app, page.api
    n_tg = len(page.fake.texts())
    code, out = api.post("chat/send", {"session": "main", "text": "/ping"})
    assert code == 200 and out["ok"] and [m["text"] for m in out["said"]] == ["pong"]
    assert [(m["from"], m["text"]) for m in said(page)] == [("you", "/ping"), ("kurooto", "pong")]  # phones see both
    assert len(page.fake.texts()) == n_tg  # nothing on Telegram
    # its context and its chat: handled as an app message, in the open chat
    got = []
    app.handle = lambda msg: got.append((msg.via, msg.session, msg.message_id)) or msg.reply("ok")
    send(page, op="session.new", args={"session": S1, "title": "Topology"})
    code, out = api.post("chat/send", {"session": S1, "text": "compactness?"})
    assert code == 200 and got[-1][:2] == ("app", S1) and got[-1][2] == "app:" + out["id"]
    assert out["said"][0]["session"] == S1
    # a reply to Kurooto's message reaches the feature that sent it, as in the app
    app.settings.set("notify.app_chat", True)
    del app.handle
    app.notify("Your train leaves at 9.", kind="reminder", map_kind="fakeq", map_ref="r7")
    rid = said(page)[-1]["id"]
    code, out = api.post("chat/send", {"session": "main", "text": "moved to 10", "reply": rid})
    assert code == 200 and page.fake_mod.got[-1] == ("reply", "r7", "moved to 10", "app")
    # refusals
    assert api.post("chat/send", {"session": "main", "text": "  "})[0] == 400
    assert api.post("chat/send", {"session": "e" * 16, "text": "hi"})[0] == 404  # a chat that isn't there
    assert api.post("chat/op", {"op": "settings.set", "key": "x"})[0] == 400  # the being's requests are the phone's


def test_a_button_on_the_page_is_a_tap_in_the_app(page):
    api = page.api
    pong = api.post("chat/send", {"session": "main", "text": "/ping"})[1]["said"][0]
    code, out = api.post("chat/button", {"msg": pong["id"], "n": 0})
    assert code == 200 and out["note"] == "Did again." and page.fake_mod.got[-1] == ("button", "p1", "again")
    assert said(page)[-1]["text"] == "Did again."
    assert api.post("chat/button", {"msg": pong["id"], "n": 1})[0] == 400  # a link isn't pressed here
    assert api.post("chat/button", {"msg": "f" * 16, "n": 0})[0] == 400


def test_waiting_for_you_answered_on_the_page_settles_everywhere(page):
    app, api = page.app, page.api
    qid = app.ask.ask("Which topic first?", choices=["Bayes", "Markov"])
    waiting = api.get("chat")[1]["waiting"]
    assert len(waiting) == 1 and waiting[0]["qid"] == qid and waiting[0]["choices"] == ["Bayes", "Markov"]
    assert page.live.chat("waiting")  # the open page hears it came
    code, out = api.post("chat/answer", {"item": waiting[0]["id"], "answer": "Bayes"})
    assert code == 200 and out["ok"]
    q = app.ask.get(qid)
    assert q["status"] == "answered" and q["answer"] == "Bayes"
    assert ops(page, "notify-clear")  # off your phones too
    assert api.get("chat")[1]["waiting"] == []
    assert api.post("chat/answer", {"item": waiting[0]["id"], "answer": "Markov"})[0] == 410  # once
    assert api.post("chat/answer", {"item": "x"})[0] == 400
    # a message with buttons under Waiting for you: its button, as on the phone
    app.notify("How was the lecture?", kind="question", map_kind="fakeq", map_ref="r1",
               buttons=[[("Nothing", "fq:r1:none")]])  # fmt: skip
    it = api.get("chat")[1]["waiting"][0]
    assert api.post("chat/answer", {"item": it["id"], "button": 0})[1]["note"] == "Did none."
    assert page.fake_mod.got[-1] == ("button", "r1", "none") and api.get("chat")[1]["waiting"] == []


def test_new_messages_reach_the_open_page_live(page):
    app, api, live = page.app, page.api, page.live
    send(page, text="/ping")  # typed in the app
    msgs = [m["msg"] for m in live.chat("msg")]
    assert [(m["from"], m["text"]) for m in msgs] == [("you", "/ping"), ("kurooto", "pong")]
    assert all(not k.startswith("_") for m in msgs for k in m)
    send(page, op="session.new", args={"session": S1})
    assert live.chat("sessions")
    page.calls.chat.status(S1, "working", "j1")
    assert live.chat("status")[-1] == {"t": "chat", "kind": "status", "session": S1, "state": "working", "job": "j1"}
    pong = msgs[-1]
    send(page, op="msg.pin", args={"target": pong["id"], "on": True})
    assert live.chat("msg")[-1]["update"] is True and live.chat("msg")[-1]["msg"]["pinned"] is True
    # the switch: off, the page's routes refuse and nothing about the chat goes to open pages
    app.settings.set("look.chat_page", False)
    n = len(live.chat())
    send(page, text="/ping")
    assert len(live.chat()) == n
    code, out = api.get("chat")
    assert code == 403 and out["off"] and "look.chat_page" in out["note"]
    assert api.post("chat/send", {"session": "main", "text": "hi"})[0] == 403
    app.settings.set("look.chat_page", True)
    assert api.get("chat")[0] == 200


def test_without_phone_calls_the_page_says_where_the_chat_comes_from(env):
    api = Api(env.app)
    code, out = api.get("chat")
    assert code == 200 and out["on"] is False and "Phone calls" in out["note"]
    assert api.post("chat/send", {"text": "hi"})[1]["on"] is False


def test_the_page_is_behind_the_dashboards_key(web):  # noqa: F811
    app, srv = web
    assert call(srv, "/api/chat", token=False)[0] == 401
    assert call(srv, "/api/chat/send", {"text": "hi"}, token=False)[0] == 403
    code, out = call(srv, "/api/chat")
    assert code == 200 and out["on"] is False  # Phone calls is off here
    assert app.settings.get("look.chat_page") is True  # on by default


def test_the_dashboard_has_the_chat_page():
    static = resources.files("kurooto.web") / "static"
    js = (static / "home.js").read_text(encoding="utf-8")
    pkey = js.split("const PKEY = {")[1].split("}")[0]
    keys = [k.split(":")[1].strip().strip('"') for k in pkey.split(",")]
    assert '"h"' in pkey.split("chat:")[1].split(",")[0] and len(keys) == len(set(keys))  # Alt+H, no clash
    assert "chat:" in js.split("const DLABEL")[1].split("\n")[0] and "chat:" in js.split("const TABS")[1].split("\n")[0]
    assert 'm.t === "chat"' in js and "look.chat_page" in js and "/static/chat.js" in js
    assert "K" not in [k.upper() for k in keys] and "M" not in [k.upper() for k in keys]  # the talk box, Study mode
    chat = (static / "chat.js").read_text(encoding="utf-8")
    assert "window.CHATPAGE" in chat and '"chat/send"' in chat and '"chat/answer"' in chat
    node = shutil.which("node")
    if node:
        assert subprocess.run([node, "--check", str(static / "chat.js")], capture_output=True).returncode == 0


def test_the_chat_fills_the_page_with_the_box_at_its_foot():
    """0.8.17: the chat's list is class "log", and style.css's .log (a box of at most 180 px, for setup's logs) shrank
    it, with the box to write in right under it and the rest of the page empty. The chat's own rule undoes it."""
    static = resources.files("kurooto.web") / "static"
    style = (static / "style.css").read_text(encoding="utf-8")
    assert ".log { font: 12px/1.5 var(--mono); color: var(--dim); max-height: 180px;" in style
    chat = (static / "chat.js").read_text(encoding="utf-8")
    log = chat.split(".cp .log{", 1)[1].split("}", 1)[0]
    assert "flex:1" in log and "min-height:0" in log and "max-height:none" in log and "margin:0" in log
    th = chat.split(".cp .th{", 1)[1].split("}", 1)[0]
    assert "flex-direction:column" in th and "min-height:0" in th


# ------------------------------------------------------------------------------- formatted answers (0.10.0)
CHAT_MD = __import__("pathlib").Path(__file__).parent.parent / "js" / "chatmd.mjs"


def md(*texts):
    node = shutil.which("node")
    if not node:
        pytest.skip("no node here")
    r = subprocess.run([node, str(CHAT_MD)], input=json.dumps(list(texts)), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_answers_are_formatted_markdown_code_and_maths():
    head, lists, code, maths, money, table = md(
        "## Plan\nSome **bold**, *it* and `x<y`.",
        "- a\n  - nested\n1. one\n2. two",
        "```python\nprint('<hi>')\n```",
        "Euler $e^{i\\pi}+1=0$, $$\\int_0^1 x\\,dx$$, \\(a^2\\) and \\[b\\]",
        "It costs $5 and $6 in all",
        "| a | b |\n|---|---|\n| 1 | 2 |",
    )
    assert head == "<h2>Plan</h2><p>Some <b>bold</b>, <i>it</i> and <code>x&lt;y</code>.</p>"
    assert '<li class="i1">nested</li>' in lists and "<ol><li" in lists
    assert 'data-copy="1"' in code and "<span>python</span>" in code and "print(&#39;&lt;hi&gt;&#39;)" in code
    assert maths.count('class="katex"') == 4 and maths.count('class="kd"') == 2  # two inline, two on their own line
    assert money == "<p>It costs $5 and $6 in all</p>"  # prices aren't maths
    assert "<th>a</th>" in table and "<td>2</td>" in table


def test_formatting_never_lets_html_or_scripts_through():
    (out,) = md(
        "<img src=x onerror=alert(1)> [bad](javascript:alert(1)) > <script>x</script> [ok](https://example.org/a)"
    )
    assert "<img" not in out and "<script" not in out and "javascript:" not in out.replace("[bad](javascript:", "")
    assert '<a href="https://example.org/a" target="_blank" rel="noopener noreferrer">ok</a>' in out
    assert "&lt;img src=x onerror=alert(1)&gt;" in out


def test_the_formatting_has_a_switch(page):
    assert page.api.get("chat")[1]["markdown"] is True
    page.app.settings.set("dashboard.chat_markdown", False)
    assert page.api.get("chat")[1]["markdown"] is False


# ---------------------------------------------------------------------------- search, export, archive (0.10.0)
def test_search_finds_every_chats_messages_newest_first(page):
    app, api = page.app, page.api
    app.handle = lambda msg: msg.reply("Compact sets are closed and bounded in R^n.")
    send(page, op="session.new", args={"session": S1, "title": "Topology"})
    api.post("chat/send", {"session": S1, "text": "what is a compact set?"})
    api.post("chat/send", {"session": "main", "text": "Compact disc player?"})
    code, out = api.get("chat/search", {"q": "compact"})
    assert code == 200 and len(out["hits"]) == 4  # two asked, two answered
    assert out["hits"][0]["at"] >= out["hits"][-1]["at"]
    both = api.get("chat/search", {"q": "COMPACT closed"})[1]["hits"]  # every word, any case
    assert {h["session"] for h in both} == {S1, "main"} and all(h["from"] == "kurooto" for h in both)
    assert both[0]["title"] in ("Topology", app.name)
    assert api.get("chat/search", {"q": "  "})[1]["hits"] == []
    # a deleted message isn't searched
    mid = next(h["id"] for h in api.get("chat/search", {"q": "disc"})[1]["hits"])
    assert api.post("chat/op", {"op": "msg.delete", "target": mid})[0] == 200
    assert api.get("chat/search", {"q": "disc"})[1]["hits"] == []
    app.settings.set("dashboard.chat_search", False)
    assert api.get("chat/search", {"q": "compact"})[0] == 403
    assert api.get("chat")[1]["tools"]["search"] is False


def test_export_gives_a_chat_as_markdown(page):
    app, api = page.app, page.api
    app.handle = lambda msg: msg.reply("**Yes**: a compact metric space is complete.")
    send(page, op="session.new", args={"session": S1, "title": "Topology: week 3"})
    api.post("chat/send", {"session": S1, "text": "is it complete?"})
    code, out = api.get("chat/export", {"session": S1})
    assert code == 200 and out["name"] == "Topology-week-3.md"
    text = out["text"]
    assert text.startswith("# Topology: week 3\n") and "**You** · " in text and "is it complete?" in text
    assert "**Yes**: a compact metric space is complete." in text
    assert api.get("chat/export", {"session": "f" * 16})[0] == 404
    app.settings.set("dashboard.chat_export", False)
    assert api.get("chat/export", {"session": S1})[0] == 403


def test_archive_takes_a_chat_off_the_list_until_a_message_comes(page):
    app, api = page.app, page.api
    app.handle = lambda msg: msg.reply("ok")
    send(page, op="session.new", args={"session": S1, "title": "Old"})
    code, out = api.post("chat/op", {"op": "session.archive", "session": S1, "on": True})
    assert code == 200 and out["ok"] and next(r for r in out["sessions"] if r["id"] == S1)["archived"] is True
    assert (
        "stay in the list" in api.post("chat/op", {"op": "session.archive", "session": "main", "on": True})[1]["note"]
    )
    api.post("chat/send", {"session": S1, "text": "back again"})  # a new message brings it back
    assert next(r for r in api.get("chat")[1]["sessions"] if r["id"] == S1)["archived"] is False
    app.settings.set("dashboard.chat_archive", False)
    assert "off" in api.post("chat/op", {"op": "session.archive", "session": S1, "on": True})[1]["note"]


def test_again_asks_the_same_message_once_more_without_a_second_copy(page):
    app, api = page.app, page.api
    n = []
    app.handle = lambda msg: n.append((msg.text, msg.session)) or msg.reply(f"answer {len(n)}")
    send(page, op="session.new", args={"session": S1, "title": "Sums"})
    out = api.post("chat/send", {"session": S1, "text": "what is 2+2?"})[1]
    first = out["said"][0]
    assert first["re"] == out["id"] and api.get("chat")[1]["tools"]["again"] is True
    code, again = api.post("chat/op", {"op": "msg.again", "target": first["id"]})  # from Kurooto's answer
    assert code == 200 and again["ok"] and n[-1] == ("what is 2+2?", S1)
    thread = api.get("chat/thread", {"session": S1})[1]["msgs"]
    assert [m["text"] for m in thread if m["from"] == "you"] == ["what is 2+2?"]  # not a second copy
    assert [m["text"] for m in thread if m["from"] == "kurooto"] == ["answer 1", "answer 2"]
    assert api.post("chat/op", {"op": "msg.again", "target": out["id"]})[1]["ok"]  # from your own message too
    assert api.post("chat/op", {"op": "msg.again", "target": "0" * 16})[0] == 404
    app.settings.set("dashboard.chat_again", False)
    assert api.post("chat/op", {"op": "msg.again", "target": out["id"]})[0] == 403


def test_the_answer_streams_to_the_page_as_its_written(page):
    from kurooto.core import jobs as jobs_mod

    app, api = page.app, page.api

    def handle(msg):  # what Chat.ask does: queue the request inside the page's turn options, then the brain streams
        opts = getattr(jobs_mod._TURN, "opts", None) or {}
        opts["on_text"]("0:k", "Compact means")
        opts["on_text"]("0:k", "Compact means every open cover")  # too soon after the last: not sent
        msg.reply("Compact means every open cover has a finite subcover.")

    app.handle = handle
    api.post("chat/send", {"session": "main", "text": "what is compact?"})
    streamed = [m for m in page.live.sent if m.get("kind") == "stream"]
    assert [m["text"] for m in streamed] == ["Compact means"] and streamed[0]["session"] == "main"
    app.settings.set("dashboard.chat_stream", False)
    page.live.sent.clear()
    app.handle = lambda msg: (getattr(jobs_mod._TURN, "opts", None) is None and msg.reply("plain")) or msg.reply("x")
    api.post("chat/send", {"session": "main", "text": "again?"})
    assert not [m for m in page.live.sent if m.get("kind") == "stream"]


def test_edit_then_ask_again_and_branch_a_chat_from_a_message(page):
    import json as json_

    app, api = page.app, page.api
    n = []
    app.handle = lambda msg: n.append(msg.text) or msg.reply(f"answer {len(n)}")
    send(page, op="session.new", args={"session": S1, "title": "Sums"})
    api.post("chat/op", {"op": "session.brain", "session": S1, "brain": "", "effort": "high"})
    one = api.post("chat/send", {"session": S1, "text": "what is 2+2?"})[1]
    two = api.post("chat/send", {"session": S1, "text": "and 3+3?"})[1]
    code, out = api.post("chat/op", {"op": "msg.edit", "target": one["id"], "text": "what is 2+5?", "again": True})
    assert code == 200 and out["op"] == "msg.again" and n[-1] == "what is 2+5?"
    thread = api.get("chat/thread", {"session": S1})[1]["msgs"]
    assert [m["text"] for m in thread if m["from"] == "you"] == ["what is 2+5?", "and 3+3?"]
    assert api.get("chat")[1]["tools"]["branch"] is True
    new = "b" * 16
    code, out = api.post("chat/op", {"op": "session.branch", "target": one["said"][0]["id"], "session": new})
    assert code == 200 and out["copied"] == 2  # your first message and its answer, not what came after
    branch = api.get("chat/thread", {"session": new})[1]["msgs"]
    assert [(m["from"], m["text"]) for m in branch] == [("you", "what is 2+5?"), ("kurooto", "answer 1")]
    assert branch[1]["re"] == branch[0]["id"] and branch[0]["id"] != one["id"]
    rows = {r["id"]: r for r in api.get("chat")[1]["sessions"]}
    assert rows[new]["title"] == "Sums (branch)" and rows[new]["effort"] == "high"
    hist = json_.loads(app.modules["chat"].session_file(new).read_text())
    assert [(h["user"], h["assistant"]) for h in hist] == [("what is 2+5?", "answer 1")]
    assert len(api.get("chat/thread", {"session": S1})[1]["msgs"]) == 5  # the original is untouched
    assert two["id"]
    app.settings.set("dashboard.chat_branch", False)
    assert api.post("chat/op", {"op": "session.branch", "target": one["id"], "session": "c" * 16})[0] == 403
    app.settings.set("dashboard.chat_again", False)
    assert api.post("chat/op", {"op": "msg.edit", "target": one["id"], "text": "x", "again": True})[0] == 403


def test_context_under_an_answer_finds_the_request_behind_it(page):
    app, api = page.app, page.api
    app.handle = lambda msg: msg.reply("Paris.")
    out = api.post("chat/send", {"session": "main", "text": "capital of France?"})[1]
    asked = []
    app.jobs.for_reply = lambda reply_to, at: asked.append(reply_to) or "j1"
    app.jobs.inspect = lambda jid: {"id": jid, "context": "ctx"}
    assert api.get("chat")[1]["tools"]["inspect"] is True
    code, got = api.get("chat/inspect", {"msg": out["said"][0]["id"]})
    assert code == 200 and got["id"] == "j1" and asked == ["app:" + out["id"]]
    assert api.get("chat/inspect", {"msg": out["id"]})[0] == 404  # your own message isn't an answer
    app.settings.set("jobs.inspect", False)
    assert api.get("chat/inspect", {"msg": out["said"][0]["id"]})[0] == 403


def test_compare_asks_two_ais_and_marks_their_answers(page, monkeypatch):
    from kurooto import providers
    from kurooto.core import jobs as jobs_mod

    app, api = page.app, page.api
    monkeypatch.setattr(providers, "choices", lambda app: {"claude": "Claude Code", "agy": "agy", "ollama": "Ollama"})
    seen = []

    def handle(msg):
        opts = getattr(jobs_mod._TURN, "opts", None) or {}
        seen.append(opts.get("brain"))
        msg.reply(f"from {opts.get('brain')}")

    out = api.post("chat/send", {"session": "main", "text": "prove it"})[1]
    app.handle = handle
    code, got = api.post("chat/op", {"op": "msg.compare", "target": out["id"], "brains": ["claude", "agy"]})
    assert code == 200 and seen == ["claude", "agy"] and got["brains"] == ["claude", "agy"]
    cmp = [m for m in api.get("chat/thread", {"session": "main"})[1]["msgs"] if m.get("cmp")]
    assert [(m["cmpb"], m["title"], m["text"]) for m in cmp] == [
        ("claude", "Claude Code", "from claude"),
        ("agy", "Antigravity (agy)", "from agy"),
    ] and all(m["cmp"] == out["id"] for m in cmp)
    assert api.post("chat/op", {"op": "msg.compare", "target": out["id"], "brains": ["claude"]})[0] == 400
    assert api.post("chat/op", {"op": "msg.compare", "target": out["id"], "brains": ["claude", "nope"]})[0] == 400
    app.settings.set("dashboard.chat_compare", False)
    assert api.post("chat/op", {"op": "msg.compare", "target": out["id"], "brains": ["claude", "agy"]})[0] == 403


def test_a_chat_carries_on_in_an_ai_programs_terminal(page, tmp_path):
    from kurooto.modules.terminals import HANDOFF, Terminals

    app, api = page.app, page.api
    app.handle = lambda msg: msg.reply("A group is a set with an associative operation.")
    api.post("chat/send", {"session": "main", "text": "what is a group?"})
    terms = Terminals(app)
    terms._profiles = {
        "agent": {"title": "Antigravity (agy)", "argv": ["agy"], "cwd": "/w", "env": {}, "key": "agy"},
        "agent-claude": {"title": "Claude Code", "argv": ["claude"], "cwd": "/w", "env": {}, "key": "claude"},
    }
    app.modules["terminals"] = terms
    assert api.post("chat/handoff", {"session": "main"})[0] == 400  # Terminals is off
    app.settings.set("modules.enabled", [*(app.settings.get("modules.enabled") or []), "terminals"])
    assert api.get("chat")[1]["tools"]["handoff"] is True
    code, out = api.post("chat/handoff", {"session": "main"})
    assert code == 200 and out["term"] == HANDOFF and out["program"] == "agy"
    f = app.paths.state / "handoff" / "main.md"
    assert "what is a group?" in f.read_text() and "associative operation" in f.read_text()
    prof = terms.profiles()[HANDOFF]
    assert prof["argv"][:3] == ["agy", "--add-dir", str(f.parent)] and prof["argv"][3] == "-i"
    assert str(f) in prof["argv"][4] and "Carry on" in prof["argv"][4]
    app.settings.set("brain.main", "claude")  # your AI is Claude Code: its terminal, the prompt as its argument
    out = api.post("chat/handoff", {"session": "main"})[1]
    argv = terms.profiles()[HANDOFF]["argv"]
    assert out["program"] == "claude" and argv[:3] == ["claude", "--add-dir", str(f.parent)] and "-i" not in argv
    assert str(f) in argv[3] and len(argv) == 4
    app.settings.set("dashboard.chat_handoff", False)
    assert api.post("chat/handoff", {"session": "main"})[0] == 403


def test_an_artifact_is_kept_in_your_files_or_made_into_a_pdf(page, monkeypatch):
    from kurooto.core import layout, opener
    from kurooto.modules import skills

    app, api = page.app, page.api
    code, out = api.post("chat/artifact", {"action": "save", "lang": "python", "code": "print(42)\n"})
    assert code == 200 and out["ok"]
    saved = list(layout.file_dir(app, "inbox").glob("artifact-*.py"))
    assert len(saved) == 1 and saved[0].read_text() == "print(42)\n"
    compiled, opened = [], []

    def fake_compile(app_, tex, timeout=900):
        compiled.append(tex.read_text())
        tex.with_suffix(".pdf").write_bytes(b"%PDF-1.4 fake")
        return True, ""

    monkeypatch.setattr(skills, "compile_tex", fake_compile)
    monkeypatch.setattr(opener, "open_default", lambda p: opened.append(p) or True)
    code, out = api.post("chat/artifact", {"action": "pdf", "lang": "latex", "code": r"$e^{i\pi}+1=0$"})
    assert code == 200 and out["note"].startswith("PDF made")
    assert compiled[0].startswith("\\documentclass{article}") and r"$e^{i\pi}+1=0$" in compiled[0]  # framed
    assert opened and opened[0].suffix == ".pdf" and opened[0].exists()
    whole = "\\documentclass{article}\\begin{document}x\\end{document}"
    api.post("chat/artifact", {"action": "pdf", "lang": "tex", "code": whole})
    assert compiled[-1] == whole  # a whole document is compiled as it is
    assert api.post("chat/artifact", {"action": "pdf", "lang": "python", "code": "x"})[0] == 400
    monkeypatch.setattr(skills, "compile_tex", lambda a, t, timeout=900: (False, "! Undefined control sequence"))
    code, out = api.post("chat/artifact", {"action": "pdf", "lang": "latex", "code": r"\oops"})
    assert code == 400 and "Undefined control sequence" in out["note"]
    app.settings.set("dashboard.chat_artifacts", False)
    assert api.post("chat/artifact", {"action": "save", "lang": "python", "code": "x"})[0] == 403


def test_a_chat_is_kept_in_your_files_without_overwriting(page):
    from kurooto.core import layout

    app, api = page.app, page.api
    app.handle = lambda msg: msg.reply("Paris.")
    api.post("chat/send", {"session": "main", "text": "capital of France?"})
    for _ in range(2):
        code, out = api.post("chat/keep", {"session": "main"})
        assert code == 200 and out["note"].startswith("Kept:")
    kept = sorted(layout.file_dir(app, "inbox").glob("*.md"))
    assert len(kept) == 2 and all("capital of France?" in f.read_text() for f in kept)
    app.settings.set("dashboard.chat_export", False)
    assert api.post("chat/keep", {"session": "main"})[0] == 403
