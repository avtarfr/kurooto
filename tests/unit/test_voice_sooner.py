"""voice.listen.live_early (0.15.0, modules/voice/sooner.py): a turn that goes to Gemini Live while it's being said.
Only in the owner's voice, only when it's likely meant for Kurooto, and nothing comes of it (no sound, no tool, no trace
in the talk) unless the gate then says it was."""

# ruff: noqa: F811 (the fixtures imported from the voice tests are taken as arguments)
import asyncio
import base64
import json
import threading
import time

import pytest

from kurooto.core import nearby
from kurooto.modules.voice import live as live_mod
from kurooto.modules.voice.audio import FRAME, Listener
from kurooto.modules.voice.gate import Heard
from kurooto.modules.voice.speakerid import Verdict
from tests.unit.test_voice import voice  # noqa: F401 (pytest fixtures)
from tests.unit.test_voice_live import MOON, SOUND, FakeLive, ev, events, lv, say  # noqa: F401 (pytest fixtures)

F = FRAME * 2
PCM = (SOUND * 2)[: 60 * F]  # about two seconds


def wait_for(cond, s=5.0):
    end = time.monotonic() + s
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture
def early(ev, monkeypatch):
    """live_early on, every turn may go to Live, his face looking at it and talking."""
    v = ev
    v.app.settings.set("voice.listen.live_early", True)
    v.app.settings.set("voice.listen.live_prewarm", True)
    v.app.settings.set("voice.live.resume", True)
    v.attending = (True, True)
    monkeypatch.setattr(nearby, "owner_attending", lambda *a, **k: v.attending)
    monkeypatch.setattr(v.voiceid, "conversation", lambda: False)
    monkeypatch.setattr(v, "blocked", lambda: "")
    v.app.settings.set("voice.listen.auto_gain", False)
    return v


def speak(v, pcm=PCM, wait=True, pause_at=None):
    """The listener's thread: the stretch begins, each frame, the end. wait: until it's being sent (or not)."""
    s = v.live.sooner
    v._stretch_at = time.monotonic()
    s.begin(pcm[: 5 * F])
    st = s.now
    for n, i in enumerate(range(5 * F, len(pcm), F)):
        s.frame(pcm[i : i + F], True)
        if pause_at == n:
            s.pause(i + F)
    if wait and st is not None:
        wait_for(lambda: st.sess is not None or (st.tries and not st.checking))
    s.end()
    return st


def hear(v, text=MOON, pcm=PCM):
    end = time.monotonic()
    nearby.set_facing(v.app, 1, 1, at=end - 0.5)
    return v.hear(Heard(speech=True, text=text, seconds=1.0, ended_at=end), pcm)


def test_it_is_sent_while_he_speaks_and_the_answer_is_there_when_the_gate_says_yes(early):
    srv = early.fake()
    st = speak(early)
    assert st.sess is not None and wait_for(lambda: srv.turns == [PCM])  # all of it, once, before hear() knew
    assert early.out.got == []  # and its answer isn't played yet
    assert hear(early) == "It's due Friday."
    assert srv.turns == [PCM] and len(srv.setups) == 1 and srv.starts == 1
    assert early.out.got and early.live.sooner.used == 1 and early.live.sooner.dropped == 0
    assert early.live.sess is st.sess and not st.sess.closed and st.sess.q is None
    # the talk goes on, on the same connection, early again or whole
    st = speak(early)
    assert hear(early) and st.sess is early.live.sess and len(srv.turns) == 2 and len(srv.setups) == 1
    assert say(early, MOON) and len(srv.turns) == 3 and len(srv.setups) == 1


def test_a_turn_that_wasnt_for_it_is_never_heard_of_again(early):
    srv = early.fake()
    st = speak(early)
    assert wait_for(lambda: srv.turns == [PCM])
    assert hear(early, "Did you water the plants?") is None
    assert early.out.got == [] and st.sess.closed and early.live.sess is None
    assert wait_for(srv.closed.is_set) and early.live.sooner.dropped == 1 and early.live.sooner.waits is None
    assert not [e for e in events(early, "voice_live") if e.get("stage") == "answered"]
    assert hear(early) == "It's due Friday." and len(srv.setups) == 2  # a new connection, which never heard of it
    assert "sessionResumption" in srv.setups[1] and not srv.setups[1]["sessionResumption"].get("handle")


