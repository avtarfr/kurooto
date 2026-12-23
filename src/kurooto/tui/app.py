"""Kurooto's screen in the terminal (0.14.0, "kurooto home"): talk to it, and the dashboard's pages, with its brain in
braille beside them. The first tab of Kurooto Terminal.

Everything comes from the running Kurooto through the dashboard's own API and live stream (client.py); what the pages
say is worked out in pages.py; this file draws and passes on what you press. The colours are the dashboard's
(look.palette), and change with it.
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

from markdown_it import MarkdownIt
from rich.segment import Segment
from rich.style import Style
from rich.text import Text
from textual import events, on, work
from textual._ansi_sequences import ANSI_SEQUENCES_KEYS
from textual.app import App, ComposeResult, SystemCommand
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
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

SHOWN = 40  # messages of a chat drawn at first; "earlier messages" adds as many again
FILE_MAX, PART = 20 * 2**20, 2 * 2**20  # as the dashboard's Chat page (web/chat_api.py)
SIDE, LIST = 118, 78  # narrower than this, the brain's column goes; narrower still, the list of chats


def soft(text: str) -> str:
    """Kurooto's messages keep their line breaks (Markdown would join the lines)."""
    out, fence, lines = [], False, str(text or "").split("\n")
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith(chr(96) * 3):
            fence = not fence
        elif (
            not fence and ln.strip() and i + 1 < len(lines) and lines[i + 1].strip() and not ln.lstrip().startswith("|")
        ):
            ln += "  "
        out.append(ln)
    return "\n".join(out)


def parts(text: str) -> tuple[str, str]:
    """An AI answer without the "[AI · effort] what you asked" line on top (jobs.header), and its receipt line
    (jobs.receipt) on its own, as the dashboard shows them."""
    lines = str(text or "").strip().split("\n")
    if len(lines) > 1 and re.match(r"\[[^\]\n]{2,80}\] ", lines[0]):
        lines = lines[1:]
    last = lines[-1] if len(lines) > 1 else ""
    receipt = last if last.count(" · ") >= 2 and re.search(r" · [\d.]+ (s|min)\b", last) else ""
    return "\n".join(lines[:-1] if receipt else lines).strip(), receipt


def parser() -> MarkdownIt:
    """Markdown with tables; only a whole address is a link (notes.md is a file, not a site in Moldova)."""
    md = MarkdownIt("gfm-like")
    if md.linkify is not None:
        md.linkify.set({"fuzzy_link": False, "fuzzy_email": False})
    return md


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
        self.step, self.turning, self.frame = 10.0, True, []

    def on_mount(self) -> None:
        self.set_interval(1 / 5, self.tick)

    def tick(self) -> None:
        if not self.is_on_screen or not self.size.width:
            return
        if self.turning and self.app.app_focus:
            self.step = (self.step + 0.5) % STEPS
        elif not any(time.time() - at < 8 for at in self.brain.sparks.values()):
            if self.frame:
                return
        self.draw_now()

    def draw_now(self) -> None:
        self.frame = self.brain.rows(int(self.step), self.size.width, self.size.height, time.time())
        self.refresh()

    def on_resize(self) -> None:
        self.draw_now()

    def render_line(self, y: int) -> Strip:
        if y >= len(self.frame):
            return Strip.blank(self.size.width, self.rich_style)
        base = self.rich_style
        return Strip([Segment(t, base + Style(color=c) if c else base) for t, c in self.frame[y]], self.size.width)


