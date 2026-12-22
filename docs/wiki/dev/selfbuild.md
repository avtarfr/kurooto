# Build plugins (selfbuild, 0.12.0)

"Build X into yourself" becomes an add-on by link whose repository is the user's own. User page:
[selfbuild.md](../user/selfbuild.md). Off by default; feature `selfbuild` (`modules/selfbuild.py`), steps in
`kurooto/selfbuild/`. The whole folder is protected (`mind/stops.py`): Kurooto can't propose changes to it.

| File | What |
|---|---|
| `make.py` | the steps, each ending in a message with buttons `bld:<id>:<act>`; `rows()` for the dashboard |
| `plan.py` | the planning prompt; `read()` keeps only checked fields; `card()`; `taken()` command names |
| `tryout.py` | runs a copy in the sandbox (bubblewrap, macOS's sandbox-exec): load, tests, the example |
| `box.py` | (0.15.0) the sandbox a plugin Kurooto made for itself runs in for good, and the stand-in feature in Kurooto |
| `testing.py` | `Plugin(folder)`: a pretend Kurooto with one plugin, for its own tests and for the try |
| `scan.py` | keys and personal details, as file, line and kind, never the value |
| `publish.py` | `gh`: account, identity (GitHub's no-reply address), push |
| `store.py` | `<state>/builds.json`, the repositories' folder, `named()` ("the water log") |
| `data/plugin-guide.md`, `data/plugin-example/` | what the AI gets with every build; the example must pass `tryout` |

## The states

`planning → card → building → ready → adding → added`, with `failed` and `dropped`.

- `planning`: a `text_only` job, answered in JSON. `{"already": ...}` ends it with **Build it anyway**.
- `card`: `confirm()` makes the repository (one empty commit) and a scratch worktree of it (`core/scratch.py`).
- `building`: a job in that worktree. `check()` then runs `look()`, whose problems go back to the AI, `TRIES` (3)
  times. A check that was running at a restart runs again (`resume()`).
- `ready → added`: scan again, commit, fast-forward `main`, `addons.fetch` and `install` from the local repository (so
  it's pinned and digest-checked like any other), `overlay.reload_linked`, enable, push. A failed push is only said.
- A change (`update`) starts at `planning` with the plugin's present card. When `wider()` finds no new site or program,
  the second card is skipped, and the result is what's agreed to.

## Taps

`core/tap.py`: `bld` buttons are `addon.install`; the push is `repo.publish`, a button only. The AI's one tool,
`build_into_yourself`, makes a plan. `tests/unit/test_selfbuild.py` walks the whole way with a stand-in AI and GitHub.

## Requests

The two intents (`selfbuild.also`, `selfbuild.build`) are narrow. A request too long for instant ones goes to
`SelfBuild.take()` first (`App.handle`), since people describe what they want in a few sentences.

## Kurooto's own (0.15.0)

`wish(app, want, what, why)` (called by `alive/wants.py`) goes the same way, with `want` and `why` in the build, its AI
requests in the background, and `selfbuild.own` as the reason of its messages.

- `free(plan)`: no hosts, no programs, no `reads` (a field only its own plans are asked for: what of the user's it would
  have to read). Free, and `box.works()`: `boxed`.
- `itself(app, build)`: boxed and `selfbuild.add_itself`. Only then no card and no Add tap: `check()` adds it
  (`via="itself"`), says so with Undo, and pushes nothing. `BY_ITSELF["plugin.own"]` in `core/tap.py` is the exception.
- An AI's limit is not a failure (`_later`): the want waits an hour. `broke()` mends a boxed one once. `let_go()` takes
  out what nobody used, `back()` returns it.

**The box** (`box.py`). `addons.install(boxed=True)` marks the record; `overlay.load_linked` then calls `box.load` instead
of importing the code, so Kurooto never runs it in its own process. In the box, `serve()` runs the plugin in
`testing.Plugin` with a home that stays (`<state>/boxes/<name>/home`) and answers one JSON line a request: hello,
command, match, intent, tool, job. Outside, `Box` starts it when needed, ends it after `IDLE_S`, gives each call
`CALL_S` and stops one that floods; `Boxed` is the `Module` with its commands, intents, tools and jobs, guarded and held to
the card like any add-on. What it offers is asked once for each digest and kept in `offers.json`, outside the box.

bubblewrap gives it `--unshare-all` (no network, no other processes), a cleared environment, the system and Python
read-only, and nothing else: not `/etc/passwd`, not the config, state or data folders. What can't work there raises
(`testing.NOT_THERE`: `jobs.submit`, `ask.ask`, `scheduler.at`). An intent needs examples: only a message sharing a word
with one wakes it. `tests/unit/test_wants.py` checks from inside what it can reach.

## Breaking

`core/overlay.py` emits `addon_failed` for each failure it catches. Three within an hour for a plugin in
`store.built()` turn its features off (`broke()`), once, with the last error.

## Writing one by hand

The same guide and example work for people: copy `src/kurooto/data/plugin-example`, read `plugin-guide.md`, and run
its tests with `python -m unittest discover -s tests` where Kurooto is importable. Push it anywhere git can reach and
add it by its address.
