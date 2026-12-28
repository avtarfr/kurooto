# Alive (`kurooto/alive/`, `modules/alive.py`)

0.11.0. An event in, the right way to bring it up out. It sits on Brain and adds no way around it: everything it says
goes through `app.notify` (Brain's gate and door, Calm), `Calls.place` or `Voice`, with the reasons `alive.event`,
`alive.call`, `alive.follow` and `alive.think` (core/calm.py).

| File | What |
|---|---|
| `state.py` | one state from every sense: `read` (pure), `tick` (keeps since, "just woke", emits `owner_state`), `current`, `name` |
| `choose.py` | `choose(stake, urgency, act_now, where, level)` → quiet, save, say, message, call; `why` in words |
| `loop.py` | `Thing`, `bring_up` (once per id), the kept list, the detectors, `rescue` for a failed request |
| `hello.py` | the one thing at the desk; `Face.greet` uses `compose` when it's on, `arrived` does it without Face |
| `follow.py` | `promises.MADE` → a scheduled request → `promises.settle` and `bring_up` |
| `current.py` | the last five things dealt with; a line in a chat turn that points at something, a call's brief |
| `character.py` | who it is: the lines in `headless_context`, and first in `Calls.config_template` (0.14.1; `call_context` no longer has them); `feelings.say/vocal` keep quiet with it on, and `persona.card_text` uses `CARD_HEAD_SELF`, which doesn't say it has no life of its own |
| `think.py` | the open questions: ask, step, check, all background jobs with `then=alive_think`; `on_mind()` gives the latest to chats (`mind_text`), the call's instructions (`Calls.config_template`: a brief is gone after its first turn) and the tool `my_thoughts` (`alive.share`, 0.14.1) |
| `wants.py` | (0.15.0) what it would like for itself: `due`/`prompt` (a "wish" step of `think.tick`), `heard` (also a step's `want`), then `selfbuild.make.wish` or one `app.ask`; `moved` follows the build, `tick` starts the next and lets go of the unused |

| `cards.py` | (0.16.0) what a walk may start from: public feeds, Wikipedia, HN, arXiv, YouTube; `deal` picks by chance (`DICE`), one near an old grab, one at most from their field |
| `reading.py` | pages opened by Kurooto: `look`, `seek` → `opened` → `kept`, `found_line` (is the copied line on the page?) |
| `walk.py` | out, a page at a time, chewed over by the other AI; `been` ("I was just there") |
| `roam.py` | (0.16.2) the same through the concept graph: `deal` lays out notes by chance, `_doors` are a note's typed links, what links to it, what's near by the kept vectors (`cg.kept_vectors`), one from anywhere; then `_mull` by the other AI |
| `tell.py` | the one thing it wants to tell: held, told once anywhere, spent; "Huh." |
| `obsession.py`, `argue.py`, `bench.py`, `bets.py`, `looked.py` | its other pastimes, one file each |
| `watch.py` | a video through Gemini: notes as text |
| `weather.py`, `shared.py` | its own day; what the two of you did |
| `oncall.py` | `hold_on`, `wander`, the cold open (`/opening`, asked by the call page) |

**To raise something new**, build a `Thing` and call `loop.bring_up(app, thing)`. The id says it's the same thing
again, so put what would make it new in it (the new date, not the time now). Stake is what's lost if they never hear of
it; urgency is how soon; `act_now` is whether they can do something about it this minute. Don't pick the way yourself.

**The state's order** is in `state.read`: asleep, in class, walking or in a vehicle, at the desk, out, on the phone,
away. Being seen at the desk beats a phone that left a place. A sense that raises says nothing. Rule R7 holds: the state
never goes into an AI's context; only the chosen words do.

**rescue** runs in `JobQueue._after` before the failure is told. It only takes a request that used none of Kurooto's
tools, isn't quiet, and failed by itself (not a limit, a denial or your cancel), once per job. `JobQueue.again` puts the
same row back, so its chat and follow-up stay.

**Thinking** has no daily cap: `busy()` names what holds it (off, battery, a step under way, a request of yours, the
gap). (0.14.1) An answer that failed or can't be read goes through `_missed()`: its question moves to the back (`held`), the
gap doubles for each failure in a row (`fails`, up to `REST_MAX_S`), and `MISS_MAX` unusable answers end that question; a
limit, a sign-in or a cancel isn't counted against it. A check that failed waits its turn, so it can't block the rest.
Questions: `SPARKS` are dealt at random with each request for new ones, `ground()` gives projects and courses only, and
`WORK_MAX` open ones at most are around your work. The queue keeps the reserve; a limit Kurooto only learned by counting
doesn't hold it back (`quota.soft`), so it goes on until that AI says no, then uses the other one. (0.16.10) `alive.brain` pins it all: `think.pinned()` wins in `brains()` and `think.submit`, and in
`selfbuild.make._on` for a build with `want`; they pass `alone=True` to `jobs.submit`, so no stand-in answers. `clean()` drops anything about health, money, mood or people, on what goes in and on
what comes out.

## Its own time (0.16.0)

`think.tick` is the only clock. Each part in `think.PARTS` has `due(app)` (0: not now; 1 and up: overdue), `step(app,
brains)` (submits one request with `think.submit`, returns its name or "") and `answered(app, do, got, payload)`; `failed`
if a lost answer needs anything. The most overdue goes, so none starves the rest, and there's one request under way at a
time. Answers run on a thread of their own, because they open pages or run programs.

**An AI's word about a page isn't proof.** Its web tool gives it a summary, or only a search result, and it can't tell. So:
`reading.seek` asks only for addresses, `opened` fetches them here, the next request (`text_only`) gets the text, and
`kept` drops each copied line that isn't there. Use these for anything that says "I read". `found_line` returns the page's
own sentence, needs 60% of the words and every figure to match.

**What may go in:** `think.clean` for anything about them (no health, money, mood, people); `think.public` for what came off
public pages or where they send it, where tax law and hospitals are subjects like any other and only "your" money isn't. `roam.fit` for a line of a concept
note: there `$2` is a formula and a model reads tokens, so a line `clean` stops still passes when it names nobody, no
password and no long number. A whole note goes through `tidy.may_ask_ai` first.

**Rules for a new pastime:** its own `alive.<part>` switch and `on(app)`; state in a `Store`; everything it says from what
really happened, with its page or file; `forget(app, id)` wired into `alive/forget`; caps only through `limits.of`, with a
row for MAX; nothing that writes outside its own folder. The one exception is `roam._link`: one typed line in a note's Links
section, through `gw.add_links` and `gw.guarded` like the concept graph's own, committed, with a `tidy.record` row whose
`undo` (`kind: "link"`) goes to `roam.undraw`, and a `once` key so an undone one isn't drawn again. `looked` reads and never runs; `bench` runs only in
`selfbuild.box`. `promises.SPOKE` hooks get every word Kurooto said, so `tell.heard` knows when a find was told.

**A clash between two notes** counts only when both lines are found in the notes. It's then a question with that finding as
its first step (`think.add(..., found=)`), never news.

Tests: `tests/unit/test_own_time.py` (pages from a dict, notes from a fixture, no network).

## What MAX lifts (`core/limits.py`, 0.15.0)

Every limit that only kept Kurooto quiet or small is a row in one of two tables, with its value at MAX, what it is in
words, and its unit. `on(app)` is true at level `max` with Alive and `alive.no_limits` on.

- `SETTINGS`: a setting's default at MAX. `Settings._merged()` lays `lift(tree)` between the defaults and the user's own
  values, so a value they set always wins and nothing is written to their file. `Settings.defaults(section)` has the lift
  (for "changed" and Reset); `Settings.plain(key)` is the normal default.
- `FIXED`: a number in the code, `"module:NAME"`. Keep the constant where it is (that's the normal value) and read it
  with `limits.of(app, "module:NAME")`.

**A new limit:** ask first whether it protects something (the night, money, their data, their attention in class, a loop
that can't end). If it does, leave it out and say so in the docstring's list. If it only keeps Kurooto quiet or small, add
a row, or don't add the limit. Show a count with `limits.count(n, cap)`: `NONE` (1000) reads "no limit".

Side effects to know: with `jobs.parallel` above 1 for `you`, `JobQueue._claim` skips a request whose chat (`_chat()`) is
being answered. `feelings.vocal` asks `Notifier.blocked()` whether the gate threw a message away: a worry nobody saw
doesn't count as said (at every level).

Tests: `tests/unit/test_alive_state.py`, `tests/unit/test_alive.py`, `tests/unit/test_limits.py`.
