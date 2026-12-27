"""Talking to Kurooto aloud, on its terminal screen (0.16.7, terminal.screen_voice): whether it's listening, the sound
of you and of it as a wave in plain characters, what you said and what it's saying (voice.captions.on).

It's there while you two talk and goes a few seconds after; Alt+V keeps it. The voice itself is modules/voice, in the
running Kurooto: this only draws what the live stream says ({"t": "voice"}, docs/wiki/dev/voice.md). Speech that wasn't
for Kurooto moves the wave and is never written: its words aren't sent here. Nothing is kept.
"""

from __future__ import annotations

import textwrap
import time
from collections import deque

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Static

STAY_S = 6.0  # after the talk, time to read the last words
FRESH_S = 0.5  # levels older than this: the microphone sends nothing now
STEPS = ((0.1, " - "), (0.35, " : "), (0.6, " | "), (0.85, ".|'"))  # up to this loud: the column, top to bottom


def column(level: float) -> str:
    """One column of the wave, three rows high. A level is 0..1 on a -60..0 dB scale: a quiet room is about 0.25."""
    loud = (level - 0.25) / 0.5
    return next((c for top, c in STEPS if loud < top), "|||")


class Talk:
    """What the stream said about the voice, and what that comes to. No Textual here."""

    def __init__(self):
        self.on, self.muted = True, False
        self.state, self.portal, self.listening, self.why = "off", False, False, ""
        self.said, self.by = "", "You"
        self.lines: list[str] = []
        self.ignored, self.ignored_at = "", -99.0  # it heard you and didn't take it: why, when
        self.pinned = self.dismissed = False
        self.until = 0.0  # it stays on screen until then
        self.wave: deque[tuple[float, str]] = deque(maxlen=500)  # a column each: how loud, whose
        self.half: tuple[float, str] | None = None  # the level waiting for the one that fills its column
        # what it's saying: the levels still to come, and when the next of them is
        self.piece: tuple[list[float], float] | None = None
        self.level_at = 0.0

    def status(self, got: dict) -> None:
        """GET /api/voice: how things stand when the screen opens."""
        if "state" in got:
            self.on, self.muted = got.get("on") is not False, bool(got.get("muted"))
            self.set(got)

    def set(self, m: dict) -> None:
        was = self.portal
        self.state, self.why = str(m.get("state") or "off"), str(m.get("why") or "")
        self.portal, self.listening = bool(m.get("portal")), bool(m.get("listening"))
        if self.listening:
            self.muted = False
        if self.portal and not was:  # a new talk
            self.dismissed, self.said, self.lines = False, "", []
        if self.state in ("addressed", "closed", "off"):
            self.piece = None

    def take(self, m: dict, now: float) -> None:
        kind, talking = m.get("kind"), self.talking
        if kind == "voice_state":
            self.set(m)
        elif kind == "voice_text" and m.get("who") == "you":
            self.said, self.lines = str(m.get("text") or ""), []
            self.by = "Someone else" if m.get("speaker") not in (None, "owner", "unsure") else "You"
        elif kind == "voice_caption":
            if m.get("on"):  # its last words stay until the panel goes or you speak
                self.lines = [str(x) for x in m.get("lines") or []][-2:]
                self.until = now + STAY_S
        elif kind == "voice_ignored":
            self.ignored, self.ignored_at = str(m.get("why") or ""), now
            if self.ignored == "no face":  # you did call it: worth opening for
                self.dismissed, self.until = False, now + STAY_S
        elif kind == "voice_speak":
            self.flow(now)  # a piece comes a little before the one before it ends: it goes on after that
            left, at = self.piece or ([], now)
            self.piece = (left + [0.25 + float(x) / 2 for x in m.get("samples") or []], at)  # 0..1 of its loudest
        elif kind == "voice_level":
            self.level_at = now
            if self.piece is None:  # while it speaks, the microphone hears mostly that
                self.add(m.get("levels") or [], "you")
        if talking or self.talking:
            self.until = max(self.until, now + STAY_S)

    @property
    def talking(self) -> bool:
        return self.portal or self.state in ("addressed", "thinking", "speaking")

    def shown(self, now: float) -> bool:
        return self.pinned or not self.dismissed and (self.talking or now < self.until)

    def toggle(self) -> None:
        """Alt+V: keep it on screen; again: away, until the next talk."""
        self.pinned = not self.pinned
        self.dismissed = not self.pinned

    def add(self, levels: list, whose: str) -> None:
        """Two levels a column, the louder: made once, so a column never changes as it moves along."""
        for x in levels:
            if self.half is None or self.half[1] != whose:
                self.half = (float(x), whose)
            else:
                self.wave.append((max(self.half[0], float(x)), whose))
                self.half = None

    def flow(self, now: float) -> None:
        """Its own voice reaches the wave as it's heard, not all at once when a piece of it starts."""
        if self.piece is None:
            return
        levels, at = self.piece
        n = max(0, int((now - at) * 50 + 1e-6))
        self.add(levels[:n], "it")
        self.piece = (levels[n:], at + n / 50) if n < len(levels) else None

    def says(self, now: float, name: str) -> tuple[str, str]:
        """(what it's doing, the colour's name)."""
        if not self.on:
            return "Voice is off (features turns it on)", "dim"
        if self.muted:
            return "Muted: it hears nothing", "warn"
        if self.state == "speaking" or self.piece is not None:
            return f"{name} is speaking", "accent-text"
        if self.state == "thinking":
            return "Thinking", "warn"
        if not self.listening:
            return "Not listening" + (f": {self.why}" if self.why else ""), "dim"
        if self.state != "hearing" and now - self.ignored_at < STAY_S:
            if self.ignored == "no face":
                return "Heard you, but you weren't facing the camera", "warn"
            return f'Heard you, but it didn\'t sound meant for {name}: say "{name}" first', "warn"
        if self.portal or self.state == "addressed":
            return ("Hearing you" if self.state == "hearing" else "Listening to you"), "you"
        return f'Waiting for "{name}"', "dim"

    def columns(self, width: int) -> list[tuple[str, str]]:
        """The newest `width` columns, newest last: (three characters, whose)."""
        out = [(column(level), whose) for level, whose in list(self.wave)[-width:]]
        return [(" - ", "")] * (width - len(out)) + out


