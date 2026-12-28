"""From a card you said yes to, to a plugin you have (selfbuild). Each step ends in a message with buttons:

    ask()       your words -> a plan (plan.py), as a request to your AI
    planned()   "I can do that already", or the card: Build it (private) / Build it (public) / Change / No
    confirm()   your yes -> a repository of its own (store.repos) and a scratch folder of it, where your AI writes it
    built()     its files are checked: the card is no wider than you agreed, it loads, its tests and your example work
                (tryout.py), no keys or personal details (scan.py). What's wrong goes back to the AI, up to TRIES times
    ready       what it does, its card, its tests and the answer to your example: Add / Try it / Change / Drop
    add()       your tap -> committed, added like any add-on by link (core/addons.py), switched on, pushed to GitHub

A change to a plugin you have goes the same way from its repository; its card comes first only when it would reach or
start something new. broke() is for one that keeps failing: it's switched off, with Fix it.

(0.15.0) Kurooto's own: wish() plans what it wants for itself (alive/wants.py). One that reaches nothing, starts
nothing and reads nothing of yours lives in its box for good (box.py), and with selfbuild.add_itself on it's built and
added without a tap, told afterwards with Undo. Anything more is a card like any other. A push always waits for a tap.
"""

from __future__ import annotations

import shutil
import textwrap
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING

from kurooto.core import addons, limits, scratch
from kurooto.providers.base import Verdict
from kurooto.selfbuild import box, plan, publish, scan, store, tryout

if TYPE_CHECKING:
    from kurooto.app import App

PLANNED, BUILT = "selfbuild.planned", "selfbuild.built"  # app.jobs.then_actions
CHANGE, TRY = "selfbuild.change", "selfbuild.try"  # app.ask.hooks
TRIES = 3
DATA = Path(__file__).resolve().parent.parent / "data"
EXAMPLE = ("kurooto-addon.json", "modules/water_log.py", "tests/test_water_log.py", "README.md")
NEEDS_AI = (
    "Building a plugin needs Claude Code or Antigravity set up here, because it writes and runs code. "
    "Settings → AI has both."
)

BUILD = """Write a plugin for Kurooto in your scratch folder, which is its git repository.

What they asked for:
<<<
{request}
>>>
What they agreed to (the card). Do all of it and nothing beyond it:
{card}
{now}
kurooto-addon.json must have "name": "{name}" and "kurooto": ">=0.12.0", the commands above, and no site or program
that isn't above. {version}

Write the code, its tests and its README. Tests must cover each thing on the card, an unusable input, and (for a site
or a program) the case where it fails, with a stand-in instead of the real one: tests run without a network. Read the
files you wrote once more before you finish. Don't make a git commit.

{guide}"""

NOW = """
The folder holds the plugin as it is now. Change what this needs and keep the rest working, its tests too.
"""

BOX = """

This one runs shut off from everything, for good: a process of its own, no internet, no programs, no files but the ones
it keeps in self.app.paths.state. There, only this works: commands, intents, agent_tools, jobs with self.every, its
settings, and self.app.notify(text). Not there: self.app.jobs, self.app.ask, self.app.scheduler.at, buttons, a skills or
prompts folder, and the data of any other feature. Its process ends when it's idle, so keep everything in its file, not
in memory. Each intent needs examples: only a message that shares a word with one of them reaches it."""

AGAIN = """The plugin in your scratch folder isn't ready. What Kurooto found when it checked it:

{problems}

Fix the cause in the scratch folder, not the check: keep every test that is right, and keep to the card they agreed to:
{card}

{guide}"""


def _tell(app: App, b: dict, text: str, *rows) -> None:
    buttons = [[(label, f"bld:{b['id']}:{act}") for label, act in row] for row in rows]
    why = "selfbuild.own" if b.get("want") else "asked"
    app.notify(text, kind="result", why=why, reply_to=b.get("reply_to"), buttons=buttons or None)


def _spawn(fn, *args) -> None:
    threading.Thread(target=fn, args=args, name="selfbuild", daemon=True).start()


def builder(app: App) -> str:
    """The AI that writes it: your main one when it's an agent program, else another that is set up; "" for none."""
    from kurooto import providers
    from kurooto.providers import fallback

    programs = providers.agent_programs(app)
    main = str(app.settings.get("brain.main") or "")
    if main in programs:
        return main
    return next((b.id for b in fallback.candidates(app, {main}) if b.id in programs), "")


def _on(app: App, b: dict, brain: str) -> dict:
    """Which AI a request of this build runs on. One Kurooto wants for itself runs on the AI picked for its own time
    (0.16.10, alive.brain), and on no other."""
    from kurooto.alive import think

    only = think.pinned(app) if b.get("want") else ""
    return {"brain": only, "alone": True} if only else {"brain": brain or None}