# ------------------------------------------------------------------------------------------------------- the chat
class Said(Vertical):
    """One message of a chat."""

    def __init__(self, m: dict, name: str):
        super().__init__(id=f"m-{m['id']}", classes="said you" if m.get("from") == "you" else "said")
        self.m, self.who = m, name

    def compose(self) -> ComposeResult:
        m, you = self.m, self.m.get("from") == "you"
        head = Text("you" if you else self.who, style="bold")
        extra = [pages.clock(m.get("at") or 0)] + (["edited"] if m.get("edited") else [])
        head.append("  " + ", ".join(x for x in extra if x), style=self.app.c("dim"))
        yield Static(head, classes="who")
        if m.get("title") and m["title"] != self.who:
            yield Static(Text(m["title"], style="bold"), classes="title")
        if you:
            yield Static(Text(str(m.get("text") or "")), classes="mine")
        else:
            text, receipt = parts(m.get("text"))
            yield Markdown(soft(text), open_links=False, parser_factory=parser)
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

    def compose(self) -> ComposeResult:
        yield Static("", classes="who")
        yield Markdown("", open_links=False, parser_factory=parser)

    def say(self, doing: str, text: str) -> None:
        dots = "·" * (1 + int(time.time() * 2) % 3)
        line = Text(self.app.who, style="bold").append(f"  {doing} {dots}", style=self.app.c("warn"))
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
            yield Markdown("", open_links=False, parser_factory=parser)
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
        empty = "Nothing matches." if self.rows else pages.EMPTY.get(self.key, "")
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
        yield Markdown("", open_links=False, parser_factory=parser)


