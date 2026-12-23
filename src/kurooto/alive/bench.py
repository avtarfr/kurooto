"""The Bench (0.16.0, alive.bench): Kurooto builds small things that run, because it doubts something ("Pi? No. I'm
measuring.") or because it wants to see or hear it.

One thing at a time. A step is: your AI writes the program, it runs here in the same kind of box as a plugin of its own
(selfbuild/box.py: no internet, none of your files, its own folder, CPU and memory limits), and the next step sees what
came out. Every version and every output is kept, the failed ones too. It ends in a verdict it can repeat, or in the
bin with the reason, after ROUNDS versions at most.

    due(app), step(app, brains), answered(...)   as one of the steps of its own time (think.py), on the charger
    again(app, how)                              "run that again with noise": the last thing, changed the way you say
    on_mind(app), view(app), text(app)           /bench
"""

from __future__ import annotations

import base64
import functools
import importlib.util
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import TYPE_CHECKING

from kurooto import alive
from kurooto.alive import cards, weather
from kurooto.core import limits
from kurooto.core.state import Store

if TYPE_CHECKING:
    from kurooto.app import App

STORE = Store("alive-bench.json", now=dict, past=list, last=float)
DIR = "alive-bench"
KEEP = 40  # things kept, with all their versions
ROUNDS = 8  # versions of one thing before it has to end
RUN_S = 120
OUT = 5000
CODE = 24_000
SHOW = (".svg", ".txt", ".csv", ".wav")
SVG_MAX = 400_000
# at MAX sooner (core/limits.py)
BENCH_S = 12 * 3600  # between two new things
ROUND_S = 20 * 60  # between two versions of the same one
NEW = """This is your own time, and you have a bench: you may build one small thing that runs. Nobody asked for it.

What's around in your head:
{mind}

What you built before (not again, unless you now know better):
{past}

Pick ONE thing you want to find out or just want to see: something you doubt and could measure instead of believing, \
something that ought to look or sound strange when it runs, a toy version of something you read about on a walk, a \
small world with silly rules you want to watch. Dealt by chance, in case one of these helps: {sparks}.

Never a textbook demonstration: if you already know how it comes out (a law of large numbers, an arcsine law, pi from \
darts, a birthday problem), there's nothing to build. Either answer should be able to surprise you, or it's something \
to look at and not a question at all. Not a tool, not something for them, nothing about how you run yourself. It has \
to show something on its own in under {secs} seconds.
{how}
Answer with ONE JSON object and nothing else: {{"name": "two to four words", "why": "why you want to know or see it, \
one sentence as yourself", "bet": "what you think will come out, before it runs, one sentence", "code": "the whole \
program"}}, or {{"name": ""}} when nothing itches."""
HOW = """
The program: one Python file, at most 200 lines, {libs}. No internet, no files but its own folder (the working \
directory), no windows, no input. Print what matters in a few lines with units. If there's something to look at, write \
it as out.svg (drawn by your own code, under 300 KB). Seed anything random and print the seed."""
NEXT = """Your bench: {name}. Why: {why}
What you thought would come out: {bet}

Version {n}:
```python
{code}
```
{ran}
What came out:
{out}
{notes}{ask}
Look at it properly. Is the result real, or is it the program? What would show the difference? Then either change it, \
or stop: a thing that has shown you what you wanted is done, and one that isn't going anywhere goes in the bin.
{how}
Answer with ONE JSON object and nothing else: {{"note": "what this version showed, one or two sentences, with the \
numbers", "then": "change", "done" or "bin", "code": "only for change: the whole new program", "verdict": "only for \
done or bin: what you now know, or why it's in the bin, one to three sentences, saying whether you'd called it. \
{voice}", "tell": "only for done, if it's too good to keep: the one or two sentences you'd say to them out of
nowhere"}}"""


def on(app: App) -> bool:
    from kurooto.selfbuild import box

    return alive.part_on(app, "bench") and box.works()