class VoiceView(Vertical):
    def __init__(self, motion: bool = True):
        super().__init__(id="voice")
        self.talk, self.motion = Talk(), motion

    def compose(self) -> ComposeResult:
        with Horizontal(id="voice-top"):
            yield Static(id="voice-state")
            yield Static(id="voice-keys")
        if self.motion:
            yield Static(id="voice-wave")
        yield Static(id="voice-words")

    def on_mount(self) -> None:
        self.display = False
        self.set_interval(0.1, self.tick)

    def take(self, m: dict) -> None:
        self.talk.take(m, time.time())
        if m.get("kind") != "voice_level":
            self.tick()

    def tick(self) -> None:
        now, talk = time.time(), self.talk
        talk.flow(now)
        show = talk.shown(now)
        if self.display != show:
            self.display = show
        if show and self.is_mounted:
            self.draw_now(now)

    def draw_now(self, now: float) -> None:
        c, talk, width = self.app.c, self.talk, max(20, self.size.width - 4)
        says, colour = talk.says(now, self.app.who)
        self.put("#voice-state", Text(f"● {says}", style=f"bold {c(colour)}", no_wrap=True, overflow="ellipsis"))
        keys = ["[@click=app.voice_mute]" + ("unmute" if talk.muted else "mute") + "[/] Alt+Q"] if talk.on else []
        if talk.state == "speaking" or talk.piece is not None:
            keys.insert(0, "[@click=app.voice_stop]stop talking[/]")
        keys.append(f"[@click=app.voice]{'close' if talk.pinned else 'keep open'}[/] Alt+V")
        self.put("#voice-keys", "   ".join(keys))
        if self.motion:
            wave = Text(no_wrap=True)
            live = talk.piece is not None or now - talk.level_at < FRESH_S
            cols = talk.columns(width) if live else [(" - ", "")] * width
            for y in range(3):
                for chars, whose in cols:
                    tone = "dim" if chars == " - " else "you" if whose == "you" else "accent-text"
                    wave.append(chars[y], style=c(tone))
                wave.append("\n" if y < 2 else "")
            self.put("#voice-wave", wave)
        words = Text(no_wrap=True, overflow="ellipsis")
        if talk.said:
            head = f"{talk.by}: "
            said = textwrap.wrap(head + talk.said, width, max_lines=1 if talk.lines else 2, placeholder=" …")
            words.append("\n".join(said), style=c("fg")).stylize(f"bold {c('you')}", 0, len(head) - 1)
        for i, x in enumerate(talk.lines):
            old = i < len(talk.lines) - 1
            words.append(("\n" if words else "") + x, style=c("dim") if old else f"bold {c('fg')}")
        self.put("#voice-words", words)

    def put(self, where: str, what: str | Text) -> None:
        """Only what changed is drawn again."""
        box = self.query_one(where, Static)
        if getattr(box, "was", None) != (key := (what, what.spans if isinstance(what, Text) else None)):
            box.was = key
            box.update(what)
