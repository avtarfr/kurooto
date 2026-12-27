"""The voice panel on Kurooto's terminal screen (kurooto/tui/voice.py): when it's there, what it says, its wave."""

import pytest

from kurooto.tui.voice import STAY_S, Talk, VoiceView, column
from tests.unit.test_tui import Fake, drive, settle


def state(name, portal=True, listening=True, why=""):
    return {"t": "voice", "kind": "voice_state", "state": name, "portal": portal, "listening": listening, "why": why}


def msg(kind, **kw):
    return {"t": "voice", "kind": kind, **kw}


def test_it_comes_with_a_talk_and_goes_after():
    t = Talk()
    t.take(state("hearing", portal=False), 100)  # someone talking in the room, not to it
    t.take(msg("voice_heard", samples=[0.5]), 100)
    assert not t.shown(100)
    t.take(state("addressed"), 101)
    assert t.shown(101)
    t.take(state("closed", portal=False), 110)
    assert t.shown(110 + STAY_S - 0.1) and not t.shown(110 + STAY_S + 0.1)


def test_alt_v_keeps_it_and_puts_it_away_until_the_next_talk():
    t = Talk()
    t.toggle()
    assert t.shown(0)
    t.take(state("addressed"), 1)
    t.toggle()
    assert not t.shown(1)
    t.take(state("thinking"), 2)
    assert not t.shown(2)
    t.take(state("closed", portal=False), 3)
    t.take(state("addressed"), 50)
    assert t.shown(50)


def test_the_wave_has_the_microphone_then_its_own_voice_as_it_is_heard():
    t = Talk()
    t.take(msg("voice_level", levels=[0.2, 0.2, 0.9, 0.9], rate=50), 0)
    assert t.columns(3) == [(" - ", ""), (" - ", "you"), ("|||", "you")]
    t.take(msg("voice_speak", samples=[0.9] * 100, rate=50), 10)
    t.take(msg("voice_level", levels=[0.9] * 5, rate=50), 10.5)  # its own sound in the microphone
    t.flow(11)
    assert [w for _, w in t.wave].count("it") == 25 and len(t.wave) == 27
    t.flow(12.1)
    assert t.piece is None and len(t.wave) == 52
    t.take(msg("voice_speak", samples=[0.9] * 100, rate=50), 13)
    t.take(state("addressed"), 13.1)  # you cut in
    assert t.piece is None
    assert len(t.columns(40)) == 40


def test_a_piece_that_comes_early_waits_for_the_one_before():
    t = Talk()
    t.take(msg("voice_speak", samples=[0.9] * 50, rate=50), 0)
    t.take(msg("voice_speak", samples=[0.1] * 50, rate=50), 0.5)
    t.flow(1)
    assert [round(x, 2) for x, _ in t.wave] == [0.7] * 25
    t.flow(2)
    assert len(t.wave) == 50 and t.piece is None


def test_a_column_never_changes_as_it_moves():
    t = Talk()
    t.take(msg("voice_level", levels=[0.9, 0.2, 0.2, 0.9, 0.2]), 0)
    before = t.columns(2)
    t.take(msg("voice_level", levels=[0.2, 0.2, 0.2, 0.2, 0.2]), 0)
    assert t.columns(5)[:2] == before and len(t.wave) == 5


def test_louder_is_never_drawn_lower():
    ink = [sum(" -.':|".index(ch) for ch in column(i / 50)) for i in range(51)]
    assert ink == sorted(ink) and column(0) == " - " and column(1) == "|||"


@pytest.mark.parametrize(
    ("got", "says"),
    [
        ({"on": False, "state": "off"}, "Voice is off"),
        ({"on": True, "state": "off", "muted": True}, "Muted"),
        ({"on": True, "state": "off", "why": "night"}, "Not listening: night"),
        ({"on": True, "state": "closed", "listening": True}, 'Waiting for "Kurooto"'),
        ({"on": True, "state": "hearing", "listening": True, "portal": True}, "Hearing you"),
        ({"on": True, "state": "thinking", "listening": True, "portal": True}, "Thinking"),
        ({"on": True, "state": "speaking", "portal": True}, "Kurooto is speaking"),
    ],
)
def test_it_says_how_things_stand(got, says):
    t = Talk()
    t.status(got)
    assert t.says(0, "Kurooto")[0].startswith(says)