def guide() -> str:
    out = [(DATA / "plugin-guide.md").read_text(encoding="utf-8").strip()]
    for rel in EXAMPLE:
        out.append(f"--- {rel}\n{(DATA / 'plugin-example' / rel).read_text(encoding='utf-8').strip()}")
    return "\n\n".join(out)


# ------------------------------------------------------------------------------------------------- the plan
def ask(app: App, request: str, reply_to=None, name: str = "", public: bool = False, force: bool = False) -> str:
    """Plan it. name: the plugin of yours this changes. force: build it even though Kurooto can do it already."""
    request = " ".join(str(request or "").split())
    if len(request) < 6:
        return "What should I be able to do? e.g. /build log how much water I drink"
    if not builder(app):
        return NEEDS_AI
    if any(b.get("request") == request and b["status"] in ("planning", "building") for b in store.every(app)):
        return "I'm on that one already; /built shows how far it is."
    known = store.built(app).get(name) or {}  # a change goes where the plugin already is
    b = store.new(app, request, name=name, update=bool(name), public=bool(known.get("public")) if known else public,
                  reply_to=reply_to, force=force)  # fmt: skip
    _plan(app, b)
    if name:
        title = known.get("title") or name
        return f"I'll work out how to change {title}. It keeps working as it is until you've seen the new version."
    return "I'll check whether I can do that already, and plan it if not. The plan comes here."


def wish(app: App, want: str, what: str, why: str, **kw) -> str:
    """Something Kurooto wants for itself: planned quietly, at the back of the queue. Returns its id."""
    b = store.new(
        app, what, want=want, why=why, **{"name": "", "update": False, "public": False, "reply_to": None, **kw}
    )
    _plan(app, b)
    return b["id"]


def _own(app: App, b: dict) -> str:
    """Why Kurooto wants it, when it's its own; "" for yours."""
    if b.get("want"):
        return b.get("why") or "it would like to have it"
    if b.get("update") and (addons.installed(app.paths).get(b["name"]) or {}).get("boxed"):
        return "it made it for itself, and now they'd like it changed"
    return ""


def free(p: dict) -> bool:
    """It needs nothing but its box."""
    return not (p["hosts"] or p["programs"] or p.get("reads"))


def itself(app: App, b: dict) -> bool:
    """This one it may build and add without asking."""
    return bool(b.get("want") and b.get("boxed") and app.settings.get("selfbuild.add_itself"))


def _later(app: App, b: dict, result) -> bool:
    """Its own, and an AI's limit or sign-in was in the way: nothing to say, it's tried again later (alive/wants.py)."""
    if not b.get("want") or result.verdict not in (Verdict.RATE_LIMITED, Verdict.AUTH, Verdict.CANCELLED):
        return False
    sc = scratch.get(app, b.get("sid"))
    if sc is not None:
        scratch.remove(app, sc)
    store.change(app, b["id"], status="dropped", sid=None, error="later")
    return True


def _plan(app: App, b: dict, said: str = "") -> None:
    if b.get("force"):
        said = f"They know about what Kurooto has and still want this built. {said}".strip()
    if b.get("plan"):
        said = f"{said}\n(Your last plan: {plan.card(b['plan'], '')})"
    jid = app.jobs.submit(
        plan.prompt(app, b["request"], b["name"] if b.get("update") else "", said, _own(app, b)),
        title=f"Plan a plugin: {b['request']}"[:80], quiet=True, text_only=True, then=PLANNED,
        then_payload={"id": b["id"]}, background=bool(b.get("want")), **_on(app, b, builder(app)),
    )  # fmt: skip
    store.change(app, b["id"], status="planning", job=jid)


