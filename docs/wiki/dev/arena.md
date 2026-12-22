# Sub-agents, Competition, Ring mode and fresh chats

0.12.1. `src/kurooto/arena/` has the steps, `modules/arena.py` the two features, the Arena page's data and its taps.

## Staying in the chat (`core/inchat.py`)

`App.handle` passes `inchat.note(app, msg)`, `{"reply_to", "session"}`, to whatever a command starts; it's kept in the
work's own record, so it outlives a restart. `context()` is that chat's last turns (`chat.commands_see`), put before every
prompt; `say()` posts there; `show()` edits one line in place (a ref of `"-"` means it can't be, so it's said once);
`submit()` makes a request with the chat's project, `turn=False` for steps whose answers aren't turns of the chat;
`keep()` appends the question and the outcome to the chat's history. `/plan` runs as a turn, so it needs no `keep()`.
In a fresh chat `/plan`, `/loop` and `/agents` refuse (`FRESH`), and the arena's requests are sealed like the chat.

## Sub-agents (`team.py`)

`command` → the planner's request → `planned` (`parts_of()` reads its JSON; a wait for a later part is dropped, so the
order always ends) → card → `go` → `_next` starts every part whose waits are over → `did` → at the end the merging
request → `merged` → `_answer`. Parts are ordinary requests with tools, in the `arena` lane. Planner and merger use the
loop's planner role. State changes happen under `arena.LOCK`, as in `ring.py`; button prefix `sub`.

## Seats

A seat is `<AI>[:<model>][@<effort>]`, parsed by `core/loops.py seat()` (loops use it too). `arena.ask()` turns one into
a quiet job in a lane of its own (`arena`, three at once), so your own requests never wait for a panel, with
`text_only=TEXT_WEB`: no tool of Kurooto's and no files, but the web search. When a fallback AI answered
instead, `arena.stood_in()` says so: Competition then compares nothing, Ring mode keeps the post and shows who wrote it.

## Competition (`compete.py`)

`start` → two jobs → `answered` (both in: A and B are sent, the judge is asked once per order) → `judged` → `_finish`.

- `rec["shown"]` is the order you see, drawn at the start. Names appear only in `reveal()`, after your pick; `page()`
  leaves `who` empty until then.
- `judge_won()`: a seat only if every readable verdict agrees; else a tie. A judge that always likes the first place
  gives two different seats, so its bias can't score.
- `settle()` closes rounds whose requests were lost.

## Ring mode (`ring.py`)

`start` → card → `go` → `_round` per round → `posted` → `summed`. A round is a barrier: the next starts when every seat
still in has posted or dropped out. A post belongs to its round's number, so a late one changes nothing. State changes
happen under `arena.LOCK`; `_round` holds it while it submits, so an answer can't arrive before its job id is stored.
`resume()` stops a panel whose jobs are gone after a restart.

Both emit `arena_step`; `static/arena.js` fetches `GET /api/arena` again on it. `POST /api/arena` takes `{what, q}` or
`{what, id, act}`.

## Fresh chats

`chat.fresh`. A job with `audience="fresh"` runs like a guest's (no memory, profile, notes, MCP, session; an empty
folder, `jobs.fresh_folder`) with `providers/context.py fresh_context` and the web search. Afterwards `_after` skips the
watchers and blanks the job's prompt and result, so nothing learns from it or finds it. Tools are held by
`core/tools.py` too, in case a request reaches for one another way.

A chat is fresh when its row says so (`calls/sessions.py`). `App.handle` sends its messages straight to
`chat.ask_fresh()`, before anything that reads, learns or acts; only slash commands still work. Its turns are in
`chat/fresh/`, outside `history_files()`, which learning reads; `/forget` and retention reach both.

Tests: `tests/unit/test_inchat.py`, `tests/unit/test_arena.py`, `tests/unit/test_fresh_chat.py`.
