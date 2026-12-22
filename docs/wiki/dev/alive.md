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
| `character.py` | the lines in `headless_context` and `call_context`; `feelings.say/vocal` keep quiet with it on |
| `think.py` | the open questions: ask, step, check, all background jobs with `then=alive_think` |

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
gap). The queue keeps the reserve. `clean()` drops anything about health, money, mood or people, on what goes in and on
what comes out.

Tests: `tests/unit/test_alive_state.py`, `tests/unit/test_alive.py`.