def planned(app: App, job, result, payload: dict) -> None:
    from kurooto.core.integrate_ai import parse_json

    b = store.get(app, payload.get("id", ""))
    if b is None or b["status"] != "planning":
        return
    if not result.ok:
        if not _later(app, b, result):
            _failed(app, b, "the AI couldn't plan it: " + str(result.text or result.verdict.value)[:200])
        return
    p, why = plan.read(app, parse_json(result.text), b["name"] if b.get("update") else "")
    if p is None:
        _failed(app, b, why)
        return
    if p.get("already"):
        store.change(app, b["id"], status="dropped", error="already there")
        if not b.get("want"):
            _tell(app, b, f"I can do that already. {p['already']}", [("Build it anyway", "anyway")])
        return
    if p.get("change"):  # they meant a plugin they have: plan that instead, on its own code
        known = store.built(app).get(p["change"]) or {}
        b = store.change(app, b["id"], name=p["change"], update=True, public=bool(known.get("public"))) or b
        _plan(app, b)
        title = known.get("title") or p["change"]
        if not b.get("want"):
            _tell(app, b, f"That changes {title}, so I'm planning it as a new version of it.")
        return
    old = b.get("plan") or _now(app, b)
    here = addons.installed(app.paths).get(b.get("name") or "") if b.get("update") else {"boxed": True}
    boxed = bool(_own(app, b)) and free(p) and bool((here or {}).get("boxed")) and box.works()
    b = store.change(app, b["id"], plan=p, name=p["name"], title=p["title"], boxed=boxed, error="") or b
    if itself(app, b) and not p["ask"]:
        _build(app, b)
        return
    b = store.change(app, b["id"], status="card") or b
    if (b.get("sid") or b.get("update")) and old and not wider(old, p) and not p["ask"]:
        _build(app, b)  # nothing new to agree to: the result is the card
        return
    text, buttons = _card(app, b, publish.account(app))
    _tell(app, b, text, *buttons)


def _card(app: App, b: dict, who: dict | None) -> tuple[str, list[list[tuple[str, str]]]]:
    """The plan to agree to and its rows of buttons, in the chat and on the dashboard. who: publish.account()."""
    text = plan.card(
        b["plan"], who["login"] if who else "", bool(b.get("update")), publish.called(app, b["plan"]["name"])
    )
    if b.get("want"):
        text = f"I'd like to make this for myself. {b.get('why') or ''}".strip() + f"\n\n{text}"
    if _own(app, b):
        text += "\nIt would run in a sandbox of its own, away from everything." if b.get("boxed") else (
            "\nIt needs more than its sandbox gives, so it would run inside Kurooto like any plugin."
        )  # fmt: skip
    if b.get("update"):
        return text, [[("Build it", "yes"), ("Change", "change"), ("No", "drop")]]
    if not who:
        return text, [[("Build it", "private"), ("Change", "change"), ("No", "drop")]]
    kinds = [("Build it (private)", "private"), ("Build it (public)", "public")]
    return text, [kinds[::-1] if b.get("public") else kinds, [("Change", "change"), ("No", "drop")]]


def _now(app: App, b: dict) -> dict | None:
    """What the plugin you have may reach and start, as a plan has it."""
    man = (addons.installed(app.paths).get(b.get("name") or "") or {}).get("manifest")
    if not man:
        return None
    return {"hosts": man.get("hosts") or [], "programs": [x["name"] for x in man.get("programs") or []]}


def wider(old: dict, new: dict) -> bool:
    """Would it reach or start something the last card you agreed to didn't have?"""
    return any(set(new.get(k) or []) - set(old.get(k) or []) for k in ("hosts", "programs", "reads"))


# ------------------------------------------------------------------------------------------------ building
def _init(app: App, b: dict) -> Path:
    """A new repository for it: <repos>/<name>, with one commit to branch from."""
    top = store.repos(app)
    repo, n = top / b["name"], 2
    while repo.exists():
        repo, n = top / f"{b['name']}-{n}", n + 1
    repo.mkdir(parents=True)
    who = publish.identity(publish.account(app))
    (repo / ".gitignore").write_text("__pycache__/\n*.pyc\n.venv/\n.env\n", encoding="utf-8")
    for args in (("init", "-q", "-b", "main"), ("add", "-A"), (*who, "commit", "-q", "-m", "Start")):
        r = scratch.git(app, repo, *args)
        if not r.ok:
            shutil.rmtree(repo, ignore_errors=True)
            raise RuntimeError(f"git couldn't start its repository: {(r.err or r.out).strip()[-200:]}")
    return repo


def _repo(app: App, b: dict) -> Path:
    if b.get("repo"):
        return Path(b["repo"])
    if b.get("update"):
        return Path((addons.installed(app.paths).get(b["name"]) or {}).get("url") or "")
    return _init(app, b)


def confirm(app: App, bid: str, public: bool | None = None) -> str:
    b = store.get(app, bid)
    if b is None or b["status"] != "card":
        return "That plan isn't waiting any more."
    if public is not None:
        b = store.change(app, bid, public=public) or b
    return _build(app, b)