# ----------------------------------------------------------------------------------------------------- the screen
CSS = """
Screen { background: $k-bg; color: $k-fg; layout: vertical; }
#top { height: 1; padding: 0 2; margin-top: 1; }
#brand { width: 1fr; } #due { width: auto; color: $k-warn; link-color: $k-warn; link-style: none; }
#nav { height: 1; padding: 0 2; margin: 1 0 1 0; color: $k-dim; link-color: $k-dim; link-style: none;
  link-color-hover: $k-fg; link-background-hover: $k-bg; link-style-hover: none; }
#body { height: 1fr; padding: 0 1; }
.page { display: none; height: 1fr; width: 1fr; }
.page.on { display: block; }
#page-chat.on, Page.on { layout: horizontal; }
#chats, .list { background: $k-panel; padding: 1 1; height: 1fr; }
#chats { width: 32; margin-right: 1; } .list { width: 2fr; min-width: 34; max-width: 72; margin-right: 1; }
#talk { width: 1fr; height: 1fr; }
#side { width: 46; height: 1fr; margin-left: 1; padding: 0 1; }
#brain { height: 17; width: 1fr; } #doing { height: 2; } #next { height: auto; margin-top: 1; }
OptionList { background: transparent; border: none; padding: 0; height: 1fr; scrollbar-size-vertical: 1; }
OptionList:focus { border: none; background: transparent; }
OptionList > .option-list--option { padding: 0 1; color: $k-fg; }
OptionList > .option-list--option-highlighted { background: $k-line; color: $k-fg; text-style: none; }
OptionList:focus > .option-list--option-highlighted { background: $k-sel; color: $k-fg; text-style: none; }
OptionList > .option-list--option-hover { background: $k-line; }
OptionList > .option-list--option-disabled { color: $k-dim; text-style: none; }
* { scrollbar-color: $k-line; scrollbar-color-hover: $k-accent; scrollbar-color-active: $k-accent;
  scrollbar-background: $k-bg; scrollbar-background-hover: $k-bg; scrollbar-background-active: $k-bg; }
VerticalScroll { scrollbar-size-vertical: 1; }
#log { height: 1fr; padding: 0 2; }
.said { height: auto; margin-bottom: 1; } #live { height: auto; margin-bottom: 1; }
.said .who, .title, .file, .receipt { height: auto; }
.said.you { background: $k-panel; padding: 0 2 0 2; margin-left: 8; }
.said .tools { height: 1; color: $k-bg; link-color: $k-bg; link-style: none; link-color-hover: $k-fg;
  link-background-hover: $k-line; link-style-hover: none; }
.said:hover .tools { link-color: $k-dim; } .said.you .tools { color: $k-panel; link-color: $k-panel; }
.said.you:hover .tools { link-color: $k-dim; }
Markdown { background: transparent; padding: 0; margin: 0; height: auto; color: $k-fg; link-color: $k-link; }
MarkdownBlock { color: $k-fg; } MarkdownParagraph { margin: 0 0 1 0; }
MarkdownH1, MarkdownH2, MarkdownH3, MarkdownH4, MarkdownH5, MarkdownH6 { content-align: left middle;
  color: $k-accent-text; text-style: bold; margin: 0 0 1 0; padding: 0; background: transparent; border: none; }
MarkdownFence { background: $k-panel; margin: 0 0 1 0; } MarkdownBlockQuote { background: $k-panel; border-left: none; }
MarkdownBullet { color: $k-accent-text; }
.acts { height: auto; margin-bottom: 1; }
Button { background: $k-line; color: $k-fg; border: none; min-width: 6; width: auto; height: 1; padding: 0 2;
  margin-right: 1; text-style: none; }
Button:hover { background: $k-sel; color: $k-fg; }
Button:focus { background: $k-accent; color: $k-accent-contrast; text-style: bold; }
Button:disabled { color: $k-dim; opacity: 1; }
.detail { width: 3fr; padding: 1 2; }
Input { background: $k-bg; color: $k-fg; border: none; height: 1; padding: 0 1; margin-bottom: 1; }
Input:focus { border: none; background: $k-line; } Input > .input--placeholder { color: $k-dim; }
#slash { display: none; height: auto; max-height: 12; background: $k-panel; margin: 0 2; }
#extras { height: auto; padding: 0 3; color: $k-dim; display: none; }
#write { height: auto; background: $k-panel; margin: 0 2; padding: 1 1 1 2; }
#prompt { width: 2; height: 1; color: $k-accent-text; }
Composer { background: $k-panel; color: $k-fg; border: none; height: auto; min-height: 1; max-height: 10; padding: 0; }
Composer:focus { border: none; } Composer .text-area--cursor-line { background: $k-panel; }
Composer > .text-area--placeholder { color: $k-dim; }
Composer > .text-area--cursor { background: $k-accent-text; color: $k-bg; }
#keys { height: 1; padding: 0 3; margin: 0 0 1 0; color: $k-dim; }
#say { height: auto; padding: 0 3; color: $k-accent-text; display: none; } #say.bad { color: $k-bad; }
#caption { display: none; height: 2; margin: 0 2 1 2; padding: 0 1; color: $k-fg; }
#off { display: none; height: auto; margin: 0 2 1 2; padding: 1 2; background: $k-panel; color: $k-warn; }
#page-today { padding: 1 3; }
.narrow #side { display: none; } .tiny #chats { display: none; } .tiny .detail { padding: 1 1; }
.nolist #chats { display: none; }
ModalScreen { align: center middle; background: $k-bg 60%; }
.box { width: 76; max-width: 90%; height: auto; max-height: 80%; background: $k-panel; padding: 1 2; }
.box Input { margin: 1 0; } .box OptionList { height: auto; max-height: 20; margin-top: 1; } .hint { height: auto; }
CommandPalette { background: $k-bg 60%; }
"""