@functools.lru_cache(maxsize=1)
def python() -> tuple[str, tuple[str, ...]]:
    """The Python the bench runs, and what it has: this computer's own when that one has NumPy, else Kurooto's."""
    ask = "import importlib.util as u;print(*[m for m in ('numpy','scipy','PIL') if u.find_spec(m)])"
    best = (sys.executable, tuple(m for m in ("numpy", "scipy", "PIL") if importlib.util.find_spec(m)))
    if "numpy" not in best[1] and Path("/usr/bin/python3").exists():
        try:
            r = subprocess.run(["/usr/bin/python3", "-I", "-c", ask], capture_output=True, text=True, timeout=20,
                               check=False)  # fmt: skip
        except (OSError, subprocess.TimeoutExpired):
            return best
        if r.returncode == 0 and "numpy" in r.stdout.split():
            return "/usr/bin/python3", tuple(r.stdout.split())
    return best


def _libs() -> str:
    have = python()[1]
    return f"the standard library{' and ' + ', '.join(have) if have else ' only'}"


def due(app: App) -> float:
    from kurooto.core import power

    if not on(app) or not power.on_ac():
        return 0.0
    d = STORE.load(app)
    if d["now"].get("ask"):
        return 90.0  # you want to see it again
    gap = limits.of(app, "alive.bench:ROUND_S" if d["now"] else "alive.bench:BENCH_S")
    return (time.time() - d["last"]) / (gap * weather.pace(app))


# ------------------------------------------------------------------------------------------------------ building
def folder(app: App, bid: str) -> Path:
    return app.paths.state / DIR / re.sub(r"\W", "", bid)


def step(app: App, brains: list[str]) -> str:
    from kurooto.alive import roam, think, walk

    d = STORE.load(app)
    o, how = d["now"], HOW.format(libs=_libs())
    STORE.change(app, lambda d: d.update(last=time.time()))
    if not o:
        mind = (
            "\n".join(f"- {x}" for x in [*walk.on_mind(app, 4), *roam.on_mind(app, 3), *_doubts(app)])
            or "- nothing in particular"
        )
        past = "\n".join(f"- {x['name']}: {x.get('verdict') or x['why']}" for x in d["past"][-15:]) or "- nothing yet"
        prompt = NEW.format(mind=mind, past=past, secs=RUN_S, how=how,
                            sparks=", ".join(cards.DICE.sample(think.SPARKS, 4)))  # fmt: skip
        think.submit(app, prompt, "At the bench", {"do": "bench", "new": True}, brains[0] if brains else "")
        return "bench"
    v = o["versions"][-1]
    n = len(o["versions"])
    before = [f"{i}. {x['note']}" for i, x in enumerate(o["versions"][:-1], 1) if x.get("note")]
    notes = "\nWhat the versions before showed:\n" + "\n".join(before) + "\n" if before else ""
    ask = f'\nThey want to see it again: "{o["ask"]}". So this time change it, that way.\n' if o.get("ask") else ""
    if n >= ROUNDS and not o.get("ask"):
        ask = "\nThat was the last version: end it now, done or bin.\n"
    code = (folder(app, o["id"]) / f"v{n}.py").read_text(encoding="utf-8")
    prompt = NEXT.format(name=o["name"], why=o["why"], bet=o["bet"] or "-", n=n, code=code, ran=v["ran"],
                         out=v["out"] or "(it printed nothing)", notes=notes, ask=ask, how=how,
                         voice=walk.VOICE)  # fmt: skip
    think.submit(app, prompt, f"At the bench: {o['name']}", {"do": "bench", "id": o["id"]},
                 brains[n % len(brains)] if brains else "")  # fmt: skip
    return "bench"


def _doubts(app: App) -> list[str]:
    from kurooto.alive import argue

    if not argue.on(app):
        return []
    return [f"You think: {v['claim']} What would change that: {v['flips']}" for v in argue.view(app)[:4]]


