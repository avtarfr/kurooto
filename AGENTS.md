# Helping someone with Kurooto (a guide for AI agents)

You're an AI agent (Antigravity, Claude Code, or any other) helping a person install, set up, use or fix
Kurooto on their own computer. Kurooto is a mind that lives on that computer: a background program plus a local web page,
with one memory and character, talking to its owner in its phone app, out loud, on calls and, if they like, on Telegram.
It borrows AIs like you for the thinking. The person may know very little about computers: explain in plain
words, one step at a time, and let them do the clicking in their browser.

## A prompt the person can paste to you

> Help me install and set up Kurooto (github.com/avtarfr/kurooto) on this computer. Read its AGENTS.md first and
> follow it. Ask me before anything that installs, deletes or signs in, and never ask me to paste passwords or keys
> into this chat.

## Ground rules

- **Never ask the person to paste secrets into the chat:** Telegram bot tokens, API keys, GitHub tokens, Google client
  files, call links, pairing codes. Those go only into Kurooto's own setup page (`http://127.0.0.1:8770`), which keeps
  them in the system keychain. If they paste one anyway, tell them to revoke it and make a new one.
- **Don't edit Kurooto's files by hand** (settings, databases, the installed program). Use the setup page, the
  dashboard's Settings, or the `kurooto` command. Settings changed by hand while it runs can be overwritten.
- **Don't delete anything** in Kurooto's folders or the person's notes folder without asking. `kurooto uninstall`
  removes Kurooto but never the notes folder; say so before running it.
- **Sign-ins are the person's:** Google, Telegram, Cloudflare, GitHub, ChatGPT and Claude sign-ins happen in their
  browser. Don't try to automate them.
- **Ask first** before installing anything, before uninstalling, and before turning on a feature that sends data
  somewhere (see `docs/PRIVACY.md`).
- **Nothing goes to anyone but the person.** Kurooto never sends mail or messages for them by itself; don't make it.
  When they aren't watching and you need their OK, use `kurooto ask-approval` (it reaches their phone, and Telegram if they use it)
  instead of guessing.
- **Passphrases are theirs too:** Profile sync's passphrase is typed only by the person, never by you.

## Commands