class Home(App):
    CSS = CSS
    TITLE = "Kurooto"
    ENABLE_COMMAND_PALETTE = True
    COMMAND_PALETTE_BINDING = "ctrl+k"
    COLOURS = "bg fg dim line panel accent accent-text accent-contrast link ok warn bad".split()
    BINDINGS = [
        *[Binding(f"alt+{k}", f"page('{key}')", says, show=False, priority=True) for key, says, k in pages.PAGES],
        Binding("alt+g", "page('projects')", show=False, priority=True),  # the dashboard's letters for these two
        Binding("alt+u", "page('memory')", show=False, priority=True),
        Binding("ctrl+n", "new", "New chat", show=False, priority=True),
        Binding("ctrl+b", "chats", "Show or hide the chats", show=False, priority=True),
        Binding("alt+x", "stop", "Stop the answer", show=False, priority=True),
        Binding("escape", "back", "Back to typing", show=False),
        Binding("ctrl+q", "quit", "Close", show=False),
        Binding("pageup", "up", show=False),
        Binding("pagedown", "down", show=False),
        Binding("slash", "find", show=False),
    ]

    def __init__(
        self, client: Client | None = None, colours: dict | None = None, brain: bool = True, motion: bool = True
    ):
        from kurooto.modules.terminal.look import KURO

        self.k = {**KURO, **(colours or {})}
        super().__init__()
        self.client = client or Client()
        self.with_brain, self.motion = brain, motion
        self.page, self.sid, self.who, self.n = "chat", "main", "Kurooto", SHOWN
        self.list: dict = {}
        self.body: dict = {}
        self.held: dict = {}
        self.board: dict = {}
        self.msgs: list[dict] = []
        self.streams: dict[str, str] = {}
        self.jobs: dict[str, str] = {}
        self.commands: list[dict] = []
        self.files: list[dict] = []
        self.reply_to = ""
        self.happened: list[dict] = []
        self.up = True

    # ----------------------------------------------------------------------------------------------- colours
    def c(self, name: str) -> str:
        return self.k.get(name, self.k["fg"])

    def get_css_variables(self) -> dict[str, str]:
        from kurooto.tui.brain import mix

        mine = {f"k-{n}": self.k[n] for n in self.COLOURS}
        return {**super().get_css_variables(), **mine, "k-sel": mix(self.k["panel"], self.k["accent"], 0.42)}

    def paint(self, colours: dict) -> None:
        new = {k.lstrip("-"): v for k, v in colours.items() if re.fullmatch(r"#[0-9a-fA-F]{6}", str(v))}
        if not {**self.k, **new} == self.k:
            self.k.update(new)
            self.theme_now()
            self.draw_all()

    def theme_now(self) -> None:
        k, dark = self.k, sum(int(self.k["bg"][i : i + 2], 16) for i in (1, 3, 5)) < 380
        name = f"kurooto-{abs(hash(tuple(sorted(k.items()))))}"
        self.register_theme(
            Theme(name, primary=k["accent"], secondary=k["accent-text"], accent=k["accent-text"], foreground=k["fg"],
                  background=k["bg"], surface=k["panel"], panel=k["panel"], success=k["ok"], warning=k["warn"],
                  error=k["bad"], dark=dark)
        )  # fmt: skip
        self.theme = name
        if self.with_brain:
            b = self.query_one(BrainView).brain
            b.dark, b.light = k["line"], k["accent-text"]

    # ------------------------------------------------------------------------------------------------ layout
    def compose(self) -> ComposeResult:
        with Horizontal(id="top"):
            yield Static(id="brand")
            yield Static(id="due")
        yield Static(id="nav")
        yield Static("Kurooto isn't running. [@click=app.start]Start it[/], or run: kurooto start", id="off")
        with Horizontal(id="body"):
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
                    yield Static("Enter sends   Shift+Enter new line   Ctrl+K go to   Ctrl+N new chat", id="keys")
            yield Today()
            for key, _, _ in pages.PAGES[2:]:
                yield Page(key)
            with Vertical(id="side"):
                if self.with_brain:
                    yield BrainView(id="brain")
                    yield Static(id="doing")
                yield Static(id="next")
        yield Static(id="caption")

    def on_mount(self) -> None:
        self.theme_now()
        if self.with_brain:
            self.query_one(BrainView).turning = self.motion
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
        self.draw_nav()

    def on_unmount(self) -> None:
        self.client.stop.set()

    def tick(self) -> None:
        if self.query("#live"):
            self.draw_live()
        if self.with_brain:
            self.draw_doing()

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
        self.msgs = [m for m in got.get("msgs") or [] if not m.get("deleted")]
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
        self.draw_side()

    def draw_nav(self) -> None:
        out = []
        for key, says, k in pages.PAGES:
            i = says.index(k)
            word = f"{says[:i]}[u]{says[i]}[/u]{says[i + 1 :]}"
            out.append(
                f"[bold {self.c('fg')}]{word}[/]" if key == self.page else f"[@click=app.page('{key}')]{word}[/]"
            )
        self.query_one("#nav", Static).update(("   " if self.size.width >= 104 else "  ").join(out))

    def draw_top(self) -> None:
        t = Text("✦ ", style=self.c("accent-text")).append(self.who, style=f"bold {self.c('fg')}")
        t.append(f" {__version__}   ", style=self.c("dim"))
        if self.body:
            on_ = sum(1 for c in self.body.get("cells") or [] if c.get("on"))
            busy = sum(1 for j in self.body.get("jobs") or [] if j.get("status") == "running")
            cpu = round(100 * ((self.body.get("sys") or {}).get("cpu") or 0))
            asks = f"{busy} AI request{'' if busy == 1 else 's'} running" if busy else "no AI request running"
            t.append(f"{on_} features on, {asks}, cpu {cpu}%", style=self.c("dim"))
        self.query_one("#brand", Static).update(t)
        n = len(self.list.get("waiting") or []) + int(self.held.get("proposals") or 0)
        due = f"[@click=app.page('waiting')]{n} wait{'s' if n == 1 else ''} for you[/]" if n else ""
        self.query_one("#due", Static).update(due)

    def row_text(self, r: pages.Row, width: int) -> Text:
        if r.head:
            return Text(r.title, style=f"bold {self.c('dim')}")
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
            t = self.row_text(r, 28)
            if r.head and r.title:
                t = Text("\n").append_text(t)
            if r.id == self.sid:
                t.stylize(f"bold {self.c('accent-text')}")
            opts.append(Option(t, id=f"{r.id}" if not r.head else f"head-{i}", disabled=r.head))
        box.add_options(opts)
        box.highlighted = next((i for i, r in enumerate(rows) if r.id == self.sid), None)
        box.scroll_to(y=top, animate=False)

    async def draw_log(self) -> None:
        log = self.query_one("#log", VerticalScroll)
        with self.batch_update():
            await log.remove_children()
            more = len(self.msgs) - self.n
            parts: list[Widget] = []
            if more > 0:
                parts.append(Static(f"[@click=app.earlier]{more} earlier messages[/]", classes="hint", id="earlier"))
            if not self.msgs:
                parts.append(Static(Text(self.hello(), style=self.c("dim")), id="hello"))
            parts += [Said(m, self.who) for m in self.msgs[-self.n :]]
            await log.mount(*parts)
        self.draw_live()
        self.call_after_refresh(log.scroll_end, animate=False)

    def hello(self) -> str:
        if self.sid == "main":
            return "This chat is the same one as on your phone and the dashboard. Its own messages land here too."
        return "What are we working on? Type / to see everything Kurooto can do."

    def near_end(self) -> bool:
        log = self.query_one("#log", VerticalScroll)
        return log.max_scroll_y - log.scroll_y < 4

    @work(group="msgs")
    async def upsert(self, m: dict) -> None:
        """A message that's new, or that changed."""
        log, end = self.query_one("#log", VerticalScroll), self.near_end()
        at = next((i for i, x in enumerate(self.msgs) if x["id"] == m["id"]), None)
        old = self.query(f"#m-{m['id']}")
        if m.get("deleted"):
            self.msgs = [x for x in self.msgs if x["id"] != m["id"]]
            await old.remove()
            return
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
        """What the lights in the brain are."""
        now, t = time.time(), Text()
        sparks = sorted(self.query_one(BrainView).brain.sparks.items(), key=lambda kv: -kv[1])
        for w, at in sparks:
            if now - at < 7:
                t.append("● ", style=WORK[w][1]).append(WORK[w][0] + "  ", style=self.c("dim"))
        self.query_one("#doing", Static).update(t or Text("resting", style=self.c("dim")))

    def draw_side(self) -> None:
        t, dim, width = Text(), self.c("dim"), 42
        head = f"bold {self.c('fg')}"

        def group(name: str, rows: list[tuple[str, str]]) -> None:
            if not rows:
                return
            if t:
                t.append("\n")
            t.append(name + "\n", style=head)
            for left, right in rows:
                t.append(f"{left:<7}", style=dim).append(pages.clip(right, width - 8) + "\n", style=self.c("fg"))

        if self.board.get("won"):  # it won this screen in a bet (alive/bets.py)
            t.append(textwrap.fill(str(self.board["won"]), width) + "\n", style=self.c("accent-text"))
        run = [j for j in self.body.get("jobs") or [] if j.get("status") in ("running", "queued")][:3]
        group("Now", [("◐" if j["status"] == "running" else "◌", j.get("title") or "") for j in run])
        group("Today", [(str(i.get("at") or ""), i.get("what") or "") for i in pages.coming(self.board)[:5]])
        group("Lately", [(str(e.get("ts") or "")[11:16], pages.event_line(e)) for e in reversed(self.happened[-8:])])
        self.query_one("#next", Static).update(t)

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
        except RuntimeError:  # the screen is closing
            pass

    def spark(self, kind: str) -> None:
        if self.with_brain:
            self.query_one(BrainView).brain.spark(kind, time.time())

    def live(self, m: dict) -> None:
        t = m.get("t")
        if t == "line":
            if m["up"] and not self.up:
                self.load(True)
            self.up = bool(m["up"])
            self.query_one("#off").display = not self.up
        elif t == "body":
            self.body = m
            if any(j.get("status") == "running" for j in m.get("jobs") or []):
                self.spark("think")
            self.draw_top()
            self.draw_side()
            if self.page in ("jobs", "schedule"):
                self.query_one(f"#page-{self.page}", Page).show(getattr(pages, self.page)(m))
        elif t == "event":
            self.happened = [*self.happened, m][-80:]
            self.spark(work_of(str(m.get("kind") or "")))
            self.draw_side()
        elif t == "chat":
            self.chat_event(m)
        elif t == "voice" and m.get("kind") == "voice_caption":
            self.caption(m)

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
                self.upsert(msg)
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
        text, menu = self.query_one(Composer).text, self.query_one("#slash", OptionList)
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
            t.append(pages.clip(c["help"], max(20, menu.parent.size.width - 26)), style=self.c("dim"))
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
        self.query_one("#log" if self.page == "chat" else f"#page-{self.page} .detail, #page-today").scroll_page_up()

    def action_down(self) -> None:
        self.query_one("#log" if self.page == "chat" else f"#page-{self.page} .detail, #page-today").scroll_page_down()

    async def action_earlier(self) -> None:
        self.n += SHOWN
        await self.draw_log()

    def action_stop(self) -> None:
        job = self.jobs.get(self.sid)
        if job:
            self.do(pages.Act("Stop", "jobs/cancel", {"id": job}))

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

    def get_system_commands(self, screen):
        """Ctrl+K: every page, chat and what else there is."""
        for key, says, k in pages.PAGES:
            yield SystemCommand(says.capitalize(), f"The {says} page (Alt+{k.upper()})", partial(self.action_page, key))
        yield SystemCommand("New chat", "Start a chat (Ctrl+N)", self.action_new)
        yield SystemCommand("Fresh chat", "One that gets none of your notes or memory", partial(self.action_new, True))
        yield SystemCommand("Open the dashboard", "The web page, in your browser", partial(self.web, ""))
        for r in getattr(self, "chat_rows", []):
            if not r.head and r.id not in ("new", "fresh") and not r.id.startswith("boss:"):
                yield SystemCommand(
                    f"Chat: {pages.clip(r.title, 60)}", "Open this chat", partial(self.open_named, r.id)
                )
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
    from kurooto.modules.terminal.look import palette

    s = Settings(paths().config)
    os.environ.setdefault("COLORTERM", "truecolor")
    plain_alt()
    Home(
        colours=palette(s.get("look.palette") or "kuro"),
        brain=s.get("terminal.screen_brain") is not False,
        motion=s.get("terminal.screen_motion") is not False,
    ).run()
    return 0
