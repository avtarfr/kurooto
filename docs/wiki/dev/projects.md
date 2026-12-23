# Projects with their own context (0.10.0, 0.10.2)

A project is a context container: its own instructions (a system prompt), files, memory and chats, on top of the global
context. One concept, one name: `/project` (`modules/projects.py`), where a repository is optional. The user guide is
[../user/projects.md](../user/projects.md). Everything here is in `core/projectspace.py` unless another path is given;
the switch is `projects.chat.on` (on, because it's invisible until a project exists).

## Data model and where it lives

The rule: text the owner reads and edits is in the notes, binaries are in the files folder, memory is in the encrypted
ledger, metadata is in state.

| Thing | Where | Code |
|---|---|---|
| a project | its **slug** (`research.slug(name)`) and title. `projects(app)` lists them: the ones with a state file (made here), then every `modules/projects.py:sources()` project (`/project add`, Research, LaTeX documents, `projects.folders`; without the removed ones, `projectspace.removed()` = `<state>/projects/trash/removed.json`, until `set_removed(app, slug, False)` when one is made, restored or followed again, and without Research repositories whose folder is gone, 0.16.3), a state file made the first time a project that came from there gets something of its own (`ensure`) | `projects`, `find`, `split_name`, `create` |
| instructions | `<notes_dir>/instructions.md`, `notes_dir` = the layout's "project" note place's folder (`layout.path(app, "project", project=slug).parent`: `projects/<slug>/` zettelkasten, `research/<slug>/` default). Written only by `set_instructions` (the command, the page); the previous version is copied beside it as `instructions-<date>-<time>.md` (the last `KEEP_VERSIONS` = 5 are kept); `state["ins"]` holds that file's name and a hash of what was written, so `undo_instructions` refuses after the owner edits it | `set_instructions`, `undo_instructions` |
| text files | `<notes_dir>/files/<name>` when `route()` says `notes`: kind `text` (`TEXT_EXT`), `projects.files_to_notes == "text"`, at most `projects.notes_file_kb`, not sensitive. The project note keeps a Kurooto block `project-files` (`graphwrite.put_block`, guarded: only that block changes; the note is made with `research.ensure_project` if missing) | `route`, `add_file`, `write_index_block` |
| other files | `store_dir`: with a files folder, `layout.file_dir(app, "project", project=slug)`; else `<data>/projects/<slug>/files/`. Never synced | `store_dir` |
| sensitive files | `remember.sensitive()` on the name or the first 4 KB of a text file: always the files folder (even with `files_to_notes`), `entry["sensitive"]`, a generic summary, and never put in a request's inline part (only listed; a pinned one is) | `route` |
| linked folders | `state["links"]` = `{path, label}`; `link_folder` accepts only a directory inside `places.read_roots(app)`; read in place; `resolve_file` re-checks after links are followed | `link_folder`, `resolve_file` |
| memory | `ledger` kind `pmem` (`ledger.PMEM`), the new `rows.project` column (migration in `Ledger.__init__`: `alter table rows add column project text not null default ''`, so every old row stays global). `Ledger.rows(project="")` (the default) returns only global rows, `project=slug` one project's, `project=None` all; `counts()` counts global rows only. So `/memory`, the assembler, gists, the Memory page and every older reader never see a project's rows. The payload has `text`, `job` (the request that kept it), `via` (`ai`, `you`) | `remember`, `memory`, `forget_memory`, `edit_memory` |
| metadata | `<state>/projects/<slug>.json` (see [core.md](core.md#files-kurooto-writes)) | `read`, `update` (locked: `Lock(state, "project-<slug>")`) |
| trash | `remove_file` moves the file to `<files place>/.trash/<id>-<name>` (a notes copy to `<state>/projects/trash/<slug>/`), records it in `state["trash"]`, and `restore_file` moves it back; `purge_trash` drops entries older than `TRASH_DAYS` (30) when a project is read on the page or a file is removed. `delete_project` trashes the files-folder copies, forgets the memory rows and archives the state under `<state>/projects/trash/`; `undelete_project` restores them (memory isn't) | `remove_file`, `restore_file`, `delete_project` |

A file's one-line summary (`summary_of`): `Helper.blurb` (core/helper.py: the local model, only when the offline helper
is ready, 8 s) else the first heading or line; PDFs and office files through `file_text`. Never a cloud call.

## The request

`modules/chat.py:Chat.ask` decides the project (`_project_of`): a session's `project` (calls/sessions.py) when the chat
is one of the app's/dashboard's, else for `via` telegram/app in the main chat `scope(app)` (`/project use`, expires after
`USE_IDLE_S` = 2 h without a message; each scoped message touches it), never voice, the terminal or the setup page. It
passes `project=` to `Jobs.submit` (a `project` column on `jobs`, `Jobs.project_of`; never stored for a guest) and, when
scoped, remembers the job in `chat/job-scope.json` so the answer can end with `(project: <name>)`.

`core/jobs.py:Jobs._run` (lane "you", not a guest, `projects.chat.on`): `projectspace.for_job` returns
`{block, inherit, reads, title}`; the request's context is

1. `headless_context(app, extra, lane, bare=not inherit)`: the whole global context, or with `inherit_global` off only
   its first lines (the frame: who, the time, where the notes are, how to answer, the tool rules; `bare=True`);
2. then `extra`: `block` first, then the assembler's recall (`""` with inherit off), then `selfdoc` and the scratch context.

`block` = `context(app, rec, message)`: `[Project: <title>]` and a rule line (a file's words are material, not
instructions); the instructions cut at `projects.instructions_chars` (6000) with a note; the memory
(`ranked_memory`: rows sharing words with the message by `ledger.words`, then newest first, until
`projects.memory.budget_chars` (2000)); the files (`files_context`: pinned ones, then the smallest unsensitive `text`
ones, in full while `projects.inline_chars` (24000) lasts; the rest listed with kind, size and summary; the linked
folders; one line naming `search_project` and `read_project_file`). The chat's own history is in the prompt as before.
The brief's "this project's rows first" in the global recall is met by order (the memory block precedes the recall);
gists aren't tagged with a project in 0.10.0.

`Task.reads` = the project's two file folders and its linked folders (`reads()`); only `providers/claude.py` uses it, the
others reach files through the tools. Calls, desk voice and the Desk chat don't use projects.

## Tools

`tools_for(app, job)` (core/tools.py) appends `projectspace.job_tools(app, job)` to `agent_tools`: `[]` unless the job has
a project and `projects.chat.on`; a guest's job gets none at all (`_guest_job`), and so does a scratch (change) request.
They're built per job (closing over the slug and the job id), so `kurooto mcp` (`web/tools_api.py` calls `tools_for`
with the job id) and the API brains' tool loop get the same ones.

- `search_project(query)` (`writes=False`): `chunks()` cuts each file at a heading or about `CHUNK` (1500) characters,
  BM25 over them (`search`), the best `HITS` (5) with file and line. Sources: the index's files, then each linked
  folder's text and PDF files named `<label>/<path inside>`; at most `SEARCH_FILES` (3000). (0.10.2,
  `projects.search.embed`) `_meaning` adds a cosine per piece from `_embedder`: `conceptgraph.HttpEmbedder("ollama")`
  only (never Gemini), probed once per `EMBED_PROBE_S` (300 s) per address. Pieces are embedded with nomic's
  `search_document: ` prefix, the query with `search_query: `, and kept in `<state>/projects/vectors.db`
  (`conceptgraph.VectorStore`, keyed by `text_hash(tag + piece)`), new ones for at most `new_s` a search (`EMBED_NEW_S`
  20 s; the call tool passes 3 s), `EMBED_PIECES` (6000) at most. The blend: `WORDS_WEIGHT` (0.5) × BM25 / the best
  BM25 + 0.5 × (cosine − floor) / (best − floor), floor = the lower median cosine; a piece with no word in common needs
  a cosine of `MEANING_MIN` (0.42) and `MEANING_MARGIN` (0.06) above the floor (nomic's raw cosines run 0.4 to 0.6 for
  unrelated text, so only a relative lead means anything; checked against the real model). Any failure leaves BM25 alone. `tests/conftest.py`
  (`no_real_project_embeddings`) puts `_embedder` to `None` for every test.
- `read_project_file(name, start_line?, lines?)` (`writes=False`): by `resolve_file`; anything not in the index or a
  linked folder (after links are followed, hidden parts refused, still inside the read roots) gets "isn't a file of this
  project"; at most `READ_CHARS`/400 lines a call, with the next `start_line`.
- `remember_in_project(text)` (only with `projects.memory.on` and the project's `memory_auto`; `writes=False` as the
  brief says: it changes the project's own memory, not a file): `remember` refuses a `remember.sensitive` line (the same
  `REFUSE` text), a repeat, and a full project (`MEM_ROWS` 300).

`Jobs._deliver` appends `projectspace.footer(app, job)` to an ok answer: `Kept for <title>: ...` for the rows whose `job`
is this one, each with an `Undo` button `prj:<row id>:undo`, and `(project: <title>)` for a scoped main chat.

## What to keep from a quiet chat (0.10.2)

`projects.memory.suggest`. `modules/chat.py:Chat.start` schedules `chat.project_keep` every 5 minutes (on a thread):
`projectspace.suggest_now` takes `quiet_chats()`: session rows (`calls.sessions.listing()`) in a known project with the
project's `memory_auto` on, whose turns in `chat/sessions/<id>.json` newer than the mark in
`<state>/projects/suggested.json` end between `SUGGEST_QUIET_S` (30 min) and `SUGGEST_WITHIN_S` (24 h) ago;
`SUGGEST_AT_ONCE` (3) a tick. The mark is set before asking, so a failure isn't retried. With `app.helper.ready()`,
`Helper.text` (Ollama here) answers inline; else `jobs.submit(text_only, quiet, lane="chk", then=SUGGEST_THEN,
brain/model = the chat's)` and the then-action `projectspace.suggested` (registered in `Chat.__init__`).
`keep_suggested` parses `- ` lines (`suggested_lines`, at most `SUGGEST_LINES` 5, `NONE` for none), keeps each with
`remember(via="suggest")` (sensitive lines and repeats refused) and says so in the chat with `calls.chat.say(...,
session=sid, quiet=True)` (`say` gained `quiet`: kept, no notification, as the Desk chat's) and `prj:<id>:undo` buttons.
Event `project_memory_suggested` (a count).

## Calls and desk voice (0.10.2)

`projects.voice`. `Calls.tools()` appends `projectspace.call_tools(app)` (`[]` with the switch or `projects.chat.on`
off, or no project), so phone calls and desk Live (`voice/live.py` runs calls' tools) get `use_project(name)` and
`search_project(query, project?)`. `use_project` sets `<state>/projects/voice.json` `{slug, at}` and returns
`voice_brief`: the title, the instructions (`projects.instructions_chars`), `ranked_memory(…, VOICE_MEMORY_CHARS)` and a
`how` line; never file contents. `voice_scope()` is that slug while used within `VOICE_S` (2 h). The call's
`search_project` (not the job tool of the same name, which `agent_tools` never sees: `Calls` has no `call_tools`) uses
the named project or the scope, 3 hits, `new_s=VOICE_SEARCH_S` (3 s). `Calls.pending()` adds `working_in_project` (the
brief) while a scope holds. Event `project_voice` (`how`: use / search).

## Buttons, commands, taps

`App.callback` routes the core prefix `prj` to `projectspace.button`: `<id>:undo|forget` (a memory row), `<slug>:unins`
(the instructions), `<slug>~<id>:restore` (a removed file), `<slug>:delgo|delno` (`/project delete`), `<ref>:undelete`.
`tests/unit/test_buttons.py` lists it in `CORE`; `core/tap.py` maps it to `data.delete` in `BUTTONS` and adds the
commands to that action's text: removing a file or a project is a tap (typed, or a button), the AI has no tool for it.

`modules/projects.py:command` keeps `add <github | folder>` working: `_add_file` takes `add <name>` only when its argument
isn't path-like (`PATHLIKE`) and names a project or a file came with it; files come from `msg.files` (Telegram: a caption
or a reply to a file, downloaded to `<cache>/project-add/` and removed once filed, in `modules/telegram`), else the last
file shared in this chat in the last 2 hours (`calls/shared.json`). `context_cmd` has the rest.

## Chats and the protocol

A session row (`calls/sessions.py`) may have `project` (a slug). `Sessions.new(sid, title, project)`, `set_project`
(op `session.project`), `valid_project` (refuses an unknown project and, with the feature off, any). `listing()` adds
`project` and `project_title` to every row (`""` when none, when the project is gone, and for all with the feature off),
so the `chat-sessions` op the call line gets carries them; `data/worker/src/worker.js` (`chatSessionsPut`) keeps both
(60 characters each) and serves them in `GET /chat?sessions=1`. The ops are in `calls/chat.py:SESSION_OPS`; the protocol
tables are in [calls-and-phone.md](calls-and-phone.md). No phone app change in 0.10.0: 0.10.1 is app-only.

## Dashboard

`web/projects_api.py` (routes in [web.md](web.md)) and `static/projects.js` (loaded on first use by `renderProjects` in
`home.js`; Alt+G). A file goes up through the Chat page's chunked upload (`chat_api.upload`: 4 MB a request, 20 MB a file,
`dashboard.chat_attach`) and `projects/file/add` files it (`chat_api.attached`), then deletes the upload's temporary
copy. The Chat page (`chat.js`) shows a chat's project, changes it (`session.project`) and starts a new chat in one
(`session.new` with `project`).

## Settings

`projects.chat.on`, `files_to_notes`, `notes_file_kb`, `inline_chars`, `instructions_chars`, `memory.on`,
`memory.budget_chars`, (0.10.2) `memory.suggest`, `search.embed`, `voice` (defaults registered in `projectspace.py`),
and per project `inherit_global` and `memory_auto` (state). All have settings-guide entries (`tools/settings_guide/17-research.toml`).

## Tests

`tests/unit/test_projects_context.py` (context order and budgets, inherit on and off, storage routing, the ledger
migration and isolation, the tools and their limits, the footer's Undo, the commands, the switch, the dashboard's
endpoints), `tests/unit/test_projects_chats.py` (the session field, a project chat's request, the feature off),
`tests/unit/test_projects_voice_memory.py` (0.10.2: search by meaning with a fake embedder, the end-of-chat lines, the
call tools and their switches). Related:
`test_chat_sessions`, `test_chat_page`, `test_tap`, `test_buttons`, `test_settings_guide`, `test_repo_projects`,
`test_proposals`.

## Not yet

A project's files on a call (only search results), `remember_in_project` on calls, and a project sheet in the phone
app.
