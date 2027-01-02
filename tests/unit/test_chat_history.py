"""(0.16.11, dashboard.chat_history) Chat messages past the app's week (or its 100 a chat) are kept on this computer and
loaded a page at a time: modules/calls/older.py, PhoneChat.page, GET chat/thread, and the terminal's "earlier"."""

from __future__ import annotations

import time

from textual.containers import VerticalScroll

from kurooto.modules.calls.chat import KEEP, KEEP_S, PAGE
from kurooto.tui.app import Said
from tests.unit.test_chat_page import page  # noqa: F401 (the fixture)
from tests.unit.test_chat_sessions import S1
from tests.unit.test_phone import phone  # noqa: F401 (the shared fixture)
from tests.unit.test_tui import Fake, drive, settle

OLD = time.time() - KEEP_S - 1000


def put(page, n, sid="main", at=None, start=0, **more):  # noqa: F811
    """n messages from Kurooto in a chat, as say() keeps them."""
    for i in range(start, start + n):
        page.pc._add(
            {"id": f"{sid[:4]}{i:012d}", "from": "kurooto", "text": f"note {i}", "session": sid,
             "at": int(at + i if at else time.time()), **more}
        )  # fmt: skip


def thread(page, **q):  # noqa: F811
    code, out = page.api.get("chat/thread", {"session": "main", **q})
    assert code == 200
    return [m["text"] for m in out["msgs"]], out["more"], out["msgs"]


def test_a_message_past_its_week_is_moved_and_still_shown(page):  # noqa: F811
    put(page, 3, at=OLD)
    assert thread(page)[0] == ["note 0", "note 1", "note 2"]  # still in chat.json: shown all the same
    put(page, 1, start=3)  # the next save moves what has expired
    assert [m["text"] for m in page.pc._raw()] == ["note 3"]
    assert [m["text"] for m in page.pc.older.all()] == ["note 0", "note 1", "note 2"]
    texts, more, _ = thread(page)
    assert texts == ["note 0", "note 1", "note 2", "note 3"] and not more


def test_switched_off_the_chat_is_as_it_was(page):  # noqa: F811
    page.app.settings.set("dashboard.chat_history", False)
    put(page, 2, at=OLD)
    put(page, 1, start=2)
    assert thread(page)[:2] == (["note 2"], False) and page.pc.older.all() == []


def test_a_long_chat_loads_a_page_at_a_time(page):  # noqa: F811
    put(page, KEEP + 30, at=OLD)
    put(page, 1, start=KEEP + 30)
    texts, more, msgs = thread(page)
    assert len(texts) == PAGE and more and texts[-1] == f"note {KEEP + 30}"
    seen = list(texts)
    while more:
        texts, more, msgs = thread(page, before=msgs[0]["id"])
        seen = texts + seen
    assert seen == [f"note {i}" for i in range(KEEP + 31)]
    assert thread(page, before="f" * 16)[:2] == ([], False)
    found, more, _ = thread(page, around="main000000000020")
    assert found[0] == "note 10" and found[-1] == f"note {KEEP + 30}" and more


def test_search_export_and_delete_reach_the_older_ones(page):  # noqa: F811
    assert page.calls.sessions.new(S1, "Maths")[0]
    put(page, 2, sid=S1, at=OLD, buttons=[{"label": "Yes"}, {"label": "Docs", "url": "https://example.com"}],
        _data=["fq:p1:again", ""])  # fmt: skip
    put(page, 1, sid=S1, start=2)
    assert [h["snip"] for h in page.api.get("chat/search", {"q": "note 0"})[1]["hits"]] == ["note 0"]
    assert "note 0" in page.api.get("chat/export", {"session": S1})[1]["text"]
    old = page.pc.older.all()[0]
    assert "_data" not in old and [b["label"] for b in old["buttons"]] == ["Docs"]  # no dead buttons
    assert page.pc._button(old["id"], 0)[0] == 400
    code, out = page.api.post("chat/op", {"op": "msg.pin", "target": old["id"], "on": True})
    assert code == 200 and out["ok"] and page.pc.older.get(old["id"])["pinned"] is True
    assert page.calls.sessions.delete(S1)[0]
    assert page.pc.older.all() == [] and not [m for m in page.pc._raw() if m.get("session") == S1]


def test_a_branch_from_an_old_message_has_what_came_before(page):  # noqa: F811
    put(page, 3, at=OLD)
    put(page, 1, start=3)
    code, out = page.pc.branch("main000000000001", S1)
    assert code == 200 and out["copied"] == 2
    assert [m["text"] for m in page.pc.history(S1)] == ["note 0", "note 1"]


def test_a_disk_that_cannot_take_them_loses_nothing(page, monkeypatch):  # noqa: F811
    put(page, 2, at=OLD)

    def full(msgs):
        raise OSError("no space")

    monkeypatch.setattr(page.pc.older, "keep", full)
    put(page, 1, start=2)
    assert [m["text"] for m in page.pc._raw()] == ["note 1", "note 2"]  # note 0 was kept while the disk took it
    assert [m["text"] for m in page.pc.history("main")] == ["note 0", "note 1", "note 2"]


class Long(Fake):
    """A chat with a page still on the computer."""

    def ask(self, path, body=None, timeout=30):
        if body is None and path.startswith("chat/thread") and "session=main" in path:
            msgs = [{"id": f"m{i}", "from": "you", "text": f"{i}", "at": time.time(), "session": "main"}
                    for i in range(100)]  # fmt: skip
            return {"ok": True, "msgs": msgs[:50], "more": False} if "before=m50" in path else {
                "ok": True, "msgs": msgs[50:], "more": True}  # fmt: skip
        return super().ask(path, body, timeout)


def test_the_terminal_brings_earlier_messages_as_you_go_up():
    async def steps(app, p):
        assert len(app.query(Said)) == 40 and app.more
        await app.action_earlier()
        await settle(p)
        assert len(app.query(Said)) == 80 and [w.m["id"] for w in app.query(Said)][0] == "m20" and not app.more
        app.query_one("#log", VerticalScroll).scroll_home(animate=False)
        await settle(p)
        await p.pause(0.2)
        assert [w.m["id"] for w in app.query(Said)][0] == "m0" and len(app.query(Said)) == 100

    drive(steps, Long())
