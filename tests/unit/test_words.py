"""Telegram is optional and off unless turned on, so what a person (or the AI answering them) reads can't assume it.

Every user-facing string that says Telegram is listed here with its reason; a new one fails until it says "in chat",
"the phone app" or app.chat_place() instead, or is listed because Telegram is really what it is about.
"""

import ast
import json
import re
from pathlib import Path

import pytest

from kurooto.app import App
from kurooto.core import tools

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "kurooto"

# settings-help.json keys (besides telegram.*) -> why the tooltip names Telegram
SETTINGS = {
    "cases.surfaces": "lists where Wrong works; Telegram is named as the extra one, if on",
    "chat.handoff": "/chat use is a Telegram command",
    "files.to_app": "only matters with Telegram on: the copy beside Telegram's",
    "notify.app_chat": "only matters with Telegram on: the copy beside Telegram's",
    "notify.desk_silent_phone": "silences Telegram's copy",
    "notify.presence.line_telegram": "the Telegram bot's token on the call line",
}

# pieces of a page's line -> why that line names Telegram (the setup page's Chat step is skipped as a whole)
PAGES = {
    "Telegram or the phone app": "the setup step where one of the two is picked",
    "Telegram's own bot for making bots": "what BotFather means",
    "If you use Telegram, you can also send /phone": "only for someone with a bot",
    "Send /help to your bot in Telegram": "shown only when Telegram is paired",
    "Pick the phone app or connect Telegram": "offers both",
    'telegram: "Telegram"': "where the Telegram feature's messages go, on the Features page",
    "the phone app, or Telegram": "what a feature needs: either one",
    '"Telegram", state.telegram.paired': "the summary row of someone who picked Telegram",
}


def says(text: str) -> bool:
    return bool(re.search(r"\bTelegram\b", str(text)))  # the word, not renderTelegram or TELEGRAM_API


@pytest.fixture
def app(tmp_path, monkeypatch):
    """Everything on but Telegram: the phone app's chat is where this person talks to Kurooto."""
    monkeypatch.setenv("KUROOTO_HOME", str(tmp_path))
    a = App()
    a.settings.set("modules.enabled", [m for m in a.modules if m != "telegram"])
    yield a
    a.close()


def test_feature_words(app):
    bad = []
    for m in app.modules.values():
        if m.id == "telegram" or m.telegram_only:  # Telegram itself, and what works only on it
            continue
        texts = [m.title, m.description, m.privacy, *(x for row in m.setup_notes for x in row)]
        texts += [c.help for c in m.commands()]
        texts += [x for i in m.intents() for x in (i.description, *i.examples)]
        bad += [(m.id, t) for t in texts if says(t)]
    assert not bad, bad


def test_what_the_ai_is_told(app):
    bad = []
    for t in tools.tools_for(app):
        if says(json.dumps([t.description, t.hint, t.params], default=str)):
            bad.append((t.name, t.description, t.hint))
    assert not bad, bad
    assert app.chat_place() == "the phone app"


def test_chat_place(app):
    app.settings.set("modules.enabled", ["telegram", "calls"])
    assert app.chat_place() == "Telegram"
    app.settings.set("modules.enabled", [])
    assert app.chat_place() == "the dashboard"


def test_the_basics_without_telegram(app):
    """/pause, /focus... answer in the app's chat (app.basics), so its "/" list and /help have them as theirs."""
    basics = {"pause", "resume", "status", "hold", "calls", "focus"}
    menu = {c["command"] for c in app.modules["telegram"].menu()}
    assert basics <= menu
    help_text = "\n".join(app.help_parts("all"))
    for name in basics:
        assert re.search(rf"(?m)^/{name}  ", help_text), name
        assert f"/{name}" in app.help_parts(name)[0] and "(off" not in app.help_parts("focus")[0]
    allowed = ("Telegram is optional", "Off: Telegram", "(more:")
    bad = [x for x in help_text.splitlines() if says(x) and not any(a in x for a in allowed)]
    assert not bad, bad


def test_command_line_help():
    allowed = ("Telegram message",)  # `kurooto notify`: --reply-to and --print-id take Telegram's message ids
    bad = []
    for node in ast.walk(ast.parse((SRC / "cli.py").read_text(encoding="utf-8"))):
        if isinstance(node, ast.keyword) and node.arg in ("help", "description"):
            text = " ".join(str(c.value) for c in ast.walk(node.value) if isinstance(c, ast.Constant))
            if says(text) and not any(a in text for a in allowed):
                bad.append(text)
    assert not bad, bad


def test_settings_tooltips():
    helps = json.loads((SRC / "data" / "settings-help.json").read_text(encoding="utf-8"))
    bad = {k: v for k, v in helps.items() if says(v) and not k.startswith("telegram.") and k not in SETTINGS}
    assert not bad, bad
    assert all(k in helps and says(helps[k]) for k in SETTINGS), "drop what no longer names Telegram"


def shown_lines(f: Path) -> list[str]:
    text = f.read_text(encoding="utf-8")
    if f.name == "setup.html":  # the Chat step is where Telegram is set up
        text = re.sub(r'<section data-step="telegram".*?</section>', "", text, flags=re.S)
    if f.name == "setup.js":
        text = re.sub(r"\n// -+ telegram\n.*?(?=\n// -{20,}|\Z)", "", text, flags=re.S)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return [re.sub(r"(^|\s)//(\s.*)?$", "", line) for line in text.splitlines()]


def pages() -> list[Path]:
    static = SRC / "web" / "static"
    worker = SRC / "data" / "worker"
    own = [*static.glob("*.html"), *static.glob("*.js"), *(static / "views").glob("*.js")]
    out = [p for p in own if p.name != "settings-guide.js"]  # the guide: every setting, telegram.* too
    out += [*(worker / "public").glob("*.html"), *(worker / "public").glob("*.js"), *(worker / "web").glob("*.js")]
    return [p for p in out if not p.name.endswith(".min.js")]


def test_pages():
    bad = []
    for f in pages():
        for line in shown_lines(f):
            if says(line) and not any(a in line for a in PAGES):
                bad.append(f"{f.name}: {line.strip()[:200]}")
    assert not bad, "\n".join(bad)


def test_the_phone_app():
    bad = []
    for f in [*(ROOT / "android" / "src").rglob("*.kt"), *(ROOT / "android" / "src").rglob("*.java")]:
        for line in shown_lines(f):
            strings = re.findall(r'"(?:[^"\\]|\\.)*"', line)
            if any(says(x) for x in strings) and "If you use Telegram" not in line:
                bad.append(f"{f.name}: {line.strip()[:200]}")
    assert not bad, "\n".join(bad)
