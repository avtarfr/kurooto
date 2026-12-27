"""0.16.9: one voice (voice.speak.live_voice, modules/voice/reader.py) and short phrases ("cool", "that's crazy")."""

# ruff: noqa: F811 (the fixtures imported from the voice tests are taken as arguments)
import asyncio
import base64
import json
import threading
import time

import pytest

from kurooto.modules.voice import audio
from kurooto.modules.voice import barge as barge_mod
from kurooto.modules.voice import live as live_mod
from kurooto.modules.voice.gate import Decision, Heard
from kurooto.modules.voice.reader import LiveVoice, alike
from kurooto.modules.voice.speakerid import Verdict
from tests.unit.test_voice import Engine, voice  # noqa: F401 (pytest fixtures)
from tests.unit.test_voice_barge import rig  # noqa: F401 (pytest fixtures)
from tests.unit.test_voice_live import ANSWER, SOUND, events, lv, say  # noqa: F401 (pytest fixtures)


@pytest.fixture
def one(lv, monkeypatch):
    """live_voice on, Google's side reading out what it's sent, the engine here recorded."""
    v = lv
    v.srv = v.fake()
    v.srv.reads = lambda text: text
    monkeypatch.setattr(v, "tts", lambda: (v.live.reader.over(v.engine), ""))
    v.app.settings.set("voice.speak.live_voice", True)
    return v


def test_off_nothing_changes_and_nothing_is_sent(one):
    one.app.settings.set("voice.speak.live_voice", False)
    assert one.say("Good morning.", wait=True)[0]
    assert one.engine.said == ["Good morning."] and one.srv.setups == [] and one.tts_key() == one._tts_key


def test_what_it_says_by_itself_is_in_lives_voice_too(one):
    assert one.say("Good morning.", wait=True)[0]
    assert one.engine.said == [] and one.srv.notes == ["Good morning."]
    assert b"".join(p for p, _ in one.out.got) == ANSWER and one.out.got[0][1] == 24000
    (setup,) = one.srv.setups
    assert "tools" not in setup and "sessionResumption" not in setup  # nothing of the owner's goes with it
    assert one.say("Two things are due.", wait=True)[0] and len(one.srv.setups) == 1  # the same connection
    assert one.say("Good morning.", wait=True)[0] and len(one.srv.notes) == 2  # a short line is kept
    assert one.tts_key() != one._tts_key  # its voice print and kept sounds are this voice's


def test_an_answer_in_place_of_the_line_is_never_played(one):
    one.srv.reads = lambda text: "I'm doing really well today, thanks so much for asking me!"
    assert one.say("Bus at six.", wait=True)[0]
    assert one.engine.said == ["Bus at six."] and len(one.srv.setups) == 2  # tried once more, then said here
    assert events(one, "voice_live")[-1]["stage"] == "reading"
    one.say("And another.", wait=True)
    assert one.engine.said[-1] == "And another." and len(one.srv.setups) == 4  # one bad line isn't the end of it
    one.say("And a third.", wait=True)
    assert one.engine.said[-1] == "And a third." and len(one.srv.setups) == 4  # two are: left alone for a while


class Slow:
    """Google's side, sending a line's sound a piece at a time, on the test's word."""

    def __init__(self, n):
        self.n, self.sent, self.go = n, 0, threading.Event()

    async def __call__(self, ws, text):
        for i in range(self.n):
            if i == 4:
                await asyncio.get_running_loop().run_in_executor(None, self.go.wait, 5)
            data = {"mimeType": "audio/pcm;rate=24000", "data": base64.b64encode(b"\x05\x00" * 2400).decode()}
            for sc in ({"outputTranscription": {"text": text if not i else ""}},
                       {"modelTurn": {"parts": [{"inlineData": data}]}}):  # fmt: skip
                await ws.send(json.dumps({"serverContent": sc}))
            self.sent += 1
        await ws.send(json.dumps({"serverContent": {"turnComplete": True}}))


def slowly(one, monkeypatch, n):
    slow = Slow(n)

    async def note(ws, text):
        one.srv.slow = asyncio.run_coroutine_threadsafe(slow(one.srv.ws, text), one.srv.loop)

    monkeypatch.setattr(live_mod, "_note", note)
    return slow


def test_a_line_is_heard_before_all_of_it_is_made(one, monkeypatch):
    slow = slowly(one, monkeypatch, 10)
    t = threading.Thread(target=lambda: one.say("One long line about nothing at all.", wait=True))
    t.start()
    end = time.monotonic() + 5
    while not one.out.got and time.monotonic() < end:
        time.sleep(0.01)
    assert one.out.got and slow.sent == 4  # the rest isn't made yet
    slow.go.set()
    t.join(5)
    assert not t.is_alive() and sum(len(p) for p, _ in one.out.got) == 10 * 4800 and one.engine.said == []


