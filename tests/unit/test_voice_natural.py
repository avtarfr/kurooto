"""Talking to it naturally (0.16.8): whose talk it is comes from the voice, once you've spoken, however the talk was
opened; your own dropped words don't make it wary of you; voice.listen.own_voice. Fakes only."""

# ruff: noqa: F811 (the fixtures imported from the other voice tests are taken as arguments)

import time

import pytest

from kurooto.modules.voice.gate import Context, Gate, Heard
from tests.unit.test_voice import Judge, hear, vid, voice  # noqa: F401 (pytest fixtures)
from tests.unit.test_voice_face_gate import fv, look  # noqa: F401 (pytest fixtures)
from tests.unit.test_voice_look import looks, lv, opened  # noqa: F401 (pytest fixtures)

NO = '{"class": "chatter", "confidence": 0.9}'


@pytest.fixture
def me(vid, lv):
    """Voice ID and Face presence on; the local model turns everything down, so only the rules let a turn in."""
    lv.judge = Judge(NO)
    lv.app.settings.set("voice.listen.need_face", False)
    return lv


def said(v):
    return [t for t, _ in v.portal.send.got]


def ignored(v):
    return [m["why"] for m in v.app.live.got if m.get("kind") == "voice_ignored"]


@pytest.mark.parametrize("how", ["look", "tap", "name", "greeting"])
def test_you_go_on_talking_however_it_was_opened(me, how):
    if how == "look":
        looks(me, 1.2, 0.0)
        assert opened(me)
    elif how == "tap":
        me.portal.tapped()
    elif how == "greeting":
        me.portal.invite("Welcome back.", 20)
    hear(me, "Kurooto, what's due tomorrow?" if how == "name" else "what's due tomorrow?")
    assert me.portal.opener == "owner"  # known once you've spoken, not before
    hear(me, "the second one sounds easier to me", utt=2)
    hear(me, "right, that leaves the evening free", utt=3)
    assert len(said(me)) == 3 and me.portal.open


def test_someone_else_cant_go_on_with_your_talk(me):
    looks(me, 1.2, 0.0)
    assert opened(me)
    hear(me, "what's due tomorrow?")
    hear(me, "the second one sounds easier to me", who_voice=55, utt=2)
    assert len(said(me)) == 1


def test_your_own_dropped_words_dont_make_a_look_worth_less(me):
    hear(me, "that is a nice evening out there")
    assert not said(me) and me.portal._chatter_at and me.portal._others_at is None
    looks(me, 0.0, on=False)
    looks(me, 1.2, 0.0)
    assert opened(me)
    hear(me, "the lamp in the hall", utt=2)  # no question, no request: the look is enough
    assert said(me) == ["the lamp in the hall"]


def test_with_others_talking_a_look_still_needs_a_request():
    gate = Gate(["kurooto"], judge=lambda _p: NO)

    def why(**kw):
        ctx = Context(portal_open=True, looked=True, speaker="owner", careful=True, since_chatter_s=5.0, **kw)
        return gate.decide(Heard(speech=True, text="the lamp in the hall"), ctx).addressed

    assert why(own_chatter=True) and not why(own_chatter=False)


def away(v):
    """The camera looks, and nobody is facing it."""
    now = time.monotonic()
    for ago in (2.5, 1.0, 0.0):
        look(v.app, now - ago, 1, 0)


def test_your_voice_is_enough_with_the_switch(me):
    me.app.settings.set("voice.listen.need_face", True)
    me._face_sleep = lambda s: None
    me.portal.state = lambda *a, **k: None
    away(me)
    hear(me, "Kurooto, what's due tomorrow?")
    assert not said(me)  # as before: it wants a face
    me.app.settings.set("voice.listen.own_voice", True)
    away(me)
    hear(me, "Kurooto, what's due tomorrow?", utt=2)
    away(me)
    hear(me, "the second one sounds easier to me", utt=3)
    assert len(said(me)) == 2
    away(me)
    hear(me, "what's the weather like?", who_voice=55, utt=2)
    assert len(said(me)) == 2  # nobody else's


def test_with_someone_else_about_your_voice_alone_isnt_enough(me):
    from kurooto.modules.voice.gate import ADDRESSED, Decision
    from kurooto.modules.voice.speakerid import OWNER, Verdict

    me.app.settings.set("voice.listen.own_voice", True)
    call, who = Decision(ADDRESSED, 0.95, "its name", "exact", "first"), Verdict(OWNER, "", 0.8)
    assert me._voice_enough(call, who)
    assert not me._voice_enough(Decision(ADDRESSED, 0.95, "its name", "near", "first"), who)
    assert not me._voice_enough(Decision(ADDRESSED, 0.9, "the local model"), who)
    me.portal._others_at = me.portal.clock()
    assert not me._voice_enough(call, who)


def test_the_screen_is_told_why_you_were_ignored_without_your_words(me):
    me.app.live = type("L", (), {"got": [], "push": lambda s, m, only=None: s.got.append(m), "watched": lambda s: 1})()
    hear(me, "that is a nice evening out there")
    hear(me, "that is a nice evening out there", who_voice=55, utt=2)
    assert ignored(me) == ["not to it"]
    assert "evening" not in str(me.app.live.got)