def test_googles_handle_of_a_turn_it_wasnt_for_isnt_kept(early):
    early.fake()
    early.live._handle = ("before", time.monotonic())
    st = speak(early)
    assert st.sess.waiting()
    st.sess.kept_handle = ("with it", time.monotonic())
    hear(early, "Did you water the plants?")
    assert early.live._handle[0] == "before"
    st = speak(early)
    st.sess.kept_handle = ("with it", time.monotonic())
    assert hear(early) and early.live._handle[0] == "with it"


@pytest.mark.parametrize("meant", [True, False])
def test_a_tool_waits_for_the_gate(early, monkeypatch, meant):
    srv = early.fake("tool")
    ran = []
    calls = early.app.modules["calls"]
    monkeypatch.setattr(calls, "run_tool", lambda name, args: ran.append(name) or {"ok": True})
    st = speak(early)
    assert wait_for(lambda: srv.turns == [PCM])
    time.sleep(0.15)
    assert ran == [] and st.sess.waiting()
    out = hear(early, MOON if meant else "Did you water the plants?")
    if meant:
        assert out == "It's due Friday." and ran == ["hold_calls"]
    else:
        time.sleep(0.15)
        assert out is None and ran == [] and srv.tool_responses == []


def test_only_his_voice_and_only_when_it_looks_meant(early):
    srv = early.fake()
    for who, attending in (("guest", (True, True)), ("unsure", (True, True)), ("owner", (False, None)),
                           ("owner", (True, False))):  # fmt: skip
        early.who = Verdict(who, "", 0.2, 2.0)
        early.attending = attending
        assert not early.portal.open
        assert speak(early).sess is None
        early.live.sooner.waits = None
    assert srv.setups == [] and srv.turns == []
    early.who = Verdict("owner", "your voice", 0.9, 2.0)
    early.portal.open = True  # in a conversation his face needn't be seen (live_everyone)
    assert speak(early).sess is not None


def test_never_without_live_everyone_unless_his_face_is_there(early):
    early.fake()
    early.app.settings.set("voice.listen.live_everyone", False)
    early.attending = (False, None)
    early.portal.open = True
    assert speak(early).sess is None


def test_the_ways_it_doesnt_start_at_all(early, monkeypatch):
    s = early.live.sooner
    off = [
        lambda m: early.app.settings.set("voice.listen.live_early", False),
        lambda m: early.app.settings.set("voice.speak.on", False),
        lambda m: m.setattr(early.voiceid, "conversation", lambda: True),  # people talking
        lambda m: m.setattr(early.voiceid, "on", lambda: False),
        lambda m: m.setattr(early.live, "resting", lambda: True),
        lambda m: m.setattr(early, "_once", {"done": None}),
        lambda m: m.setattr(s, "waits", object()),
    ]
    for how in off:
        with monkeypatch.context() as m:
            before = early.app.settings.get("voice.listen.live_early"), early.app.settings.get("voice.speak.on")
            how(m)
            s.begin(b"")
            assert s.now is None
            early.app.settings.set("voice.listen.live_early", before[0])
            early.app.settings.set("voice.speak.on", before[1])
    s.begin(b"")
    assert s.now is not None


def test_a_short_one_is_looked_at_at_its_pause(early):
    srv = early.fake()
    short = PCM[: 18 * F]  # 13 frames said, about 0.4 s
    assert speak(early, short, pause_at=12).sess is not None
    assert hear(early, pcm=short) and srv.turns == [short]


def test_kurooto_starting_to_speak_lets_it_go(early):
    early.fake()
    s = early.live.sooner
    early._stretch_at = time.monotonic()
    s.begin(PCM[: 5 * F])
    st = s.now
    for i in range(5 * F, len(PCM), F):
        s.frame(PCM[i : i + F], True)
    assert wait_for(lambda: st.sess is not None)
    s.cancel()
    assert st.gone and st.sess.closed and early.live.sess is None and s.now is None and s.waits is None