def _build(app: App, b: dict, problems: str = "") -> str:
    """Have the AI write it (or put right what the check found) in its scratch folder."""
    brain = builder(app)
    if not brain:
        _failed(app, b, NEEDS_AI)
        return NEEDS_AI
    try:
        sc = scratch.get(app, b.get("sid"))
        if sc is None:
            repo = _repo(app, b)
            sc = scratch.create(app, repo, label=b["title"])
            b = store.change(app, b["id"], sid=sc.id, repo=str(repo)) or b
            if sc.kind != "git":
                raise RuntimeError(f"{repo} isn't a git repository any more")
    except (OSError, RuntimeError) as e:
        _failed(app, b, str(e))
        return f"I couldn't start: {e}"
    card = plan.card({**b["plan"], "ask": ""}, "", update=True).rsplit("\n", 1)[0]
    if problems:
        text = AGAIN.format(problems=problems, card=card, guide=guide())
    else:
        there = b.get("update") or (sc.work / addons.MANIFEST).exists()
        now = NOW if there else ""
        version = 'Raise its "version".' if b.get("update") else '"version" is "1.0.0".'
        text = BUILD.format(request=b["request"], card=card, now=now, name=b["name"], version=version, guide=guide())
    jid = app.jobs.submit(
        text + (BOX if b.get("boxed") else ""), title=f"Build a plugin: {b['title']}"[:80], effort="high", quiet=True,
        then=BUILT, then_payload={"id": b["id"]}, scratch=sc.id, background=bool(b.get("want")),
        **_on(app, b, brain),
    )  # fmt: skip
    scratch.attach(app, sc, jid)
    store.change(app, b["id"], status="building", job=jid, tries=int(b.get("tries") or 0) + 1, checking=False)
    return "Building it. This takes some minutes; I'll show you the result here."


def built(app: App, job, result, payload: dict) -> None:
    b = store.get(app, payload.get("id", ""))
    if b is None or b["status"] != "building":
        return
    if not result.ok:
        if not _later(app, b, result):
            _failed(app, b, "the AI stopped before it was done: " + str(result.text or result.verdict.value)[:200])
        return
    store.change(app, b["id"], checking=True)
    _spawn(check, app, b["id"])


def look(app: App, b: dict, work: Path) -> tuple[list[str], dict]:
    """Everything wrong with it, in words for the AI, and what the try gave."""
    p = b["plan"]
    try:
        man = addons.read_manifest(work)
        card = addons.card(work, man)
    except (addons.AddonError, OSError) as e:
        return [f"{addons.MANIFEST}: {e}"], {"ran": False, "why": "its card can't be read"}
    out = [str(w) for w in card["warnings"]]
    if man["name"] != b["name"]:
        out.append(f'its "name" has to be "{b["name"]}"')
    if man["classify"]:
        out.append('"classify" has to be false')
    more = {"site": set(man["hosts"]) - set(p["hosts"]),
            "program": {x["name"] for x in man["programs"]} - set(p["programs"])}  # fmt: skip
    out += [f"it asks for the {k} {x}, which they didn't agree to" for k, xs in more.items() for x in sorted(xs)]
    have = {c["name"] for c in man["commands"]}
    clash = sorted(have & plan.taken(app, b["name"]))
    out += [f"/{c} is a command Kurooto has already: pick another word" for c in clash]
    out += [f"/{c['name']} from the card is missing" for c in p["commands"] if c["name"] not in have]
    if "*" in have:
        out.append('"*" can\'t be one of its commands')
    if not (work / "README.md").is_file():
        out.append("it has no README.md")
    found = scan.find(app, work)
    if found:
        out.append("these must not be in it (use made-up ones):\n" + scan.text(found, 20))
    boxed = bool(b.get("boxed"))
    if boxed:
        out += box.unfit(man, work)
    got = tryout.run(app, work, p["example"]["say"], online=bool(man["hosts"]), boxed=boxed)
    if got["ran"]:
        out += [f"when it was loaded and tried: {e}" for e in got["errors"]]
        t = got["tests"]
        if not t["ok"]:
            out.append(f"its tests don't pass:\n{t['out'][-2500:]}")
        if p["example"]["say"] and not got["errors"] and not got["reply"]:
            out.append(f'nothing came back for "{p["example"]["say"]}"')
    if boxed and not out:  # once more as it will really run
        out += [f"in its sandbox: {e}" for e in box.trial(app, work, p["example"]["say"])[0]]
    return out, got


def check(app: App, bid: str) -> None:
    """Its files are written: is it what you agreed to, and does it work? Never raises."""
    b = store.get(app, bid)
    sc = scratch.get(app, (b or {}).get("sid"))
    if b is None or b["status"] != "building":
        return
    if sc is None:
        _failed(app, b, "its folder is gone")
        return
    try:
        problems, got = look(app, b, sc.work)
    except Exception as e:
        app.events.emit("selfbuild_check_failed", id=bid, error=f"{type(e).__name__}: {e}"[:200])
        _failed(app, b, f"checking it failed: {e}")
        return
    app.events.emit("selfbuild_checked", id=bid, problems=len(problems), tries=b.get("tries"))
    if problems and int(b.get("tries") or 0) < limits.of(app, "selfbuild.make:TRIES"):
        _build(app, b, "\n".join(f"- {x}" for x in problems))
        return
    if problems:
        _failed(app, b, "it still doesn't work after " + str(b.get("tries")) + " tries:\n" + "\n".join(problems)[:900])
        return
    if itself(app, b) and got["ran"]:
        store.change(app, bid, status="adding", result=got, error="", checking=False)
        _add(app, bid, True)
        return
    b = store.change(app, bid, status="ready", result=got, error="", checking=False) or b
    text, rows = ready(app, b)
    _tell(app, b, text, *rows)