| Command | What it does | Safe to run? |
|---|---|---|
| `kurooto --version` | the installed version | yes |
| `kurooto paths` | where settings, data, logs and the program live | yes |
| `kurooto doctor` | checks Kurooto, the AI, every feature that's on, free space; exit code = number of problems | yes |
| `kurooto doctor --json` | the same, as JSON | yes |
| `kurooto doctor --bundle` | saves a diagnostics zip (secrets and personal details blanked out) | yes; ask before sending it anywhere |
| `kurooto doctor --fix ID` | runs the fix a `working: ...` line offers (Kurooto's own state only: a sync, timers, the call line link, the alarm, stuck messages) | yes |
| `kurooto open` | opens the setup page or dashboard in the browser | yes |
| `kurooto start` / `kurooto stop` | starts / stops the background program (it starts again at sign-in) | yes |
| `kurooto pause [2h\|18:00]` / `kurooto resume` | pauses it (it answers "paused" and keeps what's sent) / wakes it | yes |
| `kurooto notify [--title T] TEXT` | sends the person a message through Kurooto (exit 2: not running, shown on the desktop only) | yes, when they asked to be told |
| `kurooto ask-me "question" [--choices "a\|b"] [--wait [--timeout MIN]]` | asks the person something in the app's chat, on Telegram or on the next call; prints the id, or the answer with `--wait` | yes, when you need their input |
| `kurooto ask-approval "question" [--timeout MIN]` | asks for Approve / Deny and waits: exit 0 yes, 1 no, 2 timeout or not running | yes; use it before anything that needs their OK |
| `kurooto ask "plain English"` | the same as a message in its chat; quick things answer at once, bigger ones go to their AI and print here | yes, for what they asked you to do |
| `kurooto ask --popup` / `kurooto ask --shortcut` | a small window to type one request in / a Quick ask entry in their app menu, which they bind to a key in their system's settings | yes; the key binding is theirs to set |
| `kurooto call "reason" [--at TIME]` | rings their phone (needs Phone calls); waits out classes, holds and the night unless `--force` | yes, when they asked to be called |
| `kurooto send FILE [--caption T]` | sends them a file in the app's chat, and on Telegram if they use it (up to 50 MB there) | yes, a file they asked for |
| `kurooto home` | Kurooto's own screen in the terminal: its chat and the dashboard's pages | yes; it's for the person, not for you |
| `kurooto note [--title T] TEXT` | saves a quick note in their notes' inbox (or what's piped in) | yes, when they asked |
| `kurooto top --once` | one screen of the status board (this computer and Kurooto) | yes |
| `kurooto face` / `kurooto face test-camera` / `kurooto face forget` | Face presence's status / opens the camera for 3 s and prints numbers only / deletes their face model | status yes; **ask first** for test-camera (it turns their camera on) and forget (it can't be undone) |
| `kurooto cases` / `kurooto cases export` | the Wrong-button test cases and taught phrasings / writes them as a pytest file | yes; the export holds what they typed: ask before sending it anywhere |
| `kurooto jobs` / `kurooto jobs --cancel ID\|all` | what the AI is working on and what waits / cancels one (a running one's program is stopped) | yes; cancel only what they asked you to |
| `kurooto logs [-n N] [-f]` | the end of Kurooto's log (`-f` keeps following) | yes |
| `kurooto sync` | runs every sync that's on and prints one line each (needs Kurooto running) | yes |
| `kurooto mcp` | Kurooto's tools for you, as an MCP server on stdin/stdout (add it to your MCP settings) | yes |
| `kurooto runlog …`, `kurooto watch -- CMD` | log experiment runs into their notes; message them when a long job ends | yes, when they asked |
| `kurooto runlog diff A B` | two runs side by side (config, code diff, metrics, curves) in the project's notes (Research add-on) | yes, when they asked |
| `kurooto addons` / `kurooto addons show NAME` | the add-ons added by link and whether each loaded / one add-on's card | yes |
| `kurooto addons add URL [--ref TAG]` | shows an add-on's card (what it does, the hosts and programs it may reach), then adds it pinned to one commit if they say yes | **ask first**; it runs someone else's code. Never pass `--yes` for them: they read the card |
| `kurooto addons update NAME` / `remove NAME` / `undo NAME` | what a newer commit changes, then update on a yes / take it away / put back what the last remove or update took | ask first |
| `kurooto project [list]` / `kurooto project add github.com/owner/name\|FOLDER` / `update NAME` | their projects / set one up from a repository or folder (read, never run) / read it again | `list` yes; `add` and `update` when they asked |
| `kurooto project help on\|off NAME` / `kurooto project help NAME "what to do"` / `checks NAME [CMD\|off]` | lets the AI help with a project / asks for a change, which comes back as a proposal to apply / what runs after its changes | when they asked; never apply the proposal for them |
| `kurooto ai accounts` / `kurooto ai test NAME` | their Claude accounts / a test reply from one AI | yes |
| `kurooto ai add-claude [NAME]` / `rename-claude` / `remove-claude` | adds another Claude account (it signs in in this terminal) / renames / removes one | ask first; they sign in, not you |
| `/sort` (in chat) | the notes sorter: what waits in the scratch folder; `/sort now` sorts it; `/sort undo` puts the last pass back | yes; it never deletes, and each pass has Undo |
| `kurooto backup [--to FOLDER]` | makes a backup zip now | yes; ask before `--to` a folder they didn't pick |
| `kurooto profile status` | what the encrypted profile holds and when it was saved | yes |
| `kurooto profile save` | saves the profile now (the first time it asks for a repository and a passphrase) | yes, when set up; never type a passphrase for them |
| `kurooto off` / `kurooto on` | off completely (no start at sign-in, call line silent) / back on | ask first |
| `kurooto autostart status` | whether it starts at sign-in | yes |
| `kurooto autostart on` / `off` | turns start-at-sign-in on or off | ask first |
| `kurooto update` / `kurooto update --now` | checks for / installs an update now | ask first |
| `kurooto restore ZIP` | replaces Kurooto's settings and data with a backup's (keeps a copy first; notes are only added, never overwritten) | **ask first** |
| `kurooto profile restore` | replaces Kurooto's settings, keys and saved state with the profile's (keeps a copy of the settings first) | **ask first**; it needs their passphrase, which only they type |
| `kurooto rotate [--yes]` | new keys for their call line (a lost phone, a backup with keys that got out); every paired phone has to pair again | **ask first**; they pair their phones, not you |
| `kurooto uninstall [--keep-data] [--revoke]` | removes Kurooto; `--revoke` first deletes their call line and takes back Google's and the bot's access | **ask first**; explain what goes |

Install (only if it isn't installed; ask first). This is the beta, which these docs describe; without the
`KUROOTO_CHANNEL` part it's the stable channel, still 0.2.1:
- Windows PowerShell: `$env:KUROOTO_CHANNEL = 'beta'; irm https://avtarfr.github.io/kurooto/install.ps1 | iex`
- macOS / Linux: `curl -LsSf https://avtarfr.github.io/kurooto/install.sh | KUROOTO_CHANNEL=beta sh`

Running the installer again repairs an installation.

## Where to look

- **Start here: what it's running.** `self.md` in the state folder's `reserve/` (`kurooto paths` shows the state
  folder): the version and update channel, this computer's hardware profile, the AIs and models set up (fallback
  order, any at a limit and until when), each feature that's on and whether its health check passes, the last day's
  failures by kind, and where the log and settings are. No messages or secrets. Beside it, `ai-manual.md`: how Kurooto
  works and what an AI may and may not do. With `kurooto mcp` added to your MCP settings they're the resources
  `kurooto://self` and `kurooto://manual`, and the tool `kurooto_self`. They're written at start and when something
  changes; `kurooto reserve` writes them now.
- **Settings:** `settings.json` in the settings folder (`kurooto paths`). Read it to understand the setup; change
  settings through the dashboard (Settings tab).
- **Log:** `kurooto.log` in the logs folder (`kurooto logs` prints the end). The newest lines are at the end.
- **Right now:** `kurooto top --once` shows the computer, what's on, open questions, AI requests and what's next.
- **What happened:** `events.jsonl` in the state folder (one JSON object per line: `ts`, `kind`, details).
- **The person's notes:** the notes folder (`you.workspace` in settings; default `Documents/Kurooto`). It's theirs:
  read it only if they ask you to.

## Reading `kurooto doctor`

Each line is `ok`, `--` (a note, not a problem) or `FAIL`, then what it checked and the detail.

| Line | Meaning | Fix |
|---|---|---|
| `running  no` | the background program isn't running | `kurooto start`; if it stops again, read the end of `kurooto.log` |
| `AI ... not signed in` / `isn't installed` | the chosen AI can't answer | setup page → AI → Install / sign in → Test |
| `free space FAIL` | under 5 GB free | help them free space; don't delete their files yourself |
| `Telegram FAIL ... token` | the bot token is missing or revoked | setup page → Telegram (a new token from @BotFather if it was revoked) |
| `Phone calls FAIL not connected` | the call line isn't reachable | check the internet connection; it reconnects by itself; else Features → Phone calls → Set up |
| `Notes sync FAIL` | the repository can't be reached, a change clashes, or a merge is unfinished | read the detail; a clash: in `stop` mode merge it in the notes folder (`git pull --rebase`), or set `notes_sync.on_conflict` to `keep both`; an unfinished merge: finish it |
| `notes layout FAIL` | a notes setting doesn't work (`notes.layout`, `notes.paths`, `files.folder`) | read the detail (it says what Kurooto does meanwhile); fix the setting in the dashboard's Settings → notes or files |
| `Google FAIL sign in` | Google's sign-in expired | Features → Google → Save; if it happens weekly, the consent screen isn't published |
| `Backups FAIL the backup folder isn't there` | the drive is unplugged or the cloud app signed out | they plug in or sign in, then `kurooto backup` |
| Profile sync: another computer saved the profile | they used or restored Kurooto elsewhere | ask which computer is the one: `kurooto profile restore` here, or `/profile save` to keep this one |
| Your add-ons: a file failed | their own add-on code has an error | `/addons` shows the file and error; they fix it, then `kurooto stop` and `kurooto start` |
| `working: <feature> FAIL` | that feature stopped working (it went quiet, a sign-in ended, the call line or tonight's alarm is broken) | read the detail; if it ends in `fix: kurooto doctor --fix <id>`, run that; a sign-in that ended needs the person (the detail says where) |
| a folder `FAIL` | Kurooto can't write its own folder | check disk space and permissions on that folder |

## Common jobs

- **"It doesn't answer":** `kurooto doctor`. Turned off (`off.json` in the state folder) → ask, then
  `kurooto on`. Paused → `/resume` in chat or `kurooto resume`. Not running → `kurooto start`. The computer asleep → suggest the
  "Stay awake on charger" feature. Chat off → free text needs the Chat feature.
- **"It says I'm at my limit":** free AI tiers have daily limits. When both agy and Claude Code are set up (each has
  answered once, the setup page's Test counts), one stands in for the other at a limit by itself
  (unless `brain.fallback` names other AIs); `self.md` and `/usage` say who is waiting and until when. Otherwise suggest setting a
  fallback AI in Settings (`brain.fallback`), for example a Gemini key (free tier: see `docs/PRIVACY.md`).
- **"Which AI answered that?":** the last line under each answer (the run receipt) names the AI and model, and who
  stood in; `kurooto jobs` lists the last few with their AI and model.
- **"Today is empty on my phone"** (the app says "Nothing here yet"): the phone seals Today with its own key, which
  it gives the call line after pairing. Open the app once with the internet on (from 0.6.1 that sends the key again if
  it never arrived; on 0.6.0, swipe the app away and open it again). It shows within a minute or two while the
  computer is on. "Turned off on your computer" means `calls.today` is off. A call line from before 0.6.0 says so on
  the screen; the computer updates it by itself.
- **"Requests are waiting":** with no internet, Kurooto keeps requests and runs them when it's back (`kurooto jobs`
  shows them as held); quick questions get a short answer from the offline helper if it's on (`/helper` in chat
  shows its state and speed test). Nothing is dropped; don't resend them.
- **"Add this add-on":** `kurooto addons add <git url>` and let the person read the card before they say yes. The
  five official ones (restic backups, desktop helpers, command words, handwriting from the cloud, night performance)
  are one tap in the dashboard, pinned to an exact commit and marked Official; `docs/wiki/user/add-ons.md` describes
  them. An add-on reaches only the hosts and programs on its card. Night performance's `/perf` shows what it found.
- **"It won't check my draft":** a course's AI policy (`/subject policy <course> allowed|hints|off`) can turn checks
  down to hints or off. Draft checks mark gaps and errors at their lines and never rewrite the work; don't offer to.
- **"My phone doesn't ring":** in the Kurooto Android app, every checklist item should be ✓ (battery unrestricted,
  notifications, full-screen calls). On Samsung/Xiaomi/Oppo/Vivo/OnePlus/Huawei, take it off "sleeping apps". Then
  dashboard → Phone → "Ring my phone". iPhones only get notifications, not rings. The app's Phone tab says whether
  it's "Connected straight to your call line" (from 0.7.0); if not, calls still come through ntfy.sh.
- **"The app closes as soon as I open it"** (Android 8 and up, app 0.7.0): a bug fixed in 0.7.1. `kurooto update
  --now` on the computer, then the app offers the new version; or install it from the pairing page.
- **Setting up a feature:** dashboard → Features → the feature's card. `docs/MANUAL.md` has every feature's steps.
- **Moving to a new computer:** with Profile sync on, the old computer saves (`/profile save`) and is turned off
  (`kurooto off`); on the new one, the setup page's **I've used Kurooto before** (or `kurooto profile restore`, ask
  first). Without it, a backup zip and `kurooto restore` (ask first). The manual's "Moving to a new computer" has the
  steps.
- **Something you can't fix:** `kurooto doctor --bundle`, then tell the person where the zip is and that they can
  send it to whoever gave them Kurooto. Don't upload it anywhere yourself.

## Facts that help

- The setup page and dashboard are at `http://127.0.0.1:8770` (or the next free port; `web.json` in the state folder
  says which). They need a key that's embedded in the page Kurooto serves; you can't call the API without it, and
  shouldn't try.
- Every feature is a module, off until turned on. The full list with what each needs is in `docs/MANUAL.md`.
- What the night changes waits for a tap: Dreaming's duplicate and conflicting memories (Keep A / Keep B / Both
  true), look-alike concept notes (Merge / Keep both / Add alias), Dream RSI's one change a night, all with Undo. Don't
  apply them for the person by editing files.