def test_a_connection_that_goes_meanwhile_is_no_loss(early):
    srv = early.fake()
    st = speak(early)
    assert wait_for(lambda: srv.turns == [PCM])
    early.live._end(st.sess)
    assert hear(early) == "It's due Friday." and len(srv.setups) == 2 and srv.turns == [PCM, PCM]


def test_an_answer_nobody_takes_is_thrown_away(early, monkeypatch):
    early.fake()
    st = speak(early)
    early.live.tick()
    assert early.live.sooner.waits is st
    monkeypatch.setattr("kurooto.modules.voice.sooner.WAIT_S", 0.0)
    early.live.tick()
    assert early.live.sooner.waits is None and st.sess.closed


def test_a_guests_turn_never_takes_it(early):
    srv = early.fake()
    st = speak(early)
    assert st.sess is not None
    early.who = Verdict("guest", "not you", 0.1, 2.0)  # the whole of it says it wasn't him after all
    hear(early)
    assert st.sess.closed and early.live.sooner.used == 0
    assert "tools" not in srv.setups[-1]  # answered in the guest session, with nothing of his


def test_a_look_at_a_voice_counts_for_nothing(voice, monkeypatch):
    vid = voice.voiceid
    before = dict(vid.who), vid.last_word, vid.last_above
    vid.check(PCM, 1.0, peek=True)
    assert (dict(vid.who), vid.last_word, vid.last_above) == before and not vid._others
    vid.check(PCM, 1.0)
    assert dict(vid.who) != before[0]


# ------------------------------------------------------------------------- a pause is the end, until he goes on
class Google(FakeLive):
    """As gemini-4-live answered on 2026-12-23: its own words for a turn, "that was all of it", then the answer; one
    cut off says so. The nth turn is heard as words[n] and answered with its own sound."""

    def __init__(self, words, tool_in=None, slow=0.0):
        super().__init__("speak")
        self.words, self.tool_in, self.slow = words, tool_in, slow

    async def _answer(self, ws, got):
        n = len(self.turns) - 1
        await asyncio.sleep(0.03)
        await ws.send(json.dumps({"serverContent": {"inputTranscription": {"text": self.words[n]}}}))
        await ws.send(json.dumps({"voiceActivity": {"type": "ACTIVITY_END", "audioOffset": "1s"}}))
        if self.tool_in == n:
            call = {"id": f"fc{n}", "name": "hold_calls", "args": {"until": "18:00"}}
            await ws.send(json.dumps({"toolCall": {"functionCalls": [call]}}))
        pcm = base64.b64encode(bytes([n + 1, 0]) * 6000).decode()
        part = {"inlineData": {"mimeType": "audio/pcm;rate=24000", "data": pcm}}
        await ws.send(json.dumps({"serverContent": {"outputTranscription": {"text": f"Answer {n}."}}}))
        await ws.send(json.dumps({"serverContent": {"modelTurn": {"parts": [part]}}}))
        await asyncio.sleep(self.slow)
        await ws.send(json.dumps({"serverContent": {"turnComplete": True}}))


@pytest.fixture
def google(early, monkeypatch):
    made = []

    def make(*a, **k):
        made.append(Google(*a, **k))
        monkeypatch.setattr(live_mod, "LIVE_URL", made[-1].url)
        return made[-1]

    yield make
    early.live.close()
    for s in made:
        s.stop()


def frames(v, pcm, speech=True):
    for i in range(0, len(pcm), F):
        v.live.sooner.frame(pcm[i : i + F], speech, not speech)


def begun(v):
    v._stretch_at = time.monotonic()
    v.live.sooner.begin(b"")
    return v.live.sooner.now


QUIET = b"\0" * (10 * F)


