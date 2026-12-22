"""0.15.0, always there: Live's connection opens while you speak and is kept after a talk, a slow local model never
holds the words up, an add-on's mute can't leave Voice deaf. Fakes only: no Google, microphone, camera or speaker."""

from __future__ import annotations

import os
import threading
import time

import pytest

from kurooto.core import nearby, overlay
from kurooto.core.state import jload, jsave
from kurooto.modules.voice import FLAPS, audio, fast
from kurooto.modules.voice import live as live_mod
from tests.unit.test_voice import voice  # noqa: F401 (pytest fixtures)
from tests.unit.test_voice_latency import SlowSetup, Stt, events, lv, lvx, say, use, wait_for  # noqa: F401
from tests.unit.test_voice_live import SOUND


@pytest.fixture
def ready(lvx, monkeypatch):  # noqa: F811
    lvx.app.settings.set("voice.listen.live_prewarm", True)
    lvx.app.settings.set("voice.live.resume", True)
    monkeypatch.setattr(lvx, "_look_why", lambda: "")
    return lvx


# ------------------------------------------------------------------------------------------- opened as you start
def test_live_opens_the_moment_you_start_to_speak(ready, monkeypatch):
    srv = use(ready, monkeypatch, SlowSetup(delay=0.2))
    ready._stretch_start()  # someone spoke, your face isn't there: nothing
    time.sleep(0.1)
    assert srv.setups == [] and ready.live._warming is None
    nearby.set_owner(ready.app, True, True, None)
    t = time.monotonic()
    ready._stretch_start()
    assert time.monotonic() - t < 0.1  # the listener's thread never waits for it
    assert wait_for(lambda: ready.live.sess is not None and ready.live.sess.warm)
    assert srv.turns == []  # open, and not a sound sent
    assert say(ready) == "It's due Friday." and len(srv.setups) == 1
    assert events(ready, "voice_timing")[-1]["live_warm"] == 1
    ready.app.settings.set("voice.listen.live_prewarm", False)
    ready.live.close()
    ready._stretch_start()
    time.sleep(0.1)
    assert len(srv.setups) == 1


def test_your_face_alone_opens_one_and_then_rests_when_you_say_nothing(ready, monkeypatch):
    srv = use(ready, monkeypatch, SlowSetup(delay=0.0))
    nearby.set_owner(ready.app, True, True, None)
    ready.look_tick()
    assert wait_for(lambda: ready.live.sess is not None and ready.live._warming is None)
    ready.live.sess.used_at -= live_mod.PREWARM_IDLE_S + 1
    ready.live.tick()
    assert ready.live.sess is None
    nearby.set_owner(ready.app, True, True, None)
    ready.look_tick()
    time.sleep(0.1)
    assert len(srv.setups) == 1  # looking at the screen isn't asking
    ready._stretch_start()  # speaking is
    assert wait_for(lambda: ready.live.sess is not None) and len(srv.setups) == 2


# ----------------------------------------------------------------------------------------- kept after a talk
def test_a_talk_s_session_is_kept_silent_for_the_next_one(ready, monkeypatch):
    srv = use(ready, monkeypatch, SlowSetup(delay=0.0))
    assert say(ready) == "It's due Friday."
    ready.portal.close("quiet")
    assert ready.live.sess is not None and ready.live.sess.warm and ready.live.sess.why == "kept"
    assert say(ready) == "It's due Friday."
    assert len(srv.setups) == 1 and len(srv.turns) == 2 and events(ready, "voice_timing")[-1]["live_warm"] == 1
    ready.portal.close("quiet")
    ready.live.sess.used_at -= live_mod.PREWARM_IDLE_S + 1
    ready.live.tick()
    assert ready.live.sess is None  # never past Google's own limit


@pytest.mark.parametrize("how", ["muted", "resume off", "desk call"])
def test_it_is_not_kept_when_muted_switched_off_or_a_desk_call(ready, monkeypatch, how):
    use(ready, monkeypatch, SlowSetup(delay=0.0))
    say(ready)
    if how == "muted":
        ready.mute(True, by="you")
    elif how == "resume off":
        ready.app.settings.set("voice.live.resume", False)
        ready.portal.close("quiet")
    else:
        ready.desk_calling = {"since": "", "reason": "the check-in", "script": "Ask how it went."}
        ready.portal.close("quiet")
    assert ready.live.sess is None