def ready(app: App, b: dict) -> tuple[str, list]:
    """What you see before Add: what it does, its card, what its tests and your example gave."""
    sc = scratch.get(app, b.get("sid"))
    if sc is None:
        return "Its folder is gone; ask again.", []
    man = addons.read_manifest(sc.work)
    card = addons.card(sc.work, man)
    got = b.get("result") or {}
    out = [f"{b['title']} is ready."]
    if b.get("want"):
        out.append(f"I made it for myself. {b.get('why') or ''}".strip())
    if b.get("update"):
        here = addons.folder(app.paths, b["name"])
        ch = addons.changes(here, sc.work, (addons.installed(app.paths).get(b["name"]) or {}).get("manifest"), man)
        out.append(addons.changes_text(ch))
    if got.get("ran"):
        n = got["tests"]["n"]
        out.append(f"Its {n} test{'s' if n != 1 else ''} pass{'es' if n == 1 else ''}.")
        if got.get("say"):
            out.append(f'I tried "{got["say"]}" and it said:\n{got["reply"][:700]}')
    else:
        out.append(f"It hasn't been tried: {got.get('why') or 'no sandbox here'}. Its code is in {sc.work}.")
    text = addons.card_text({**card, "description": "", "warnings": []}).splitlines()
    out.append("\n".join(text[1:]))
    if b.get("boxed"):
        out.append("It runs in a sandbox of its own: no internet, no programs, none of your files.")
    who = publish.account(app)
    if who:
        kind = "public" if b.get("public") else "private"
        pushed = f"pushes it to your GitHub ({who['login']}, {kind})"
        out.append(f"{'Update' if b.get('update') else 'Add'} switches it on and {pushed}.")
    label = "Update" if b.get("update") else "Add and publish" if who and b.get("public") else "Add"
    tries = [("Try it", "try")] if got.get("ran") else []
    return "\n\n".join(x for x in out if x), [[(label, "add"), *tries], [("Change", "change"), ("Drop", "drop")]]


def _failed(app: App, b: dict, why: str) -> None:
    store.change(app, b["id"], status="failed", error=why[:1200], checking=False)
    app.events.emit("selfbuild_failed", id=b["id"], why=why[:120])
    what = b.get("title") or b["request"][:60]
    _tell(app, b, f"I couldn't build {what}: {why}", [("Try again", "again"), ("Change", "change"), ("Drop", "drop")])


# ---------------------------------------------------------------------------------------------- your answers
def again(app: App, bid: str) -> str:
    b = store.get(app, bid)
    if b is None or b["status"] != "failed":
        return "That one isn't waiting."
    b = store.change(app, bid, tries=0) or b
    if b.get("plan") and scratch.get(app, b.get("sid")) is not None:
        return _build(app, b, f"- {b.get('error') or 'it was stopped'}")
    if b.get("plan"):
        store.change(app, bid, sid=None)
        return _build(app, {**b, "sid": None})
    _plan(app, b)
    return "Planning it again."


def change(app: App, bid: str) -> str:
    b = store.get(app, bid)
    if b is None or b["status"] not in ("card", "ready", "failed"):
        return "That one isn't waiting any more."
    q = (b.get("plan") or {}).get("ask") if b["status"] == "card" else ""
    title = str(b.get("title") or "it")
    app.ask.ask(q or f"What should be different about {title}?", hook=CHANGE, hook_payload={"id": bid},
                source="selfbuild", title="Change the plugin", why="asked", about=title[:60])  # fmt: skip
    return "Say what should be different (reply to the question)."


def change_with(app: App, bid: str, said: str) -> str:
    b = store.get(app, bid)
    if b is None or b["status"] not in ("card", "ready", "failed") or not str(said or "").strip():
        return "Left it as it was."
    said = " ".join(str(said).split())[:1000]
    b = store.change(app, bid, tries=0, request=f"{b['request']}\nThen they said: {said}"[:4000]) or b
    _plan(app, b, said)
    return "Working that in."