def test_listening_again_is_not_muted():
    t = Talk()
    t.status({"on": True, "state": "off", "muted": True})
    t.take(state("closed", portal=False), 1)
    assert t.says(1, "Kurooto")[0] == 'Waiting for "Kurooto"'


def text(app, where):
    return str(app.query_one(where).render())


def test_a_talk_on_the_screen():
    async def steps(app, p):
        view, side = app.query_one(VoiceView), app.query_one("#side")
        before = side.region
        assert not view.display
        app.live(state("addressed"))
        app.live(msg("voice_level", levels=[0.9] * 50, rate=50))
        app.live(msg("voice_text", who="you", text="what's [due] today", speaker="owner"))
        await p.pause(0.2)
        tall = view.region.height
        assert view.display and "Listening to you" in text(app, "#voice-state") and "|" in text(app, "#voice-wave")
        assert text(app, "#voice-words") == "You: what's [due] today"
        app.live(state("speaking"))
        app.live(msg("voice_caption", on=True, lines=["Two things are", "due today"]))
        await p.pause(0.1)
        assert text(app, "#voice-words").endswith("Two things are\ndue today")
        assert "stop talking" in text(app, "#voice-keys") and "speak" in app.sparks
        assert view.region.height == tall  # what you're typing doesn't jump about as the words come
        assert side.region == before and view.region.bottom <= app.size.height  # the brain and the eyes don't move
        assert app.query_one("#write").region.bottom <= view.region.y
        app.action_page("jobs")
        await settle(p)
        assert view.display and view.region.height  # on every page
        await p.press("alt+v", "alt+v")
        assert not view.display

    drive(steps)


def test_it_fits_a_small_window_and_mutes():
    fake = Fake()

    async def steps(app, p):
        await p.press("alt+v")
        view = app.query_one(VoiceView)
        app.live(state("addressed"))
        app.live(msg("voice_text", who="you", text="word " * 200))
        app.live(msg("voice_caption", on=True, lines=["one", "two"]))
        await p.pause(0.2)
        assert view.region.bottom <= 24 and app.query_one("#write").region.height >= 3
        assert text(app, "#voice-words").endswith("one\ntwo") and "…" in text(app, "#voice-words")
        app.action_voice_mute()
        await p.pause(0.2)

    drive(steps, fake, size=(70, 24))
    assert ("voice/mute", {}) in fake.posts


def test_it_says_when_you_were_heard_and_ignored():
    t = Talk()
    t.take(state("closed", portal=False), 0)
    t.take(msg("voice_ignored", why="not to it"), 1)
    assert not t.shown(1) and "meant for Kurooto" in t.says(1, "Kurooto")[0]  # you may have been on the phone
    t.take(msg("voice_ignored", why="no face"), 20)
    assert t.shown(20) and "facing the camera" in t.says(20, "Kurooto")[0]
    assert t.says(20 + STAY_S, "Kurooto")[0].startswith("Waiting")


def test_alt_q_mutes_from_any_page_and_the_top_bar_says_so():
    class Voiced(Fake):
        muted = False

        def ask(self, path, body=None, timeout=30):
            if path == "voice/mute":
                self.muted = not self.muted
                return {"ok": True, "muted": self.muted, "message": "Muted." if self.muted else "Listening."}
            if path == "voice":
                return {"on": True, "muted": self.muted, "state": "off" if self.muted else "closed"}
            return super().ask(path, body, timeout)

    async def steps(app, p):
        app.action_page("jobs")
        await settle(p)
        assert "muted" not in text(app, "#due")
        await p.press("alt+q")
        await p.pause(0.2)
        assert "voice muted" in text(app, "#due")
        app.client.muted = False  # unmuted somewhere else
        app.live({"t": "event", "kind": "voice_mute", "on": False})
        await p.pause(0.2)
        assert "muted" not in text(app, "#due")

    drive(steps, Voiced())
    drive(steps, Voiced(), voice=False)


def test_off_leaves_the_captions_as_they_were():
    async def steps(app, p):
        assert not app.query(VoiceView)
        app.live(state("addressed"))
        app.live(msg("voice_caption", on=True, lines=["hello"]))
        assert app.query_one("#caption").display
        await p.press("alt+v")

    drive(steps, voice=False)


def test_still_means_no_wave():
    async def steps(app, p):
        app.live(state("addressed"))
        await p.pause()
        assert app.query_one(VoiceView).display and not app.query("#voice-wave")

    drive(steps, motion=False)