@pytest.mark.parametrize("slow", [0.0, 1.0])  # its answer to the first half finished already, or still being made
def test_going_on_after_a_pause_makes_it_one_turn(early, google, slow):
    srv = google(["Tell me about the moon.", "And how far away is it?"], slow=slow)
    s = early.live.sooner
    st = begun(early)
    frames(early, PCM)
    assert wait_for(lambda: st.sess is not None)
    frames(early, QUIET, False)
    s.pause(len(PCM))
    assert wait_for(lambda: len(srv.turns) == 1) and srv.turns[0] == PCM + QUIET  # told at the pause, before the end
    time.sleep(0.2)  # and it answers that
    frames(early, PCM)  # he goes on
    s.pause(len(PCM) * 2 + len(QUIET))
    assert wait_for(lambda: len(srv.turns) == 2) and srv.turns[1] == PCM
    s.end()
    whole = PCM + QUIET + PCM
    assert hear(early, MOON, whole) == "Answer 1."
    assert {bytes(p[:2]) for p, _ in early.out.got} == {b"\x02\x00"}  # only the second answer's sound
    assert len(srv.setups) == 1 and early.live.sooner.used == 1
    assert not st.sess.skip and st.sess.ended and not st.sess.stale


def test_what_the_first_half_wanted_done_isnt_done(early, google, monkeypatch):
    srv = google(["Hold my calls.", "No, wait, don't."], tool_in=0, slow=1.0)
    ran = []
    monkeypatch.setattr(early.app.modules["calls"], "run_tool", lambda name, args: ran.append(name) or {"ok": True})
    st = begun(early)
    frames(early, PCM)
    assert wait_for(lambda: st.sess is not None)
    early.live.sooner.pause(len(PCM))
    assert wait_for(lambda: len(srv.turns) == 1)
    time.sleep(0.2)
    frames(early, PCM)
    early.live.sooner.end()
    assert hear(early, MOON, PCM + PCM) == "Answer 1."
    time.sleep(0.1)
    assert ran == [] and srv.tool_responses == []


def test_a_breath_after_the_last_word_isnt_going_on(early, google):
    srv = google(["How far away is the moon?", ""])
    s = early.live.sooner
    st = begun(early)
    frames(early, PCM)
    assert wait_for(lambda: st.sess is not None)
    s.pause(len(PCM))
    assert wait_for(lambda: st.over)
    frames(early, PCM[: 2 * F])  # a breath: two frames the VAD takes for speech
    n = len(PCM) + 2 * F
    early.early.got = {"n": n, "words": threading.Event(), "text": None, "end_ms": None, "done": threading.Event()}
    s.pause(n)
    s.known(n)  # and the words count for that pause too
    assert early.early.end_ms(n) == early.early.QUESTION_END_MS
    s.end()
    assert hear(early, MOON, PCM + PCM[: 2 * F]) == "Answer 0." and len(srv.turns) == 1 and srv.starts == 1


def test_when_google_makes_nothing_of_it_the_turn_is_sent_whole(early, google, monkeypatch):
    srv = google(["", "How far away is the moon?"])
    monkeypatch.setattr(live_mod, "EARLY_FIRST_S", 0.3)
    answer = srv._answer

    async def first_silent(ws, got):
        if len(srv.turns) > 1:
            await answer(ws, got)

    srv._answer = first_silent
    st = speak(early)
    assert wait_for(lambda: len(srv.turns) == 1)
    assert hear(early) == "Answer 1." and st.sess.closed
    assert srv.turns == [PCM, PCM] and len(srv.setups) == 2 and early.text_way == []


class Slow:
    """The transcriber here: right, and late."""

    def __init__(self, text, s=0.8):
        self.said, self.s, self.last_wait = text, s, 0.0

    def text(self, pcm):
        time.sleep(self.s)
        return self.said