def try_it(app: App, bid: str) -> str:
    b = store.get(app, bid)
    if b is None or b["status"] != "ready":
        return "That one isn't waiting any more."
    eg = b["plan"]["example"]["say"] or "/help"
    app.ask.ask(f"What should I send {b['title']}, as you would? e.g. {eg}", hook=TRY,
                hook_payload={"id": bid}, source="selfbuild", title="Try the plugin", why="asked",
                about=b["title"][:60])  # fmt: skip
    return "Say what to try (reply to the question)."


def try_with(app: App, bid: str, said: str) -> str:
    b = store.get(app, bid)
    sc = scratch.get(app, (b or {}).get("sid"))
    if b is None or sc is None or b["status"] != "ready" or not str(said or "").strip():
        return "Nothing to try."

    def go() -> None:
        got = tryout.run(app, sc.work, str(said)[:500], online=bool(b["plan"]["hosts"]), boxed=bool(b.get("boxed")))
        reply = got.get("reply") or "; ".join(got.get("errors") or []) or got.get("why") or "Nothing came back."
        _, rows = ready(app, b)
        _tell(app, b, f'"{str(said)[:200]}" gave:\n{reply[:1500]}', *rows)

    _spawn(go)
    return "Trying it."


def drop(app: App, bid: str) -> str:
    b = store.get(app, bid)
    if b is None or b["status"] in ("added", "dropped"):
        return "That one isn't waiting any more."
    if b.get("job") and b["status"] in ("planning", "building"):
        app.jobs.cancel(b["job"])
    sc = scratch.get(app, b.get("sid"))
    if sc is not None:
        scratch.remove(app, sc)
    repo = Path(b["repo"]) if b.get("repo") and not b.get("update") else None
    if repo is not None and repo.is_dir():  # only the empty one made for it: anything more is yours
        n = scratch.git(app, repo, "rev-list", "--count", "HEAD")
        clean = scratch.git(app, repo, "status", "--porcelain")
        if n.ok and n.out.strip() == "1" and clean.ok and not clean.out.strip():
            shutil.rmtree(repo, ignore_errors=True)
    store.change(app, bid, status="dropped", sid=None)
    return "Dropped; nothing was added."


def add(app: App, bid: str) -> str:
    b = store.get(app, bid)
    if b is None or b["status"] != "ready":
        return "That one isn't waiting any more."
    store.change(app, bid, status="adding")
    _spawn(_add, app, bid)
    return "Adding it."


def _add(app: App, bid: str, alone: bool = False) -> None:
    """alone: nobody tapped; only for one that itself() allows."""
    b = store.get(app, bid) or {}
    try:
        text, rows = _added(app, b, alone)
    except Exception as e:
        store.change(app, bid, status="ready")
        app.events.emit("selfbuild_add_failed", id=bid, error=f"{type(e).__name__}: {e}"[:200])
        did, label = ("updated", "Update") if b.get("update") else ("added", "Add")
        text, rows = f"{b.get('title')} wasn't {did}: {e}", [[(label, "add"), ("Drop", "drop")]]
    _tell(app, b, text, *rows)


