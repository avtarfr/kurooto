# Project threads

0.13.0. `src/kurooto/crew/`; the feature is `modules/threads.py` (id `threads`). Not `core/threads.py`: those are "what
you're in the middle of" (`/threads`, button prefix `thr`). The user's page: [Project threads](../user/threads.md).

## What's stored

A thread is a session of the phone app's chat (`modules/calls/sessions.py`) whose `project` is the project's slug. What
makes it more than that is in `<state>/threads/<slug>.json` (`_all.json` for the Agent chat, slug `""` = `ALL`):

`on`, `main` (the main chat's id), `own` (the project's switches), `threads` `{sid: {task, state, line, by, ...}}`,
`every` (the schedule), `day` (today's counts), `agent`. `crew.change(app, slug, fn)` edits it under a lock.

So converting (`convert.do`) writes one file and makes one chat, and going back (`convert.back`) flips `on`. Neither
touches a message. `crew.where(app, sid)` says `(slug, "main" | "thread")`, or None for a plain chat.

## A thread at work (`threads.py`)

`start` → `run` → `chat.ask(Incoming)` **directly**, never `App.handle`: an AI's text can't be a command. Requests run in the
`thread` lane (`jobs.LANES`, `threads.at_once`), so they never hold up yours. With `files` it's
`proposals.submit` in a scratch copy; a waiting proposal of that thread is changed instead of a second one made.

A thread ends with a line `In short: …` or `Need: …` (`gist`). `finished` (a `jobs.watchers` entry) stores it, sets
`ready` or `waiting`, and posts the line in the main chat without a notification.

`for_request` is what a request is told about where it is; `tools` gives the main chat `tell_thread`, `read_thread`,
`finish_thread`, `start_threads` (and `list_projects` in the Agent chat), and a thread `work_on_project_files`.
`start_threads` makes a card (prefix `ptr`, `<state>/threads/cards/open.json`) when the project asks first or there are more
than run at once.

## States

`view.rows` derives them: `working` from the running requests, `waiting` also when a proposal of the thread waits,
`ready` while it has something unread, `done` only when closed. The list of chats carries `role` (`main`, `thread`,
`agent`) and `state` per row (`Sessions._roles`), so the drawer and the Chat page group without another request.

## One door

`acts.act(app, {act, project, ...})` serves both `POST /api/projects/threads` and the app's sealed op `project.threads`
(`BEING_OPS`). `act`: `page`, `preview`, `start`, `stop`, `done`, `open`, `tell`, `every`, `unschedule`, `set`, `convert`,
`back`, `convert_all`, `bring_in`, `main`. The answer has `note` and `page` (`view.page`); `all: true` asks for the Agent
chat's page, which has every project's threads. The panel is `static/threads.js` on both pages and `ChatThreads.kt` in the
app. Other button prefixes: `ptc` (convert), `pte` (take off the schedule).

## The agent (`agent.py`)

`tick` runs every 10 minutes: the briefing once a day after `threads.brief_at`, `look` (one request per project whose
threads changed since its last look, answered by `looked`), `remind` once per wait. Messages go through Calm, reason
`threads.agent`. It only has a main chat's tools.

## Switches and limits

`crew.opt(app, slug, key)`: the setting for all **and** the project's own; `ask_first` alone is a way of working, so there
the project's answer wins. `crew.spend` counts threads and AI requests against the day's limits before anything starts.

Tests: `tests/unit/test_crew.py`.