def test_a_desk_call_never_goes_on_a_session_without_its_steps(ready, monkeypatch):
    srv = use(ready, monkeypatch, SlowSetup(delay=0.0))
    say(ready)
    ready.portal.close("quiet")
    assert ready.live.sess.warm
    ready.desk_calling = {"since": "", "reason": "the check-in", "script": "Ask how it went."}
    say(ready)
    assert len(srv.setups) == 2 and "Ask how it went." in str(srv.setups[-1])


# ------------------------------------------------------------------------------------------- the words first
def test_a_slow_local_model_doesn_t_hold_the_words_up(ready, monkeypatch):
    go = threading.Event()
    stt = Stt()
    stt.said = "what is due this week?"
    monkeypatch.setattr(ready, "stt", lambda: stt)
    monkeypatch.setattr(ready, "_fast_pause", lambda job, pcm, text: go.wait(5))
    flags = b"\x01" * (len(SOUND) // 1024)
    ready.early.pause(SOUND, flags)
    t = time.monotonic()
    job = ready.early.peek(SOUND + bytes(2048), flags + bytes(2))
    assert job is not None and job["text"] == stt.said and not job["done"].is_set()
    assert ready.early.end_ms(len(SOUND)) == fast.Early.QUESTION_END_MS  # and a finished question ends sooner
    assert ready.early.take(SOUND + bytes(2048), flags + bytes(2)) == stt.said
    assert time.monotonic() - t < 1.0
    go.set()


# ------------------------------------------------------------------------------------------------ never deaf
def test_your_mute_is_kept_and_an_add_on_s_is_not(ready):
    ready.mute(True)  # an add-on: a call began
    assert ready.muted() and not (jload(ready.file, {}) or {}).get("muted")  # a restart starts listening again
    ready.mute(False)
    assert not ready.muted()
    ready.mute(True, by="you")
    ready.mute(True)
    ready.mute(False)  # the call ended: yours stays
    assert ready.muted() and jload(ready.file, {})["muted"]
    ready.mute(False, by="you")
    assert not ready.muted()


def test_something_that_keeps_muting_is_no_longer_listened_to(ready):
    for _ in range(FLAPS + 2):
        ready.mute(True)
        ready.mute(False)
    ready.mute(True)
    assert not ready.muted() and len(events(ready, "voice_mute_flapping")) == 1
    ready.mute(True, by="you")  # yours always counts
    assert ready.muted()


def test_an_old_mute_is_asked_about_once(ready, monkeypatch):
    said = []
    monkeypatch.setattr(ready.app, "notify", lambda text, **kw: said.append((text, kw.get("buttons"))) or "id")
    ready.app.settings.set("voice.listen.on", True)
    jsave(ready.file, {"muted": True})
    ready._old_mute()
    ready._old_mute()
    assert len(said) == 1 and ready.muted() and "vrd:0:unmute" in str(said[0][1])
    assert ready.callbacks()["vrd"]("0", "unmute") == "Unmuted." and not ready.muted()


def test_its_own_recorder_says_whose_it_is(monkeypatch):
    monkeypatch.setattr(audio.sys, "platform", "linux")
    monkeypatch.setattr(audio.shutil, "which", lambda n: "/usr/bin/" + n)
    a = audio.Mic(backend="pipewire").record_args()
    assert f'application.process.id = "{os.getpid()}"' in a[a.index("-P") + 1]


# ------------------------------------------------------------------------------------------- a slow classifier
def test_a_classifier_that_never_answers_in_time_stops_costing_every_message(env, monkeypatch):
    class Slow:
        id, classify_timeout, asked = "slow", 0.05, 0

        def classify_intent(self, text, offered):
            Slow.asked += 1
            time.sleep(0.3)

        def intents(self):
            return [type("I", (), {"name": "x", "questions": True, "description": "", "match": lambda s, t: None})()]

    m = Slow()
    for _ in range(overlay.CLASSIFY_FAILS + 3):
        assert overlay.classify(env.app, "hello", [m]) is None
    assert Slow.asked == overlay.CLASSIFY_FAILS
    env.app._classify_slow["slow"][1] = 0.0  # its rest is over: tried once, and it rests again
    overlay.classify(env.app, "hello", [m])
    overlay.classify(env.app, "hello", [m])
    assert Slow.asked == overlay.CLASSIFY_FAILS + 1