def run(app: App, bid: str, code: str, n: int) -> dict:
    """One version in the box: {"at", "ran" (a sentence), "ok", "out", "files"}."""
    from kurooto.selfbuild import box

    base = folder(app, bid)
    base.mkdir(parents=True, exist_ok=True)
    (base / f"v{n}.py").write_text(code, encoding="utf-8")
    work = base / f"v{n}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    prog = base / "prog"  # what the box sees, read-only: this version, and nothing else of the bench
    prog.mkdir(exist_ok=True)
    (prog / "main.py").write_text(code, encoding="utf-8")
    argv = box._argv(app, prog, work, [python()[0], "-I", f"{box.PLUGIN}/main.py"])  # noqa: SLF001 (the same box)
    t0 = time.monotonic()
    try:
        r = subprocess.run(argv, capture_output=True, timeout=RUN_S, check=False, preexec_fn=box._limits)  # noqa: S603, SLF001, PLW1509
        ok, out, err = r.returncode == 0, r.stdout, r.stderr
        ran = f"It ran in {time.monotonic() - t0:.1f} s." if ok else "It broke:"
    except subprocess.TimeoutExpired as e:
        ok, out, err, ran = False, e.stdout or b"", b"", f"I stopped it after {RUN_S} seconds."
    except OSError as e:
        ok, out, err, ran = False, b"", str(e).encode(), "The box didn't start."
    said = out.decode("utf-8", "replace").strip()
    if not ok:
        said += "\n" + err.decode("utf-8", "replace").strip()[-1500:]
    files = sorted(p.name for p in work.iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() in SHOW
                   and p.stat().st_size <= SVG_MAX)[:4]  # fmt: skip
    if files:
        said += f"\n(it wrote {', '.join(files)})"
    said = said.strip()
    return {"at": time.time(), "ran": ran, "ok": ok, "files": files,
            "out": said if len(said) <= OUT else said[: OUT // 2] + "\n[...]\n" + said[-OUT // 2 :]}  # fmt: skip


def answered(app: App, do: str, got: dict, p: dict) -> None:
    from kurooto.alive import tell, think

    code = str(got.get("code") or "").strip()
    if p.get("new"):
        name, why, bet = (str(got.get(k) or "").strip()[:240] for k in ("name", "why", "bet"))
        if not name or not code or len(code) > CODE or not think.public(f"{name} {why} {bet}"):
            return
        o = {"id": uuid.uuid4().hex[:8], "name": name[:60], "why": why, "bet": bet, "at": time.time(), "versions": []}
        o["versions"].append(run(app, o["id"], code, 1))
        STORE.change(app, lambda d: d.update(now=o))
        app.events.emit("alive_bench", version=1, ok=o["versions"][0]["ok"])
        return
    o = STORE.load(app)["now"]
    if not o or o["id"] != p.get("id"):
        return
    n = len(o["versions"])
    o["versions"][-1]["note"] = str(got.get("note") or "").strip()[:500]
    asked = o.pop("ask", "")
    if got.get("then") == "change" and code and len(code) <= CODE and (n < ROUNDS or asked):
        o["versions"].append(run(app, o["id"], code, n + 1))
        STORE.change(app, lambda d: d.update(now=o))
        app.events.emit("alive_bench", version=n + 1, ok=o["versions"][-1]["ok"])
        if asked:
            v = o["versions"][-1]
            app.notify(f"{o['name']}, {asked}: {v['out'][-900:] or v['ran']}", kind="result", why="asked")
        return
    verdict = str(got.get("verdict") or got.get("note") or "").strip()[:700]
    o.update(state="bin" if got.get("then") == "bin" else "done", ended=time.time(),
             verdict=verdict if think.public(verdict) else "")  # fmt: skip

    def end(d: dict) -> list[str]:
        d["now"], d["past"] = {}, [*d["past"], o]
        gone, d["past"] = d["past"][:-KEEP], d["past"][-KEEP:]
        return [x["id"] for x in gone]

    for bid in STORE.change(app, end):
        shutil.rmtree(folder(app, bid), ignore_errors=True)
    app.events.emit("alive_bench_over", state=o["state"], versions=n)
    weather.note(
        app,
        0.4 if o["state"] == "done" else -0.2,
        f"{'finished' if o['state'] == 'done' else 'binned'} a thing on the bench: {o['name']}",
    )
    say = str(got.get("tell") or "").strip()[:400]
    if o["state"] == "done" and say and think.public(say):
        tell.hold(app, say, o["name"], "", 5, f"bench:{o['id']}")


def again(app: App, how: str) -> str:
    """ "Run that again with noise": the thing on the bench, or the last one that came off it, changed your way."""
    from kurooto.alive import shared

    how = " ".join(how.split())[:200]
    if not on(app):
        return "The bench is off (Settings, Alive, Build for fun)."

    def go(d: dict) -> dict:
        if not d["now"] and d["past"]:  # back on the bench, with its versions
            o = d["past"].pop()
            for k in ("state", "ended", "verdict"):
                o.pop(k, None)
            d["now"] = o
        if d["now"]:
            d["now"]["ask"] = how or "again"
        return d["now"]

    o = STORE.change(app, go)
    if not o:
        return "There's nothing on my bench yet."
    shared.note(app, "bench", f"{o['name']}, {how}" if how else o["name"], o["name"])
    return f"{o['name'].capitalize()}, {how or 'again'}. I'll put it back on the bench and show you what comes out."


# ------------------------------------------------------------------------------------------------------- telling
def on_mind(app: App) -> list[str]:
    from kurooto.alive import walk

    if not alive.part_on(app, "bench"):
        return []
    d = STORE.load(app)
    o = d["now"]
    if o:
        v = o["versions"][-1]
        so = v.get("note") or (o["versions"][-2].get("note") if len(o["versions"]) > 1 else "") or v["ran"]
        return [
            f"On your bench: {o['name']}. {o['why']} You thought: {o['bet']} Version {len(o['versions'])}: {so[:240]}"
        ]
    last = d["past"][-1] if d["past"] else None
    if last and time.time() - last["ended"] < 10 * 86400 and last.get("verdict"):
        end = "finished" if last["state"] == "done" else "binned"
        return [f"You {end} something on your bench {walk.ago(last['ended'])}: {last['name']}. {last['verdict'][:300]}"]
    return []


def picture(app: App, bid: str, n: int, name: str = "out.svg") -> bytes | None:
    """One version's drawing, for the page (shown as an image, so nothing in it can run)."""
    f = folder(app, bid) / f"v{int(n)}" / Path(name).name
    try:
        return f.read_bytes() if f.suffix == ".svg" and not f.is_symlink() and f.stat().st_size <= SVG_MAX else None
    except OSError:
        return None


def code_of(app: App, bid: str, n: int) -> str:
    try:
        return (folder(app, bid) / f"v{int(n)}.py").read_text(encoding="utf-8")
    except (OSError, ValueError):
        return ""


def view(app: App) -> dict:
    """For the page: each with its last drawing (as an image) and its program."""
    d = STORE.load(app)

    def row(o: dict, full: bool) -> dict:
        n = len(o["versions"])
        pic = next((p for k in range(n, 0, -1) if (p := picture(app, o["id"], k))), None) if full else None
        src = f"data:image/svg+xml;base64,{base64.b64encode(pic).decode()}" if pic else ""
        return {**o, "pic": src, "code": code_of(app, o["id"], n) if full else ""}

    past = list(reversed(d["past"]))[:12]
    return {"now": row(d["now"], True) if d["now"] else {}, "past": [row(o, i < 4) for i, o in enumerate(past)]}


def forget(app: App, bid: str) -> bool:
    def go(d: dict) -> bool:
        n = len(d["past"]) + bool(d["now"])
        d["past"] = [x for x in d["past"] if x["id"] != bid]
        if d["now"].get("id") == bid:
            d["now"] = {}
        return len(d["past"]) + bool(d["now"]) < n

    if not STORE.change(app, go):
        return False
    shutil.rmtree(folder(app, bid), ignore_errors=True)
    return True


def text(app: App) -> str:
    """/bench"""
    d = STORE.load(app)
    out = []
    if d["now"]:
        o = d["now"]
        out.append(f"On the bench: {o['name']}. {o['why']}\nI thought: {o['bet']}\nVersion {len(o['versions'])}: "
                   f"{o['versions'][-1]['out'][-700:] or o['versions'][-1]['ran']}")  # fmt: skip
    out += [f"{x['name']} ({'done' if x['state'] == 'done' else 'in the bin'}): {x.get('verdict') or x['why']}"
            for x in list(reversed(d["past"]))[:5]]  # fmt: skip
    if out:
        return "\n\n".join(out)
    return "Nothing on it yet." if on(app) else "The bench is off, or this computer has no sandbox for it (bubblewrap)."
