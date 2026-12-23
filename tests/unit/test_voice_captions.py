"""Speech without gaps and its captions (0.16.1): one line for a whole answer (audio.Player.say), the words on screen as
they're said (voice/captions.py), and Gemini Live's own voice never taken for someone cutting in."""

# ruff: noqa: F811 (the fixtures imported from test_voice are taken as arguments)

import io
import threading
import time

import pytest

from kurooto.modules.voice import audio
from kurooto.modules.voice.captions import LINGER_S, Captions, lines
from tests.unit.test_voice import Tts, speakers, voice  # noqa: F401 (pytest fixtures)
from tests.unit.test_voice_barge import Clock, frames, rig  # noqa: F401 (pytest fixtures)

SECOND = b"\0\0" * 16000


# ------------------------------------------------------------------------------------------------ one line
class Child:
    """A pw-play that takes sound at once and ends when its stdin closes."""

    made: list = []

    def __init__(self, args, **kw):
        self.args, self.got, self.code, self.killed = args, bytearray(), None, False
        self.stdin = self
        Child.made.append(self)

    def write(self, b):
        self.got += b

    def close(self):
        self.code = 0

    def poll(self):
        return self.code

    def terminate(self):
        self.killed, self.code = True, -15

    def wait(self, timeout=None):
        return self.code


@pytest.fixture
def player(monkeypatch):
    Child.made = []
    monkeypatch.setattr(audio.Player, "detect", staticmethod(lambda choice="auto": "pw-play"))
    monkeypatch.setattr(audio.subprocess, "Popen", Child)
    return audio.Player()


def test_a_whole_answer_is_one_player(player):
    t = time.monotonic()
    for _ in range(3):
        player.say(SECOND[: 32000 // 2], 16000)  # half a second each
    assert len(Child.made) == 1 and len(Child.made[0].got) == 3 * 16000
    # each piece is handed over before the one before it has played out
    assert time.monotonic() - t < 1.5 and 0 < player.lead() <= audio.AHEAD_S + 0.05
    player.finish()
    assert Child.made[0].code == 0 and player.lead() == 0
    player.say(SECOND[:3200], 16000)
    assert len(Child.made) == 2  # the next answer opens its own


def test_stop_ends_the_line_and_the_next_piece_opens_a_new_one(player):
    th = threading.Thread(target=player.say, args=(SECOND * 5, 16000))
    th.start()
    time.sleep(0.1)
    player.stop()
    th.join(2)
    assert not th.is_alive() and Child.made[0].code is not None
    player.say(SECOND[:3200], 16000)
    assert len(Child.made) == 2 and Child.made[1].code is None


def test_another_rate_or_a_player_that_died_opens_a_new_line(player):
    player.say(SECOND[:3200], 16000)
    player.say(SECOND[:3200], 24000)
    assert [c.args[c.args.index("--rate") + 1] for c in Child.made] == ["16000", "24000"]
    Child.made[1].code = 1
    player.say(SECOND[:3200], 24000)
    assert len(Child.made) == 3


# ------------------------------------------------------------------------------------------------ captions
def test_lines_never_reflow():
    text = "one two three four five six seven"
    seen = [lines(text, n, width=13) for n in range(1, len(text) + 1)]
    assert seen[0] == ["one"] and seen[-1] == ["four five six", "seven"]
    for a, b in zip(seen, seen[1:], strict=False):
        assert b[-1].startswith(a[-1]) or b[0] == a[-1]  # a line only grows, or moves up whole


class V:
    def __init__(self, **on):
        self.sent, self.set = [], {"captions.on": True, "captions.desktop": False, **on}

    def setting(self, k):
        return self.set[k]

    def publish(self, kind, **kw):
        self.sent.append((kind, kw))


def caps(v, clock):
    c = Captions(v, clock)
    c._thread = threading.current_thread()  # stepped by hand
    return c


def test_words_appear_as_they_are_said():
    clock, v = Clock(), V()
    c = caps(v, clock)
    c.piece("Rain by noon.", 1.0, lead=0.2)
    assert c.step() and v.sent == []  # not yet: it starts in 0.2 s
    clock.t += 0.5
    c.step()
    assert v.sent[-1] == ("voice_caption", {"on": True, "lines": ["Rain"]})
    c.piece("Take a coat.", 1.0, lead=0.7)
    c.end()
    clock.t += 5
    assert not c.step()
    assert v.sent[-1][1]["lines"] == ["Rain by noon. Take a coat."]


def test_what_was_cut_isnt_shown_and_a_piece_said_again_starts_over():
    clock, v = Clock(), V()
    c = caps(v, clock)
    c.piece("First this. Then that.", 2.0)
    clock.t += 0.5
    c.cut()
    clock.t += 5
    c.step()
    assert v.sent[-1][1]["lines"] == ["First"]
    c.piece("First this. Then that.", 1.0, again=True)
    clock.t += 2
    c.step()
    assert v.sent[-1][1]["lines"] == ["First this. Then that."]


def test_live_words_follow_the_sound():
    clock, v = Clock(), V()
    c = caps(v, clock)
    c.words("Rain by noon, then", 4, 0.5)
    clock.t += 0.6
    c.step()
    assert v.sent[-1][1]["lines"] == ["Rain"]
    c.words("Rain by noon, then sun.", 23, 1.0)
    c.end()
    clock.t += 1.1
    c.step()
    assert v.sent[-1][1]["lines"] == ["Rain by noon, then sun."]


def test_off_shows_nothing():
    v = V(**{"captions.on": False})
    c = Captions(v)
    c.piece("Rain by noon.", 1.0)
    c.words("Rain", 4, 1.0)
    assert c._thread is None and v.sent == []


def test_the_desktop_gets_one_notification_replaced(monkeypatch):
    from types import SimpleNamespace

    from kurooto.core import desktop

    got = []
    monkeypatch.setattr(desktop, "caption", lambda title, text, nid="", ms=4000: got.append((text, nid)) or "7")
    clock, v = Clock(), V(**{"captions.desktop": True})
    v.app = SimpleNamespace(name="Kurooto")
    c = caps(v, clock)
    c.piece("Rain by noon.", 1.0)
    for _ in range(12):
        clock.t += 0.1
        c.step()
    assert got[0][1] == "" and all(n == "7" for _, n in got[1:]) and got[-1][0] == "Rain by noon."
    assert len(got) <= 5


def test_an_answer_spoken_here_is_captioned_and_the_caption_goes_away(voice, speakers):
    assert voice.say("One. Two.", wait=True)[0]
    end = time.monotonic() + LINGER_S + 3
    cap = lambda: [m for m in voice.app.live.sent if m["kind"] == "voice_caption"]  # noqa: E731
    while time.monotonic() < end and not (cap() and cap()[-1]["on"] is False):
        time.sleep(0.05)
    assert [m["lines"] for m in cap()][-2:] == [["One. Two."], []]
    kept = io.StringIO()
    for e in voice.app.events.tail(100):
        kept.write(str(e))
    assert "One. Two." not in kept.getvalue()  # on screen only


# ------------------------------------------------------------------------------------- Live's own voice
def test_a_growing_transcript_stays_whole(rig):
    whole = ""
    for i, w in enumerate(
        "the forecast for tomorrow is light rain in the morning and sun by noon or a bit later".split()
    ):
        whole = f"{whole} {w}".strip()
        rig.b.speaking([whole], same=i > 0)
    assert list(rig.b._said) == [whole]  # it was twelve scraps of it, and its own echo looked like someone else's words
    rig.b.speaking(["Next answer"], same=False)
    assert list(rig.b._said) == [whole, "Next answer"]
