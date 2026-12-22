# Build plugins (selfbuild, 0.12.0)

"Build X into yourself" becomes an add-on by link whose repository is the user's own. User page:
[selfbuild.md](../user/selfbuild.md). Off by default; feature `selfbuild` (`modules/selfbuild.py`), steps in
`kurooto/selfbuild/`. The whole folder is protected (`mind/stops.py`): Kurooto can't propose changes to it.

| File | What |
|---|---|
| `make.py` | the steps, each ending in a message with buttons `bld:<id>:<act>`; `rows()` for the dashboard |
| `plan.py` | the planning prompt; `read()` keeps only checked fields; `card()`; `taken()` command names |
| `tryout.py` | runs a copy in the sandbox (bubblewrap, macOS's sandbox-exec): load, tests, the example |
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

## Breaking

`core/overlay.py` emits `addon_failed` for each failure it catches. Three within an hour for a plugin in
`store.built()` turn its features off (`broke()`), once, with the last error.

## Writing one by hand

The same guide and example work for people: copy `src/kurooto/data/plugin-example`, read `plugin-guide.md`, and run
its tests with `python -m unittest discover -s tests` where Kurooto is importable. Push it anywhere git can reach and
add it by its address.