def test_a_stop_ends_the_line_and_the_next_one_is_read(one, monkeypatch):
    slow = slowly(one, monkeypatch, 10)
    t = threading.Thread(target=lambda: one.say("One long line about nothing at all.", wait=True))
    t.start()
    end = time.monotonic() + 5
    while not one.out.got and time.monotonic() < end:
        time.sleep(0.01)
    one.speaker.stop()
    slow.go.set()
    t.join(6)
    assert not t.is_alive()
    while one.live.reader.now is not None and time.monotonic() < end:  # its connection closes on Live's own loop
        time.sleep(0.01)
    assert one.live.reader.now is None
    n = len(one.out.got)
    assert one.say("Then another line.", wait=True)[0] and len(one.out.got) > n and one.engine.said == []


def test_without_a_connection_the_voice_here_speaks(one, monkeypatch):
    monkeypatch.setattr(live_mod, "LIVE_URL", "ws://127.0.0.1:9/none")
    assert one.say("Good morning.", wait=True)[0]
    assert one.engine.said == ["Good morning."]


def test_the_outline_and_the_warm_up_send_nothing(one):
    one.app.is_on = lambda mid: True
    one.shape("Good morning.")
    one._warm_voice()
    assert one.srv.notes == [] and "Okay." in one.engine.said


def test_the_rate_reaches_the_engine_here():
    e = Engine()
    e.rate = 1.0
    w = LiveVoice(None, e)
    w.rate = 1.2
    assert e.rate == 1.2 and w.rate == 1.2


def test_alike():
    assert alike("Yes?", "Yes?") and alike("Lab at nine thirty-one P-M.", "Lab at 9:31 PM.") and alike("Hi.", "")
    assert not alike("Bus at six.", "I'm doing really well today, thanks so much for asking!")


# ------------------------------------------------------------------------------------------- short phrases
def test_a_short_turn_live_made_nothing_of_goes_again_as_words(lv, monkeypatch):
    monkeypatch.setattr(live_mod, "FIRST_S", 0.3)
    srv = lv.fake("silent")
    srv.reads = lambda text: "Right?"
    assert say(lv, "Kurooto, that's crazy") == "Right?"
    assert lv.text_way == [] and lv.engine.said == []  # still Live, still its voice
    assert srv.turns == [SOUND] and len(srv.notes) == 1 and "crazy" in srv.notes[0]


def test_said_as_it_finishes_is_kept_for_the_listener(rig):
    r = rig
    sp = r.v.speaker
    sp._here, sp.busy = True, False
    held = [True]
    sp.holding = lambda: held[0]
    r.playing(seconds=1.0)
    r.quiet(1.0)
    sp.until = r.clock.t + barge_mod.TAIL_S  # its last sound was now
    r.quiet(0.2)
    word = b"\x10\x20" * (audio.FRAME * 5)
    r.feed(word, 0.9)
    held[0] = False
    assert r.b.wants() is False
    pcm, flags = r.b.leftover()
    assert pcm.endswith(word) and sum(flags) == 5 and len(pcm) == len(flags) * audio.FRAME * 2
    assert r.b.leftover() is None


def test_its_own_echo_running_on_is_still_dropped(rig):
    r = rig
    sp = r.v.speaker
    sp._here = True
    held = [True]
    sp.holding = lambda: held[0]
    r.playing(seconds=1.0)
    r.echo(1.0)
    sp.until = r.clock.t + barge_mod.TAIL_S
    r.echo(0.1)  # the room's last bit of it
    r.quiet(0.25)
    held[0] = False
    assert r.b.wants() is False and r.b.leftover() is None


def test_the_listener_goes_on_with_it():
    word, quiet = b"\x10\x20" * audio.FRAME, bytes(audio.FRAME * 2)

    class Mic:
        def frames(self):
            yield from [quiet, *[word] * 3, *[quiet] * 40]

        def close(self):
            pass

    class Vad:
        def prob(self, f):
            return 0.9 if f == word else 0.0

        def reset(self):
            pass

    class Barge:
        n = 0

        def wants(self):  # Kurooto speaking for the first two frames
            self.n += 1
            return self.n <= 2

        def feed(self, frame, p):
            return False

        def leftover(self):
            return word, b"\x01"

    got = []
    li = audio.Listener(Mic(), Vad(), None, lambda pcm, woke, s, flags: got.append((pcm, flags)), barge=Barge())
    li._run()
    assert li.error == "" and len(got) == 1
    assert got[0][0].startswith(word * 3) and sum(got[0][1]) == 3  # from its first frame, not from the second


def test_a_word_it_couldnt_write_out_doesnt_end_the_talk(voice):
    p = voice.portal
    p.send, p.speak = (lambda *a: "Sure."), (lambda t: None)
    owner = Verdict("owner", "your voice", 0.9, 0.5)
    p.take(Heard(speech=True, text="Kurooto, hi"), Decision("addressed", 0.9, "its name"), who=owner)
    assert p.open
    p.take(Heard(speech=True, speech_s=0.4), Decision("noise", 0.9, "no words"), who=owner)
    assert p.open
    p.take(Heard(speech=True, speech_s=0.4), Decision("noise", 0.9, "no words"), who=Verdict("guest", "", 0.1, 0.4))
    assert not p.open
