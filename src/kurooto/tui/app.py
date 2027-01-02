"""Kurooto's screen in the terminal (0.14.0, "kurooto home"): talk to it, and the dashboard's pages, with its brain
(brain.py) and its eyes on you (eyes.py), the time and today beside them. The first tab of Kurooto Terminal.

Everything comes from the running Kurooto through the dashboard's own API and live stream (client.py); what the pages
say is worked out in pages.py; what it writes is drawn by words.py; talking aloud is voice.py; this file draws the rest
and passes on your keys.
The colours are the dashboard's (look.palette) and change with it, moved apart by tones() until everything can be read
and told from what's next to it: that comes before how it looks.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import shlex
import textwrap
import threading
import time
import uuid
from functools import partial
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

from rich.segment import Segment
from rich.style import Style
from rich.text import Text
from textual import events, on, work
from textual._ansi_sequences import ANSI_SEQUENCES_KEYS
from textual.app import App, ComposeResult, SystemCommand
from textual.binding import Binding
from textual.command import CommandPalette
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.css.query import NoMatches
from textual.message import Message as Msg
from textual.screen import ModalScreen
from textual.strip import Strip
from textual.theme import Theme
from textual.widget import Widget
from textual.widgets import Button, Input, Markdown, OptionList, Static, TextArea
from textual.widgets.option_list import Option

from kurooto import __version__
from kurooto.tui import pages
from kurooto.tui.brain import STEPS, WORK, Brain, work_of
from kurooto.tui.client import Client, Offline, guide
from kurooto.tui.eyes import LONG, Eyes
from kurooto.tui.voice import VoiceView
from kurooto.tui.words import Words, soft, typed

SHOWN = 40  # messages of a chat drawn at first; "earlier messages" adds as many again
FILE_MAX, PART = 20 * 2**20, 2 * 2**20  # as the dashboard's Chat page (web/chat_api.py)
SIDE, LIST = 140, 90  # narrower than this, the right column goes; narrower still, the list of chats
SHORT = 32  # rows: lower than this, no brain and no eyes
BOTH = 26  # rows the brain and the eyes need to be there together


def tones(k: dict[str, str]) -> dict[str, str]:
    """The palette as this screen uses it. Dashboards have shadows and hairlines to part one thing from the next; here
    it's only colour, and a palette's own steps can be too small to see (Void's panels are 1% lighter than its black).
    So each role is moved towards the text's colour, or lighter, until the contrast it needs is there:

        band    behind the top line, your messages, code    1.3 to 1 against the background
        edge    lines between areas, frames                 2.4 to 1
        sel     the row you're on                           1.9 to 1, its text 7 to 1
        dim     times, notes, hints                         5.5 to 1 on band, 4.5 on a picked row (WCAG AA is 4.5)
        fg      what you read                               9 to 1 on band, or as far as the palette goes
    """
    from kurooto.core.palette import contrast, mix, readable

    def away(start: str, to: str, ratio: float) -> str:
        return next((c for i in range(0, 51) if contrast(c := mix(start, to, i / 50), k["bg"]) >= ratio), to)

    out = dict(k)
    out["band"] = away(k["panel"], k["fg"], 1.3)
    out["edge"] = away(k["line"], k["fg"], 2.4)
    out["button"] = away(out["band"], k["fg"], 1.8)
    out["sel"] = away(mix(k["bg"], k["accent"], 0.3), k["accent"], 1.9)
    on = [k["bg"], out["band"]]
    out["fg"] = readable(k["fg"], on, 9.0)
    out["dim"] = readable(readable(k["dim"], on, 5.5), [out["sel"], out["button"]], 4.5)  # a picked row's notes too
    out["on-sel"] = readable(k["fg"], [out["sel"]], 7.0)
    out["you"] = readable(k.get("peach") or k["warn"], on, 5.5)
    for n in ("accent-text", "link", "ok", "warn", "bad"):
        out[n] = readable(k[n], on, 5.5)
    return out


def parts(text: str) -> tuple[str, str]:
    """An AI answer without the "[AI · effort] what you asked" line on top (jobs.header), and its receipt line
    (jobs.receipt) on its own, as the dashboard shows them."""
    lines = str(text or "").strip().split("\n")
    if len(lines) > 1 and re.match(r"\[[^\]\n]{2,80}\] ", lines[0]):
        lines = lines[1:]
    last = lines[-1] if len(lines) > 1 else ""
    receipt = last if last.count(" · ") >= 2 and re.search(r" · [\d.]+ (s|min)\b", last) else ""
    return "\n".join(lines[:-1] if receipt else lines).strip(), receipt


def pasted_file(text: str) -> Path | None:
    """The file a paste names (what a terminal pastes when you drop a file on it), else None."""
    s = text.strip()
    if not s or "\n" in s or len(s) > 1000:
        return None
    if s.startswith("file://"):
        s = unquote(urlparse(s).path)
    elif s[0] in "'\"" or "\\ " in s:
        try:
            parts = shlex.split(s)
        except ValueError:
            return None
        s = parts[0] if len(parts) == 1 else ""
    p = Path(s).expanduser() if s else Path()
    try:
        return p if p.is_absolute() and p.is_file() else None
    except OSError:
        return None


# ------------------------------------------------------------------------------------------------------ the brain
class BrainView(Widget):
    """The being's brain, turning slowly while the window is in front; what Kurooto does lights it up."""

    can_focus = False

    def __init__(self, **kw):
        super().__init__(**kw)
        self.brain = Brain()
        self.step, self.turning, self.frame = 10, True, []

    def on_mount(self) -> None:
        self.set_interval(1 / 2.5, self.tick)

    def tick(self) -> None:
        if not self.is_on_screen or not self.size.width:
            return
        if self.turning and self.app.app_focus:
            self.step = (self.step + 1) % STEPS
        elif self.frame and not any(time.time() - at < 8 for at in self.brain.sparks.values()):
            return
        self.draw_now()

    def draw_now(self) -> None:
        self.frame = self.brain.rows(self.step, self.size.width, self.size.height, time.time())
        self.refresh()

    def on_resize(self) -> None:
        self.draw_now()

    def render_line(self, y: int) -> Strip:
        if y >= len(self.frame):
            return Strip.blank(self.size.width, self.rich_style)
        base = self.rich_style
        return Strip([Segment(t, base + Style(color=c) if c else base) for t, c in self.frame[y]], self.size.width)


class EyeView(Widget):
    """The being's eyes: on your mouse, on what you type, and now and then elsewhere."""

    can_focus = False

    def __init__(self, **kw):
        super().__init__(**kw)
        self.brain = Eyes()
        self.turning, self.frame, self.seen = True, [], 0.0  # seen: when you last did something

    def on_mount(self) -> None:
        self.set_interval(1 / 12, self.tick)

    def glance(self, x: int, y: int) -> None:
        """Look at a place on the screen."""
        r = self.region
        dx, dy = (x - r.x - r.width / 2) / LONG, y - r.y - r.height / 2
        far = (dx * dx + dy * dy) ** 0.5 + 6
        self.brain.look(1.1 * dx / far, 1.1 * dy / far)
        self.seen = time.time()

    def tick(self) -> None:
        now = time.time()
        if not self.is_on_screen or not self.size.width:
            return
        if self.frame and not self.app.app_focus and not any(now - at < 8 for at in self.brain.sparks.values()):
            return  # the window is behind another: nothing moves
        if self.brain.step(now, self.turning, now - self.seen > 6):
            self.draw_now()

    def draw_now(self) -> None:
        self.frame = self.brain.rows(self.size.width, self.size.height, time.time())
        self.refresh()

    def on_resize(self) -> None:
        self.draw_now()

    render_line = BrainView.render_line


# ------------------------------------------------------------------------------------------------------- the chat
class Said(Vertical):
    """One message of a chat."""

    def __init__(self, m: dict, name: str):
        super().__init__(id=f"m-{m['id']}", classes="said you" if m.get("from") == "you" else "said")
        self.m, self.who = m, name

    def compose(self) -> ComposeResult:
        m, you = self.m, self.m.get("from") == "you"
        head = Text("You" if you else self.who, style=f"bold {self.app.c('you' if you else 'accent-text')}")
        extra = [pages.clock(m.get("at") or 0)] + (["edited"] if m.get("edited") else [])
        head.append("  " + ", ".join(x for x in extra if x), style=self.app.c("dim"))
        yield Static(head, classes="who")
        if m.get("title") and m["title"] != self.who:
            yield Static(Text(m["title"], style="bold"), classes="title")
        if you:
            yield Static(Text(typed(m.get("text"))), classes="mine")
        else:
            text, receipt = parts(m.get("text"))
            yield Words(soft(text))
            if receipt:
                yield Static(Text(receipt, style=self.app.c("dim")), classes="receipt")
        for f in [m["file"]] if isinstance(m.get("file"), dict) else m.get("files") or []:
            if isinstance(f, dict):
                yield Static(Text(f"▤ {f.get('name') or 'a file'}", style=self.app.c("link")), classes="file")
        if m.get("buttons"):
            with Horizontal(classes="acts"):
                for i, b in enumerate(m["buttons"]):
                    yield Button(b["label"], id=f"b-{m['id']}-{i}", compact=True)
        links = f"[@click=app.copy('{m['id']}')]copy[/]  [@click=app.reply('{m['id']}')]reply[/]"
        tools = self.app.list.get("tools") or {}
        if you and tools.get("again"):
            links += f"  [@click=app.again('{m['id']}')]ask again[/]"
        if not you and tools.get("branch"):
            links += f"  [@click=app.branch('{m['id']}')]branch[/]"
        yield Static(links, classes="tools")


class Live(Vertical):
    """The answer being written: what it's doing, then the text as it comes."""

    def __init__(self, **kw):
        super().__init__(classes="said", **kw)

    def compose(self) -> ComposeResult:
        yield Static("", classes="who")
        yield Words()

    def say(self, doing: str, text: str) -> None:
        dots = "·" * (1 + int(time.time() * 2) % 3)
        line = Text(self.app.who, style=f"bold {self.app.c('accent-text')}").append(
            f"  {doing} {dots}", style=self.app.c("warn")
        )
        self.query_one(Static).update(line)
        if text != getattr(self, "text", None):
            self.text = text
            self.query_one(Markdown).update(soft(text))


class Composer(TextArea):
    """Where you type. Enter sends; Shift+Enter, Alt+Enter or Ctrl+J starts a new line; / lists the commands."""

    class Send(Msg):
        def __init__(self, text: str):
            super().__init__()
            self.text = text

    async def _on_key(self, event: events.Key) -> None:
        menu = self.app.query_one("#slash", OptionList)
        if menu.display and event.key in ("up", "down", "tab", "enter", "escape"):
            event.stop()
            event.prevent_default()
            if event.key == "up":
                menu.action_cursor_up()
            elif event.key == "down":
                menu.action_cursor_down()
            elif event.key == "escape":
                menu.display = False
            else:
                opt = menu.highlighted_option
                typed = self.text.strip()
                if event.key == "enter" and opt and typed == opt.id:
                    menu.display = False
                    self.post_message(self.Send(self.text))
                elif opt:
                    self.app.fill(opt.id)
            return
        if event.key == "enter":
            event.stop()
            event.prevent_default()
            self.post_message(self.Send(self.text))
            return
        if event.key in ("shift+enter", "alt+enter", "ctrl+j"):
            event.stop()
            event.prevent_default()
            self.insert("\n")
            return
        if event.key == "backspace" and not self.text and (self.app.files or self.app.reply_to):
            self.app.drop_extras()
        await super()._on_key(event)

    async def _on_paste(self, event: events.Paste) -> None:
        f = pasted_file(event.text)
        if f is not None:
            event.stop()
            event.prevent_default()
            self.app.attach(f)
            return
        await super()._on_paste(event)


# ------------------------------------------------------------------------------------------------ small questions
class Ask(ModalScreen):
    """A question with a line to type in."""

    BINDINGS = [Binding("escape", "dismiss", "Cancel")]

    def __init__(self, title: str, value: str = "", hint: str = ""):
        super().__init__()
        self.ask_title, self.value, self.hint = title, value, hint

    def compose(self) -> ComposeResult:
        with Vertical(classes="box"):
            yield Static(Text(self.ask_title, style="bold"))
            if self.hint:
                yield Static(Text(self.hint.replace(chr(96), ""), style=self.app.c("dim")), classes="hint")
            yield Input(self.value)
            yield Static(Text("Enter saves, Esc leaves it as it is", style=self.app.c("dim")), classes="hint")

    @on(Input.Submitted)
    def done(self, e: Input.Submitted) -> None:
        e.stop()
        self.dismiss(e.value)


class Pick(ModalScreen):
    """A question with a list of answers."""

    BINDINGS = [Binding("escape", "dismiss", "Cancel")]

    def __init__(self, title: str, options: list, now: object = None):
        super().__init__()
        self.ask_title, self.options, self.now = title, options, now

    def compose(self) -> ComposeResult:
        with Vertical(classes="box"):
            yield Static(Text(self.ask_title, style="bold"))
            yield OptionList(*[Option(Text(("● " if v == self.now else "○ ") + str(says))) for v, says in self.options])

    def on_mount(self) -> None:
        at = next((i for i, (v, _) in enumerate(self.options) if v == self.now), 0)
        self.query_one(OptionList).highlighted = at

    @on(OptionList.OptionSelected)
    def done(self, e: OptionList.OptionSelected) -> None:
        e.stop()
        self.dismiss((self.options[e.option_index][0],))


# ------------------------------------------------------------------------------------------------------ the pages
class Page(Horizontal):
    """A page: a list with a search box on the left, what's picked and its buttons on the right."""

    def __init__(self, key: str):
        super().__init__(id=f"page-{key}", classes="page")
        self.key, self.rows, self.seen, self.row = key, [], [], None

    def compose(self) -> ComposeResult:
        with Vertical(classes="list"):
            yield Input(placeholder=f"Search {self.key}", classes="find")
            yield OptionList(classes="rows")
        with VerticalScroll(classes="detail"):
            yield Words()
            yield Horizontal(classes="acts")

    def show(self, rows: list[pages.Row]) -> None:
        self.rows = rows
        self.draw_rows()

    def draw_rows(self) -> None:
        box = self.query_one(OptionList)
        keep, top = self.row.id if self.row else None, box.scroll_y
        self.seen = pages.match(self.rows, self.query_one(Input).value)
        box.clear_options()
        box.add_options([Option(self.app.row_text(r, box.size.width - 4), id=r.id, disabled=r.head) for r in self.seen])
        at = next((i for i, r in enumerate(self.seen) if r.id == keep), None)
        if at is None:
            at = next((i for i, r in enumerate(self.seen) if not r.head), None)
        box.highlighted = at
        box.scroll_to(y=top, animate=False)
        self.open(self.seen[at] if at is not None else None)

    def open(self, row: pages.Row | None) -> None:
        old, self.row = self.row, row
        empty = "Nothing matches." if self.rows else pages.EMPTY.get(self.key, "") if self.app.up else pages.AWAY
        text = row.detail if row else empty
        if old is None or row is None or old != row:
            self.query_one(Markdown).update(text)
            acts = self.query_one(".acts", Horizontal)
            acts.remove_children()
            if row:
                acts.mount(*[Button(a.label, compact=True, name=str(i)) for i, a in enumerate(row.acts)])

    def on_resize(self) -> None:
        if self.rows:
            self.call_after_refresh(self.draw_rows)

    @on(Input.Changed, ".find")
    def searching(self, e: Input.Changed) -> None:
        e.stop()
        self.draw_rows()

    @on(Input.Submitted, ".find")
    def found(self, e: Input.Submitted) -> None:
        e.stop()
        self.query_one(OptionList).focus()

    @on(OptionList.OptionHighlighted)
    def moved(self, e: OptionList.OptionHighlighted) -> None:
        e.stop()
        row = next((r for r in self.seen if r.id == e.option_id), None)
        if row and row != self.row:
            self.open(row)

    @on(OptionList.OptionSelected)
    def chosen(self, e: OptionList.OptionSelected) -> None:
        e.stop()
        if self.row and self.row.acts:
            self.app.do(self.row.acts[0], self)

    @on(Button.Pressed)
    def pressed(self, e: Button.Pressed) -> None:
        e.stop()
        if self.row and e.button.name:
            self.app.do(self.row.acts[int(e.button.name)], self)


class Today(VerticalScroll):
    def __init__(self):
        super().__init__(id="page-today", classes="page")

    def compose(self) -> ComposeResult:
        yield Words()


# ----------------------------------------------------------------------------------------------------- the screen
CSS = """
Screen { background: $k-bg; color: $k-fg; layout: vertical; }
#top { height: auto; background: $k-band; }
#brand { width: auto; padding: 0 2; }
#due { width: auto; padding: 0 2; color: $k-dim; link-color: $k-warn; link-style: bold; }
#nav { width: 1fr; height: auto; color: $k-dim; link-color: $k-dim; link-style: none;
  link-color-hover: $k-on-sel; link-background-hover: $k-sel; link-style-hover: none; }
#body { height: 1fr; } #main { width: 1fr; height: 1fr; }
.page { display: none; height: 1fr; width: 1fr; }
.page.on { display: block; }
#page-chat.on, Page.on { layout: horizontal; }
#chats, .list { padding: 1 1; height: 1fr; border-right: solid $k-edge; }
#chats { width: 34; } .list { width: 2fr; min-width: 34; max-width: 72; }
#talk { width: 1fr; height: 1fr; }
#side { width: 50; height: 1fr; padding: 1 1 0 1; border-left: solid $k-edge; }
#eyes, #brain { width: 1fr; }
#doing { height: 1; text-align: center; margin-bottom: 1; }
#clock { height: 3; padding: 0 1; } #next { height: auto; margin-top: 1; padding: 0 1; }
OptionList { background: transparent; border: none; padding: 0; height: 1fr; scrollbar-size-vertical: 1; }
OptionList:focus { border: none; background: transparent; }
#chats:focus { border: none; border-right: solid $k-edge; }
OptionList > .option-list--option { padding: 0 1; color: $k-fg; }
OptionList > .option-list--option-highlighted { background: $k-button; color: $k-fg; text-style: none; }
OptionList:focus > .option-list--option-highlighted { background: $k-sel; color: $k-on-sel; text-style: none; }
OptionList > .option-list--option-hover { background: $k-band; }
OptionList > .option-list--option-disabled { color: $k-dim; text-style: none; }
* { scrollbar-color: $k-edge; scrollbar-color-hover: $k-accent; scrollbar-color-active: $k-accent;
  scrollbar-background: $k-bg; scrollbar-background-hover: $k-bg; scrollbar-background-active: $k-bg; }
VerticalScroll { scrollbar-size-vertical: 1; }
#log { height: 1fr; padding: 1 2 0 2; }
.said { height: auto; margin-bottom: 1; max-width: 112; padding: 0 2 0 1; border-left: outer $k-accent; }
.said .who, .title, .file, .receipt { height: auto; }
.said.you { background: $k-band; border-left: outer $k-you; }
.said .tools { height: 1; color: $k-bg; link-color: $k-bg; link-style: none; link-color-hover: $k-on-sel;
  link-background-hover: $k-sel; link-style-hover: none; }
.said:hover .tools { link-color: $k-dim; } .said.you .tools { color: $k-band; link-color: $k-band; }
.said.you:hover .tools { link-color: $k-dim; }
Markdown { background: transparent; padding: 0; margin: 0; height: auto; color: $k-fg; link-color: $k-link; }
MarkdownBlock { color: $k-fg; } MarkdownParagraph { margin: 0 0 1 0; }
MarkdownBlock > .code_inline { background: $k-button; color: $k-fg; }
MarkdownH1, MarkdownH2, MarkdownH3, MarkdownH4, MarkdownH5, MarkdownH6 { content-align: left middle;
  color: $k-accent-text; text-style: bold; margin: 0 0 1 0; padding: 0; background: transparent; border: none; }
MarkdownFence { background: $k-band; margin: 0 0 1 0; }
MarkdownBlockQuote { background: transparent; border-left: outer $k-edge; padding: 0 1; }
MarkdownBullet { color: $k-accent-text; }
Words > MarkdownBlock:last-child { margin-bottom: 0; }
Formula { margin: 0 0 1 0; padding: 0 0 0 3; }
.acts { height: auto; margin: 1 0; } .said .acts { margin-bottom: 0; } .receipt { margin-top: 1; }
MarkdownList Vertical > MarkdownBlock:last-child { margin-bottom: 0; }
Button { background: $k-button; color: $k-fg; border: none; min-width: 6; width: auto; height: 1; padding: 0 2;
  margin-right: 1; text-style: none; }
Button:hover { background: $k-sel; color: $k-on-sel; }
Button:focus { background: $k-accent; color: $k-accent-contrast; text-style: bold; }
Button:disabled { color: $k-dim; opacity: 1; }
.detail { width: 3fr; padding: 1 3; }
Input { background: $k-band; color: $k-fg; border: none; height: 1; padding: 0 1; margin-bottom: 1; }
Input:focus { border: none; background: $k-button; } Input > .input--placeholder { color: $k-dim; }
#slash { display: none; height: auto; max-height: 14; margin: 0 1; border: round $k-edge; }
#extras { height: auto; padding: 0 3; color: $k-dim; display: none; }
#write { height: auto; margin: 0 1; padding: 0 1; border: round $k-edge; border-subtitle-color: $k-dim;
  border-subtitle-background: $k-bg; }
#write:focus-within { border: round $k-accent; }
#prompt { width: 2; height: 1; color: $k-accent-text; text-style: bold; }
Composer { background: $k-bg; color: $k-fg; border: none; height: auto; min-height: 1; max-height: 10; padding: 0; }
Composer:focus { border: none; } Composer .text-area--cursor-line { background: $k-bg; }
Composer > .text-area--placeholder { color: $k-dim; }
Composer > .text-area--cursor { background: $k-accent-text; color: $k-bg; }
#say { height: auto; padding: 0 3; color: $k-accent-text; display: none; } #say.bad { color: $k-bad; }
#caption { display: none; height: 3; padding: 0 2; border-top: solid $k-edge; color: $k-fg; }
#voice { display: none; height: auto; padding: 0 2; border-top: solid $k-edge; }
#voice-top { height: 1; } #voice-state { width: 1fr; }
#voice-keys { width: auto; color: $k-dim; link-color: $k-dim; link-color-hover: $k-on-sel;
  link-background-hover: $k-sel; link-style-hover: none; }
#voice-wave { height: 3; } #voice-words { height: 3; }
#off { display: none; height: auto; padding: 1 2; background: $k-band; color: $k-warn; link-color: $k-warn; }
#page-today { padding: 1 3; }
.narrow #side { display: none; }
.tiny #chats, .tiny #brand { display: none; } .tiny #nav { padding: 0 1; } .tiny .detail { padding: 1 1; }
.nolist #chats { display: none; }
ModalScreen { align: center middle; background: $k-bg 60%; }
.box { width: 76; max-width: 90%; height: auto; max-height: 80%; padding: 1 2;
  background: $k-bg; border: round $k-accent; }
.box Input { margin: 1 0; } .box OptionList { height: auto; max-height: 20; margin-top: 1; } .hint { height: auto; }
CommandPalette { background: $k-bg 60%; } CommandPalette SearchIcon { display: none; }
CommandPalette > Vertical { width: 84; max-width: 95%; background: $k-bg; }
CommandPalette #--input, CommandPalette #--input.--list-visible { height: 3; border: round $k-accent; padding: 0 1; }
CommandPalette CommandInput, CommandPalette CommandInput:focus { background: $k-bg; border: none; height: 1; }
CommandPalette CommandList, CommandPalette CommandList:focus { border: round $k-edge; background: $k-bg; }
"""


class Home(App):
    CSS = CSS
    TITLE = "Kurooto"
    ENABLE_COMMAND_PALETTE = True
    COMMAND_PALETTE_BINDING = "ctrl+k"
    COLOURS = "bg band edge button sel on-sel fg dim you accent accent-text accent-contrast link ok warn bad".split()
    BINDINGS = [
        *[Binding(f"alt+{k}", f"page('{key}')", says, show=False, priority=True) for key, says, k in pages.PAGES],
        Binding("alt+g", "page('projects')", show=False, priority=True),  # the dashboard's letters for these two
        Binding("alt+u", "page('memory')", show=False, priority=True),
        Binding("ctrl+n", "new", "New chat", show=False, priority=True),
        Binding("ctrl+b", "chats", "Show or hide the chats", show=False, priority=True),
        Binding("alt+x", "stop", "Stop the answer", show=False, priority=True),
        Binding("alt+v", "voice", "Keep the voice panel open", show=False, priority=True),
        Binding("alt+q", "voice_mute", "Mute or unmute the voice", show=False, priority=True),
        Binding("escape", "back", "Back to typing", show=False),
        Binding("ctrl+q", "quit", "Close", show=False),
        Binding("pageup", "up", show=False),
        Binding("pagedown", "down", show=False),
        Binding("slash", "find", show=False),
    ]

    def __init__(
        self,
        client: Client | None = None,
        colours: dict | None = None,
        brain: bool = True,
        motion: bool = True,
        eyes: bool = True,
        clock: bool = True,
        voice: bool = True,
    ):
        from kurooto.modules.terminal.look import KURO

        self.k = {**KURO, **(colours or {})}
        self.t = tones(self.k)
        super().__init__()
        self.client = client or Client()
        self.with_brain, self.with_eyes, self.motion, self.with_clock = brain, eyes, motion, clock
        self.with_voice, self.muted = voice, False
        self.sparks: dict[str, float] = {}  # work -> when it last happened: the brain and the eyes light up together
        self.rows, self.day = 0, 0  # the window's height; the lines today's list takes beside the chat (share())
        self.mind: dict = {}  # asleep, focus (mind/status.py)
        self.minute = ""
        self.page, self.sid, self.who, self.n = "chat", "main", "Kurooto", SHOWN
        self.list: dict = {}
        self.body: dict = {}
        self.held: dict = {}
        self.board: dict = {}
        self.msgs: list[dict] = []
        self.more, self.first, self.fetching = False, "", False  # (0.16.11) older messages still on the computer
        self.streams: dict[str, str] = {}
        self.jobs: dict[str, str] = {}
        self.commands: list[dict] = []
        self.files: list[dict] = []
        self.reply_to = ""
        self.up = True

    # ----------------------------------------------------------------------------------------------- colours
    def c(self, name: str) -> str:
        return self.t.get(name, self.t["fg"])

    def get_css_variables(self) -> dict[str, str]:
        return {**super().get_css_variables(), **{f"k-{n}": self.t[n] for n in self.COLOURS}}

    def paint(self, colours: dict) -> None:
        new = {k.lstrip("-"): v for k, v in colours.items() if re.fullmatch(r"#[0-9a-fA-F]{6}", str(v))}
        if not {**self.k, **new} == self.k:
            self.k.update(new)
            self.t = tones(self.k)
            self.theme_now()
            self.draw_all()

    def theme_now(self) -> None:
        k, dark = self.t, sum(int(self.k["bg"][i : i + 2], 16) for i in (1, 3, 5)) < 380
        name = f"kurooto-{abs(hash(tuple(sorted(k.items()))))}"
        self.register_theme(
            Theme(name, primary=k["accent"], secondary=k["accent-text"], accent=k["accent-text"], foreground=k["fg"],
                  background=k["bg"], surface=k["band"], panel=k["band"], success=k["ok"], warning=k["warn"],
                  error=k["bad"], dark=dark)
        )  # fmt: skip
        self.theme = name
        for v in self.query(EyeView):
            v.brain.colours(k["edge"], k["fg"], k["accent-text"], k["bg"])
        for v in self.query(BrainView):
            v.brain.dark, v.brain.light = k["edge"], k["accent-text"]

    # ------------------------------------------------------------------------------------------------ layout
    def compose(self) -> ComposeResult:
        with Horizontal(id="top"):
            yield Static(id="brand")
            yield Static(id="nav")
            yield Static(id="due")
        yield Static("Kurooto isn't running. [@click=app.start]Start it[/], or run: kurooto start", id="off")
        with Horizontal(id="body"):
            with Vertical(id="main"):
                with Horizontal(id="page-chat", classes="page on"):
                    yield OptionList(id="chats")
                    with Vertical(id="talk"):
                        yield VerticalScroll(id="log")
                        yield OptionList(id="slash")
                        yield Static(id="extras")
                        yield Static(id="say")
                        with Horizontal(id="write"):
                            yield Static("❯", id="prompt")
                            yield Composer(placeholder="Talk to Kurooto, or / for everything it can do", compact=True)
                yield Today()
                for key, _, _ in pages.PAGES[2:]:
                    yield Page(key)
                if self.with_voice:
                    yield VoiceView(self.motion)
            with Vertical(id="side"):
                if self.with_brain:
                    yield BrainView(id="brain")
                if self.with_eyes:
                    yield EyeView(id="eyes")
                if self.with_brain or self.with_eyes:
                    yield Static(id="doing")
                if self.with_clock:
                    yield Static(id="clock")
                yield Static(id="next")
        yield Static(id="caption")

    def on_mount(self) -> None:
        self.theme_now()
        for v in self.views:
            v.turning, v.brain.sparks = self.motion, self.sparks
        self.query_one("#write").border_subtitle = "Enter sends · Shift+Enter new line · Ctrl+K go anywhere"
        log = self.query_one("#log", VerticalScroll)
        self.watch(log, "scroll_y", self.scrolled, init=False)
        self.query_one("#slash").can_focus = False
        self.query_one("#log").can_focus = False
        self.draw_nav()
        self.draw_top()
        self.query_one(Composer).focus()
        threading.Thread(target=self.client.listen, args=(self.from_line,), daemon=True, name="kurooto-screen").start()
        self.set_interval(0.5, self.tick)
        self.set_interval(30, self.look)
        self.load(True)
        self.look()

    def on_resize(self, e: events.Resize) -> None:
        self.screen.set_class(e.size.width < SIDE, "narrow")
        self.screen.set_class(e.size.width < LIST, "tiny")
        self.rows = e.size.height
        self.share()
        self.draw_nav()
        self.draw_top()

    def share(self) -> None:
        """The brain and the eyes get what the clock, three requests and today's list leave of the column: nothing you
        read is pushed off it. Too little for both: the eyes."""
        rows, both = self.rows or self.size.height, self.with_brain and self.with_eyes
        room = max(13, rows - 10 - 3 * self.with_clock - self.day)
        for v in self.views:
            brain = isinstance(v, BrainView)
            if both and room >= BOTH:
                v.styles.height = min(20, room // 2 if brain else room - room // 2)
            else:
                v.styles.height = min(20, room)
            v.display = rows >= SHORT and not (brain and both and room < BOTH)

    async def on_event(self, event: events.Event) -> None:
        if isinstance(event, events.MouseMove) and self.with_eyes and self.is_mounted:
            for eyes in self.query(EyeView):
                eyes.glance(event.screen_x, event.screen_y)
        await super().on_event(event)

    def on_unmount(self) -> None:
        self.client.stop.set()

    def tick(self) -> None:
        try:
            if self.query("#live"):
                self.draw_live()
            if self.views:
                self.draw_doing()
            if self.minute != time.strftime("%H:%M"):
                self.draw_clock()
                self.draw_top()
        except NoMatches:  # the screen is closing: some of it is gone already
            pass

    @property
    def views(self) -> list[BrainView | EyeView]:
        return [*self.query(BrainView), *self.query(EyeView)]

    # ------------------------------------------------------------------------------------------------ asking
    async def ask(self, path: str, body: dict | None = None) -> dict:
        try:
            return await asyncio.to_thread(self.client.ask, path, body)
        except Offline:
            return {"ok": False, "offline": True, "note": "Kurooto didn't answer. Is it running?"}

    @work(group="look", exclusive=True)
    async def look(self) -> None:
        got = await self.ask("look")
        if got.get("vars"):
            self.paint(got["vars"])
        got = await self.ask("board")
        if not got.get("offline"):
            self.board = got
            self.draw_side()
        got = await self.ask("mind/status")
        if not got.get("offline"):
            self.mind = got

    @work(group="list", exclusive=True)
    async def load(self, thread: bool = False) -> None:
        got = await self.ask("chat")
        if got.get("offline"):
            return
        if "sessions" not in got:
            self.say(
                got.get("note") or got.get("message") or "Chat is off: turn on Phone calls or Chat in features.", True
            )
            return
        self.list, self.who = got, got.get("name") or "Kurooto"
        if self.sid != "main" and not any(s["id"] == self.sid for s in got["sessions"]):
            self.sid, thread = "main", True
        self.draw_chats()
        self.held = await self.ask("waiting")
        self.draw_top()
        if self.page == "waiting":
            self.query_one("#page-waiting", Page).show(pages.waiting(self.list, self.held))
        if not self.commands:
            self.commands = (await self.ask("chat/commands")).get("commands") or []
        if thread:
            self.open_chat(self.sid)
        self.draw_live()

    @work(group="thread", exclusive=True)
    async def open_chat(self, sid: str) -> None:
        self.sid, self.n = sid, SHOWN
        got = await self.ask(f"chat/thread?session={quote(sid)}")
        if self.sid != sid or got.get("offline"):
            return
        page = got.get("msgs") or []
        self.more, self.first = bool(got.get("more")), page[0]["id"] if page else ""
        self.msgs = [m for m in page if not m.get("deleted")]
        await self.draw_log()
        self.draw_chats()
        self.read()

    @work(group="read")
    async def read(self) -> None:
        if self.msgs and self.page == "chat":
            await self.ask("chat/op", {"op": "read", "session": self.sid, "upto": self.msgs[-1]["id"]})

    # ----------------------------------------------------------------------------------------------- drawing
    def draw_all(self) -> None:
        self.draw_nav()
        self.draw_top()
        self.draw_chats()
        self.draw_clock()
        self.draw_side()

    def draw_nav(self) -> None:
        """The pages: the one that's open filled in, each other one with the letter that opens it (Alt and it)."""
        out, pad = [], " " if self.size.width >= SIDE else ""
        for key, says, k in pages.PAGES:
            i = says.index(k)
            word = f"{pad}{says[:i]}[u {self.c('accent-text')}]{says[i]}[/]{says[i + 1 :]}{pad}"
            if key == self.page:
                out.append(f"[bold {self.c('accent-contrast')} on {self.c('accent')}] {says} [/]")
            else:
                out.append(f"[@click=app.page('{key}')]{word}[/]")
        self.query_one("#nav", Static).update(" ".join(out))

    def draw_top(self) -> None:
        t = Text(self.who.upper(), style=f"bold {self.c('accent-text')}")
        t.append(f" {__version__}", style=self.c("dim"))
        self.query_one("#brand", Static).update(t)
        n = len(self.list.get("waiting") or []) + int(self.held.get("proposals") or 0)
        due = "[@click=app.voice_mute]voice muted[/] Alt+Q" if self.muted else ""
        if n:
            due += "   " * bool(due) + f"[@click=app.page('waiting')]{n} wait{'s' if n == 1 else ''} for you[/]"
        if self.size.width < SIDE or not self.with_clock:  # no room for the big clock, or it's off
            due += ("   " if due else "") + time.strftime("%H:%M")
        self.query_one("#due", Static).update(due)

    def draw_clock(self) -> None:
        """The time in big figures, with the day beside it."""
        self.minute = time.strftime("%H:%M")
        for box in self.query("#clock"):
            t, day = Text(no_wrap=True), time.localtime()
            says = (time.strftime("%A"), f"{day.tm_mday} " + time.strftime("%B"), "")
            for i, line in enumerate(pages.figures(self.minute)):
                t.append(line, style=self.c("fg")).append("   " + says[i] + "\n" * (i < 2), style=self.c("dim"))
            box.update(t)

    def row_text(self, r: pages.Row, width: int) -> Text:
        if r.head:
            return Text(r.title, style=f"bold {self.c('accent-text')}")
        t = Text(no_wrap=True, overflow="ellipsis")
        if r.mark:
            t.append(r.mark + " ", style=self.c(r.tone))
        room = max(8, width - t.cell_len - (len(r.note) + 2 if r.note else 0))
        name = Text(pages.clip(r.title, 200))
        name.truncate(room, overflow="ellipsis", pad=bool(r.note))
        t.append_text(name)
        if r.note:
            t.append("  " + r.note, style=self.c("dim"))
        return t

    def draw_chats(self) -> None:
        if not self.list:
            return
        box = self.query_one("#chats", OptionList)
        top = box.scroll_y
        rows = [pages.Row("new", "New chat", mark="+", tone="accent-text")]
        if self.list.get("fresh"):
            rows.append(pages.Row("fresh", "Fresh chat", mark="+", tone="accent-text"))
        rows.append(pages.Row("gap", "", head=True))
        rows += pages.chats(self.list)
        self.chat_rows = rows
        box.clear_options()
        opts = []
        for i, r in enumerate(rows):
            t = self.row_text(r, 29)
            if r.head and r.title:
                t = Text("\n").append_text(t)
            if r.id == self.sid:
                t.stylize("bold")
            opts.append(Option(t, id=f"{r.id}" if not r.head else f"head-{i}", disabled=r.head))
        box.add_options(opts)
        box.highlighted = next((i for i, r in enumerate(rows) if r.id == self.sid), None)
        box.scroll_to(y=top, animate=False)

    async def draw_log(self, keep: str = "") -> None:
        """The open chat's last `n` messages; keep: a message to hold in view (else its end)."""
        log = self.query_one("#log", VerticalScroll)
        with self.batch_update():
            await log.remove_children()
            more = len(self.msgs) - self.n
            parts: list[Widget] = []
            if more > 0 or self.more:
                says = f"{more} earlier messages" if more > 0 and not self.more else "earlier messages"
                parts.append(Static(f"[@click=app.earlier]{says}[/]", classes="hint", id="earlier"))
            if not self.msgs:
                parts.append(Static(Text(self.hello(), style=self.c("dim")), id="hello"))
            parts += [Said(m, self.who) for m in self.msgs[-self.n :]]
            await log.mount(*parts)
        self.draw_live()
        if keep and self.query(f"#m-{keep}"):
            self.call_after_refresh(log.scroll_to_widget, self.query_one(f"#m-{keep}"), animate=False, top=True)
        else:
            self.call_after_refresh(log.scroll_end, animate=False)

    def hello(self) -> str:
        if self.sid == "main":
            return "This chat is the same one as on your phone and the dashboard. Its own messages land here too."
        return "What are we working on? Type / to see everything Kurooto can do."

    def near_end(self) -> bool:
        log = self.query_one("#log", VerticalScroll)
        return log.max_scroll_y - log.scroll_y < 4

    @work(group="msgs")
    async def upsert(self, m: dict, update: bool = False) -> None:
        """A message that's new, or that changed."""
        log, end = self.query_one("#log", VerticalScroll), self.near_end()
        at = next((i for i, x in enumerate(self.msgs) if x["id"] == m["id"]), None)
        old = self.query(f"#m-{m['id']}")
        if m.get("deleted"):
            self.msgs = [x for x in self.msgs if x["id"] != m["id"]]
            await old.remove()
            return
        if at is None and update and (self.more or len(self.msgs) > self.n):
            return  # a change to one further up that isn't drawn
        if at is None:
            self.msgs.append(m)
            await self.query("#hello").remove()
        else:
            if self.msgs[at] == m and old:
                return
            self.msgs[at] = m
        new = Said(m, self.who)
        if old:
            before = log.children.index(old.first())
            await old.remove()
            await log.mount(new, before=before if before < len(log.children) else None)
        elif at is None:
            await log.mount(new, before="#live" if self.query("#live") else None)
        if end:
            self.call_after_refresh(log.scroll_end, animate=False)
        self.read()

    def draw_live(self) -> None:
        """The bubble of an answer that's coming, in the chat that's open."""
        busy = self.sid in (self.list.get("working") or [])
        here = self.query("#live")
        if not busy:
            here.remove()
            return
        end = self.near_end()
        if not here:
            self.query_one("#log").mount(Live(id="live"))
            self.call_after_refresh(self.draw_live)
            return
        text = self.streams.get(self.sid, "")
        job = next((j for j in self.body.get("jobs") or [] if str(j["id"]) == str(self.jobs.get(self.sid))), {})
        steps = [pages.step(s) for s in job.get("steps") or []]
        doing = "writing" if text else steps[-1] if steps else "thinking"
        live = here.first(Live)
        if live.children:
            live.say(doing, text)
        if end:
            self.call_after_refresh(self.query_one("#log", VerticalScroll).scroll_end, animate=False)

    def draw_doing(self) -> None:
        """What the lights in the brain and the eyes are; else what it's up to. The lids and the slit too."""
        now, t = time.time(), Text(no_wrap=True, overflow="ellipsis")
        lit = [w for w, at in sorted(self.sparks.items(), key=lambda kv: -kv[1]) if now - at < 7]
        busy = bool(self.list.get("working")) or any(j.get("status") == "running" for j in self.body.get("jobs") or [])
        glance = (self.mind.get("look") or {}).get("status") is not False and self.mind.get("on") is not False
        away = "asleep" if self.mind.get("asleep") else "your focus time, eyes shut" if self.mind.get("focus") else ""
        for w in lit[:3]:
            t.append("  " if t else "").append("● ", style=WORK[w][1]).append(WORK[w][0], style=self.c("fg"))
        near = False
        for v in self.query(EyeView):
            near = now - v.seen < 6
            v.brain.want = 1.0 if not (glance and away) else 0.45 if near else 0.0  # someone's there: half an eye
            if not self.up:  # it isn't running, so it isn't looking
                v.brain.want = 0.0
            v.brain.want_wide = 0.36 if busy else 0.24
        for v in self.query(BrainView):  # nor thinking
            v.turning = self.motion and self.up
        if not lit:
            says = "not running" if not self.up else away if glance and away else "thinking" if busy else ""
            t.append(says or ("watching" if near else "resting"), style=self.c("dim"))
        self.query_one("#doing", Static).update(t)

    def draw_side(self) -> None:
        """What it's doing now and what's still to come today; everything that happened is on the activity page."""
        t, dim, width = Text(), self.c("dim"), 45

        def group(name: str, rows: list[tuple[str, str]]) -> None:
            if not rows:
                return
            if t:
                t.append("\n")
            t.append(name + " ", style=f"bold {self.c('accent-text')}")
            t.append("─" * (width - len(name) - 1) + "\n", style=self.c("edge"))
            for left, right in rows:
                t.append(f"{left:<7}", style=dim).append(pages.clip(right, width - 8) + "\n", style=self.c("fg"))

        if self.board.get("won"):  # it won this screen in a bet (alive/bets.py)
            t.append(textwrap.fill(str(self.board["won"]), width) + "\n", style=self.c("accent-text"))
        run = [j for j in self.body.get("jobs") or [] if j.get("status") in ("running", "queued")][:3]
        group("Now", [("◐" if j["status"] == "running" else "◌", j.get("title") or "") for j in run])
        today = [(str(i.get("at") or ""), i.get("what") or "") for i in pages.coming(self.board)[:6]]
        group("Today", today)
        t.rstrip()
        self.query_one("#next", Static).update(t)
        won = textwrap.wrap(str(self.board.get("won") or ""), width)
        if self.day != (day := len(today) + bool(today) + len(won)):
            self.day = day
            self.share()

    def say(self, text: str, bad: bool = False) -> None:
        """A line above where you type (in chat), or a note in the corner (elsewhere). Empty clears it."""
        box = self.query_one("#say", Static)
        box.display = bool(text) and self.page == "chat"
        box.set_class(bad, "bad")
        box.update(Text(str(text or "")))
        if text and self.page != "chat":
            self.notify(str(text), severity="error" if bad else "information", markup=False)

    # --------------------------------------------------------------------------------------- the live stream
    def from_line(self, m: dict) -> None:
        try:
            self.call_from_thread(self.live, m)
        except (RuntimeError, NoMatches):  # the screen is closing
            pass

    def spark(self, kind: str) -> None:
        if kind in WORK:
            self.sparks[kind] = time.time()

    def live(self, m: dict) -> None:
        t = m.get("t")
        if t == "line":
            if m["up"] and not self.up:
                self.load(True)
            self.up = bool(m["up"])
            self.look_voice()
            self.query_one("#off").display = not self.up
        elif t == "body":
            self.body = m
            if any(j.get("status") == "running" for j in m.get("jobs") or []):
                self.spark("think")
            self.draw_side()
            if self.page in ("jobs", "schedule"):
                self.query_one(f"#page-{self.page}", Page).show(getattr(pages, self.page)(m))
        elif t == "event":
            self.spark(work_of(str(m.get("kind") or "")))
            if m.get("kind") in ("voice_mute", "voice_listening"):  # here or anywhere else
                self.look_voice()
        elif t == "mind" and m.get("kind") == "status":
            self.mind = {**self.mind, **m}
        elif t == "chat":
            self.chat_event(m)
        elif t == "voice" and self.with_voice:
            self.query_one(VoiceView).take(m)
            if m.get("kind") == "voice_text" and m.get("who") == "you":
                self.spark("hear")
            elif m.get("kind") == "voice_caption" and m.get("on"):
                self.spark("speak")
            elif m.get("kind") == "voice_state" and m.get("state") == "off":
                self.look_voice()  # muted, or why not
        elif t == "voice" and m.get("kind") == "voice_caption":
            self.caption(m)

    @work(group="voice", exclusive=True)
    async def look_voice(self) -> None:
        """Whether Voice is on, muted, listening: asked when the screen connects and when that may have changed."""
        got = await self.ask("voice") if self.up else {}
        if self.muted != (muted := bool(got.get("on") and got.get("muted"))):
            self.muted = muted
            self.draw_top()
        for view in self.query(VoiceView):
            if self.up:
                view.talk.status(got)
            else:
                view.talk.set({"state": "off", "why": "not running"})
            view.tick()

    def caption(self, m: dict) -> None:
        """(0.16.1, voice.captions.on) What it says aloud, as it says it: the line before (dim) and the one it's on."""
        lines = [str(x) for x in m.get("lines") or []][-2:] if m.get("on") else []
        text = Text(no_wrap=True, overflow="ellipsis")
        for i, x in enumerate(lines):
            text.append(("\n" if i else "") + x, style=self.c("dim") if i < len(lines) - 1 else "bold")
        box = self.query_one("#caption", Static)
        box.update(text)
        box.display = bool(lines)
        if lines:
            self.spark("speak")

    def chat_event(self, m: dict) -> None:
        kind = m.get("kind")
        if kind == "stream":
            self.streams[m["session"]] = m.get("text") or ""
            self.spark("speak")
            if m["session"] == self.sid:
                self.draw_live()
            return
        if kind == "msg" and m.get("msg"):
            msg = m["msg"]
            sid = msg.get("session") or "main"
            if msg.get("from") != "you":
                self.streams.pop(sid, None)
            self.spark("hear" if msg.get("from") == "you" else "speak")
            if sid == self.sid:
                self.upsert(msg, bool(m.get("update")))
        elif kind == "status":
            busy = set(self.list.get("working") or [])
            if m.get("state") == "working":
                busy.add(m["session"])
                if m.get("job"):
                    self.jobs[m["session"]] = str(m["job"])
            else:
                busy.discard(m["session"])
                self.jobs.pop(m["session"], None)
                self.streams.pop(m["session"], None)
            self.list["working"] = list(busy)
            self.draw_live()
        self.soon()

    def soon(self) -> None:
        if getattr(self, "_soon", None):
            self._soon.stop()
        self._soon = self.set_timer(0.4, self.load)

    # ------------------------------------------------------------------------------------------------- typing
    @on(TextArea.Changed)
    def typed(self) -> None:
        box, menu = self.query_one(Composer), self.query_one("#slash", OptionList)
        text = box.text
        for eyes in self.query(EyeView) if text else ():  # it watches what you type
            eyes.glance(*box.cursor_screen_offset)
        m = re.fullmatch(r"/(\S*)", text)
        hits = []
        if m and self.commands:
            q = m[1].lower()
            starts = [c for c in self.commands if c["name"].lower().startswith(q)]
            hits = starts + [
                c for c in self.commands if c not in starts and q and q in f"{c['name']} {c['help']}".lower()
            ]
        menu.clear_options()
        for c in hits:
            t = Text(no_wrap=True, overflow="ellipsis").append(f"/{c['name']:<14} ", style=self.c("accent-text"))
            t.append(pages.clip(c["help"], max(20, menu.parent.size.width - 26)))
            menu.add_option(Option(t, id="/" + c["name"]))
        menu.display = bool(hits)
        if hits:
            menu.highlighted = 0

    def fill(self, command: str) -> None:
        box = self.query_one(Composer)
        box.text = command + " "
        box.move_cursor(box.document.end)
        self.query_one("#slash").display = False
        box.focus()

    @on(OptionList.OptionSelected, "#slash")
    def slash(self, e: OptionList.OptionSelected) -> None:
        self.fill(e.option_id)

    @on(Composer.Send)
    def sending(self, e: Composer.Send) -> None:
        if e.text.strip() or self.files:
            self.send(e.text.strip())

    @work(group="send")
    async def send(self, text: str) -> None:
        box, files, reply = self.query_one(Composer), self.files, self.reply_to
        box.text = ""
        self.files, self.reply_to = [], ""
        self.draw_extras()
        self.say("")
        body = {"session": self.sid, "text": text, "reply": reply}
        if files:
            body["files"] = [f["id"] for f in files]
        got = await self.ask("chat/send", body)
        if not got.get("ok"):  # nothing you typed is lost
            box.text = text if not box.text else f"{text}\n{box.text}"
            self.files, self.reply_to = files, reply
            self.draw_extras()
            self.say(got.get("note") or got.get("message") or "That didn't go through.", True)
        self.query_one("#log", VerticalScroll).scroll_end(animate=False)

    def draw_extras(self) -> None:
        parts = [f"▤ {f['name']}" for f in self.files]
        if self.reply_to:
            m = next((x for x in self.msgs if x["id"] == self.reply_to), {})
            parts.insert(0, "↳ " + pages.clip(m.get("text"), 60))
        box = self.query_one("#extras", Static)
        box.display = bool(parts)
        box.update(Text("   ".join(parts) + "   (Backspace drops it)"))

    def drop_extras(self) -> None:
        self.files, self.reply_to = self.files[:-1], "" if not self.files else self.reply_to
        self.draw_extras()

    @work(group="attach")
    async def attach(self, f: Path) -> None:
        """A file dropped on the window: to Kurooto in parts, as the dashboard's Chat page does it."""
        try:
            size = f.stat().st_size
            if not 0 < size <= FILE_MAX:
                self.say("That file is empty." if not size else "The chat takes files up to 20 MB.", True)
                return
            data = await asyncio.to_thread(f.read_bytes)
        except OSError as e:
            self.say(f"Couldn't read {f.name}: {e.strerror}", True)
            return
        parts, uid, got = -(-len(data) // PART), "", {}
        self.say(f"Attaching {f.name}")
        for p in range(parts):
            chunk = base64.b64encode(data[p * PART : (p + 1) * PART]).decode()
            body = {"part": p, "parts": parts, "size": len(data), "name": f.name, "data": chunk}
            got = await self.ask("chat/upload", {**body, **({"id": uid} if uid else {})})
            uid = got.get("id") or uid
            if not got.get("ok"):
                self.say(got.get("note") or "That file didn't go through.", True)
                return
        self.files.append({"id": (got.get("file") or {}).get("id") or uid, "name": f.name})
        self.say("")
        self.draw_extras()

    # ------------------------------------------------------------------------------------------------ pressing
    @on(OptionList.OptionSelected, "#chats")
    def picked_chat(self, e: OptionList.OptionSelected) -> None:
        cid = e.option_id or ""
        if cid in ("new", "fresh"):
            self.action_new(cid == "fresh")
        elif cid.startswith("boss:"):
            self.go_main(cid[5:])
        else:
            self.open_chat(cid)
        self.query_one(Composer).focus()

    @work(group="new")
    async def go_main(self, project: str) -> None:
        got = await self.ask("projects/threads", {"act": "main", "project": project})
        self.answered(got)

    def answered(self, got: dict) -> None:
        sid = got.get("session") or got.get("id")
        if got.get("ok") and sid:
            self.sid = str(sid)
            self.action_page("chat")
            self.load(True)
        elif got.get("note") or got.get("message"):
            self.say(got.get("note") or got["message"], not got.get("ok"))

    @on(Button.Pressed, ".said Button")
    async def button(self, e: Button.Pressed) -> None:
        mid, _, n = (e.button.id or "")[2:].rpartition("-")
        b = next((m["buttons"][int(n)] for m in self.msgs if m["id"] == mid), {})
        if b.get("url"):
            self.web(b["url"])
            return
        e.button.disabled = True
        got = await self.ask("chat/button", {"msg": mid, "n": int(n)})
        if not got.get("ok"):
            self.say(got.get("note") or "That button is out of date.", True)
        elif got.get("note"):
            self.say(got["note"])
        self.query_one(Composer).focus()

    @on(Markdown.LinkClicked)
    def link(self, e: Markdown.LinkClicked) -> None:
        self.web(e.href)

    @work(thread=True)
    def web(self, url: str) -> None:
        """A link in your browser; a page's name (or nothing) opens the dashboard."""
        from kurooto.core import opener

        full = url if url.startswith(("http://", "https://")) else f"{self.client.url}{url}"
        ok, note = opener.open_url(full)
        if not ok:
            self.call_from_thread(self.say, note, True)

    def do(self, act: pages.Act, page: Page | None = None) -> None:
        self.doing(act, page)

    @work(group="do")
    async def doing(self, act: pages.Act, page: Page | None) -> None:
        body, go = dict(act.body), act.go
        if go and go[0] == "web":
            self.web(go[1] if len(go) > 1 else "")
            return
        if go and go[0] == "new":
            self.action_new(project=go[1])
            return
        if act.sure:
            got = await self.push_screen_wait(Pick(act.sure, [(True, "Yes"), (False, "No")], False))
            if not got or not got[0]:
                return
        if act.ask and act.pick:
            got = await self.push_screen_wait(Pick(act.ask, [(v, says) for v, says in act.pick], act.value))
            if not got:
                return
            body[act.into] = got[0]
        elif act.ask:
            title, _, hint = act.ask.partition("\n")
            got = await self.push_screen_wait(Ask(title, str(act.value), hint))
            if got is None:
                return
            if act.kind != "text":
                try:
                    got = json.loads(got)
                    if act.kind == "number" and (isinstance(got, bool) or not isinstance(got, int | float)):
                        raise ValueError
                except ValueError:
                    want = "a number" if act.kind == "number" else 'a list like ["one", "two"], or what the format says'
                    self.say(f"That takes {want}. Nothing was changed.", True)
                    return
            body[act.into] = got
        got = await self.ask(act.path, body)
        if go and go[0] == "answer":
            self.answered(got)
            return
        said = got.get("message") or got.get("note") or got.get("error") or ""
        for r in (got.get("results") or {}).values():
            said, got = r.get("message") or said, {**got, "ok": r.get("ok")}
        bad = got.get("ok") is False or bool(got.get("error"))
        self.say(said or ("That didn't work." if bad else "Done."), bad)
        if act.path.startswith("chat/"):
            self.load()
        elif page is not None:
            self.fetch(page.key)

    # --------------------------------------------------------------------------------------------- the actions
    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        """With a box open (a question, a list, Ctrl+K), the keys that go elsewhere wait until it's closed."""
        return not (len(self.screen_stack) > 1 and action in ("page", "new", "chats", "stop", "back", "find"))

    def action_page(self, key: str) -> None:
        self.page = key
        for p in self.query(".page"):
            p.set_class(p.id == f"page-{key}", "on")
        self.draw_nav()
        if key == "chat":
            self.query_one(Composer).focus()
            self.read()
            return
        self.fetch(key)
        if key == "today":
            self.query_one("#page-today").focus()
        else:
            self.query_one(f"#page-{key} .rows", OptionList).focus()

    @work(group="page", exclusive=True)
    async def fetch(self, key: str) -> None:
        if key == "today":
            got, board = await asyncio.gather(self.ask("today"), self.ask("board"))
            if not got.get("offline"):
                await self.query_one("#page-today Markdown", Markdown).update(pages.today(got, board))
            return
        if key == "activity":
            rows = pages.activity((await self.ask("events")).get("events") or [])
        elif key in ("jobs", "schedule"):
            rows = getattr(pages, key)(self.body)
        elif key == "features":
            rows = pages.features(await self.ask("state"))
        elif key == "plugins":
            rows = pages.plugins(*await asyncio.gather(self.ask("addons"), self.ask("builds")))
        elif key == "settings":
            rows = pages.settings((await self.ask("settings")).get("sections") or [], guide())
        elif key == "projects":
            rows = pages.projects(await self.ask("projects"), self.list.get("sessions") or [])
        elif key == "memory":
            rows = pages.memory(await self.ask("memory"))
        else:
            self.list = {**self.list, **await self.ask("chat")}
            rows = pages.waiting(self.list, await self.ask("waiting"))
        if self.page == key:
            self.query_one(f"#page-{key}", Page).show(rows)

    def action_new(self, fresh: bool = False, project: str = "") -> None:
        self.make_chat(fresh, project)

    @work(group="new")
    async def make_chat(self, fresh: bool, project: str) -> None:
        sid = uuid.uuid4().hex[:16]
        body = {"op": "session.new", "session": sid, **({"fresh": True} if fresh else {})}
        got = await self.ask("chat/op", {**body, **({"project": project} if project else {})})
        self.answered({**got, "session": sid})

    def action_chats(self) -> None:
        self.screen.toggle_class("nolist")

    def action_back(self) -> None:
        if self.page != "chat":
            self.action_page("chat")
        else:
            self.say("")
            self.query_one(Composer).focus()

    def action_find(self) -> None:
        if self.page not in ("chat", "today"):
            self.query_one(f"#page-{self.page} .find", Input).focus()

    def action_up(self) -> None:
        box = self.query_one("#log" if self.page == "chat" else f"#page-{self.page} .detail, #page-today")
        if self.page == "chat" and box.scroll_y <= 0:
            self.run_worker(self.action_earlier())
        box.scroll_page_up()

    def action_down(self) -> None:
        self.query_one("#log" if self.page == "chat" else f"#page-{self.page} .detail, #page-today").scroll_page_down()

    async def action_earlier(self) -> None:
        """More of the chat above: what's here already, and the page before it from the computer (0.16.11)."""
        if self.fetching:
            return
        self.fetching = True
        try:
            sid, top = self.sid, self.msgs[-self.n :][0]["id"] if self.msgs else ""
            if self.more and len(self.msgs) < self.n + SHOWN:
                got = await self.ask(f"chat/thread?session={quote(sid)}&before={quote(self.first)}")
                if self.sid != sid or got.get("offline") or not got.get("ok"):
                    return
                page = got.get("msgs") or []
                self.more, self.first = bool(got.get("more")), page[0]["id"] if page else self.first
                have = {m["id"] for m in self.msgs}
                self.msgs = [m for m in page if not m.get("deleted") and m["id"] not in have] + self.msgs
            self.n += SHOWN
            await self.draw_log(keep=top)
        finally:
            self.fetching = False

    def scrolled(self, old: float, new: float) -> None:
        """(0.16.11) Scrolled to the top of a chat: bring the messages before."""
        if new <= 0 < old and (self.more or len(self.msgs) > self.n):
            self.run_worker(self.action_earlier())

    def action_stop(self) -> None:
        job = self.jobs.get(self.sid)
        if job:
            self.do(pages.Act("Stop", "jobs/cancel", {"id": job}))

    def action_voice(self) -> None:
        for view in self.query(VoiceView):
            view.talk.toggle()
            view.tick()
            self.look_voice()

    @work(group="voice-do")
    async def action_voice_mute(self) -> None:
        """Alt+Q: Kurooto stops listening and speaking, or starts again; from any page, with the panel off too."""
        got = await self.ask("voice/mute", {})  # flips it, whatever this screen thinks it is
        if "muted" in got:
            self.muted = bool(got["muted"])
            for view in self.query(VoiceView):
                view.talk.muted = self.muted
                view.tick()
            self.draw_top()
        self.say(got.get("message") or got.get("note") or got.get("error") or "", got.get("ok") is not True)
        self.look_voice()

    @work(group="voice-do")
    async def action_voice_stop(self) -> None:
        got = await self.ask("voice/stop", {})
        if got.get("ok") is not True:
            self.say(got.get("note") or got.get("error") or "That didn't work.", True)

    def action_copy(self, mid: str) -> None:
        m = next((x for x in self.msgs if x["id"] == mid), None)
        if m:
            self.copy_to_clipboard(str(m.get("text") or ""))
            self.notify("Copied", timeout=2)

    def action_reply(self, mid: str) -> None:
        self.reply_to = mid
        self.draw_extras()
        self.query_one(Composer).focus()

    def action_again(self, mid: str) -> None:
        self.do(pages.Act("Again", "chat/op", {"op": "msg.again", "target": mid}))

    @work(group="new")
    async def action_branch(self, mid: str) -> None:
        got = await self.ask("chat/op", {"op": "session.branch", "target": mid, "session": uuid.uuid4().hex[:16]})
        self.answered(got)

    @work(thread=True)
    def action_start(self) -> None:
        from kurooto.core import proc
        from kurooto.modules.terminal.plan import kurooto_argv

        r = proc.run(kurooto_argv("start"), timeout=60)
        if r.returncode:
            self.call_from_thread(self.say, "It didn't start. Run: kurooto doctor", True)

    def action_command_palette(self) -> None:
        if not CommandPalette.is_open(self):
            self.push_screen(CommandPalette(id="--command-palette", placeholder="Go to a page or a chat"))

    def get_system_commands(self, screen):
        """Ctrl+K: every page, chat and what else there is."""
        for key, says, k in pages.PAGES:
            yield SystemCommand(says.capitalize(), f"The {says} page (Alt+{k.upper()})", partial(self.action_page, key))
        yield SystemCommand("New chat", "Start a chat (Ctrl+N)", self.action_new)
        yield SystemCommand("Fresh chat", "One that gets none of your notes or memory", partial(self.action_new, True))
        if self.with_voice:
            yield SystemCommand("Voice panel", "Keep it on screen, or put it away (Alt+V)", self.action_voice)
            yield SystemCommand(
                "Mute or unmute the voice", "Whether it listens and speaks (Alt+Q)", self.action_voice_mute
            )
        yield SystemCommand("Open the dashboard", "The web page, in your browser", partial(self.web, ""))
        where = ""
        for r in getattr(self, "chat_rows", []):
            if r.head:
                where = "" if r.id == "h-chats" else pages.clip(r.title, 40)
            elif r.id not in ("new", "fresh") and not r.id.startswith("boss:"):
                says = f"Open this chat, in {where}" if where else "Open this chat"
                yield SystemCommand(f"Chat: {pages.clip(r.title, 60)}", says, partial(self.open_named, r.id))
        yield SystemCommand("Close", "Close this screen; Kurooto keeps running (Ctrl+Q)", self.exit)

    def open_named(self, sid: str) -> None:
        self.action_page("chat")
        self.open_chat(sid)


def plain_alt() -> None:
    """Older terminals send Alt+F as the two bytes Textual reads as "next word" (Ctrl+Right): here it's Features.
    kitty and a real Ctrl+Right send sequences of their own."""
    ANSI_SEQUENCES_KEYS.pop("\x1bf", None)


def main() -> int:
    from kurooto.core.config import Settings
    from kurooto.core.paths import paths
    from kurooto.modules.terminal.look import current

    s = Settings(paths().config)
    os.environ.setdefault("COLORTERM", "truecolor")
    plain_alt()
    Home(
        colours=current(s),
        brain=s.get("terminal.screen_brain") is not False,
        motion=s.get("terminal.screen_motion") is not False,
        eyes=s.get("terminal.screen_eyes") is not False,
        clock=s.get("terminal.screen_clock") is not False,
        voice=s.get("terminal.screen_voice") is not False,
    ).run()
    return 0