def paused(v, pcm=PCM):
    """Said, with a pause: as the listener does it, the transcriber's own work started too."""
    st = begun(v)
    frames(v, pcm)
    assert wait_for(lambda: st.sess is not None)
    v.early.reset()
    v.live.sooner.pause(len(pcm))
    v.early.pause(pcm, b"\x01" * (len(pcm) // F))
    return st


def test_googles_words_come_first_and_end_the_turn_sooner(early, google, monkeypatch):
    google(["Kurooto, how far away is the moon?"])
    monkeypatch.setattr(early, "stt", lambda: Slow("something else"))
    paused(early)
    assert wait_for(lambda: early.early.end_ms(len(PCM)) == early.early.QUESTION_END_MS, 0.6)
    early.live.sooner.end()
    t = time.monotonic()
    nearby.set_facing(early.app, 1, 1)
    got = early.hear(Heard(speech=True, seconds=2.0, ended_at=t), PCM, b"\x01" * (len(PCM) // F))
    assert got == "Answer 0." and time.monotonic() - t < 0.75  # not waiting for the slow one


@pytest.mark.parametrize(
    ("own", "answer"), [("Kurooto, how far is the moon?", "Answer 0."), ("Corrupt the moon.", None)]
)
def test_a_no_on_googles_words_asks_the_ones_written_out_here(early, google, monkeypatch, own, answer):
    google(["Corrupt how far the moon."])  # it didn't know the name
    monkeypatch.setattr(early, "stt", lambda: Slow(own, 0.3))
    monkeypatch.setattr(early, "judge", lambda prompt: None)
    st = paused(early)
    assert wait_for(lambda: early.early.end_ms(len(PCM)) is not None or early.early.got["words"].is_set())
    early.live.sooner.end()
    nearby.set_facing(early.app, 1, 1)
    got = early.hear(Heard(speech=True, seconds=2.0, ended_at=time.monotonic()), PCM, b"\x01" * (len(PCM) // F))
    assert got == answer and st.sess.closed is (answer is None)


class Vad:
    def prob(self, frame):
        return 0.9 if max(frame) > 1 else 0.0

    def reset(self):
        pass


class Mic:
    def __init__(self, frames):
        self.list = frames

    def frames(self):
        yield from self.list

    def close(self):
        pass


class Told:
    def __init__(self):
        self.got = []

    def begin(self, pre):
        self.got.append(["begin", len(pre)])
        self.n = len(pre)

    def frame(self, frame, speech, quiet=False):
        self.n += len(frame)

    def pause(self, spoke):
        self.got.append(["pause", spoke])

    def known(self, spoke):
        self.got.append(["known", spoke])

    def end(self):
        self.got.append(["end", self.n])

    def cancel(self):
        self.got.append(["cancel", self.n])


class Early:
    def pause(self, pcm, flags):
        pass

    def end_ms(self, spoke):
        return None


def test_the_listener_hands_on_the_same_sound():
    quiet, loud = b"\0" * F, b"\x40\x20" * FRAME
    heard, told, hold = [], Told(), [False]
    frames = [quiet] * 12 + [loud] * 30 + [quiet] * 30

    def level(_):
        level.n += 1
        hold[0] = level.n > 90

    level.n = 0
    mic = Mic([*frames, *([loud] * 25)])  # the second stretch is let go: Kurooto begins to speak
    lis = Listener(mic, Vad(), None, lambda *a: heard.append(a), on_level=level, hold=lambda: hold[0], early=Early(),
                   sooner=told)  # fmt: skip
    lis._run()
    assert lis.error == "" and len(heard) == 1
    kinds = [k for k, _ in told.got]
    assert kinds == ["begin", "pause", "known", "end", "begin", "cancel"]
    assert told.got[1][1] == told.got[2][1] and told.got[3][1] == len(
        heard[0][0]
    )  # byte for byte as long as what hear() gets: how the two are matched


def test_status_says_so(early):
    st = early.live.status()
    assert st["early"] is True and st["early_used"] == 0 and st["early_dropped"] == 0
    assert live_mod.Sooner is type(early.live.sooner)


def test_your_keys_limit_puts_that_model_last_for_a_while(early):
    """Google closes with 1011 when the key's limit per minute is reached, mid-talk too: the next model goes first."""
    srv = early.fake()
    st = speak(early)
    assert wait_for(lambda: srv.turns == [PCM])
    first = early.live.models(early.app.modules["calls"])[0]

    async def full():
        for ws in list(srv.server.connections):
            await ws.close(1011, "You exceeded your current quota")

    asyncio.run_coroutine_threadsafe(full(), srv.loop).result(5)
    assert wait_for(lambda: st.sess.closed) and early.live.models(early.app.modules["calls"])[-1] == first
    assert hear(early) == "It's due Friday."
    assert srv.setups[1]["model"] != srv.setups[0]["model"]