def _added(app: App, b: dict, alone: bool = False) -> tuple[str, list]:
    """Commit, add, switch on, push. Raises with the reason when it isn't added; a push that fails is only said.
    alone: added without a tap, so nothing is pushed."""
    sc = scratch.get(app, b.get("sid"))
    if sc is None:
        raise RuntimeError("its folder is gone; ask again")
    found = scan.find(app, sc.work)
    if found:
        raise RuntimeError("there are keys or personal details in it now:\n" + scan.text(found))
    who = publish.account(app)
    repo = sc.src
    says = b["request"].splitlines()[0][:60]
    message = (f"Change it: {says}" if b.get("update") else f"{b['title']}: {b['plan']['description']}")[:200]
    scratch.git(app, sc.work, "add", "-A")
    if scratch.git(app, sc.work, "status", "--porcelain").out.strip():
        r = scratch.git(app, sc.work, *publish.identity(who), "commit", "-q", "-m", message)
        if not r.ok:
            raise RuntimeError(f"git didn't commit it: {(r.err or r.out).strip()[-200:]}")
    r = scratch.git(app, repo, "merge", "-q", "--ff-only", sc.branch)
    if not r.ok:
        raise RuntimeError("its repository changed while this was being built; ask again and it starts from there")
    p, name = app.paths, b["name"]
    out = addons.check_update(p, name) if name in addons.installed(p) else addons.fetch(p, str(repo))
    if not out.get("same"):
        via = "itself" if alone else "button"
        ok, said = addons.install(p, out["token"], True, via=via, boxed=bool(b.get("boxed")))
        if not ok:
            raise RuntimeError(said)
    from kurooto.core import overlay

    st = overlay.reload_linked(app)
    row = (st.get("linked") or {}).get(name) or {}
    off = []
    for mid in row.get("modules") or []:
        if not app.is_on(mid):
            ok, why = app.enable(mid)
            off += [] if ok else [why]
    scratch.remove(app, sc)
    lines = [f"{b['title']} is {'updated' if b.get('update') else 'added and switched on'}."]
    if alone:
        lines = [f"I made myself something: {b['title']}. {b['plan']['description']}"]
        if b.get("update"):
            lines = [f"I changed {b['title']}. {b['plan']['description']}"]
        lines += [b["why"]] if b.get("why") else []
    if row.get("problem") or off:
        lines = [f"{b['title']} is added, but it isn't on: {row.get('problem') or '; '.join(off)}."]
    say = b["plan"]["example"]["say"]
    if say:
        lines.append(f'Try: "{say}"')
    mine = alone and who is not None  # its own goes to your GitHub only when you say so
    who = None if alone else who
    url, why = publish.push(app, repo, name, b["title"], bool(b.get("public")), who) if who else ("", "")
    store.change(app, b["id"], status="added", sid=None, url=url or b.get("url") or "", error="", added_at=time.time())
    if url:
        lines.append(f"It's on your GitHub: {url}")
    elif why:
        lines.append(f"It works here, but {why}")
    elif alone:
        lines.append("It runs in a sandbox of its own: no internet, no programs, none of your files.")
    else:
        lines.append(f"Its repository: {repo}")
    app.events.emit("selfbuild_added", id=b["id"], name=name, update=bool(b.get("update")), pushed=bool(url))
    more = [("Push again", "push")] if why else [("Put it on my GitHub", "push")] if mine else []
    return "\n".join(lines), [[("Undo", "undo"), *more]]


def push_again(app: App, bid: str) -> str:
    b = store.get(app, bid)
    who = publish.account(app)
    if b is None or b["status"] != "added" or not b.get("repo"):
        return "There's nothing to push."
    if who is None:
        return "gh isn't signed in to GitHub: run gh auth login in a terminal, then try again."

    def go() -> None:
        found = scan.find(app, Path(b["repo"]))
        if found:
            _tell(app, b, "Not pushed: there are keys or personal details in it.\n" + scan.text(found))
            return
        url, why = publish.push(app, Path(b["repo"]), b["name"], b["title"], bool(b.get("public")), who)
        if url:
            store.change(app, bid, url=url)
        _tell(app, b, f"It's on your GitHub: {url}" if url else f"Not pushed: {why}")

    _spawn(go)
    return "Pushing it."


def undo(app: App, bid: str) -> str:
    """Take back the last Add or Update. Its repository stays."""
    from kurooto.core import overlay

    b = store.get(app, bid)
    if b is None or b["status"] != "added":
        return "There's nothing to undo."
    ok, said = addons.undo(app.paths, b["name"]) if b.get("update") else addons.remove(app.paths, b["name"])
    if ok:
        overlay.reload_linked(app)
        store.change(app, bid, status="dropped", error="")
    return said


def let_go(app: App, name: str, b: dict) -> None:
    """One it made for itself that nobody used: it goes, and says so. What it kept stays in its box."""
    from kurooto.core import overlay

    ok, _ = addons.remove(app.paths, name)
    if not ok:
        return
    overlay.reload_linked(app)
    store.change(app, b["id"], status="dropped", error="unused")
    _tell(app, b, f"I took {b['title']} out again: neither of us used it for a month.", [("Bring it back", "back")])


def back(app: App, bid: str) -> str:
    from kurooto.core import overlay

    b = store.get(app, bid)
    if b is None or b.get("error") != "unused":
        return "That one isn't waiting any more."
    ok, said = addons.undo(app.paths, b["name"])
    if not ok:
        return said
    overlay.reload_linked(app)
    store.change(app, bid, status="added", error="", used=time.time())
    return switch_on(app, bid)


# ------------------------------------------------------------------------------------------- when one breaks
BROKEN = (
    "It fails while it runs, with this error: {error}. "
    "Find the cause and fix it, with a test that would have caught it."
)


def broke(app: App, name: str, error: str) -> None:
    """A plugin made here keeps failing: its features go off, and you're offered a fix."""
    b = store.built(app).get(name)
    if b is None:
        return
    rec = addons.installed(app.paths).get(name) or {}
    off = [f for f in (rec.get("manifest") or {}).get("features") or [] if app.is_on(f)]
    for mid in off:
        app.disable(mid)
    store.change(app, b["id"], error=error[:600], broke=time.time())
    app.events.emit("selfbuild_broke", name=name)
    if rec.get("boxed") and app.settings.get("selfbuild.add_itself") and not b.get("mended") and builder(app):
        wish(app, "self", BROKEN.format(error=error[:600]), "it kept failing", name=name, update=True, mended=True)
        said = f"{b['title']}, which I made for myself, kept failing. It's off, and I'm fixing it."
        app.notify(said, kind="info", why="selfbuild.broke")
        return
    fixes = [[("Fix it", f"bld:{b['id']}:fix"), ("Switch it on", f"bld:{b['id']}:on")]]
    said = f"{b['title']} kept failing, so I switched it off. The error: {error[:300]}"
    app.notify(said, kind="info", why="selfbuild.broke", buttons=fixes)