- Location reminders, email in, shared class calendars and the Research add-on are off until the person turns them
  on. Location reminders use Android's own proximity alerts for places saved in the app; Kurooto doesn't track where
  the phone is.
- The phone app (Android 6 and up) has Today, Inbox, Views and Phone tabs, widgets, Quick note and a bedside mode
  (Views is off until the person turns it on in the dashboard → Phone); an old phone on a charger can
  be a bedside clock. iPhones use the Home Screen web app and a "Tell Kurooto" Shortcut whose link the person can
  revoke from the dashboard.
- Brain (0.8.0, off until turned on in Features) is Kurooto's mind. Its log and scores in the state folder's `mind/`
  folder are written only by its scorekeeper process: never edit or delete those files. `/mind` and `/mind verify`
  say how it is; deleting it is the person's tap after turning Brain off. `tools/mind_harden.sh` (optional hardened
  mode) needs sudo: ask first.
- Alive (0.11.0, off until turned on; needs Brain) lets it speak up when something happens and, with `alive.think`, think,
  read the web, wander the notes, build in a sandbox and bet on its own time. That uses the person's AI limits: say so
  before turning it on. `/alive quiet|normal|max` sets how much; `/alive limits` what MAX lifts. Its stories come from
  pages it really read: don't make any up for it.
- Build plugins (0.12.0, off) writes a plugin the person asked for and adds it on their tap. If they want something
  Kurooto can't do, that's the way, not editing the installed program.
- With the concept graph on, `kurooto mcp` also offers read-only `graph_search`, `concept_card`, `graph_links` and
  `graph_status` (0.7.3): look concepts up there instead of reading the notes folder file by file.
- Updates install themselves at night by default, signed and with automatic rollback.
- On battery (`power.on_battery`, default `saver`) heavy work waits for the charger on purpose; chat keeps working.
- The notes folder is plain Markdown files; Kurooto never deletes it, and its notes tools only create, add to and
  tick tasks. A change to the person's text, or to a project's files, is drafted by the AI in a scratch folder and
  reaches them only as a proposal (a diff) they apply with a tap (`/proposals`); never apply one for them. `about-me/how-to-help-me.md` there says how the person likes to be helped: follow it.
- Kurooto's tools (reminders, deadlines, notes, questions to the person) are yours too through `kurooto mcp`, while
  Kurooto runs.
- `about-me/profile.md` in the notes folder is the person's profile, built from what their other AI accounts know
  ("About you" on the setup page). Read it for context. The raw reports are in Kurooto's data folder: personal, so
  don't open or quote them unless the person asks.