def fix(app: App, bid: str) -> str:
    b = store.get(app, bid)
    if b is None or b["status"] != "added":
        return "That plugin isn't there any more."
    return ask(app, BROKEN.format(error=b.get("error")), reply_to=b.get("reply_to"), name=b["name"])


def switch_on(app: App, bid: str) -> str:
    b = store.get(app, bid) or {}
    rec = addons.installed(app.paths).get(b.get("name") or "") or {}
    said = [app.enable(f)[1] for f in (rec.get("manifest") or {}).get("features") or []]
    return ". ".join(said) or "That plugin isn't there any more."


BUTTON = {
    "yes": lambda a, i: confirm(a, i),
    "private": lambda a, i: confirm(a, i, public=False),
    "public": lambda a, i: confirm(a, i, public=True),
    "change": change, "drop": drop, "add": add, "try": try_it, "again": again, "undo": undo, "push": push_again,
    "fix": fix, "on": switch_on, "back": back,
}  # fmt: skip


def button(app: App, ref: str, act: str) -> str:
    if act == "anyway":
        b = store.get(app, ref)
        if b is None:
            return "It's gone."
        return ask(app, b["request"], b.get("reply_to"), public=bool(b.get("public")), force=True)
    fn = BUTTON.get(act)
    return fn(app, ref) if fn else "unknown button"


def resume(app: App) -> None:
    """After a restart: a check that was under way starts again (its AI request resumes by itself)."""
    for b in store.every(app):
        if b["status"] == "building" and b.get("checking"):
            _spawn(check, app, b["id"])
        elif b["status"] == "adding":
            store.change(app, b["id"], status="ready")


STATUS = {
    "planning": "planning it",
    "card": "waits for your yes",
    "building": "being built",
    "ready": "ready: waits for Add",
    "adding": "being added",
    "added": "added",
    "failed": "didn't work out",
    "dropped": "dropped",
}


def _shown(app: App) -> list[dict]:
    """The records worth a line: what's under way, what failed, and each plugin you have once (its latest)."""
    have = {b["id"] for b in store.built(app).values()}
    return [b for b in store.every(app) if b["status"] != "dropped" and (b["status"] != "added" or b["id"] in have)]


def _state(b: dict) -> str:
    if b.get("checking") and b["status"] == "building":
        return "being checked"
    said = STATUS[b["status"]]
    return said.replace("Add", "Update").replace("added", "updated") if b.get("update") and said != "added" else said


def listing(app: App) -> str:
    rows = _shown(app)[:12]
    if not rows:
        return "Nothing built yet. Say what I should be able to do: /build log how much water I drink"
    out = []
    for b in rows:
        where = f" {b['url']}" if b.get("url") else f" {b['repo']}" if b.get("repo") and b["status"] == "added" else ""
        out.append(f"- {b.get('title') or b['request'][:60]}: {_state(b)}{where}")
    return "\n".join(out)


def rows(app: App, who: dict | None = None) -> list[dict]:
    """The dashboard's list (Plugins, Build one). who: publish.account(), for the cards."""
    out = []
    for b in _shown(app):
        text, buttons = "", []
        if b["status"] == "ready":
            try:
                text, buttons = ready(app, b)
            except (addons.AddonError, OSError) as e:
                text = str(e)
        elif b["status"] == "card":
            text, buttons = _card(app, b, who)
        elif b["status"] == "failed":
            err = b.get("error") or ""
            text = err[:1].upper() + err[1:]
            buttons = [[("Try again", "again"), ("Change", "change"), ("Drop", "drop")]]
        flat = [x for r in buttons for x in r]
        title = b.get("title") or textwrap.shorten(b["request"], 80, placeholder="…")
        text = text.removeprefix(f"{title}: ")  # it's the row's heading already
        out.append({"id": b["id"], "name": b.get("name") or "", "title": title, "state": _state(b),
                    "status": b["status"], "text": text, "buttons": flat, "url": b.get("url") or "",
                    "repo": b.get("repo") or "", "public": bool(b.get("public")), "at": b["at"]})  # fmt: skip
    return out[:20]
