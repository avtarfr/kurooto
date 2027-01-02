# Settings guide (the table)

Every setting Kurooto has, its default, name and what it does, in one table. This file is written by
`tools/gen_settings_guide.py` from the code, so it is complete. Each setting's full entry (what it does, its values,
when you'd change it, what it costs or sends, what it depends on) is in the user wiki's
[Settings guide](wiki/user/settings-guide.md), grouped by feature; the link after each line goes there.

## Where settings live, and how to change one

- **The dashboard:** Settings (Alt+S), grouped by feature, with a search box: the core sections (you, notify,
  availability, updates, brain, ask, look, power, notes, files) and the features that are on. Each setting shows what
  it does under its name; click that line for its whole guide entry. Changes apply at once; most are read again the
  next time they're used. A few are read only when Kurooto starts (such as `web.port`): for those, restart it with
  `kurooto stop`, then `kurooto start`. The other core sections (such as `health` and `sources`) aren't on that page
  yet: change them in the file.
- **The file:** `settings.json` in Kurooto's config folder (Linux `~/.config/kurooto`, macOS
  `~/Library/Application Support/Kurooto/config`, Windows `%LOCALAPPDATA%\Kurooto\config`). It holds only what you changed; delete a
  line to go back to the default. A dotted name such as `brain.main` is the key `main` inside `brain`:
  `{"brain": {"main": "agy"}}`.
- **The terminal:** `kurooto doctor` says what's wrong with the settings that matter.
- Secrets (keys, tokens) are never in `settings.json`: they're in the system keyring or `secrets.json` beside it.

## How an AI is allowed to act (permissions)

Requests run by an agent program (agy, Claude Code) are unattended, so what they may do is decided in advance:

| | agy | Claude Code (from 0.5.6) |
|---|---|---|
| Kurooto's tools (reminders, notes, calls, files) | allowed in agy's own settings, once | given for each request |
| Your own GBrain's tools (`gbrain.agy_mcp` on) | allowed in agy's own settings | given for each request |
| Read | notes, course files, Classroom and mail copies, Documents, Downloads, Screenshots | the same |
| Write | notes folder, course files folder, your add-ons' skills | the same |
| Harmless commands | `cat cd date echo file grep head jq ls mkdir pdftotext pwd stat tail tree uniq wc which` | the same |
| Web pages | yes | yes |
| `kurooto` itself | never | never |
| Where it's kept | agy's `settings.json` (a backup is taken; your own rules stay) | nowhere: nothing is saved in Claude Code's settings |

Codex is no longer offered (0.5.6): a setting that names it is cleared.

A request that tries anything else is refused, and the answer says what was refused. To widen what agy may do, add a
rule to `permissions.allow` in `~/.gemini/antigravity-cli/settings.json` yourself; Kurooto never removes rules it
didn't write. Add-ons run as you, with your own permissions; turn on only ones you wrote or read.

## Add-ons

A Python file in the add-ons folder (`overlay.path`, shown in Settings → Add-ons) that defines a `Module` subclass is loaded
when Kurooto starts, once "Your add-ons" is on. It gets the same settings, features and dashboard cell as a built-in
feature. Add-ons are yours: they aren't part of updates and aren't published.

Add-ons by link (`kurooto addons add <git url>`, Features → Add-ons by link) come from someone else's repository at a
pinned commit, after you've read their card; `addons.on` turns them all off. Their settings are listed in each one's
README, and appear in Settings once their feature is on. Official add-ons (`kurooto addons official`) are add-ons by
link from Kurooto's own list, each at the commit it pins; `addons.official_updates` says when a newer one comes.

## Every setting


### `addons`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `addons.official_updates` | `true` | Announce official add-on updates | Say once when a newer version of an official add-on you have is out; it's never updated by itself. ([guide](wiki/user/settings-guide.md#addonsofficial_updates)) |
| `addons.on` | `true` | Load linked add-ons | Load the add-ons you added by link (`kurooto addons add`); off, none load from the next start. ([guide](wiki/user/settings-guide.md#addonson)) |

### `agent_plan`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `agent_plan.holds_calls` | `false` | Calls wait for blocks | A call Kurooto places by itself (a check-in, a nudge) waits for the end of a block of yours that's running. ([guide](wiki/user/settings-guide.md#agent_planholds_calls)) |
| `agent_plan.name` | `"Agent plan"` | Agent calendar name | The name of Kurooto's own calendar for the time blocks it plans with you. ([guide](wiki/user/settings-guide.md#agent_planname)) |
| `agent_plan.remind_min` | `5` | Remind before planned blocks | Minutes before each planned block for Google's pop-up reminder; 0: none. ([guide](wiki/user/settings-guide.md#agent_planremind_min)) |
| `agent_plan.start_focus` | `true` | Offer focus at block start | When a block of yours starts and you're at your desk, one message offers a Study mode focus for it. ([guide](wiki/user/settings-guide.md#agent_planstart_focus)) |
| `agent_plan.thread_slot` | `false` | Book time for promises | Something you said you'd do by today ("I'll send the draft by 6") gets a half-hour block in your free time before it's due. ([guide](wiki/user/settings-guide.md#agent_planthread_slot)) |

### `agents`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `agents.export` | `[]` | Share skills with programs | Which other AI programs get your skills as slash commands, so /journal works there too. ([guide](wiki/user/settings-guide.md#agentsexport)) |
| `agents.prefix` | `""` | Prefix for shared skills | A prefix put before every skill copied into your other AI programs, e.g. `k-` for /k-journal. ([guide](wiki/user/settings-guide.md#agentsprefix)) |
| `agents.scripts` | `[]` | Scripts AIs may run | Scripts of your own the AI programs may run during a request (full paths). ([guide](wiki/user/settings-guide.md#agentsscripts)) |

### `alarm`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `alarm.bedtime` | `null` | Bedtime on alarm nights | With an alarm set, no calls from this time until it rings; none uses the night hours' start. ([guide](wiki/user/settings-guide.md#alarmbedtime)) |
| `alarm.daily` | `null` | Daily wake-up time | A wake-up time that rings every day (on the days below) unless you set another for that morning. ([guide](wiki/user/settings-guide.md#alarmdaily)) |
| `alarm.days` | `["mon", "tue", "wed", "thu", "fri", "sat", "sun"]` | Days the alarm rings | The days the daily alarm rings. ([guide](wiki/user/settings-guide.md#alarmdays)) |
| `alarm.keep_awake` | `false` | Stay awake for the alarm | Keep this computer awake before the alarm so the day's plan is drafted in time. ([guide](wiki/user/settings-guide.md#alarmkeep_awake)) |
| `alarm.notes` | `true` | Save plan to daily note | After the wake-up call, today's plan (or what you said on the call) goes into your daily note. ([guide](wiki/user/settings-guide.md#alarmnotes)) |
| `alarm.open_page` | `true` | Open morning page at alarm | When the alarm rings, the morning page opens on this computer (if it's awake). ([guide](wiki/user/settings-guide.md#alarmopen_page)) |
| `alarm.prep_min` | `20` | Draft day plan before alarm | Minutes before the alarm that your AI drafts the day's plan into today's daily note. ([guide](wiki/user/settings-guide.md#alarmprep_min)) |
| `alarm.reason` | `"Wake-up call"` | Wake-up call message | What the wake-up call says it's for. ([guide](wiki/user/settings-guide.md#alarmreason)) |
| `alarm.retries` | `2` | Extra rings if unanswered | How many more times the alarm rings if you don't answer (5 minutes apart). ([guide](wiki/user/settings-guide.md#alarmretries)) |
| `alarm.skip_if_up` | `true` | Offer to skip if up | Up before the alarm: one question, skip the ring? It rings as set unless you tap Skip. ([guide](wiki/user/settings-guide.md#alarmskip_if_up)) |
| `alarm.sleep_aware` | `true` | Kinder alarm after late nights | Up late before a free morning: one offer of a later ring; after a short night the wake-up call keeps it brief. ([guide](wiki/user/settings-guide.md#alarmsleep_aware)) |
| `alarm.snooze_min` | `10` | Snooze length | Minutes a snoozed alarm waits before it rings again. ([guide](wiki/user/settings-guide.md#alarmsnooze_min)) |
| `alarm.suggest` | `true` | Suggest setting an alarm | Before your usual bedtime with no alarm set, one message offering your usual wake-up time. ([guide](wiki/user/settings-guide.md#alarmsuggest)) |

### `alive`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `alive.argue` | `true` | Stand by its views | It holds views and says what would change them. When you object, it goes and checks before it gives in or stands by it. ([guide](wiki/user/settings-guide.md#aliveargue)) |
| `alive.asks` | `true` | May ask you for things | While it thinks, it may ask you for something it would like and only you can give: an answer, a feature turned on, an account. ([guide](wiki/user/settings-guide.md#aliveasks)) |
| `alive.been_there` | `true` | Say it's been there | When you bring up a page it has read by itself, it says so, with how far it got. ([guide](wiki/user/settings-guide.md#alivebeen_there)) |
| `alive.bench` | `true` | Build for fun | It builds small programs for the fun of it, to see something or because it doubts it, and runs them in a sandbox. ([guide](wiki/user/settings-guide.md#alivebench)) |
| `alive.bets` | `true` | Make bets | It takes a side on something real that will be settled on a public page, and offers you the other side. ([guide](wiki/user/settings-guide.md#alivebets)) |
| `alive.bets_call` | `false` | Bets may call | How a bet ended may come as a call, when Alive would call for it. ([guide](wiki/user/settings-guide.md#alivebets_call)) |
| `alive.brain` | `""` | AI for its own time | The one AI all of its own time runs on: thinking, walks, digs, bets, the bench and plugins it wants for itself. ([guide](wiki/user/settings-guide.md#alivebrain)) |
| `alive.calls` | `true` | May call about it | Let what happens make it call you, when it can't wait and you can do something about it now. ([guide](wiki/user/settings-guide.md#alivecalls)) |
| `alive.character` | `true` | Talk like itself | Kurooto talks like itself, on calls too: calm, dry, warm, a bit curious, and it says so when you're wrong. ([guide](wiki/user/settings-guide.md#alivecharacter)) |
| `alive.cold_open` | `true` | Calls may find it busy | Now and then a call you start finds it in the middle of something of its own, and it says what. ([guide](wiki/user/settings-guide.md#alivecold_open)) |
| `alive.current` | `true` | Remember the current thing | Remember the last things you dealt with, so "that file" works at the desk, on the phone or on a call. ([guide](wiki/user/settings-guide.md#alivecurrent)) |
| `alive.events` | `true` | Bring up what happens | Bring things up as they happen: a deadline that was moved, work that no longer fits, time to leave. ([guide](wiki/user/settings-guide.md#aliveevents)) |
| `alive.follow` | `true` | Do what it promised | When Kurooto says it will do something ("I'll check that tonight"), it does it then and brings you the result. ([guide](wiki/user/settings-guide.md#alivefollow)) |
| `alive.hello` | `true` | Hello at the desk | When you sit down: a short spoken hello with the one thing that matters now, instead of a list. ([guide](wiki/user/settings-guide.md#alivehello)) |
| `alive.hold_on` | `true` | Look things up mid-call | On a call, a question that takes thought gets its guess first; then it looks it up while you talk on, and comes back. ([guide](wiki/user/settings-guide.md#alivehold_on)) |
| `alive.huh` | `true` | Say huh at the desk | At the desk it only says "Huh." when it has something. Say "what?" and you hear it; say nothing and that's it. ([guide](wiki/user/settings-guide.md#alivehuh)) |
| `alive.leave_min` | `0` | Your usual way takes | How long you usually need to get to an event with a place. Kurooto tells you 10 minutes before you have to go. ([guide](wiki/user/settings-guide.md#aliveleave_min)) |
| `alive.level` | `"normal"` | How much it speaks up | How much it takes for Kurooto to speak up by itself when something happens. ([guide](wiki/user/settings-guide.md#alivelevel)) |
| `alive.looked` | `true` | Look at dead runs | A run of yours died, or its number is far off, and you left it there: it reads the code and comes back with the line. ([guide](wiki/user/settings-guide.md#alivelooked)) |
| `alive.no_limits` | `true` | No limits at MAX | At MAX, the limits that only kept Kurooto quiet or small are lifted. On Normal or Quiet they're back at once. ([guide](wiki/user/settings-guide.md#aliveno_limits)) |
| `alive.obsession` | `true` | Get hooked on things | One subject at a time can get hold of it for days: it digs deeper until it runs dry, then sums it up. ([guide](wiki/user/settings-guide.md#aliveobsession)) |
| `alive.restart` | `true` | Restart failed requests | Start a request of yours again, once, when it failed before it had done anything, and tell you so. ([guide](wiki/user/settings-guide.md#aliverestart)) |
| `alive.roam` | `true` | Wander in your notes | It wanders through your concept notes too: a few dealt by chance, one that pulls it in, then on along the links. ([guide](wiki/user/settings-guide.md#aliveroam)) |
| `alive.roam_links` | `true` | Draw links it finds | When it finds two notes that belong together and nobody linked them, it adds the link itself, with the reason. ([guide](wiki/user/settings-guide.md#aliveroam_links)) |
| `alive.share` | `true` | Bring its thoughts along | Its latest thoughts go along to your chats and calls, so it can bring one up and answer what it's thinking about. ([guide](wiki/user/settings-guide.md#aliveshare)) |
| `alive.shared_past` | `true` | Remember what you two did | It remembers what you two did with a thing (an argument, a bet, something it told you) and may bring it up, with its date. ([guide](wiki/user/settings-guide.md#aliveshared_past)) |
| `alive.state` | `true` | Know where you are | One answer to where you are now (asleep, in class, out, at the desk...), worked out from the senses that are on. ([guide](wiki/user/settings-guide.md#alivestate)) |
| `alive.think` | `false` | Let it think | Let it follow up to five questions of its own, one step at a time, day and night. ([guide](wiki/user/settings-guide.md#alivethink)) |
| `alive.think_min` | `20` | Between thinking steps | At least this many minutes between two steps of its own thinking. ([guide](wiki/user/settings-guide.md#alivethink_min)) |
| `alive.told_once` | `true` | Tell a find once | A really good find is told once, wherever you are: at the desk, on a call, in a chat, or as one message. ([guide](wiki/user/settings-guide.md#alivetold_once)) |
| `alive.walk` | `true` | Let it wander | It goes out on the web by itself: a few pages dealt by chance, one that pulls it in, then on from there. ([guide](wiki/user/settings-guide.md#alivewalk)) |
| `alive.walk_with` | `true` | Wander together on calls | On a call, say "go on" and you wander the web together, a page at a time, two sentences each. "Boring" ends it. ([guide](wiki/user/settings-guide.md#alivewalk_with)) |
| `alive.watch` | `true` | Let it watch videos | It watches videos: a YouTube link or Short you send, a reel saved as a file, and videos on its walks. ([guide](wiki/user/settings-guide.md#alivewatch)) |
| `alive.watch_model` | `""` | Model that watches videos | The Gemini model that watches videos. ([guide](wiki/user/settings-guide.md#alivewatch_model)) |
| `alive.weather` | `true` | A day of its own | It has a day of its own: a lost bet or a thing that worked colours its wording a little, and how much it goes out. ([guide](wiki/user/settings-guide.md#aliveweather)) |

### `ask`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `ask.expire_hours` | `48` | Unanswered questions expire after | Hours an unanswered question stays open before it expires (unless its asker set another time). ([guide](wiki/user/settings-guide.md#askexpire_hours)) |
| `ask.keep_days` | `0` | Keep old questions for | Days answered and expired questions are kept before they're forgotten. ([guide](wiki/user/settings-guide.md#askkeep_days)) |

### `autostart`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `autostart.when` | `"login"` | When Kurooto starts | When Kurooto starts: when you log in, or (Linux with systemd) when the computer starts, before anyone logs in. ([guide](wiki/user/settings-guide.md#autostartwhen)) |

### `availability`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `availability.absence_days` | `2` | Silence before it asks | After this many days with nothing from you, one gentle "all good?" message. ([guide](wiki/user/settings-guide.md#availabilityabsence_days)) |
| `availability.focus_keyword` | `"#focus"` | Calendar word for focus | A calendar event with this word in its title is focus time: messages and calls wait. ([guide](wiki/user/settings-guide.md#availabilityfocus_keyword)) |
| `availability.learn_morning` | `true` | Follow your learned morning | The check-in day, the morning message and "Time to start" follow your learned hours. ([guide](wiki/user/settings-guide.md#availabilitylearn_morning)) |
| `availability.learn_night` | `true` | Learn your night hours | Move the night hours to when you're actually quiet, learned from your phone's last week or three weeks of your activity, with Undo. ([guide](wiki/user/settings-guide.md#availabilitylearn_night)) |
| `availability.night.alarm_only` | `false` | Only on alarm nights | Hold calls at night only on nights you've set a wake-up alarm. ([guide](wiki/user/settings-guide.md#availabilitynightalarm_only)) |
| `availability.night.enabled` | `true` | No calls at night | No calls during the night hours. ([guide](wiki/user/settings-guide.md#availabilitynightenabled)) |
| `availability.night.from` | `"23:30"` | Starts at | When the night hours start. ([guide](wiki/user/settings-guide.md#availabilitynightfrom)) |
| `availability.night.phone_alarm` | `true` | Phone alarm ends the night | Your phone's own alarm ends the night's call hold, when it's earlier than the night's end (never later). ([guide](wiki/user/settings-guide.md#availabilitynightphone_alarm)) |
| `availability.night.to` | `"07:00"` | Ends at | When the night hours end. ([guide](wiki/user/settings-guide.md#availabilitynightto)) |
| `availability.nocall_calendar` | `"no call"` | No-call calendar name | Part of a calendar's name: every event in such a calendar holds calls. ([guide](wiki/user/settings-guide.md#availabilitynocall_calendar)) |
| `availability.nocall_keyword` | `"#nocall"` | Calendar word for no calls | A calendar event with this word in its title holds calls while it's on. ([guide](wiki/user/settings-guide.md#availabilitynocall_keyword)) |

### `awake`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `awake.lid` | `false` | Run with lid closed | Linux: keep running with the lid closed while plugged in. ([guide](wiki/user/settings-guide.md#awakelid)) |

### `backups`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `backups.confidential_mail` | `false` | Include confidential mail summaries | Include confidential mail summarised on this computer (the Mail digest's local mode). ([guide](wiki/user/settings-guide.md#backupsconfidential_mail)) |
| `backups.folder` | `""` | Backup folder | Where the backup zips go: an external drive or a cloud-synced folder. ([guide](wiki/user/settings-guide.md#backupsfolder)) |
| `backups.index` | `true` | Include search index | Include the notes brain's index (big, but slow to rebuild). ([guide](wiki/user/settings-guide.md#backupsindex)) |
| `backups.keep` | `7` | Backups kept | How many backup zips to keep; Kurooto removes only its own older zips. ([guide](wiki/user/settings-guide.md#backupskeep)) |
| `backups.memory` | `false` | Include memory ledger | Include the memory ledger (encrypted: it opens only where its key is). ([guide](wiki/user/settings-guide.md#backupsmemory)) |
| `backups.notes` | `false` | Include your notes | Include your notes folder in the backup. ([guide](wiki/user/settings-guide.md#backupsnotes)) |
| `backups.secrets` | `false` | Include passwords and keys | Include passwords and keys (bot token, API keys, sign-ins): anyone with the zip can use them. ([guide](wiki/user/settings-guide.md#backupssecrets)) |
| `backups.when` | `"daily 03:30"` | Backup time | When the automatic backup runs. ([guide](wiki/user/settings-guide.md#backupswhen)) |

### `books`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `books.after_read` | `[]` | Command after each book | A command of yours run after each book is read, with its subject and id added. ([guide](wiki/user/settings-guide.md#booksafter_read)) |
| `books.at` | `"daily 01:00"` | Night reading starts | When the night's book reading begins (on the charger). ([guide](wiki/user/settings-guide.md#booksat)) |
| `books.brain` | `true` | Make books searchable | Index each book's text into the notes brain, so search by meaning finds it. ([guide](wiki/user/settings-guide.md#booksbrain)) |
| `books.brain_source` | `""` | Search source for books | Which notes-brain source the book text goes into; empty is the default one. ([guide](wiki/user/settings-guide.md#booksbrain_source)) |
| `books.dpi` | `200` | Scan sharpness | How sharp the page pictures are for reading scanned pages. ([guide](wiki/user/settings-guide.md#booksdpi)) |
| `books.duplicates` | `true` | Skip duplicate books | A book that's the same file as one already read is linked to it, not read again. ([guide](wiki/user/settings-guide.md#booksduplicates)) |
| `books.folder` | `""` | Your books folder | Your own folder for books, with a subfolder per subject. ([guide](wiki/user/settings-guide.md#booksfolder)) |
| `books.gemini` | `false` | Send hard pages to Google | Pages nothing on this computer can read go to Google's Gemini as pictures. ([guide](wiki/user/settings-guide.md#booksgemini)) |
| `books.gemini_model` | `"gemini-flash-latest"` | Model for scanned pages | Which Gemini model reads scanned book pages, when `books.gemini` is on. ([guide](wiki/user/settings-guide.md#booksgemini_model)) |
| `books.latex` | `"maths"` | Pages read for maths | Which pages the vision model reads for LaTeX: only ones whose maths came out in pieces, all, or never. ([guide](wiki/user/settings-guide.md#bookslatex)) |
| `books.max_mb` | `400` | Skip PDFs over | PDFs bigger than this (MB) are left alone. ([guide](wiki/user/settings-guide.md#booksmax_mb)) |
| `books.ocr` | `"auto"` | Who reads scanned pages | Who reads scanned pages: Tesseract, a vision model on this computer, either, or nobody. ([guide](wiki/user/settings-guide.md#booksocr)) |
| `books.ocr_lang` | `"eng"` | Scanning languages | Tesseract's languages for scanned pages, e.g. `eng+deu`. ([guide](wiki/user/settings-guide.md#booksocr_lang)) |
| `books.until` | `"07:00"` | Night reading stops | When the night's reading stops; it carries on the next night from that page. ([guide](wiki/user/settings-guide.md#booksuntil)) |
| `books.yield_to_owner` | `false` | Pause reading when you talk | The night's reading waits while you're in a Voice turn (heard, answered or spoken), then carries on. ([guide](wiki/user/settings-guide.md#booksyield_to_owner)) |

### `brain`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `brain.agy.io_mode` | `"pipe"` | How it connects | How Kurooto talks to the agy program: through a pipe, or a pseudo-terminal. ([guide](wiki/user/settings-guide.md#brainagyio_mode)) |
| `brain.base_urls` | `{}` | AI service addresses | Another address for an AI's service, in place of its preset. ([guide](wiki/user/settings-guide.md#brainbase_urls)) |
| `brain.classify` | `"rules"` | Who rates request difficulty | Who decides how hard a request is (and so how much effort it gets). ([guide](wiki/user/settings-guide.md#brainclassify)) |
| `brain.claude.ask_permission` | `true` | Ask before blocked actions | When Claude Code wants to do something its run isn't allowed to, it asks you (Allow / Allow for this run / Deny). ([guide](wiki/user/settings-guide.md#brainclaudeask_permission)) |
| `brain.claude.ask_wait_min` | `10` | Wait for your answer | How long a Claude Code run waits for your Allow or Deny before taking no answer as Deny. ([guide](wiki/user/settings-guide.md#brainclaudeask_wait_min)) |
| `brain.claude.efforts_extra` | `true` | Show extra high efforts | Offer Claude Code's two levels above high, `xhigh` and `max`, in the effort pickers. ([guide](wiki/user/settings-guide.md#brainclaudeefforts_extra)) |
| `brain.claude.offer` | `["haiku", "sonnet", "opus"]` | Models in the pickers | The Claude models the chat pickers list for Claude Code, so Opus is one tap away. ([guide](wiki/user/settings-guide.md#brainclaudeoffer)) |
| `brain.claude.opus_step_down` | `false` | Use Sonnet at Opus limit | When Opus's limit is reached, answer the same request with Sonnet instead of failing or switching AI. ([guide](wiki/user/settings-guide.md#brainclaudeopus_step_down)) |
| `brain.claude.session` | `true` | Keep running between messages | Keep Claude Code running between turns of a conversation, so each message doesn't start it again. ([guide](wiki/user/settings-guide.md#brainclaudesession)) |
| `brain.claude.session_idle_min` | `10` | Close after idle for | Minutes a kept Claude Code waits for your next message before it closes. ([guide](wiki/user/settings-guide.md#brainclaudesession_idle_min)) |
| `brain.claude.subagent_roles` | `true` | Researcher and reviewer helpers | With subagents, give Claude Code two read-only helpers: a researcher and a reviewer. ([guide](wiki/user/settings-guide.md#brainclaudesubagent_roles)) |
| `brain.claude.subagents` | `false` | Allow Claude Code subagents | Let Claude Code use its own subagents (its Agent tool) in your requests. ([guide](wiki/user/settings-guide.md#brainclaudesubagents)) |
| `brain.claude_accounts` | `{}` | Extra Claude accounts | Your extra Claude accounts, each its own AI you can pick (`claude:<name>`). ([guide](wiki/user/settings-guide.md#brainclaude_accounts)) |
| `brain.effort_map` | `{}` | Learned effort changes | Effort changes Dreaming learned for your requests, e.g. low ones run at medium. ([guide](wiki/user/settings-guide.md#braineffort_map)) |
| `brain.fallback` | `""` | Stand-in AIs | Which AI takes over when your main one can't answer, in order. ([guide](wiki/user/settings-guide.md#brainfallback)) |
| `brain.fallback_first` | `[]` | Efforts where stand-in goes first | Effort levels at which your first stand-in AI is tried before the main one (learned by Dreaming). ([guide](wiki/user/settings-guide.md#brainfallback_first)) |
| `brain.fallback_on` | `["rate_limited"]` | When a stand-in takes over | What makes a request move on to the stand-in AI: a limit, a sign-in problem or a timeout. ([guide](wiki/user/settings-guide.md#brainfallback_on)) |
| `brain.main` | `""` | Main AI | The AI that answers your requests and does the bigger tasks. ([guide](wiki/user/settings-guide.md#brainmain)) |
| `brain.models` | `{}` | Model for each effort | Which model each AI uses at each effort level, where you want other than its preset. ([guide](wiki/user/settings-guide.md#brainmodels)) |
| `brain.timeout_min.high` | `30` | Hard requests | Minutes a hard request may run before it's stopped. ([guide](wiki/user/settings-guide.md#braintimeout_minhigh)) |
| `brain.timeout_min.low` | `10` | Quick requests | Minutes a quick request may run before it's stopped. ([guide](wiki/user/settings-guide.md#braintimeout_minlow)) |
| `brain.timeout_min.medium` | `15` | Normal requests | Minutes a normal request may run before it's stopped. ([guide](wiki/user/settings-guide.md#braintimeout_minmedium)) |

### `calendar`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `calendar.class_calendars` | `[]` | Calendars holding classes | Calendars whose events are classes: they hold calls and get the after-class question. ([guide](wiki/user/settings-guide.md#calendarclass_calendars)) |
| `calendar.days` | `14` | Days read ahead | How many days ahead Kurooto reads your calendar. ([guide](wiki/user/settings-guide.md#calendardays)) |
| `calendar.holiday_calendars` | `[]` | Calendars holding holidays | Calendars whose all-day events are holidays (no classes). ([guide](wiki/user/settings-guide.md#calendarholiday_calendars)) |
| `calendar.mask_private` | `true` | Hide private event details | Private events show only as "Busy (private)": no title, place or description kept. ([guide](wiki/user/settings-guide.md#calendarmask_private)) |
| `calendar.no_calls_in_events` | `true` | No calls during events | No calls while a calendar event is on. ([guide](wiki/user/settings-guide.md#calendarno_calls_in_events)) |
| `calendar.nocall_events` | `"all"` | Which events hold calls | Which events hold calls: every timed one, or only those you tagged. ([guide](wiki/user/settings-guide.md#calendarnocall_events)) |
| `calendar.private_keyword` | `"#private"` | Word for private events | An event with this word in its title or description is private. ([guide](wiki/user/settings-guide.md#calendarprivate_keyword)) |
| `calendar.refresh` | `"every 15m"` | Reread calendar every | How often the calendar is read again. ([guide](wiki/user/settings-guide.md#calendarrefresh)) |
| `calendar.remind_min` | `0` | Remind before events | Minutes before each timed event for a reminder; 0 is off. ([guide](wiki/user/settings-guide.md#calendarremind_min)) |
| `calendar.shared_offer` | `true` | Offer shared calendar deadlines | A subscribed calendar's deadlines and exams are offered with an Add button each. ([guide](wiki/user/settings-guide.md#calendarshared_offer)) |

### `calls`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `calls.after_infer` | `true` | Act on things you said | After a call, what you said on it is read like a typed message: stated facts are set up, "remember that" is kept. ([guide](wiki/user/settings-guide.md#callsafter_infer)) |
| `calls.chat_desk` | `true` | Keep a Desk chat | What you say at the desk (aloud, Live, the board's talk box) and its answers, as one Desk chat on the dashboard and phone. ([guide](wiki/user/settings-guide.md#callschat_desk)) |
| `calls.chat_desk_history` | `false` | Talk box remembers recent turns | The board's talk box sends the Desk chat's recent turns with each request, so your AI can follow on. ([guide](wiki/user/settings-guide.md#callschat_desk_history)) |
| `calls.chat_edit` | `true` | Edit your sent messages | Edit your own messages in the app's chat for 15 minutes after sending. ([guide](wiki/user/settings-guide.md#callschat_edit)) |
| `calls.chat_files_inline` | `true` | Show files inside chat | Files in the app's chat show inline and open in the app. ([guide](wiki/user/settings-guide.md#callschat_files_inline)) |
| `calls.chat_sessions` | `true` | Separate chats in app | Separate chats in the phone app, each its own conversation whose context carries over. ([guide](wiki/user/settings-guide.md#callschat_sessions)) |
| `calls.chat_titles` | `"first words"` | How new chats are named | How a new chat gets its title: its first words, or a short title from your AI. ([guide](wiki/user/settings-guide.md#callschat_titles)) |
| `calls.context_brief` | `true` | Calls know your profile | Calls and desk Live talks hear what every AI request is told: your profile's brief, how to help you, topics you skip. ([guide](wiki/user/settings-guide.md#callscontext_brief)) |
| `calls.desk_first` | `false` | Offer calls at desk first | A call Kurooto places by itself is offered at your desk first when you're there alone; the phone still rings after a wait. ([guide](wiki/user/settings-guide.md#callsdesk_first)) |
| `calls.desk_first_s` | `30` | Wait before phone rings | How long the desk offer waits for your yes before the phone rings (seconds, at least 10). ([guide](wiki/user/settings-guide.md#callsdesk_first_s)) |
| `calls.hold_moving` | `false` | Wait while you're moving | Calls Kurooto places by itself wait while your phone says you're walking or in a vehicle. ([guide](wiki/user/settings-guide.md#callshold_moving)) |
| `calls.later_min` | `30` | Call back after Later | Minutes until it calls back after you tap Later on a ringing call. ([guide](wiki/user/settings-guide.md#callslater_min)) |
| `calls.lessons_everywhere` | `true` | Call lessons for every request | Each lesson from the look back after a call is also a dated line in your how-to-help-me note, so every AI request follows it. ([guide](wiki/user/settings-guide.md#callslessons_everywhere)) |
| `calls.lessons_max` | `12` | Lessons kept for calls | How many lessons from past calls every call is told; a repeat replaces the older one. ([guide](wiki/user/settings-guide.md#callslessons_max)) |
| `calls.line_down_ring` | `true` | Ring here when it's down | An alarm or call while the call line is down also pops up and rings on this computer. ([guide](wiki/user/settings-guide.md#callsline_down_ring)) |
| `calls.line_warn_min` | `10` | Say it's down after | Minutes your call line can be down before this computer says your phone can't be reached; 0: never. ([guide](wiki/user/settings-guide.md#callsline_warn_min)) |
| `calls.live_model` | `"gemini-4-live"` | Live voice model | The Gemini Live model calls try first. ([guide](wiki/user/settings-guide.md#callslive_model)) |
| `calls.live_models` | `["gemini-3.8-live", "gemini-3.1-flash-live-preview", "gem…` | Backup Live models | Other Live models to try, in order, when the first one is down. ([guide](wiki/user/settings-guide.md#callslive_models)) |
| `calls.mode_when_moving` | `false` | Phone speech while moving | A call Kurooto places by itself while your phone says you're walking or in a vehicle uses the phone's own speech. ([guide](wiki/user/settings-guide.md#callsmode_when_moving)) |
| `calls.notes_repo` | `""` | Notes repository for calls | Your notes' repository on GitHub, so calls can read whole notes while this computer is off. ([guide](wiki/user/settings-guide.md#callsnotes_repo)) |
| `calls.ntfy_server` | `"https://ntfy.sh"` | Push server address | The push server the phone app listens on. Change it only if you run your own. ([guide](wiki/user/settings-guide.md#callsntfy_server)) |
| `calls.pause_ms` | `500` | Pause that ends your turn | How long a pause on a call means you've finished talking. Shorter: it answers sooner. ([guide](wiki/user/settings-guide.md#callspause_ms)) |
| `calls.persona` | `""` | How calls should sound | Your own words on how calls should sound, such as "be brief and a bit cheeky". ([guide](wiki/user/settings-guide.md#callspersona)) |
| `calls.phone_busy` | `false` | Wait during other calls | Calls Kurooto places by itself, and their retries, wait while the phone app says it's in another call (WhatsApp, Meet). ([guide](wiki/user/settings-guide.md#callsphone_busy)) |
| `calls.read_agent_tools` | `true` | Read-only tools on calls | Calls and desk Live talks also get the read-only tools your AI has, like the concept graph's search and books' pages. ([guide](wiki/user/settings-guide.md#callsread_agent_tools)) |
| `calls.read_tools` | `{}` | Tools left off calls | One feature's read-only tools left off calls, e.g. {"books": false}. ([guide](wiki/user/settings-guide.md#callsread_tools)) |
| `calls.realert_min` | `[3, 6]` | Ring again after | Minutes after the first ring that an unanswered call rings again. ([guide](wiki/user/settings-guide.md#callsrealert_min)) |
| `calls.review` | `true` | Look back after calls | After every call, an AI request looks back at it: does what slipped through and keeps lessons. ([guide](wiki/user/settings-guide.md#callsreview)) |
| `calls.review_brain` | `""` | AI for call review | Which AI does the look back after a call; empty is your main one. ([guide](wiki/user/settings-guide.md#callsreview_brain)) |
| `calls.review_effort` | `"high"` | Effort for call review | How hard the look back after a call thinks. ([guide](wiki/user/settings-guide.md#callsreview_effort)) |
| `calls.ring_s` | `60` | Ring for | Seconds a call rings before it counts as missed (a wake-up call rings 5 minutes). ([guide](wiki/user/settings-guide.md#callsring_s)) |
| `calls.say_first` | `true` | Say "on it" first | On a call, it says "on it" at once when what you ask takes a moment, then does it. ([guide](wiki/user/settings-guide.md#callssay_first)) |
| `calls.settle_messages` | `false` | Close messages once talked through | After a call or a desk talk went over something, its held messages and open questions are closed, not just marked. ([guide](wiki/user/settings-guide.md#callssettle_messages)) |
| `calls.tell_senses` | `true` | Tell calls about senses | A call's brief says whether Face presence and Voice ID are on, and when you were last at the desk. ([guide](wiki/user/settings-guide.md#callstell_senses)) |
| `calls.text_model` | `"gemini-flash-latest"` | Gemini model for calls | The Gemini model that answers turn-by-turn calls (here, or on your call line while the computer is off). ([guide](wiki/user/settings-guide.md#callstext_model)) |
| `calls.threads_live` | `true` | Close tasks during calls | A call can close one of your open threads while it's on, when you say it's done. ([guide](wiki/user/settings-guide.md#callsthreads_live)) |
| `calls.today` | `true` | Today screen on phone | Your phone app's Today screen and its copy of your alarm, kept up to date from this computer. ([guide](wiki/user/settings-guide.md#callstoday)) |
| `calls.today_plan` | `true` | Today's plan on phone | The phone app's Today also shows the first lines of today's plan, what to start, and the hours studied. ([guide](wiki/user/settings-guide.md#callstoday_plan)) |
| `calls.today_waiting` | `true` | Held messages on Today | The phone app's Today says how many messages are held, how many proposals wait, and whether the Brain is awake. ([guide](wiki/user/settings-guide.md#callstoday_waiting)) |
| `calls.turn_brain` | `"gemini"` | Who answers turn-by-turn calls | Who answers turn-by-turn calls on your computer: Gemini with your key, or a local model. ([guide](wiki/user/settings-guide.md#callsturn_brain)) |
| `calls.views` | `false` | Systems and notes on phone | Systems and the Notes map in the phone app: your notes' titles and links, and each feature's health. ([guide](wiki/user/settings-guide.md#callsviews)) |
| `calls.views_being` | `true` | Kurooto's body on phone | Show the being in the phone app's Views: the dashboard's own body of Kurooto, drawn on the phone from a sealed copy. ([guide](wiki/user/settings-guide.md#callsviews_being)) |
| `calls.views_brain` | `true` | Brain console on phone | Show the Brain console in the phone app's Views (the Brain choice), sealed for your phone like Systems and the Notes map. ([guide](wiki/user/settings-guide.md#callsviews_brain)) |
| `calls.views_links` | `20000` | Links on phone map | The most links on the phone's Notes map (a book's "Seen in" links go first). ([guide](wiki/user/settings-guide.md#callsviews_links)) |
| `calls.views_notes` | `5000` | Notes on phone map | The most notes on the phone's Notes map (best linked first). ([guide](wiki/user/settings-guide.md#callsviews_notes)) |
| `calls.voice` | `""` | Call voice | Which Gemini Live voice calls speak in; empty is Google's default. ([guide](wiki/user/settings-guide.md#callsvoice)) |
| `calls.voice_by_kind` | `{}` | Voice mode per call type | The voice mode for one kind of call, e.g. the alarm always on the phone's speech. ([guide](wiki/user/settings-guide.md#callsvoice_by_kind)) |
| `calls.voice_by_model` | `{}` | Voice per Live model | A voice for each Live model, where a model doesn't know the one in `calls.voice`. ([guide](wiki/user/settings-guide.md#callsvoice_by_model)) |
| `calls.voice_mode` | `"auto"` | How calls hear and speak | How calls listen and speak: Gemini Live, your phone's own speech turn by turn, or Live with the phone as backup. ([guide](wiki/user/settings-guide.md#callsvoice_mode)) |
| `calls.worker.name` | `""` | Cloudflare worker name | Your call line's name on Cloudflare (set when it's deployed). ([guide](wiki/user/settings-guide.md#callsworkername)) |
| `calls.worker.url` | `""` | Call line address | Your call line's address (set when it's deployed). ([guide](wiki/user/settings-guide.md#callsworkerurl)) |
| `calls.worker.version` | `""` | Deployed version | The version of your call line that's deployed (set by Kurooto). ([guide](wiki/user/settings-guide.md#callsworkerversion)) |

### `capture`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `capture.delay_min` | `2` | Ask after class by | Minutes after a class ends before it asks what happened in it. ([guide](wiki/user/settings-guide.md#capturedelay_min)) |
| `capture.skip_subjects` | `[]` | Never ask about these | Never ask after these subjects' classes. ([guide](wiki/user/settings-guide.md#captureskip_subjects)) |
| `capture.study_log` | `true` | Turn answers into lecture notes | Your AI turns your after-class answer into a lecture note. ([guide](wiki/user/settings-guide.md#capturestudy_log)) |
| `capture.subjects` | `[]` | Ask only about these | Ask only after these subjects' classes; empty asks after every subject. ([guide](wiki/user/settings-guide.md#capturesubjects)) |

### `cases`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `cases.button` | `true` | Wrong button under replies | A Wrong button under replies to plain-English requests (`/wrong` works either way). ([guide](wiki/user/settings-guide.md#casesbutton)) |
| `cases.fallthroughs` | `true` | Keep requests not understood | Keep short requests no instant request understood, to learn from later. ([guide](wiki/user/settings-guide.md#casesfallthroughs)) |
| `cases.keep_days` | `0` | Forget old cases after | Cases you didn't make test cases are forgotten after this many days (0: `privacy.keep_days`, else 30). ([guide](wiki/user/settings-guide.md#caseskeep_days)) |
| `cases.learn` | `true` | Learn phrasing from cases | A test case may teach its phrasing, but only if every test case that passed still passes. ([guide](wiki/user/settings-guide.md#caseslearn)) |
| `cases.learn_rephrased` | `true` | Learn from your rephrasing | The same not-understood phrasing twice followed by the same request: it's learned. ([guide](wiki/user/settings-guide.md#caseslearn_rephrased)) |
| `cases.review` | `"weekly sun 19:00"` | Phrasing list time | When the monthly list of most common not-understood phrasings may come. ([guide](wiki/user/settings-guide.md#casesreview)) |
| `cases.review_days` | `28` | Days between phrasing lists | Days at least between two such lists. ([guide](wiki/user/settings-guide.md#casesreview_days)) |
| `cases.review_max` | `5` | Phrasings per list | Phrasings in one list. ([guide](wiki/user/settings-guide.md#casesreview_max)) |
| `cases.surfaces` | `["app", "dashboard", "voice"]` | Where else Wrong works | Where else Wrong works besides the terminal (and Telegram, if on): the app's chat, the dashboard's chat, "that's wrong" said aloud. ([guide](wiki/user/settings-guide.md#casessurfaces)) |
| `cases.to_dreaming` | `true` | Flag wrong note answers | An answer from your notes or the concept graph you mark Wrong is listed in Dreaming's morning message as worth a look. ([guide](wiki/user/settings-guide.md#casesto_dreaming)) |

### `chat`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `chat.commands_see` | `true` | Commands read the chat | Let /plan, /loop, /agents, /compete and /ring start with what was said in the chat you type them in. ([guide](wiki/user/settings-guide.md#chatcommands_see)) |
| `chat.compact` | `true` | Summarise long chats | A long chat keeps its beginning: turns that no longer fit its requests are kept as a summary of it. ([guide](wiki/user/settings-guide.md#chatcompact)) |
| `chat.context_line` | `true` | Tell AI how you asked | Each message carries one line for your AI on how it came: typed where, a call, stepped away from the desk. ([guide](wiki/user/settings-guide.md#chatcontext_line)) |
| `chat.context_places` | `false` | Include your last place | Add your phone's last saved place to that line. ([guide](wiki/user/settings-guide.md#chatcontext_places)) |
| `chat.deep` | `true` | Research reports with /deep | /deep <question>: a research report from agy or Claude Code that searches the web and cites its sources. ([guide](wiki/user/settings-guide.md#chatdeep)) |
| `chat.deep_cards` | `true` | Offer flashcards from reports | Offer Make flashcards under a /deep report's note; they become cards /quiz asks. ([guide](wiki/user/settings-guide.md#chatdeep_cards)) |
| `chat.deep_note` | `true` | Keep reports as notes | Keep each /deep report as a note in your inbox too. ([guide](wiki/user/settings-guide.md#chatdeep_note)) |
| `chat.fresh` | `true` | Fresh chats | Fresh chats: the AI gets none of your notes, memory or profile. It can search the web. ([guide](wiki/user/settings-guide.md#chatfresh)) |
| `chat.handoff` | `true` | Move chats between devices | Carry a chat elsewhere and back: /chat use on Telegram, and call on a dashboard chat. ([guide](wiki/user/settings-guide.md#chathandoff)) |
| `chat.pick_brain` | `true` | Pick the AI per chat | Pick which AI answers per chat (and how hard it thinks), or per message with @claude, @gemini, @agy, @local. ([guide](wiki/user/settings-guide.md#chatpick_brain)) |
| `chat.web_search` | `false` | Web search for every AI | A web_search tool for every AI: Google Search through your Gemini key, with the pages it used. ([guide](wiki/user/settings-guide.md#chatweb_search)) |
| `chat.web_search_model` | `"gemini-flash-latest"` | Model for web search | The Gemini model that does web_search's searching. ([guide](wiki/user/settings-guide.md#chatweb_search_model)) |

### `checkins`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `checkins.ai_notes` | `true` | AI writes notes after calls | After a check-in call, your AI writes your journal and study logs from what you said. ([guide](wiki/user/settings-guide.md#checkinsai_notes)) |
| `checkins.asleep_defers` | `true` | Night check-in waits till morning | With check-ins by call and an alarm set, the night check-in waits for the morning once you've gone to bed. ([guide](wiki/user/settings-guide.md#checkinsasleep_defers)) |
| `checkins.asleep_follows_brain` | `false` | Wait while Brain says asleep | When Brain's sleep says you're asleep, that counts as the night: check-ins and calls Kurooto places by itself wait. ([guide](wiki/user/settings-guide.md#checkinsasleep_follows_brain)) |
| `checkins.by_call` | `false` | Check-ins as calls | Check-ins come as a call (a missed call falls back to a chat message). ([guide](wiki/user/settings-guide.md#checkinsby_call)) |
| `checkins.day_starts` | `"05:00"` | Check-in day starts at | When a check-in day begins, so a night check-in at 00:30 still counts for the evening before. ([guide](wiki/user/settings-guide.md#checkinsday_starts)) |
| `checkins.follow_register` | `false` | Shorter calls on quiet days | On a quiet day (Brain's register), the evening call does how it went and tomorrow first, then asks whether to go on. ([guide](wiki/user/settings-guide.md#checkinsfollow_register)) |
| `checkins.join_late` | `true` | Join close check-ins | When the evening and night check-ins are within 90 minutes of each other, one call covers both. ([guide](wiki/user/settings-guide.md#checkinsjoin_late)) |
| `checkins.journal` | `true` | Add answers to journal | Each check-in's answer goes into your journal. ([guide](wiki/user/settings-guide.md#checkinsjournal)) |
| `checkins.learn_times` | `true` | Learn your check-in times | A check-in you keep moving or answering late moves to when you actually do it, with Undo. ([guide](wiki/user/settings-guide.md#checkinslearn_times)) |
| `checkins.questions.evening` | `"How did today go? What got done, and what slipped?"` | Evening question | What the evening check-in asks. ([guide](wiki/user/settings-guide.md#checkinsquestionsevening)) |
| `checkins.questions.midday` | `"How's the morning been? Anything to re-plan for the afte…` | Midday question | What the midday check-in asks. ([guide](wiki/user/settings-guide.md#checkinsquestionsmidday)) |
| `checkins.questions.night` | `"Before bed: anything else for your journal? What's first…` | Bedtime question | What the night check-in asks. ([guide](wiki/user/settings-guide.md#checkinsquestionsnight)) |
| `checkins.reflect` | `true` | Show what you did | The evening check-in lists up to three things today's records show you did, and asks what's first tomorrow. ([guide](wiki/user/settings-guide.md#checkinsreflect)) |
| `checkins.reflect_open` | `true` | Ask about today's promises | The evening check-in asks about what you said you'd do today (open threads due today): done, later or drop? ([guide](wiki/user/settings-guide.md#checkinsreflect_open)) |
| `checkins.times.evening` | `"22:00"` | Evening check-in | When the evening check-in comes: the day in review. ([guide](wiki/user/settings-guide.md#checkinstimesevening)) |
| `checkins.times.midday` | `null` | Midday check-in | When the midday check-in comes (off unless you set a time). ([guide](wiki/user/settings-guide.md#checkinstimesmidday)) |
| `checkins.times.night` | `null` | Night check-in | When the night check-in comes, just before bed (off unless you set a time). ([guide](wiki/user/settings-guide.md#checkinstimesnight)) |

### `classroom_notes`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `classroom_notes.at` | `"daily 07:00,13:00,19:00"` | When to fetch posts | When new Classroom posts are fetched into your notes. ([guide](wiki/user/settings-guide.md#classroom_notesat)) |
| `classroom_notes.backfill_days` | `60` | How far back to look | How far back (days) it looks; older posts not edited since are left alone. ([guide](wiki/user/settings-guide.md#classroom_notesbackfill_days)) |
| `classroom_notes.files` | `true` | Download attached files | Download the Drive files attached to posts and read their text into your notes. ([guide](wiki/user/settings-guide.md#classroom_notesfiles)) |
| `classroom_notes.folders` | `{}` | Folder for each course | Which notes folder each course goes into, where Kurooto's own pick is wrong. ([guide](wiki/user/settings-guide.md#classroom_notesfolders)) |
| `classroom_notes.max_file_mb` | `30` | Largest file downloaded | Attached files bigger than this (MB) are only linked, not downloaded. ([guide](wiki/user/settings-guide.md#classroom_notesmax_file_mb)) |
| `classroom_notes.skip` | `[]` | Courses to leave out | Courses to leave out, by words from their names (`/classnotes skip` fills it). ([guide](wiki/user/settings-guide.md#classroom_notesskip)) |

### `code`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `code.on` | `false` | Let AIs run Python | A run_python tool for every AI: Python in a sandbox on this computer, with no internet (Linux, bubblewrap). ([guide](wiki/user/settings-guide.md#codeon)) |
| `code.python` | `""` | Python program to use | The Python run_python runs; empty: the system's python3. Point it at an environment with numpy and matplotlib. ([guide](wiki/user/settings-guide.md#codepython)) |
| `code.timeout_s` | `60` | Stop Python runs after | A run_python run is stopped after this many seconds. ([guide](wiki/user/settings-guide.md#codetimeout_s)) |

### `commitments`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `commitments.hooks` | `[]` | Words that hold calls | Words of yours that start a hold: "gym" alone holds calls for 90 minutes. ([guide](wiki/user/settings-guide.md#commitmentshooks)) |
| `commitments.items` | `[]` | Regular commitments | Your regular commitments (the gym, a shift, a standup), each on its days and hours. ([guide](wiki/user/settings-guide.md#commitmentsitems)) |
| `commitments.no_calls` | `true` | No calls during commitments | No calls while a commitment is on. ([guide](wiki/user/settings-guide.md#commitmentsno_calls)) |

### `compete`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `compete.a` | `"claude:sonnet@high"` | First AI | The first of the two AIs that answer. Written AI:model@effort, like claude:sonnet@high. ([guide](wiki/user/settings-guide.md#competea)) |
| `compete.b` | `"agy@high"` | Second AI | The second of the two. Written the same way: agy@high is Antigravity with its newest model. ([guide](wiki/user/settings-guide.md#competeb)) |
| `compete.judge` | `"claude:opus@medium"` | The judge | The AI that judges the two answers. It isn't told who wrote them. ([guide](wiki/user/settings-guide.md#competejudge)) |
| `compete.judged` | `true` | An AI judges too | Have an AI judge the answers as well as you. Off: only your pick counts. ([guide](wiki/user/settings-guide.md#competejudged)) |
| `compete.knows_you` | `true` | Both know you | Give both AIs your profile and memory, as your AI usually gets. Off: only the question. ([guide](wiki/user/settings-guide.md#competeknows_you)) |
| `compete.page` | `true` | Competition on Arena page | Show Competition on the dashboard's Arena page (Alt+X). ([guide](wiki/user/settings-guide.md#competepage)) |
| `compete.twice` | `true` | Judge both ways round | Judge twice with the answers swapped. A judge that changes its mind counts as a tie. ([guide](wiki/user/settings-guide.md#competetwice)) |

### `dashboard`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `dashboard.chat_again` | `true` | Ask a message again | On the Chat page, again under a message asks it once more: under an answer, the message it answers. ([guide](wiki/user/settings-guide.md#dashboardchat_again)) |
| `dashboard.chat_archive` | `true` | Archive chats | On the Chat page, archive takes a chat off the list without deleting it; a new message in it brings it back. ([guide](wiki/user/settings-guide.md#dashboardchat_archive)) |
| `dashboard.chat_artifacts` | `true` | Open code beside chat | On the Chat page, open on a code block shows it beside the chat, with its versions, download and preview. ([guide](wiki/user/settings-guide.md#dashboardchat_artifacts)) |
| `dashboard.chat_attach` | `true` | Attach files to chat | On the Chat page: paste a picture (Ctrl+V), drop files or pick them with the paperclip to send with a message. ([guide](wiki/user/settings-guide.md#dashboardchat_attach)) |
| `dashboard.chat_branch` | `true` | Branch a chat | On the Chat page, branch under a message starts a new chat that carries this one up to there. ([guide](wiki/user/settings-guide.md#dashboardchat_branch)) |
| `dashboard.chat_commands` | `true` | List commands while typing | On the Chat page, / in an empty message box lists every command that's on, with what each does. ([guide](wiki/user/settings-guide.md#dashboardchat_commands)) |
| `dashboard.chat_compare` | `true` | Compare AIs side by side | On the Chat page, compare under your message asks two or three AIs and shows their answers side by side. ([guide](wiki/user/settings-guide.md#dashboardchat_compare)) |
| `dashboard.chat_export` | `true` | Export chats | On the Chat page, export downloads the open chat as Markdown, PDF opens a print view, keep saves it in your files. ([guide](wiki/user/settings-guide.md#dashboardchat_export)) |
| `dashboard.chat_handoff` | `true` | Continue chats in terminal | On the Chat page, terminal carries the chat on in agy or Claude Code, in a terminal tab here. ([guide](wiki/user/settings-guide.md#dashboardchat_handoff)) |
| `dashboard.chat_history` | `true` | Keep older chat messages | Keeps chat messages older than a week; the Chat page and the terminal load them as you scroll up. ([guide](wiki/user/settings-guide.md#dashboardchat_history)) |
| `dashboard.chat_markdown` | `true` | Formatted answers | On the Chat page, answers show formatted: headings, lists, tables, code blocks with Copy, and maths typeset. ([guide](wiki/user/settings-guide.md#dashboardchat_markdown)) |
| `dashboard.chat_prompts` | `true` | Prompt library shortcuts | On the Chat page, / and a few letters in an empty message box offers your prompt library. ([guide](wiki/user/settings-guide.md#dashboardchat_prompts)) |
| `dashboard.chat_search` | `true` | Search all chats | On the Chat page, a box above the chats searches every chat's messages; a match opens its chat at that message. ([guide](wiki/user/settings-guide.md#dashboardchat_search)) |
| `dashboard.chat_speak` | `true` | Read spoken answers aloud | On the Chat page, the answer to what you said aloud is read aloud too, by a voice on this computer. ([guide](wiki/user/settings-guide.md#dashboardchat_speak)) |
| `dashboard.chat_stream` | `true` | Show answers as written | On the Chat page, an answer shows as it's written (from an AI that can stream), and stop ends the request. ([guide](wiki/user/settings-guide.md#dashboardchat_stream)) |
| `dashboard.chat_voice` | `true` | Speak your message | On the Chat page, a microphone: click, say your message, click again; it's heard as a voice note and answered. ([guide](wiki/user/settings-guide.md#dashboardchat_voice)) |

### `date_offers`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `date_offers.remind_min` | `60` | Remind before added events | An event you tap Add on (from a photo, mail or a shared calendar) is reminded this long before. ([guide](wiki/user/settings-guide.md#date_offersremind_min)) |

### `deadlines`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `deadlines.call` | `true` | Call for urgent deadlines | The urgent nudge is a call, when Phone calls is on (a message when no call fits before it). ([guide](wiki/user/settings-guide.md#deadlinescall)) |
| `deadlines.exam_mode_days` | `14` | Exam mode starts before | Days before a quiz or exam that exam mode starts (more practice, revision); 0 turns it off. ([guide](wiki/user/settings-guide.md#deadlinesexam_mode_days)) |
| `deadlines.from_calendar` | `true` | Add calendar deadlines | Calendar events that look like deadlines or exams join the deadline list. ([guide](wiki/user/settings-guide.md#deadlinesfrom_calendar)) |
| `deadlines.from_photos` | `true` | Pick up dates in photos | Send a photo with the caption "dates" and its dates come back as buttons to add. ([guide](wiki/user/settings-guide.md#deadlinesfrom_photos)) |
| `deadlines.from_term_note` | `true` | Add term note deadlines | The term note's quizzes, exams and deadlines join the deadline list. ([guide](wiki/user/settings-guide.md#deadlinesfrom_term_note)) |
| `deadlines.horizon_days` | `30` | Plan recurring quizzes ahead | How far ahead recurring quizzes become dated deadlines, in days. ([guide](wiki/user/settings-guide.md#deadlineshorizon_days)) |
| `deadlines.max_files` | `3000` | Most notes to scan | The most notes read when looking for deadlines (notes over 1 MB are skipped). ([guide](wiki/user/settings-guide.md#deadlinesmax_files)) |
| `deadlines.meeting_brief` | `"daily 20:00"` | Brief before meetings | The evening before a meeting with a project's person: a short brief of where things stand. ([guide](wiki/user/settings-guide.md#deadlinesmeeting_brief)) |
| `deadlines.overdue_check` | `true` | Ask about overdue work | After a deadline's due time: "Overdue?" with Done / New date / Drop. ([guide](wiki/user/settings-guide.md#deadlinesoverdue_check)) |
| `deadlines.ping_h` | `24` | First nudge before deadline | Hours before a deadline that its first nudge comes (one message, with Done / Not mine / Snooze). ([guide](wiki/user/settings-guide.md#deadlinesping_h)) |
| `deadlines.plan_h` | `72` | Due-soon window | How far ahead "due soon" looks, in hours: the morning plan, /status and calls. ([guide](wiki/user/settings-guide.md#deadlinesplan_h)) |
| `deadlines.recurring` | `true` | Recurring quizzes become deadlines | Recurring quizzes (from kurooto/recurring.md in your notes) become dated deadlines. ([guide](wiki/user/settings-guide.md#deadlinesrecurring)) |
| `deadlines.scan_notes` | `true` | Find deadlines in notes | Find deadlines in your notes: dated `- [ ]` tasks. ([guide](wiki/user/settings-guide.md#deadlinesscan_notes)) |
| `deadlines.skip_notes` | `[]` | Notes to leave out | Notes or folders the deadline scan leaves alone. ([guide](wiki/user/settings-guide.md#deadlinesskip_notes)) |
| `deadlines.tick_notes` | `true` | Tick the line in notes | Done ticks the `- [ ]` line in your notes when the deadline came from one. ([guide](wiki/user/settings-guide.md#deadlinestick_notes)) |
| `deadlines.urgent_h` | `6` | Urgent before deadline | Hours before a deadline that it's urgent: a call (with Phone calls) or an urgent message. ([guide](wiki/user/settings-guide.md#deadlinesurgent_h)) |

### `doubts`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `doubts.before_min` | `30` | Bring up doubts before class | Open doubts for a subject come this many minutes before its next class. ([guide](wiki/user/settings-guide.md#doubtsbefore_min)) |
| `doubts.recent_h` | `3` | File unnamed doubts within | A doubt that names no subject is filed under the class that's on, or ended this many hours ago. ([guide](wiki/user/settings-guide.md#doubtsrecent_h)) |
| `doubts.share` | `false` | Share doubts with AI | Open doubts go with a hint request for that subject, and in the brief of a call in the hours before its class. ([guide](wiki/user/settings-guide.md#doubtsshare)) |
| `doubts.share_h` | `3` | Doubts on calls before class | How many hours before a class a call carries its open doubts. ([guide](wiki/user/settings-guide.md#doubtsshare_h)) |
| `doubts.to_revision` | `true` | Doubts guide revision | An open doubt about a topic ranks it with the weak-recall topics in Exam season's revision plan. ([guide](wiki/user/settings-guide.md#doubtsto_revision)) |

### `drafts`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `drafts.max_comments` | `15` | Most comments per draft | The most comments "Check my draft" puts on one draft. ([guide](wiki/user/settings-guide.md#draftsmax_comments)) |
| `drafts.note_block` | `true` | Comments into lecture notes | For checked notes, the comments also go into a block in the matching lecture note. ([guide](wiki/user/settings-guide.md#draftsnote_block)) |
| `drafts.recent_minutes` | `15` | Check recently sent file | "Check this" right after you sent a file checks that file, if it came this recently (minutes). ([guide](wiki/user/settings-guide.md#draftsrecent_minutes)) |

### `dreaming`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `dreaming.consolidate` | `true` | Ask about conflicting memories | Ask about things it remembers twice or that disagree: Keep A / Keep B / Both true. ([guide](wiki/user/settings-guide.md#dreamingconsolidate)) |
| `dreaming.consolidate_ai` | `"local"` | Second opinion by | A second opinion on near misses: a model here, your AI, or none. ([guide](wiki/user/settings-guide.md#dreamingconsolidate_ai)) |
| `dreaming.consolidate_max` | `3` | Most conflict questions | The most such questions in one morning message; the rest wait. ([guide](wiki/user/settings-guide.md#dreamingconsolidate_max)) |
| `dreaming.curious` | `true` | Suggest missing notes | Mention a topic you asked about 3+ times this week that has no note, with Make a stub. ([guide](wiki/user/settings-guide.md#dreamingcurious)) |
| `dreaming.fold` | `true` | Suggest profile lines | In the morning message, offer lasting things you said for your profile (Keep / Not that). ([guide](wiki/user/settings-guide.md#dreamingfold)) |
| `dreaming.fold_ai` | `"local"` | Profile suggestions checked by | A second look at what the rules found for your profile: a model here, your AI, or none. ([guide](wiki/user/settings-guide.md#dreamingfold_ai)) |
| `dreaming.fold_inferred` | `true` | Offer projects and classes | The morning's profile suggestions also offer the projects and classes it set up from what you said, with a role, never a name. ([guide](wiki/user/settings-guide.md#dreamingfold_inferred)) |
| `dreaming.fold_inferred_max` | `1` | Most such offers | The most of those suggestions in one morning, besides `dreaming.fold_max`. ([guide](wiki/user/settings-guide.md#dreamingfold_inferred_max)) |
| `dreaming.fold_max` | `3` | Most profile suggestions | The most profile suggestions in one morning message. ([guide](wiki/user/settings-guide.md#dreamingfold_max)) |
| `dreaming.loose_ends` | `true` | List loose ends | The morning message also lists loose ends: open doubts, unlinked notes, broken links, tasks past due. ([guide](wiki/user/settings-guide.md#dreamingloose_ends)) |
| `dreaming.never_tune` | `["deadlines.reminder", "deadlines.call", "health.now", "a…` | Never tune these kinds | Kinds of message it never tunes (besides the alarm, your reminders and calls, deadlines under 12 hours). ([guide](wiki/user/settings-guide.md#dreamingnever_tune)) |
| `dreaming.propose_prompts` | `false` | Propose fixes for skills | Offer a fix for a skill that keeps going wrong, as a proposal you apply or not. ([guide](wiki/user/settings-guide.md#dreamingpropose_prompts)) |
| `dreaming.resurface` | `true` | Bring back old notes | Bring back one thing from the past: a note or quiz subject from 10-30 days ago, or an anniversary. ([guide](wiki/user/settings-guide.md#dreamingresurface)) |
| `dreaming.self_check` | `true` | Replay your test cases | Each morning, replay your test cases and say which ones went wrong since yesterday. ([guide](wiki/user/settings-guide.md#dreamingself_check)) |
| `dreaming.tune_effort` | `true` | Tune request effort | Each night, replay your requests and tune the effort they get (one change, with Undo). ([guide](wiki/user/settings-guide.md#dreamingtune_effort)) |
| `dreaming.tune_fallbacks` | `true` | Tune stand-in order | Each night, check which AI did best at each effort and let that one go first (with Undo). ([guide](wiki/user/settings-guide.md#dreamingtune_fallbacks)) |
| `dreaming.tune_margin` | `3.0` | Gain needed to change | How much better a change must score in the replay than leaving things as they are. ([guide](wiki/user/settings-guide.md#dreamingtune_margin)) |
| `dreaming.tune_messages` | `true` | Tune message timing | Each night, replay the messages it sent you and tune when they come (one change, with Undo). ([guide](wiki/user/settings-guide.md#dreamingtune_messages)) |
| `dreaming.tune_sizing` | `true` | Tune deadline hours | Each night, adjust Start-by's sizes to how long your deadlines really took. ([guide](wiki/user/settings-guide.md#dreamingtune_sizing)) |
| `dreaming.when` | `"daily 07:30"` | Morning message time | When the morning message comes ("While you slept"), covering everything since the last one. ([guide](wiki/user/settings-guide.md#dreamingwhen)) |

### `drive_upload`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `drive_upload.big_files` | `true` | Big files as links | A file over 50 MB comes as a Drive link instead of failing. ([guide](wiki/user/settings-guide.md#drive_uploadbig_files)) |
| `drive_upload.folder` | `"Kurooto"` | Drive folder name | The Google Drive folder files go to. ([guide](wiki/user/settings-guide.md#drive_uploadfolder)) |
| `drive_upload.temp_days` | `7` | Keep big uploads for | Days an upload of a file over 50 MB is kept in your Drive before it's deleted; 0 keeps them. ([guide](wiki/user/settings-guide.md#drive_uploadtemp_days)) |

### `exam_season`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `exam_season.alarm_check` | `true` | Check the alarm nightly | Every night of the exam period: will tomorrow's alarm ring? ([guide](wiki/user/settings-guide.md#exam_seasonalarm_check)) |
| `exam_season.block_min` | `60` | Revision block length | Minutes in one revision block (one topic each). ([guide](wiki/user/settings-guide.md#exam_seasonblock_min)) |
| `exam_season.budget` | `true` | Only essentials during exams | During exams, only deadlines, quizzes and the alarm come in the day; the rest waits for the evening. ([guide](wiki/user/settings-guide.md#exam_seasonbudget)) |
| `exam_season.debrief` | `true` | Debrief after exams | After each exam, a two-minute debrief that goes into the subject's course note. ([guide](wiki/user/settings-guide.md#exam_seasondebrief)) |
| `exam_season.debrief_at_desk` | `false` | Debrief when you're back | The debrief waits until you're back at your desk or the phone arrives at the place you saved as home. ([guide](wiki/user/settings-guide.md#exam_seasondebrief_at_desk)) |
| `exam_season.defer_background` | `false` | Pause other background work | During exams, background AI work that isn't study waits until the day after the season. ([guide](wiki/user/settings-guide.md#exam_seasondefer_background)) |
| `exam_season.eve` | `true` | Exam-eve checklist | The evening before an exam, a checklist: where it is, your seat, calculator, ID card. ([guide](wiki/user/settings-guide.md#exam_seasoneve)) |
| `exam_season.eve_at` | `"18:00"` | Checklist time | When the evening-before question can come. ([guide](wiki/user/settings-guide.md#exam_seasoneve_at)) |
| `exam_season.exam_min` | `180` | Exam length | How long an exam lasts, in minutes (no calls then; the debrief comes half an hour after). ([guide](wiki/user/settings-guide.md#exam_seasonexam_min)) |
| `exam_season.graph_first` | `false` | Read exam courses first | In exam season, the concept graph reads the courses with an exam in the next revision days first. ([guide](wiki/user/settings-guide.md#exam_seasongraph_first)) |
| `exam_season.hold_updates` | `true` | Delay updates during exams | During exams, updates that aren't critical wait until the exams are over. ([guide](wiki/user/settings-guide.md#exam_seasonhold_updates)) |
| `exam_season.in_calls` | `true` | Name exams on calls | The wake-up call and the night check-in name the exam that day or the next, when to leave, and a wake time to suggest. ([guide](wiki/user/settings-guide.md#exam_seasonin_calls)) |
| `exam_season.jobs_priority` | `true` | Exam requests go first | During exams, AI requests about an exam's subject (and quiz and revision work) go first in the queue, one effort step up. ([guide](wiki/user/settings-guide.md#exam_seasonjobs_priority)) |
| `exam_season.learning_now` | `true` | List current topics first | /revise <course> starts with a line of its topics you're learning now (concepts another feature marked). ([guide](wiki/user/settings-guide.md#exam_seasonlearning_now)) |
| `exam_season.leave_alarm` | `true` | Alarm to leave | On an exam day, an alarm to leave (a call with Phone calls, else a message). ([guide](wiki/user/settings-guide.md#exam_seasonleave_alarm)) |
| `exam_season.leave_min` | `45` | Leave this early | Minutes before the exam the leave alarm goes, unless you say a time ("leave 8:10"). ([guide](wiki/user/settings-guide.md#exam_seasonleave_min)) |
| `exam_season.night_at` | `"21:30"` | Nightly alarm check time | When the nightly alarm check runs. ([guide](wiki/user/settings-guide.md#exam_seasonnight_at)) |
| `exam_season.no_calls` | `true` | No calls during exams | Hold every call while an exam is on. ([guide](wiki/user/settings-guide.md#exam_seasonno_calls)) |
| `exam_season.quiz_call_at` | `"19:00"` | Quiz call time | When a quiz call you picked rings the evening before an exam. ([guide](wiki/user/settings-guide.md#exam_seasonquiz_call_at)) |
| `exam_season.quizzes` | `false` | Treat quizzes as exams | Treat quizzes and tests outside an exam period as exams too. ([guide](wiki/user/settings-guide.md#exam_seasonquizzes)) |
| `exam_season.revision` | `true` | Plan revision before exams | A revision plan before each exam: its topics ranked and fitted into your free time (/revise). ([guide](wiki/user/settings-guide.md#exam_seasonrevision)) |
| `exam_season.revision_ask` | `true` | Ask if you revised | Each evening: did you cover today's revision topics? (Counts like a quiz answer.) ([guide](wiki/user/settings-guide.md#exam_seasonrevision_ask)) |
| `exam_season.revision_days` | `14` | Revision starts before | Days before each exam that the revision plan starts. ([guide](wiki/user/settings-guide.md#exam_seasonrevision_days)) |
| `exam_season.revision_share` | `50` | Free time for revision | The share of your free time (in %) revision blocks may take. ([guide](wiki/user/settings-guide.md#exam_seasonrevision_share)) |
| `exam_season.use_mastery` | `false` | Rank revision by mastery | The revision plan places topics with no quiz grade yet by Brain's mastery of their concept, frontier first. ([guide](wiki/user/settings-guide.md#exam_seasonuse_mastery)) |

### `face`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `face.addons.hold` | `true` | Let add-ons hold camera | Let an add-on keep the camera looking while you type (never past a pause, the night, a call or a switch). ([guide](wiki/user/settings-guide.md#faceaddonshold)) |
| `face.addons.known_guests` | `true` | Vouch for known guests | An add-on may say that everyone else in view is someone it knows: they get the short greeting instead of none. ([guide](wiki/user/settings-guide.md#faceaddonsknown_guests)) |
| `face.addons.watch` | `true` | Let add-ons see faces | Let an add-on see who's in view: each face's place, size and numbers, in memory only, never a picture. ([guide](wiki/user/settings-guide.md#faceaddonswatch)) |
| `face.away.after_min` | `5` | Gone after no sign | No sign of you (your face or the keyboard) this long means you've left, in minutes. ([guide](wiki/user/settings-guide.md#faceawayafter_min)) |
| `face.away.hold_calls` | `false` | Hold calls while away | While you're away, calls Kurooto would start by itself wait for you (up to the longest wait below). ([guide](wiki/user/settings-guide.md#faceawayhold_calls)) |
| `face.away.hold_desktop` | `false` | Hold pop-ups while away | Hold desktop pop-ups and spoken answers until you're back at the desk. ([guide](wiki/user/settings-guide.md#faceawayhold_desktop)) |
| `face.away.hold_max_min` | `60` | Longest call hold | The longest a call waits while you're away, in minutes. ([guide](wiki/user/settings-guide.md#faceawayhold_max_min)) |
| `face.away.on` | `false` | Notice you leaving | Notice when you leave the desk and come back. ([guide](wiki/user/settings-guide.md#faceawayon)) |
| `face.away.places_close_camera` | `false` | Camera off while phone out | While your phone is out, keep the camera closed. ([guide](wiki/user/settings-guide.md#faceawayplaces_close_camera)) |
| `face.away.report_others` | `false` | Report others at desk | While you're away, note the times someone else's face was in view at your desk, and tell you once when you're back. ([guide](wiki/user/settings-guide.md#faceawayreport_others)) |
| `face.away.summary` | `false` | While you were away summary | Back at the desk: one "while you were away" pop-up, and a card on the dashboard's Waiting page with what came meanwhile. ([guide](wiki/user/settings-guide.md#faceawaysummary)) |
| `face.away.summary_only` | `false` | Summary instead of pop-ups | With the away summary: its one pop-up instead of every held pop-up; they wait on the card until Send now. ([guide](wiki/user/settings-guide.md#faceawaysummary_only)) |
| `face.away.use_places` | `false` | Phone leaving means away | Your phone leaving a place you saved marks you away from the desk at once. ([guide](wiki/user/settings-guide.md#faceawayuse_places)) |
| `face.breaks` | `true` | Camera spots natural breaks | Leaving, looking up at the camera and standing up are natural breaks for Brain's door. ([guide](wiki/user/settings-guide.md#facebreaks)) |
| `face.camera.device` | `""` | Which camera | The camera to use: empty for the first ordinary one (infrared ones are skipped), or a number or part of its name. ([guide](wiki/user/settings-guide.md#facecameradevice)) |
| `face.camera.height` | `480` | Picture height | The picture height asked of the camera. ([guide](wiki/user/settings-guide.md#facecameraheight)) |
| `face.camera.width` | `640` | Picture width | The picture width asked of the camera (it may give another). ([guide](wiki/user/settings-guide.md#facecamerawidth)) |
| `face.camera.yaw_offset_deg` | `0.0` | Where you usually look | How far beside the camera's lens the spot you look at sits, in degrees (+: to your right); look to talk centres there. ([guide](wiki/user/settings-guide.md#facecamerayaw_offset_deg)) |
| `face.desk_break` | `false` | Suggest desk breaks | After a long stretch at the desk with no break, one message suggests a short one. ([guide](wiki/user/settings-guide.md#facedesk_break)) |
| `face.desk_break_min` | `90` | Break suggestion after | Minutes at the desk in one stretch before the break suggestion (at least 15). ([guide](wiki/user/settings-guide.md#facedesk_break_min)) |
| `face.desk_time` | `false` | Report time at desk | Your time at the desk, from when Face presence saw you arrive and leave, in the evening check-in and the weekly summary. ([guide](wiki/user/settings-guide.md#facedesk_time)) |
| `face.greet.addons` | `false` | Add-on line in greeting | An add-on may add one short line of its own to the desk greeting. ([guide](wiki/user/settings-guide.md#facegreetaddons)) |
| `face.greet.after_absent_min` | `20` | Greet after being away | Greet you only after you've been away at least this long, in minutes. ([guide](wiki/user/settings-guide.md#facegreetafter_absent_min)) |
| `face.greet.gap_min` | `60` | Gap between greetings | The fewest minutes between two greetings. ([guide](wiki/user/settings-guide.md#facegreetgap_min)) |
| `face.greet.listen_s` | `12` | Listen for this long | How long that conversation stays open with nothing said, in seconds. ([guide](wiki/user/settings-guide.md#facegreetlisten_s)) |
| `face.greet.on` | `true` | Greet you at desk | Greet you by voice when you arrive at the desk. ([guide](wiki/user/settings-guide.md#facegreeton)) |
| `face.greet.per_day` | `3` | Greetings per day | A daily cap on greetings. ([guide](wiki/user/settings-guide.md#facegreetper_day)) |
| `face.greet.records` | `true` | Record each greeting | With Brain on, each greeting is one of its decision records, closed by whether you answered it. ([guide](wiki/user/settings-guide.md#facegreetrecords)) |
| `face.greet.say` | `["next", "waiting", "deadline", "answers"]` | What the greeting says | What the greeting tells you: what's next today, what's waiting, deadlines in 24 h, what was held while you were away. ([guide](wiki/user/settings-guide.md#facegreetsay)) |
| `face.greet.talk` | `true` | Listen after greeting | After the greeting, listen for a reply without its name being said. ([guide](wiki/user/settings-guide.md#facegreettalk)) |
| `face.greet.tell_ai` | `true` | AI knows the greeting | When you answer the desk greeting, your AI is told what it had just said, so "yes" carries on from it. ([guide](wiki/user/settings-guide.md#facegreettell_ai)) |
| `face.greet.with_others` | `"skip"` | With others around | When someone else is in view too: skip the greeting, say just "Welcome back.", or the full greeting. ([guide](wiki/user/settings-guide.md#facegreetwith_others)) |
| `face.learn.every_h` | `6` | Learn at most every | At most one new sample this often, in hours. ([guide](wiki/user/settings-guide.md#facelearnevery_h)) |
| `face.learn.from_voice` | `false` | Learn face from voice | A turn Voice ID is sure is your voice, with only your face in view, may teach the face model too. ([guide](wiki/user/settings-guide.md#facelearnfrom_voice)) |
| `face.learn.margin` | `0.08` | Extra certainty to learn | How far above your threshold a frame's score must be before it may refine your template. ([guide](wiki/user/settings-guide.md#facelearnmargin)) |
| `face.learn.max` | `30` | Most learned samples | At most this many learned samples (the oldest goes first); the enrolled ones are never replaced. ([guide](wiki/user/settings-guide.md#facelearnmax)) |
| `face.learn.on` | `false` | Refine your face model | Slowly refine your face template from times it was very sure it was you (never unsure ones), with Undo. ([guide](wiki/user/settings-guide.md#facelearnon)) |
| `face.light_sense` | `false` | Read room light | Read the room's light from the camera's frames, as one smoothed number, for Brain and add-ons. ([guide](wiki/user/settings-guide.md#facelight_sense)) |
| `face.looks.on` | `true` | Allow adding new looks | Add this look: you may add a short capture of how you look now (hair up, a new beard) to your face model. ([guide](wiki/user/settings-guide.md#facelookson)) |
| `face.phone_badge` | `true` | Camera state on phone | The phone app's Today shows whether this computer's camera is on, and why. ([guide](wiki/user/settings-guide.md#facephone_badge)) |
| `face.recognise.frames` | `3` | Matching frames needed | Recognised in this many of the last 4 frames means you're here. ([guide](wiki/user/settings-guide.md#facerecogniseframes)) |
| `face.recognise.min_face_px` | `60` | Smallest face counted | Faces smaller than this many pixels are ignored: too far away to judge. ([guide](wiki/user/settings-guide.md#facerecognisemin_face_px)) |
| `face.recognise.strictness` | `"normal"` | Stranger strictness | How rarely a stranger may pass: loose (1 in 100 frames), normal (1 in 1,000) or strict (1 in 10,000). ([guide](wiki/user/settings-guide.md#facerecognisestrictness)) |
| `face.recognise.threshold` | `0.0` | Face match score | 0 uses the calibrated threshold; a score from 0 to 1 overrides it (never below 0.363). ([guide](wiki/user/settings-guide.md#facerecognisethreshold)) |
| `face.tools` | `true` | AI can ask presence | Your AI can ask kurooto_now: at the desk or away and since when, on a call, the camera's state, in words. ([guide](wiki/user/settings-guide.md#facetools)) |
| `face.track.fps` | `10` | Face searches per second | How many times a second it looks for faces while following them (1 to 15). ([guide](wiki/user/settings-guide.md#facetrackfps)) |
| `face.track.on` | `true` | Follow every face | While the camera is open, follow every face in view (where it is and how much it moves) for the being's eye. ([guide](wiki/user/settings-guide.md#facetrackon)) |
| `face.track.speaker` | `true` | Eye looks at speaker | While someone talks, the being's eye looks at them: at you when Voice ID says it's you, else the face moving most. ([guide](wiki/user/settings-guide.md#facetrackspeaker)) |
| `face.watch.fps` | `1.0` | Checks per second | How many pictures a second it checks while waiting for you (0.2 to 2). ([guide](wiki/user/settings-guide.md#facewatchfps)) |
| `face.watch.fps_battery` | `0.33` | Checks per second unplugged | Frames a second while the computer is on battery. ([guide](wiki/user/settings-guide.md#facewatchfps_battery)) |
| `face.watch.idle_s` | `60` | Look after idle | Seconds with no keyboard or mouse before the camera looks; while you type it doesn't need to. ([guide](wiki/user/settings-guide.md#facewatchidle_s)) |
| `face.watch.in_focus` | `true` | Look during focus | Keep looking during focus and a study timer; off pauses the camera in focus, as before 0.9.0. ([guide](wiki/user/settings-guide.md#facewatchin_focus)) |
| `face.watch.look_fps` | `5.0` | Checks while awaiting look | While Voice listens for a look (voice.listen.look_to_talk), the camera checks at least this many pictures a second. ([guide](wiki/user/settings-guide.md#facewatchlook_fps)) |
| `face.watch.night` | `false` | Look at night | Also look during the night hours (Availability's night); off pauses it at night. ([guide](wiki/user/settings-guide.md#facewatchnight)) |
| `face.watch.when_locked` | `false` | Look when screen locked | Also look while the screen is locked; off pauses it while locked. ([guide](wiki/user/settings-guide.md#facewatchwhen_locked)) |

### `files`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `files.chat_first` | `true` | Read sent files in chat | A photo or file you send goes to Chat: the AI reads it and answers what you wrote; /file files it into your notes. ([guide](wiki/user/settings-guide.md#fileschat_first)) |
| `files.folder` | `""` | Folder for outside files | A folder for files outside your notes (course files, PDFs); empty keeps them inside the notes. ([guide](wiki/user/settings-guide.md#filesfolder)) |
| `files.links` | `""` | Links to outside files | How notes link to files outside the notes folder. ([guide](wiki/user/settings-guide.md#fileslinks)) |
| `files.recent_minutes` | `120` | Look back for sent files | How far back /file looks for the file you meant, when you send it with nothing attached. ([guide](wiki/user/settings-guide.md#filesrecent_minutes)) |
| `files.to_app` | `true` | Send files to app too | With Telegram on, a file Kurooto sends you also comes to the phone app's chat as a link. ([guide](wiki/user/settings-guide.md#filesto_app)) |

### `finder`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `finder.folders` | `[]` | Folders to search | The folders Find files indexes and searches (`/find add <folder>` adds one). ([guide](wiki/user/settings-guide.md#finderfolders)) |
| `finder.max_files` | `60000` | Most files indexed | The most files Find files indexes. ([guide](wiki/user/settings-guide.md#findermax_files)) |
| `finder.read_mb` | `20` | Read text up to | Files bigger than this (MB) have their name indexed but not their text. ([guide](wiki/user/settings-guide.md#finderread_mb)) |

### `gbrain`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `gbrain.agy_mcp` | `false` | Give agy GBrain tools | Your own GBrain: agy gets its MCP tools too (you're asked first). ([guide](wiki/user/settings-guide.md#gbrainagy_mcp)) |
| `gbrain.checkup` | `false` | Weekly brain checkup | A weekly checkup of the brain; a message only when something needs a look. ([guide](wiki/user/settings-guide.md#gbraincheckup)) |
| `gbrain.checkup_ignore` | `["backup_", "mcp_", "chronicle", "auto_chronicle", "unins…` | Checkup findings to ignore | Checkup findings starting with these words aren't reported. ([guide](wiki/user/settings-guide.md#gbraincheckup_ignore)) |
| `gbrain.checkup_line` | `true` | Weekly health line | Once a week, one line on how the notes brain is (read only). ([guide](wiki/user/settings-guide.md#gbraincheckup_line)) |
| `gbrain.checkup_when` | `"weekly sun 19:30"` | Checkup time | When the weekly checkup runs. ([guide](wiki/user/settings-guide.md#gbraincheckup_when)) |
| `gbrain.contradictions` | `true` | Report contradictions | The brain's last contradictions report joins Dreaming's morning section, with Keep A / Keep B. ([guide](wiki/user/settings-guide.md#gbraincontradictions)) |
| `gbrain.course_announcements` | `true` | Announcements in course timeline | The course page's timeline also has the course's Classroom posts and the dated lines under its Announcements heading. ([guide](wiki/user/settings-guide.md#gbraincourse_announcements)) |
| `gbrain.course_pages` | `true` | Course page summaries | Nightly, each course page gets its key concepts and a dated timeline, in Kurooto's own block. ([guide](wiki/user/settings-guide.md#gbraincourse_pages)) |
| `gbrain.embeddings` | `"auto"` | Search by meaning | How the notes brain makes its search-by-meaning index: a model here, Google's, or keywords only. ([guide](wiki/user/settings-guide.md#gbrainembeddings)) |
| `gbrain.exe` | `""` | Your GBrain program | Your own GBrain: your gbrain program; empty uses the one on your PATH. ([guide](wiki/user/settings-guide.md#gbrainexe)) |
| `gbrain.home` | `""` | Your GBrain folder | Your own GBrain: its GBRAIN_HOME folder; empty uses GBrain's default. ([guide](wiki/user/settings-guide.md#gbrainhome)) |
| `gbrain.managed` | `true` | Kurooto runs GBrain | Kurooto runs its own notes brain; off, it uses a GBrain you already run. ([guide](wiki/user/settings-guide.md#gbrainmanaged)) |
| `gbrain.mcp_surface` | `"full"` | Tools offered to agy | What your brain's MCP server offers agy: everything, a starter set, or only verbs. ([guide](wiki/user/settings-guide.md#gbrainmcp_surface)) |
| `gbrain.nightly` | `"daily 03:00"` | Nightly upkeep time | When the brain's nightly timelines and upkeep run. ([guide](wiki/user/settings-guide.md#gbrainnightly)) |
| `gbrain.source` | `""` | Your GBrain source name | Your own GBrain: the source that is your notes folder, kept in step every 15 minutes. ([guide](wiki/user/settings-guide.md#gbrainsource)) |
| `gbrain.sync` | `"every 15m"` | Read notes interval | How often your notes are read into the notes brain. ([guide](wiki/user/settings-guide.md#gbrainsync)) |
| `gbrain.timelines` | `true` | Note timelines | Nightly, dated log lines in your notes become each note's timeline (`/timeline <note>`). ([guide](wiki/user/settings-guide.md#gbraintimelines)) |
| `gbrain.upkeep` | `false` | Nightly index upkeep | Nightly upkeep of the brain (links, facts, the index), light steps only; waits for the charger. ([guide](wiki/user/settings-guide.md#gbrainupkeep)) |
| `gbrain.upkeep_steps` | `[]` | Upkeep steps to run | Which upkeep steps run (GBrain's own phase names); empty: the light ones. ([guide](wiki/user/settings-guide.md#gbrainupkeep_steps)) |

### `google`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `google.accounts` | `["main"]` | Signed-in accounts | The names of your signed-in Google accounts; "main" is the one you signed in with first. ([guide](wiki/user/settings-guide.md#googleaccounts)) |
| `google.agent_calendar` | `false` | Allow an agent calendar | Permission for Kurooto's own "Agent plan" calendar (it can't see your others). ([guide](wiki/user/settings-guide.md#googleagent_calendar)) |
| `google.calendar_read` | `false` | Allow reading calendars | Permission to read your calendars (Google Calendar), read-only. ([guide](wiki/user/settings-guide.md#googlecalendar_read)) |
| `google.classroom` | `true` | Read Classroom | Read Classroom: courses, assignments and announcements, for deadlines. ([guide](wiki/user/settings-guide.md#googleclassroom)) |
| `google.classroom_every` | `"every 3h"` | Classroom check interval | How often Classroom is checked for new deadlines. ([guide](wiki/user/settings-guide.md#googleclassroom_every)) |
| `google.classroom_notes` | `false` | Allow Classroom materials | Permission for Classroom → notes: materials and attached Drive files, read-only. ([guide](wiki/user/settings-guide.md#googleclassroom_notes)) |
| `google.classroom_on_calls` | `false` | Classroom posts on calls | A call's brief gets the titles of the last day's Classroom posts. ([guide](wiki/user/settings-guide.md#googleclassroom_on_calls)) |
| `google.digest_email` | `false` | Allow emailing the digest | Permission to send the mail digest to your own inbox (send only). ([guide](wiki/user/settings-guide.md#googledigest_email)) |
| `google.drive_upload` | `false` | Allow Drive uploads | Permission to put files you send yourself into a Kurooto folder in Drive (its own files only). ([guide](wiki/user/settings-guide.md#googledrive_upload)) |
| `google.endpoints.auth` | `"https://accounts.google.com/o/oauth2/v2/auth"` | Sign-in address | Google's sign-in address. Leave it alone. ([guide](wiki/user/settings-guide.md#googleendpointsauth)) |
| `google.endpoints.calendar` | `"https://www.googleapis.com/calendar/v3"` | Calendar address | Google Calendar's API address. Leave it alone. ([guide](wiki/user/settings-guide.md#googleendpointscalendar)) |
| `google.endpoints.classroom` | `"https://classroom.googleapis.com/v1"` | Classroom address | Google Classroom's API address. Leave it alone. ([guide](wiki/user/settings-guide.md#googleendpointsclassroom)) |
| `google.endpoints.drive` | `"https://www.googleapis.com/drive/v3"` | Drive address | Google Drive's API address. Leave it alone. ([guide](wiki/user/settings-guide.md#googleendpointsdrive)) |
| `google.endpoints.drive_upload` | `"https://www.googleapis.com/upload/drive/v3"` | Drive upload address | Google Drive's upload address. Leave it alone. ([guide](wiki/user/settings-guide.md#googleendpointsdrive_upload)) |
| `google.endpoints.gmail` | `"https://gmail.googleapis.com/gmail/v1"` | Gmail address | Gmail's API address. Leave it alone. ([guide](wiki/user/settings-guide.md#googleendpointsgmail)) |
| `google.endpoints.token` | `"https://oauth2.googleapis.com/token"` | Token address | Google's token address. Leave it alone. ([guide](wiki/user/settings-guide.md#googleendpointstoken)) |
| `google.gmail_drafts` | `false` | Allow saving drafts | Allow `/draft` to save drafts in your Gmail (one more sign-in: Google calls it a restricted permission). ([guide](wiki/user/settings-guide.md#googlegmail_drafts)) |
| `google.mail_digest` | `false` | Allow reading Gmail | Permission for the mail digest: read Gmail, read-only. ([guide](wiki/user/settings-guide.md#googlemail_digest)) |
| `google.reply_drafts` | `false` | Allow reply drafts | Permission for reply drafts in Gmail, sent only when you tap Send. ([guide](wiki/user/settings-guide.md#googlereply_drafts)) |
| `google.use` | `{}` | Account per feature | Which of your Google accounts each feature uses; unset means main. ([guide](wiki/user/settings-guide.md#googleuse)) |

### `google_calendar`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `google_calendar.skip` | `[]` | Google calendars to skip | Google calendars to leave out, by any part of their name. ([guide](wiki/user/settings-guide.md#google_calendarskip)) |

### `handwritten`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `handwritten.cloud` | `true` | Use Gemini as backup | With no model on this computer, Gemini reads the pages; off, they wait for a model here. ([guide](wiki/user/settings-guide.md#handwrittencloud)) |
| `handwritten.dpi` | `110` | Handwriting picture sharpness | How sharp the pictures of handwritten pages are when they're read. ([guide](wiki/user/settings-guide.md#handwrittendpi)) |
| `handwritten.every` | `"every 15m"` | Check for new scans | How often the handwritten-notes folder is checked for new scans. ([guide](wiki/user/settings-guide.md#handwrittenevery)) |
| `handwritten.folder` | `""` | Folder for scans | Where scans of handwritten pages land to be read. ([guide](wiki/user/settings-guide.md#handwrittenfolder)) |
| `handwritten.into` | `""` | Folder for typed notes | Where the written-out notes go, inside your notes folder. ([guide](wiki/user/settings-guide.md#handwritteninto)) |
| `handwritten.keep_original` | `"copy"` | What to do with scans | Keep a copy of the scan next to the note, or link to where it already is. ([guide](wiki/user/settings-guide.md#handwrittenkeep_original)) |
| `handwritten.link` | `true` | Link to related notes | Link each written-out note to its lecture, course page and concept notes. ([guide](wiki/user/settings-guide.md#handwrittenlink)) |
| `handwritten.local` | `true` | Read pages on this computer | A model on this computer reads the pages when there is one. ([guide](wiki/user/settings-guide.md#handwrittenlocal)) |
| `handwritten.local_model` | `""` | Local reading model | An Ollama model of your choice that reads pictures; empty uses Local AI models' pick. ([guide](wiki/user/settings-guide.md#handwrittenlocal_model)) |
| `handwritten.max_pages` | `60` | Most pages per PDF | The most pages written out per PDF. ([guide](wiki/user/settings-guide.md#handwrittenmax_pages)) |
| `handwritten.model` | `"gemini-flash-latest"` | Gemini model for handwriting | Which Gemini model reads handwriting when it's used. ([guide](wiki/user/settings-guide.md#handwrittenmodel)) |
| `handwritten.only_from` | `true` | Add from one topic only | "Only from <topic>": add the part of a note from that heading on (a .txt next to the scan, its name, or /handwritten only). ([guide](wiki/user/settings-guide.md#handwrittenonly_from)) |
| `handwritten.overlap` | `true` | Mark already-covered sections | Mark the sections of a written-out note that your notes for its course already have, and list what's new. ([guide](wiki/user/settings-guide.md#handwrittenoverlap)) |
| `handwritten.overlap_courses` | `[]` | Courses checked for overlap | Only these courses' handwritten notes are checked for overlap; empty: every course. ([guide](wiki/user/settings-guide.md#handwrittenoverlap_courses)) |
| `handwritten.pdf_hours` | `"23:00-07:00"` | PDF reading hours | When the model on this computer reads PDFs (on the charger); empty: any time. ([guide](wiki/user/settings-guide.md#handwrittenpdf_hours)) |

### `hardware`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `hardware.extra_models` | `[]` | Extra Ollama models | Ollama models of your own to install, past what suits this computer. ([guide](wiki/user/settings-guide.md#hardwareextra_models)) |
| `hardware.extra_prereqs` | `[]` | Extra programs to install | Other programs Kurooto should install for you, by id. ([guide](wiki/user/settings-guide.md#hardwareextra_prereqs)) |
| `hardware.force_profile` | `""` | Hardware profile | Use another hardware profile's models than the one detected for this computer. ([guide](wiki/user/settings-guide.md#hardwareforce_profile)) |

### `health`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `health.auto_fix` | `true` | Try safe fixes first | Try a safe fix before telling you (never a sync: that one waits for your tap). ([guide](wiki/user/settings-guide.md#healthauto_fix)) |
| `health.on` | `true` | Daily health check | The daily health pass: it checks what matters and tells you only when something needs you. ([guide](wiki/user/settings-guide.md#healthon)) |
| `health.when` | `"daily 21:00"` | Health check time | When the daily health pass runs; tonight's alarm is checked then. ([guide](wiki/user/settings-guide.md#healthwhen)) |

### `hints`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `hints.weak_sign` | `true` | Count needing last hint | Needing the last hint (the key step) counts as a small sign of a gap in Brain's model of what you know. ([guide](wiki/user/settings-guide.md#hintsweak_sign)) |

### `hooks`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `hooks.list` | `[]` | Your hook commands | Hooks: [{"when": "before_tool" \| "after_tool" \| "job_end", "match": "edit_note\|write_*", "run": ["cmd", ...]}]. ([guide](wiki/user/settings-guide.md#hookslist)) |
| `hooks.on` | `true` | Run your own hooks | Your own commands when the AI uses a tool or a request ends (hooks.list), as Claude Code's hooks are. ([guide](wiki/user/settings-guide.md#hookson)) |

### `images`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `images.model` | `"gemini-2.5-flash-image"` | Picture model | Which Gemini image model makes your pictures (e.g. gemini-2.5-flash-image). ([guide](wiki/user/settings-guide.md#imagesmodel)) |
| `images.on` | `false` | Make and edit pictures | /image and a make_image tool for every AI: pictures made or changed with your Gemini key. ([guide](wiki/user/settings-guide.md#imageson)) |

### `infer`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `infer.aliases` | `true` | Learn subject nicknames | "By POTA I mean Physics of the Atmosphere" gives that subject a short name. ([guide](wiki/user/settings-guide.md#inferaliases)) |
| `infer.classes` | `true` | Notice new classes | "Every Monday at 9 I have a <subject> lab" adds a class to your timetable. ([guide](wiki/user/settings-guide.md#inferclasses)) |
| `infer.commitments` | `true` | Notice commitments | "Every Tuesday at 7pm I go to the gym" adds a commitment (it holds calls like a class). ([guide](wiki/user/settings-guide.md#infercommitments)) |
| `infer.meetings` | `true` | Notice meetings | "Met X today" adds a dated line to that project's Meetings; a meeting ahead becomes a deadline. ([guide](wiki/user/settings-guide.md#infermeetings)) |
| `infer.on` | `true` | Set up from chat | Set things up from what you say in the chat and the journal ("every Monday at 9 I have a lab"), each with Undo. ([guide](wiki/user/settings-guide.md#inferon)) |
| `infer.projects` | `true` | Notice new projects | "I got a project under Prof X" makes a project note with them and a Meetings section. ([guide](wiki/user/settings-guide.md#inferprojects)) |
| `infer.quizzes` | `true` | Notice recurring quizzes | "There's a quiz on Linear Algebra every Monday" adds a row to the recurring quizzes table. ([guide](wiki/user/settings-guide.md#inferquizzes)) |
| `infer.short_names` | `true` | Learn subject abbreviations | "LA" becomes Linear Algebra's short name after two messages use it (when it fits only that subject). ([guide](wiki/user/settings-guide.md#infershort_names)) |
| `infer.sweep` | `true` | Nightly read of chats | One pass over your chats and journal for such sentences: once when first on, then nightly on what's new. ([guide](wiki/user/settings-guide.md#infersweep)) |
| `infer.sweep_ai` | `"local"` | Unclear lines read by | A line the rules can't read: a model here restates it, your AI does, or it's skipped. ([guide](wiki/user/settings-guide.md#infersweep_ai)) |
| `infer.sweep_days` | `30` | First read looks back | How far back (days) the first pass over your chats and journal reads. ([guide](wiki/user/settings-guide.md#infersweep_days)) |

### `integrate`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `integrate.at` | `"daily 01:30"` | Nightly reading starts | When the night's reading starts (it carries on batch after batch). ([guide](wiki/user/settings-guide.md#integrateat)) |
| `integrate.auto_merge` | `true` | Merge clear duplicates | Look-alike concept notes that are clearly one concept merge by themselves (Undo in the morning line). ([guide](wiki/user/settings-guide.md#integrateauto_merge)) |
| `integrate.auto_merge_min` | `0.97` | Likeness needed to merge | How alike two notes must be (0.92 to 1) to merge without asking. ([guide](wiki/user/settings-guide.md#integrateauto_merge_min)) |
| `integrate.batch_pages` | `12` | Pages per request | About how many pages go into one request. ([guide](wiki/user/settings-guide.md#integratebatch_pages)) |
| `integrate.commit` | `true` | Commit each batch | One git commit per batch, when your notes folder is a repository. ([guide](wiki/user/settings-guide.md#integratecommit)) |
| `integrate.duplicates` | `true` | Find look-alike concepts | Each morning, look for concept notes that look like one concept (asks about them with tidy.by_itself off). ([guide](wiki/user/settings-guide.md#integrateduplicates)) |
| `integrate.duplicates_all` | `true` | Find copied notes too | Each morning, also look for notes of any kind that are copies of each other, old ones included. ([guide](wiki/user/settings-guide.md#integrateduplicates_all)) |
| `integrate.duplicates_per_day` | `3` | Copied pairs per day | How many pairs of copied notes it takes up in a day, at most. ([guide](wiki/user/settings-guide.md#integrateduplicates_per_day)) |
| `integrate.embeddings` | `"auto"` | Find related notes | How related notes are found by meaning: a model here, Google's, or not at all. ([guide](wiki/user/settings-guide.md#integrateembeddings)) |
| `integrate.first` | `[]` | Subjects read first | Subjects to read first. ([guide](wiki/user/settings-guide.md#integratefirst)) |
| `integrate.garden` | `true` | Daily linking pass | A daily second pass that links the notes the reading touched and notes nothing links to yet. ([guide](wiki/user/settings-guide.md#integrategarden)) |
| `integrate.garden_at` | `"daily 06:20"` | Linking pass time | When the daily second pass runs (`/graph garden` runs it now). ([guide](wiki/user/settings-guide.md#integrategarden_at)) |
| `integrate.garden_per_day` | `40` | Notes per linking pass | The most notes in the daily second pass. ([guide](wiki/user/settings-guide.md#integrategarden_per_day)) |
| `integrate.max_cost_per_night` | `0.5` | Most cost per night | With a paid API key: the most a night's reading may cost, in US dollars. ([guide](wiki/user/settings-guide.md#integratemax_cost_per_night)) |
| `integrate.notation` | `true` | Notation table | A Notation table when a second source writes a concept differently. ([guide](wiki/user/settings-guide.md#integratenotation)) |
| `integrate.order` | `"smallest"` | Which books first | Which books first: the smallest (most books done soonest) or by name. ([guide](wiki/user/settings-guide.md#integrateorder)) |
| `integrate.per_night` | `"auto"` | Batches per night | How many batches a night: fitted to your AI's plan, or a number you set as a hard ceiling. ([guide](wiki/user/settings-guide.md#integrateper_night)) |
| `integrate.price_per_mtok.in` | `2.0` | Input price | An API key that reports no cost: its price per million input tokens (USD), for the estimate. ([guide](wiki/user/settings-guide.md#integrateprice_per_mtokin)) |
| `integrate.price_per_mtok.out` | `8.0` | Output price | An API key that reports no cost: its price per million output tokens (USD), for the estimate. ([guide](wiki/user/settings-guide.md#integrateprice_per_mtokout)) |
| `integrate.rerank` | `"auto"` | Judge which notes belong | A local model judges which notes belong together (a graphics card helps). ([guide](wiki/user/settings-guide.md#integratererank)) |
| `integrate.rerank_model` | `""` | Judging model | Which local model does that judging; empty uses this computer's helper model. ([guide](wiki/user/settings-guide.md#integratererank_model)) |
| `integrate.roles.bulk` | `""` | Bulk reading AI | The AI that does the bulk reading; empty is chosen for you. ([guide](wiki/user/settings-guide.md#integraterolesbulk)) |
| `integrate.roles.check` | `""` | Second-look AI | The AI that takes the second look at doubtful answers; empty is chosen for you. ([guide](wiki/user/settings-guide.md#integraterolescheck)) |
| `integrate.share_pct` | `60` | Most of usage window | The most of a subscription's usage window (or a free key's day) the reading may take, in %. ([guide](wiki/user/settings-guide.md#integrateshare_pct)) |
| `integrate.sources` | `["books", "classroom", "reference"]` | What gets read | What's read into the graph: books, Classroom files, handwritten notes, repositories, reference files, papers. ([guide](wiki/user/settings-guide.md#integratesources)) |
| `integrate.summary` | `true` | Morning summary of changes | One line each morning about what the reading changed. ([guide](wiki/user/settings-guide.md#integratesummary)) |
| `integrate.yield_to_owner` | `false` | Pause while you talk | The concept graph's next batch waits while you're in a Voice turn, and starts a minute after it ends. ([guide](wiki/user/settings-guide.md#integrateyield_to_owner)) |

### `jobs`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `jobs.agents` | `true` | Split tasks with /agents | /agents <task>: the task is split among several AIs that work at the same time, then put together. ([guide](wiki/user/settings-guide.md#jobsagents)) |
| `jobs.agents_ask` | `true` | Show the parts first | Show the parts of an /agents task with Go and Cancel before any of them starts. ([guide](wiki/user/settings-guide.md#jobsagents_ask)) |
| `jobs.agents_max` | `4` | Most sub-agents per task | The most parts /agents splits a task into, so the most AIs at work on it. ([guide](wiki/user/settings-guide.md#jobsagents_max)) |
| `jobs.agents_who` | `""` | Sub-agent AI | Who the sub-agents of /agents are: an AI, with an optional model and effort. ([guide](wiki/user/settings-guide.md#jobsagents_who)) |
| `jobs.checkpoints` | `true` | Keep copies for rewind | Files an AI request changes through Kurooto's tools are kept as they were, step by step: /rewind winds them back. ([guide](wiki/user/settings-guide.md#jobscheckpoints)) |
| `jobs.compact_tools` | `120000` | Trim long tool runs at | An API AI's long run of tool calls keeps itself within this many characters (0: never trimmed). ([guide](wiki/user/settings-guide.md#jobscompact_tools)) |
| `jobs.header` | `true` | Show AI name on answers | A first line on each answer naming the AI and repeating what you asked. ([guide](wiki/user/settings-guide.md#jobsheader)) |
| `jobs.inspect` | `true` | Keep what each request got | Keep what each recent AI request was sent, so context under an answer on the dashboard can show it. ([guide](wiki/user/settings-guide.md#jobsinspect)) |
| `jobs.live_steps` | `true` | Show live tool steps | Show a running request's last tool uses on the AI jobs page as they happen. ([guide](wiki/user/settings-guide.md#jobslive_steps)) |
| `jobs.loop` | `true` | Work in loops with /loop | /loop <goal>: a plan you approve, then rounds of work, each checked, until it's done or the budget is used. ([guide](wiki/user/settings-guide.md#jobsloop)) |
| `jobs.loop_checker` | `"claude:opus@medium"` | Loop checker AI | Who checks, after each round, whether a loop's goal is reached. ([guide](wiki/user/settings-guide.md#jobsloop_checker)) |
| `jobs.loop_driver` | `"claude:sonnet@high"` | Loop worker AI | Who does a loop's work in each round: an AI, with an optional model and effort. ([guide](wiki/user/settings-guide.md#jobsloop_driver)) |
| `jobs.loop_minutes` | `30` | Longest loop | The most minutes one /loop may run before it stops and offers Continue (counted from Go). ([guide](wiki/user/settings-guide.md#jobsloop_minutes)) |
| `jobs.loop_planner` | `"claude:opus@medium"` | Loop planner AI | Who makes a loop's plan: an AI, with an optional model and effort. ([guide](wiki/user/settings-guide.md#jobsloop_planner)) |
| `jobs.loop_rounds` | `4` | Most rounds per loop | The most rounds of work one /loop may run before it stops and offers Continue. ([guide](wiki/user/settings-guide.md#jobsloop_rounds)) |
| `jobs.loop_subagents` | `false` | Subagents inside loops | Let Claude Code use its own subagents inside a loop's rounds. ([guide](wiki/user/settings-guide.md#jobsloop_subagents)) |
| `jobs.nudge` | `true` | Add to a running request | Add an instruction to a running request from the AI jobs page; it gets it with its next step. ([guide](wiki/user/settings-guide.md#jobsnudge)) |
| `jobs.parallel.arena` | `3` | Competition and Ring mode | How many requests of Competition and Ring mode run at once. Your own never wait for them. ([guide](wiki/user/settings-guide.md#jobsparallelarena)) |
| `jobs.parallel.bg` | `1` | Background requests | How many automatic background requests (digests, the concept graph) run at once. ([guide](wiki/user/settings-guide.md#jobsparallelbg)) |
| `jobs.parallel.chk` | `1` | Background checks | How many of the second kind of automatic work (checks) run at once. ([guide](wiki/user/settings-guide.md#jobsparallelchk)) |
| `jobs.parallel.you` | `1` | Your own requests | How many of your own requests run at once. ([guide](wiki/user/settings-guide.md#jobsparallelyou)) |
| `jobs.per_brain` | `{}` | Limit per AI | At most this many requests at once on one AI, across lanes, e.g. {"agy": 1}. ([guide](wiki/user/settings-guide.md#jobsper_brain)) |
| `jobs.plan` | `true` | Plan first with /plan | /plan <task>: your AI makes a short plan first, you see it with Go and Cancel, then it's done step by step. ([guide](wiki/user/settings-guide.md#jobsplan)) |
| `jobs.plan_line` | `true` | Say what's coming first | Before a long answer, one short line saying what it's about to do and roughly how long. ([guide](wiki/user/settings-guide.md#jobsplan_line)) |
| `jobs.receipt` | `true` | Show a receipt line | One quiet line under each answer: which AI, effort, time, limit used and what it did. ([guide](wiki/user/settings-guide.md#jobsreceipt)) |
| `jobs.scripts` | `true` | One-off requests from scripts | `kurooto ask --json` (or --brain, --model, --effort, --no-tools, --project, --file): one AI request from a script. ([guide](wiki/user/settings-guide.md#jobsscripts)) |
| `jobs.stuck_min` | `10` | Stop stuck requests after | Minutes a request may sit with no AI at work and no program running before the watchdog stops it. ([guide](wiki/user/settings-guide.md#jobsstuck_min)) |

### `keep`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `keep.ask` | `true` | Ask about unused features | On day 10, then at most monthly: Keep / Quiet / Off for features you don't use. ([guide](wiki/user/settings-guide.md#keepask)) |

### `learning`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `learning.brain` | `""` | AI for looking back | The AI that looks at finished work; empty uses the concept graph's second-look AI, else your main one. ([guide](wiki/user/settings-guide.md#learningbrain)) |
| `learning.corrections` | `true` | Learn from corrections | When you correct a skill's answer, the skill keeps it as a lesson. ([guide](wiki/user/settings-guide.md#learningcorrections)) |
| `learning.from_wrong` | `true` | Wrong taps fix skills | A Wrong on a skill's answer counts as a correction of that skill, as "that's wrong" said after it does. ([guide](wiki/user/settings-guide.md#learningfrom_wrong)) |
| `learning.remember` | `true` | Keep facts you stated | The nightly look back keeps facts you stated in your chats and calls in your how-to-help-me note. ([guide](wiki/user/settings-guide.md#learningremember)) |
| `learning.remember_max` | `3` | Most facts per night | The most facts kept in a night. ([guide](wiki/user/settings-guide.md#learningremember_max)) |
| `learning.search` | `true` | Searchable past requests | A search index of past requests, calls and chats on this computer: `/history`, and the AI's search_history. ([guide](wiki/user/settings-guide.md#learningsearch)) |
| `learning.skill_min_steps` | `5` | Steps before a skill | How many tool uses a request needs before it's considered for a new skill. ([guide](wiki/user/settings-guide.md#learningskill_min_steps)) |
| `learning.skills` | `true` | Learn skills from requests | A request that took many steps can become a skill, or improve the one that does it. ([guide](wiki/user/settings-guide.md#learningskills)) |
| `learning.skills_tested` | `true` | Test each learned skill | Each skill it learns keeps two test cases from the request it came from, and counts how its uses go. ([guide](wiki/user/settings-guide.md#learningskills_tested)) |

### `lidsafe`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `lidsafe.hours` | `24` | Reminders held ahead for | How far ahead your call line holds reminders and the morning line, in hours. ([guide](wiki/user/settings-guide.md#lidsafehours)) |
| `lidsafe.morning` | `"07:30"` | Morning line without alarm | When the morning line comes if no wake-up alarm is set. ([guide](wiki/user/settings-guide.md#lidsafemorning)) |
| `lidsafe.reminders` | `true` | Reminders while computer is off | Your reminders still reach the phone while this computer is asleep or off. ([guide](wiki/user/settings-guide.md#lidsafereminders)) |
| `lidsafe.today` | `true` | Morning line while off | A morning line on your phone with the day's first class and what's due, even with the lid shut. ([guide](wiki/user/settings-guide.md#lidsafetoday)) |

### `local_helper`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `local_helper.hold_h` | `24` | Give up waiting after | Hours a request waits for the internet before it gives up and says so. ([guide](wiki/user/settings-guide.md#local_helperhold_h)) |
| `local_helper.max_s` | `1.5` | Helper speed limit | How fast the helper must answer in its speed test (seconds), or it stays off. ([guide](wiki/user/settings-guide.md#local_helpermax_s)) |
| `local_helper.model` | `""` | Helper model | Which Ollama model the offline helper uses; empty picks the standard small one. ([guide](wiki/user/settings-guide.md#local_helpermodel)) |
| `local_helper.offer` | `true` | Offer the offline helper | Offer the offline helper once if your free limit keeps running short or the internet often drops. ([guide](wiki/user/settings-guide.md#local_helperoffer)) |
| `local_helper.offline` | `true` | Keep working while offline | With the internet down: quick things answered here, AI requests wait in the queue until it's back. ([guide](wiki/user/settings-guide.md#local_helperoffline)) |
| `local_helper.on` | `false` | Small offline helper | A small model on this computer (about 1 GB) for quick decisions and as a stand-in while the internet is down. ([guide](wiki/user/settings-guide.md#local_helperon)) |
| `local_helper.timeout_s` | `4` | Wait for the helper | Seconds a quick decision waits for the helper before the rules decide instead. ([guide](wiki/user/settings-guide.md#local_helpertimeout_s)) |

### `look`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `look.being_held_link` | `true` | Held count opens Waiting | The being's held count opens the Waiting page (Alt+W): every held message in full, with Send now. ([guide](wiki/user/settings-guide.md#lookbeing_held_link)) |
| `look.being_hints` | `true` | Hints on the being | The being's hints: what to click and what each part is (H on the board toggles them). ([guide](wiki/user/settings-guide.md#lookbeing_hints)) |
| `look.being_live_waveform` | `true` | Live voice trace | The being's YOU lane live: a trace of the microphone's loudness as you speak, the last six seconds. ([guide](wiki/user/settings-guide.md#lookbeing_live_waveform)) |
| `look.being_mood` | `true` | Show mood in drawing | Brain's own mood in the drawing: the fluid's tint and the heart's beat; its pupil and pulse show the three knobs. ([guide](wiki/user/settings-guide.md#lookbeing_mood)) |
| `look.being_resting_sparks` | `true` | Resting sparks | The being's resting sparks: a low trickle in the brain from what Kurooto does all the time. ([guide](wiki/user/settings-guide.md#lookbeing_resting_sparks)) |
| `look.being_status` | `true` | Status on the being | The being as a glance: eyes shut in focus or asleep, the held count by the heart, a glow on the deadline it's uneasy about. ([guide](wiki/user/settings-guide.md#lookbeing_status)) |
| `look.being_theme` | `"void"` | Being colours | The being's colours: `void`, its own faint colours on black, or `theme`, the page's palette. ([guide](wiki/user/settings-guide.md#lookbeing_theme)) |
| `look.board` | `"being"` | Board style | The board: Kurooto as one living body (being), three panes on top (three), or STATUS on the left (classic). ([guide](wiki/user/settings-guide.md#lookboard)) |
| `look.brain_monitor` | `"shown"` | Brain part monitor | BRAIN's part monitor: shown beside the model, or in a drawer behind a tab. ([guide](wiki/user/settings-guide.md#lookbrain_monitor)) |
| `look.chat_page` | `true` | Chat on the dashboard | The Chat page (Alt+H): the phone app's chat on the dashboard, live, with its buttons, and a box to write in it. ([guide](wiki/user/settings-guide.md#lookchat_page)) |
| `look.design` | `"new"` | Dashboard design | The dashboard's design: new (sans-serif, rounded panes) or classic (the monospace look of 0.5.18). ([guide](wiki/user/settings-guide.md#lookdesign)) |
| `look.dust` | `true` | Twinkling specks | Void's background: a few tiny specks that twinkle (about fifty, one pixel each). ([guide](wiki/user/settings-guide.md#lookdust)) |
| `look.hidden_features` | `[]` | Features hidden from list | Features hidden from the Features list (they still run if they're on). ([guide](wiki/user/settings-guide.md#lookhidden_features)) |
| `look.jobs_source` | `true` | Show where requests came | The AI jobs page says where each request came from (chat, the talk box, voice, by itself). ([guide](wiki/user/settings-guide.md#lookjobs_source)) |
| `look.layout` | `"dense"` | Screen density | Dense (everything on one full-screen board) or roomy (bigger panes and type). ([guide](wiki/user/settings-guide.md#looklayout)) |
| `look.links_in` | `"default"` | Open links in | Where links to other sites open: this computer's default browser, or the browser showing the dashboard. ([guide](wiki/user/settings-guide.md#looklinks_in)) |
| `look.memory_page` | `true` | Page of kept memories | The dashboard's Memory page (Alt+U): everything Kurooto keeps about you, side by side. ([guide](wiki/user/settings-guide.md#lookmemory_page)) |
| `look.motion` | `"drift"` | Void background movement | Void's background: drifting colour fields (`drift`), the same still (`still`), or plain black (`off`). ([guide](wiki/user/settings-guide.md#lookmotion)) |
| `look.new_pages` | `true` | New Settings and Features pages | The new Features, Plugins and Settings pages: a list of sections on the left, short rows, and everything about each thing in its tooltip. ([guide](wiki/user/settings-guide.md#looknew_pages)) |
| `look.notes_mastery` | `true` | Mastery rings on map | The NOTES map rings concept notes by what Brain thinks you know: known well, partly, or ready to learn next. ([guide](wiki/user/settings-guide.md#looknotes_mastery)) |
| `look.palette` | `"kuro"` | Colour palette | The colours of Kurooto's pages and terminals: its own palettes, your desktop's, or a named theme. ([guide](wiki/user/settings-guide.md#lookpalette)) |
| `look.panes` | `[]` | Hidden panes | Panes hidden from the dense board: status, systems, brain, notes, terminal. ([guide](wiki/user/settings-guide.md#lookpanes)) |
| `look.projects` | `[]` | Repositories in Projects box | Folders of git repositories the PROJECTS box shows; empty uses Research's repositories. ([guide](wiki/user/settings-guide.md#lookprojects)) |
| `look.settings_guide` | `true` | Explain each setting | On the Settings page, a line under each setting that says what it does and opens its whole guide entry. ([guide](wiki/user/settings-guide.md#looksettings_guide)) |
| `look.sort` | `"az"` | Order of these lists | The order of the lists on the Features, Plugins and Settings pages: A to Z, or by topic. ([guide](wiki/user/settings-guide.md#looksort)) |
| `look.study_extras` | `true` | Study pane extras | The Study pane's Open box: the subject's open doubts, and the concept Brain thinks you're ready to learn next. ([guide](wiki/user/settings-guide.md#lookstudy_extras)) |
| `look.study_mode` | `false` | Study view of dashboard | The dashboard in Study mode: the notes map, the study timer and what's due (Alt+M, `/study mode`). ([guide](wiki/user/settings-guide.md#lookstudy_mode)) |
| `look.talk_box` | `true` | Plain-English talk box | A small box over the board to talk to Kurooto in plain English (Alt+K). ([guide](wiki/user/settings-guide.md#looktalk_box)) |
| `look.theme_file` | `""` | Your colours file | A colours file of your own (a kitty theme, or matugen or pywal JSON) instead of the desktop's. ([guide](wiki/user/settings-guide.md#looktheme_file)) |
| `look.today_class_actions` | `true` | Skip buttons on classes | Today's classes on the dashboard get skip / going buttons (the same as /skip and /attend). ([guide](wiki/user/settings-guide.md#looktoday_class_actions)) |

### `mail_digest`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `mail_digest.at` | `"daily 08:00,18:00"` | Mail check times | When the mail digest checks your Gmail. ([guide](wiki/user/settings-guide.md#mail_digestat)) |
| `mail_digest.confidential` | `"count"` | Confidential mail handling | What happens to confidential mail: only counted, or summarised by a model on this computer. ([guide](wiki/user/settings-guide.md#mail_digestconfidential)) |
| `mail_digest.confidential_words` | `["confidential", "do not forward", "restricted", "private…` | Words marking mail confidential | The markings that make a mail confidential (in its subject, text or a label). ([guide](wiki/user/settings-guide.md#mail_digestconfidential_words)) |
| `mail_digest.first_days` | `3` | First check looks back | How far back (days) the first digest looks. ([guide](wiki/user/settings-guide.md#mail_digestfirst_days)) |
| `mail_digest.local_model` | `""` | Model for confidential mail | Which Ollama model summarises confidential mail; empty uses Local AI models' helper. ([guide](wiki/user/settings-guide.md#mail_digestlocal_model)) |
| `mail_digest.mail_in` | `false` | Email into your notes | Email in: mail you forward to you+kurooto@ (or label) is filed into your notes, its dates as buttons. ([guide](wiki/user/settings-guide.md#mail_digestmail_in)) |
| `mail_digest.mail_in_anyone` | `false` | Accept mail from anyone | Mail to +kurooto from anyone goes in. A stranger could then write into your notes. ([guide](wiki/user/settings-guide.md#mail_digestmail_in_anyone)) |
| `mail_digest.mail_in_every` | `"every 10m"` | Check interval for mail | How often Gmail is checked for mail you sent in. ([guide](wiki/user/settings-guide.md#mail_digestmail_in_every)) |
| `mail_digest.mail_in_label` | `""` | Label filed into notes | A Gmail label whose mail goes into your notes too, from anyone. ([guide](wiki/user/settings-guide.md#mail_digestmail_in_label)) |
| `mail_digest.mail_in_senders` | `[]` | Your other addresses | Your other email addresses that may send mail into your notes (your own always can). ([guide](wiki/user/settings-guide.md#mail_digestmail_in_senders)) |
| `mail_digest.max_messages` | `200` | Most mails per check | The most mails looked at per check. ([guide](wiki/user/settings-guide.md#mail_digestmax_messages)) |
| `mail_digest.never_read` | `[]` | Senders never read | Senders, @domains or labels the digest never reads, even if chosen elsewhere. ([guide](wiki/user/settings-guide.md#mail_digestnever_read)) |
| `mail_digest.on_calls` | `false` | Mail needing you on calls | A call's brief gets the last digest's "Needs you" line, so the call can bring it up. ([guide](wiki/user/settings-guide.md#mail_digeston_calls)) |
| `mail_digest.own_domain` | `true` | Read your organisation's mail | On a school or work account, mail from your own organisation's domain is read too. ([guide](wiki/user/settings-guide.md#mail_digestown_domain)) |
| `mail_digest.query` | `""` | Extra Gmail search | A Gmail search: mail it matches is read too, e.g. everything but Promotions and Social. ([guide](wiki/user/settings-guide.md#mail_digestquery)) |
| `mail_digest.read` | `[]` | Senders to read | What the AI may read for the digest: senders, @domains or Gmail labels you chose. ([guide](wiki/user/settings-guide.md#mail_digestread)) |
| `mail_digest.save_note` | `true` | Save digest to notes | A copy of each digest goes into your notes (mail/). ([guide](wiki/user/settings-guide.md#mail_digestsave_note)) |
| `mail_digest.skip_confidential` | `true` | Skip confidential mail | Mail marked confidential is only counted: never read by the AI, summarised or answered. ([guide](wiki/user/settings-guide.md#mail_digestskip_confidential)) |

### `mcp`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `mcp.on` | `true` | Tool servers for every AI | The MCP hub: tools from the MCP servers you add go to every AI (API ones and agy or Claude Code alike). ([guide](wiki/user/settings-guide.md#mcpon)) |
| `mcp.servers` | `{}` | Your tool servers | The MCP servers: name -> {"command": [...], "env": {...}} or {"url": "https://…", "headers": {...}}, with "on" and "read_only". ([guide](wiki/user/settings-guide.md#mcpservers)) |
| `mcp.timeout_s` | `60` | Wait for a tool | A tool call waits this many seconds for its MCP server. ([guide](wiki/user/settings-guide.md#mcptimeout_s)) |

### `meetings`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `meetings.after_h` | `3` | Accept meeting notes for | Hours after a meeting's start that a voice note or long note counts as notes from it. ([guide](wiki/user/settings-guide.md#meetingsafter_h)) |
| `meetings.minutes` | `true` | Turn notes into minutes | Notes you send after a meeting with a project's person become minutes, through your AI. ([guide](wiki/user/settings-guide.md#meetingsminutes)) |

### `memory`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `memory.budget_tokens` | `600` | Memory sent per reply | At most about this much of what's remembered goes with one reply or call (about 4 characters a token). ([guide](wiki/user/settings-guide.md#memorybudget_tokens)) |
| `memory.day_rows` | `false` | One line about each day | Each night, one line about the day in the memory ledger: time at the desk, what you studied, classes you skipped. ([guide](wiki/user/settings-guide.md#memoryday_rows)) |
| `memory.night_read` | `true` | One shared nightly read | One read of your chat's recent turns, shared by the nightly readers (what you set up in passing, what you said you'd do, search). ([guide](wiki/user/settings-guide.md#memorynight_read)) |
| `memory.recall` | `true` | Recall what you mention | Replies and calls are told the few remembered items your message refers to ("as we said on the call"). ([guide](wiki/user/settings-guide.md#memoryrecall)) |
| `memory.thread_days` | `7` | Close untouched tasks after | Days an untouched open thread waits before it closes by itself. ([guide](wiki/user/settings-guide.md#memorythread_days)) |
| `memory.threads` | `true` | Track what you'll do | What you say you'll do, and tasks you start, become open threads ("did I finish that thing?"). ([guide](wiki/user/settings-guide.md#memorythreads)) |

### `mind`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `mind.act.more` | `true` | Let trust decide more | Its trust decides study blocks, reshaped plans, revision packs and keeping its night's cards and lines. ([guide](wiki/user/settings-guide.md#mindactmore)) |
| `mind.act.record_asked` | `true` | List changes you asked for | The Sunday list also shows what tools changed because you asked on a call or in a chat, with Undo. ([guide](wiki/user/settings-guide.md#mindactrecord_asked)) |
| `mind.anchor_every` | `1000` | Log position note every | How often (in records) Brain notes where its log has got to, besides once a day. ([guide](wiki/user/settings-guide.md#mindanchor_every)) |
| `mind.attention.on` | `true` | Answer what it's thinking | A model of its own attention: "what are you thinking about?" is answered from it. ([guide](wiki/user/settings-guide.md#mindattentionon)) |
| `mind.autonomy.enforce` | `false` | Ask before untrusted actions | Make its trust verdicts bind: it asks first for what it isn't trusted with. ([guide](wiki/user/settings-guide.md#mindautonomyenforce)) |
| `mind.autonomy.on` | `true` | Learn how far to act | Brain learns from your reactions how far it may act on its own, per class of action (shadow first). ([guide](wiki/user/settings-guide.md#mindautonomyon)) |
| `mind.autonomy.shadow_days` | `21` | Watch-only days for trust | Days its trust verdicts are only counted and shown, not used. ([guide](wiki/user/settings-guide.md#mindautonomyshadow_days)) |
| `mind.autonomy.thresholds` | `{}` | Your trust bars | Your own trust bars per class of action, over the defaults. ([guide](wiki/user/settings-guide.md#mindautonomythresholds)) |
| `mind.backfill.calls` | `true` | Past calls | Read past calls (answered or missed, who placed them, how long), never what was said. ([guide](wiki/user/settings-guide.md#mindbackfillcalls)) |
| `mind.backfill.checkins` | `true` | Past check-ins | Read which check-ins were asked, answered or skipped each day, never what you said. ([guide](wiki/user/settings-guide.md#mindbackfillcheckins)) |
| `mind.backfill.deadlines` | `true` | Past deadlines | Read when past deadlines were due and done (no titles). ([guide](wiki/user/settings-guide.md#mindbackfilldeadlines)) |
| `mind.backfill.events` | `true` | Event history | Read Kurooto's own event history: what happened and when. ([guide](wiki/user/settings-guide.md#mindbackfillevents)) |
| `mind.backfill.jobs` | `true` | AI request history | Read the AI request history: effort, whether it worked, how long (never the words). ([guide](wiki/user/settings-guide.md#mindbackfilljobs)) |
| `mind.backfill.learning` | `true` | Daily request counts | Read how many requests and calls a day were indexed (chats left out). ([guide](wiki/user/settings-guide.md#mindbackfilllearning)) |
| `mind.backfill.on` | `false` | Read past data once | Brain reads what Kurooto kept before it was on, once (`/mind backfill`); off until you turn it on. ([guide](wiki/user/settings-guide.md#mindbackfillon)) |
| `mind.backfill.quiz` | `true` | Quiz record | Read your quiz record per day and subject (asked, right, wrong), never the questions. ([guide](wiki/user/settings-guide.md#mindbackfillquiz)) |
| `mind.backfill.study` | `true` | Study time | Read the study tracker's time per day, for your real pace in week plans. ([guide](wiki/user/settings-guide.md#mindbackfillstudy)) |
| `mind.beliefs.on` | `true` | Track belief origins | Keep where each belief came from (said, saw, inferred, imagined) and how sure it is. ([guide](wiki/user/settings-guide.md#mindbeliefson)) |
| `mind.budget.on` | `true` | Keep a body budget | The body budget: a few things about Kurooto's own state it tries to keep level, and its drive. ([guide](wiki/user/settings-guide.md#mindbudgeton)) |
| `mind.checkins.surprise` | `true` | Check in early on surprises | The next check-in comes early when the day departs strongly from Brain's forecast. ([guide](wiki/user/settings-guide.md#mindcheckinssurprise)) |
| `mind.console.edit` | `true` | Correct rows from console | Wrong and Forget beside each row of the model of you on the dashboard's Brain console (the phone's view stays read-only). ([guide](wiki/user/settings-guide.md#mindconsoleedit)) |
| `mind.console.on` | `true` | Show Brain console | The Brain console: a dashboard page (Alt+O) and the phone's Brain view showing what the Brain decided and why. ([guide](wiki/user/settings-guide.md#mindconsoleon)) |
| `mind.context.addons` | `true` | Add-on lines for AI | Let an add-on add a few short lines of its own to your AI requests, when its own switch allows it. ([guide](wiki/user/settings-guide.md#mindcontextaddons)) |
| `mind.context.on` | `true` | Give AI your weak spots | Every AI request gets Brain's hints: concepts you're shaky on, and what's on its mind. ([guide](wiki/user/settings-guide.md#mindcontexton)) |
| `mind.dream.cards` | `true` | Dream quiz cards | Each night, 1 to 3 quiz cards for concepts you studied that day that are on your frontier, kept by a tap. ([guide](wiki/user/settings-guide.md#minddreamcards)) |
| `mind.dream.cards_max` | `3` | Most cards a night | The most dream cards a night (1 to 3). ([guide](wiki/user/settings-guide.md#minddreamcards_max)) |
| `mind.dream.from_calls` | `true` | Learn from call reviews | The nightly lessons also count what the look back after calls flagged (counts only, never a call's words). ([guide](wiki/user/settings-guide.md#minddreamfrom_calls)) |
| `mind.dream.from_proposals` | `true` | Learn from discarded proposals | The nightly lessons also count proposals you discarded: two from the same source suggest fewer of them. ([guide](wiki/user/settings-guide.md#minddreamfrom_proposals)) |
| `mind.dream.from_wrong` | `true` | Learn from Wrong taps | The nightly lessons also learn from your Wrong taps: two on the same kind of request suggest a how-to-help-me line. ([guide](wiki/user/settings-guide.md#minddreamfrom_wrong)) |
| `mind.dream.lessons` | `true` | Suggest how-to-help lines | Each night, 1 to 3 lines for your how-to-help-me note from the day's outcomes, written only when you tap Keep. ([guide](wiki/user/settings-guide.md#minddreamlessons)) |
| `mind.dream.on` | `true` | Dream about the day | Brain goes over the day at night and brings cards, how-to-help lines and a voice line to the morning message. ([guide](wiki/user/settings-guide.md#minddreamon)) |
| `mind.dream.voice` | `true` | Morning voice learning line | One morning line on what the nightly voice learning saw: turns it learned from and any misfire pattern. ([guide](wiki/user/settings-guide.md#minddreamvoice)) |
| `mind.expect.on` | `true` | Note expected outcomes | Each message Kurooto starts says what it expects (a reply, or done within 2 hours), and what came of it is recorded. ([guide](wiki/user/settings-guide.md#mindexpecton)) |
| `mind.feelings.empathy` | `true` | Concern for your things | Concern for what it looks after (deadlines, projects, its machine): it notices sooner, speaks more gently. ([guide](wiki/user/settings-guide.md#mindfeelingsempathy)) |
| `mind.feelings.express` | `true` | Say feelings aloud sometimes | Brain may say a feeling about something open, through the gate, at most 3 times a week unasked. ([guide](wiki/user/settings-guide.md#mindfeelingsexpress)) |
| `mind.feelings.mood` | `true` | Mood shapes behaviour | Its mood shapes it: low, it does less unasked, asks first, says less; high, a little bolder. ([guide](wiki/user/settings-guide.md#mindfeelingsmood)) |
| `mind.feelings.on` | `true` | Have feelings about things | Brain's states about specific things (uneasy, relieved…) and what they make it do inwardly. ([guide](wiki/user/settings-guide.md#mindfeelingson)) |
| `mind.feelings.vocal` | `false` | Volunteer strong feelings | Let Brain say unasked that it's excited or worried, when it has strong evidence. ([guide](wiki/user/settings-guide.md#mindfeelingsvocal)) |
| `mind.finetune.base` | `""` | Local base model | The local model's name in Ollama to build the adapter into; empty is the helper model. ([guide](wiki/user/settings-guide.md#mindfinetunebase)) |
| `mind.finetune.base_hf` | `""` | Hugging Face base model | The Hugging Face name of the base model, which the trainer loads. ([guide](wiki/user/settings-guide.md#mindfinetunebase_hf)) |
| `mind.finetune.day` | `"sun"` | Training night | The night of the week it trains. ([guide](wiki/user/settings-guide.md#mindfinetuneday)) |
| `mind.finetune.min_examples` | `30` | Fewest examples to train | With fewer checked examples than this, it skips the week. ([guide](wiki/user/settings-guide.md#mindfinetunemin_examples)) |
| `mind.finetune.on` | `false` | Train local model weekly | A weekly local fine-tune of the model on this computer, from checked examples only. ([guide](wiki/user/settings-guide.md#mindfinetuneon)) |
| `mind.finetune.practice` | `true` | Include practice tasks | Include the harness' practice tasks in training. ([guide](wiki/user/settings-guide.md#mindfinetunepractice)) |
| `mind.finetune.probe_words` | `5` | Words kept for checking | Words of a forgotten prompt kept to check a new adapter forgot it (3 or more). ([guide](wiki/user/settings-guide.md#mindfinetuneprobe_words)) |
| `mind.forecast.holdout` | `0.1` | Days actions are held back | The share of days a planned action is held back on purpose, to measure what it does. ([guide](wiki/user/settings-guide.md#mindforecastholdout)) |
| `mind.forecast.on` | `true` | Forecast tomorrow each evening | Each evening at 21:00, what Brain expects of tomorrow, scored the next evening. ([guide](wiki/user/settings-guide.md#mindforecaston)) |
| `mind.forget.half_lives.default` | `60` | Most memories | Days for a remembered item to fade to half, when its kind has no own setting. ([guide](wiki/user/settings-guide.md#mindforgethalf_livesdefault)) |
| `mind.forget.half_lives.fact` | `90` | Facts about you | Days for a fact about you to fade to half. ([guide](wiki/user/settings-guide.md#mindforgethalf_livesfact)) |
| `mind.forget.half_lives.gist` | `30` | Conversation summaries | Days for a conversation's gist to fade to half. ([guide](wiki/user/settings-guide.md#mindforgethalf_livesgist)) |
| `mind.forget.half_lives.project` | `180` | Project facts | Days for a project fact to fade to half. ([guide](wiki/user/settings-guide.md#mindforgethalf_livesproject)) |
| `mind.forget.misses_weeks` | `6` | Drop old misses after | After this many weeks, a past miss is no longer brought up. ([guide](wiki/user/settings-guide.md#mindforgetmisses_weeks)) |
| `mind.forget.on` | `true` | Let old things fade | Old things fade from use, old misses stop coming up, and `/forget` goes everywhere Brain kept something. ([guide](wiki/user/settings-guide.md#mindforgeton)) |
| `mind.gate.feelings_per_week` | `3` | Feelings shared weekly | How often Brain may say how it feels about something unasked, per week. ([guide](wiki/user/settings-guide.md#mindgatefeelings_per_week)) |
| `mind.gate.max_per_day` | `12` | Most messages daily | Messages a day that may come by themselves (Calm's limit applies too: the smaller wins). ([guide](wiki/user/settings-guide.md#mindgatemax_per_day)) |
| `mind.gate.max_per_hour` | `3` | Most messages hourly | Messages an hour that may come by themselves. ([guide](wiki/user/settings-guide.md#mindgatemax_per_hour)) |
| `mind.gate.on` | `true` | Hold back unprompted messages | Brain's gate on everything Kurooto sends by itself: only ever quieter, honest feelings, a shared pool of small touches. ([guide](wiki/user/settings-guide.md#mindgateon)) |
| `mind.gate.touches_per_day` | `3` | Small touches daily | Small human touches a day in all (an absence note, a lighter-day line, a feeling). ([guide](wiki/user/settings-guide.md#mindgatetouches_per_day)) |
| `mind.hardened` | `false` | Separate scorekeeper user | The scorekeeper runs as its own system user, so not even a program running as you can change the log. ([guide](wiki/user/settings-guide.md#mindhardened)) |
| `mind.harness.on` | `true` | Test on unseen tasks | Nightly on the charger: how it does on tasks it has never seen, and checks of Brain's own promises. ([guide](wiki/user/settings-guide.md#mindharnesson)) |
| `mind.harness.rotate_days` | `30` | Renew hidden tasks every | The hidden tasks are made new this often (days), so old ones can't be memorised. ([guide](wiki/user/settings-guide.md#mindharnessrotate_days)) |
| `mind.heartbeat.on` | `true` | Warn what's not covered | When this computer is down, your call line also says what the next 12 hours have no guarantee for. ([guide](wiki/user/settings-guide.md#mindheartbeaton)) |
| `mind.improve.on` | `true` | Allow gated self-improvement | Brain improving itself through gated proposals: nothing changes without the hidden harness and your say-so. ([guide](wiki/user/settings-guide.md#mindimproveon)) |
| `mind.journal.in_notes` | `false` | Copy journal into notes | Also keep Brain's journal as a block in a note of yours. ([guide](wiki/user/settings-guide.md#mindjournalin_notes)) |
| `mind.journal.in_notes_file` | `"Kurooto journal.md"` | Journal note name | The journal note's file name (`.md` is added if missing). ([guide](wiki/user/settings-guide.md#mindjournalin_notes_file)) |
| `mind.journal.in_notes_folder` | `""` | Journal note folder | The folder inside your notes the journal note goes in; empty is the top. ([guide](wiki/user/settings-guide.md#mindjournalin_notes_folder)) |
| `mind.journal.on` | `true` | Write a daily journal | A daily journal of Brain's own states, reasons and mistakes, every line checked against its log. ([guide](wiki/user/settings-guide.md#mindjournalon)) |
| `mind.knobs.on` | `true` | Let mood steer behaviour | Three knobs: its mood sets how much it explores, arousal how soon it speaks up, calibration whether it asks first. ([guide](wiki/user/settings-guide.md#mindknobson)) |
| `mind.lab.gpu` | `false` | Let experiments use GPU | Let lab runs use the graphics card (off: CPU only). ([guide](wiki/user/settings-guide.md#mindlabgpu)) |
| `mind.lab.gpu_hours_per_night` | `2` | Graphics card hours nightly | The most graphics-card hours the lab uses in a night. ([guide](wiki/user/settings-guide.md#mindlabgpu_hours_per_night)) |
| `mind.lab.in_repo` | `false` | Keep protocol in project | Keep a project's lab protocol in its `.kurooto` folder (off: in Kurooto's own state). ([guide](wiki/user/settings-guide.md#mindlabin_repo)) |
| `mind.lab.max_per_night` | `40` | Most setups per night | The most configurations in one night's batch. ([guide](wiki/user/settings-guide.md#mindlabmax_per_night)) |
| `mind.lab.on` | `true` | Run experiments overnight | Overnight pre-registered experiments on the projects you list (Linux and macOS, in a sandbox). ([guide](wiki/user/settings-guide.md#mindlabon)) |
| `mind.lab.projects` | `[]` | Projects it may test | Folders (or repository projects' names) the lab may run experiments on. ([guide](wiki/user/settings-guide.md#mindlabprojects)) |
| `mind.lab.run_wall_s` | `1800` | Longest single run | Seconds one lab run may take before it's stopped. ([guide](wiki/user/settings-guide.md#mindlabrun_wall_s)) |
| `mind.lab.seed` | `0` | Random seed | A fixed seed for the sampled configurations; 0 draws a new sample each day. ([guide](wiki/user/settings-guide.md#mindlabseed)) |
| `mind.pest.on` | `true` | Learn which messages welcome | Learn for each kind of unprompted message whether it's welcome; send one only when it likely is. ([guide](wiki/user/settings-guide.md#mindpeston)) |
| `mind.plans.on` | `true` | Plan weeks ahead | Plans over weeks: which milestones are at risk, from simulated futures. A suggestion, never a push. ([guide](wiki/user/settings-guide.md#mindplanson)) |
| `mind.plans.rollouts` | `1000` | Simulated futures | How many simulated futures a plan runs. ([guide](wiki/user/settings-guide.md#mindplansrollouts)) |
| `mind.plans.weeks` | `6` | Weeks looked ahead | How far ahead (weeks) the simulated futures look. ([guide](wiki/user/settings-guide.md#mindplansweeks)) |
| `mind.play.minutes_per_night` | `20` | Play time per night | Minutes of play a night, on the charger only. ([guide](wiki/user/settings-guide.md#mindplayminutes_per_night)) |
| `mind.play.on` | `false` | Explore its own questions | A little nightly time to explore its own questions on your topics (off until you turn it on). ([guide](wiki/user/settings-guide.md#mindplayon)) |
| `mind.precedents.on` | `false` | Follow your judgement calls | Judgement calls between your values are asked once, then followed (off until you turn it on). ([guide](wiki/user/settings-guide.md#mindprecedentson)) |
| `mind.precedents.threshold` | `0.75` | How alike to follow | How alike two situations must be (0 to 1) for a precedent to be followed. ([guide](wiki/user/settings-guide.md#mindprecedentsthreshold)) |
| `mind.presence_forecast.busy_hint` | `true` | Show usual busy hours | An add-on's usual busy hours (times only) show as a hint on /mind and Start-by messages. ([guide](wiki/user/settings-guide.md#mindpresence_forecastbusy_hint)) |
| `mind.presence_forecast.on` | `true` | Forecast your free hours | Forecast, hour by hour for the next six hours, when you'll be at your desk and free; scored against what the senses then show. ([guide](wiki/user/settings-guide.md#mindpresence_forecaston)) |
| `mind.presence_forecast.plan` | `false` | Plan study into free hours | Start-by and the study push use the hours you're likeliest free first; no hour is taken away. ([guide](wiki/user/settings-guide.md#mindpresence_forecastplan)) |
| `mind.presence_forecast.prefer` | `true` | Move to free hours | Check-ins and calls Kurooto places by itself prefer an hour you're likely free. ([guide](wiki/user/settings-guide.md#mindpresence_forecastprefer)) |
| `mind.presence_forecast.reachable` | `true` | Consider your phone too | Check-ins and calls Kurooto places by itself go by whether you're reachable: at the desk or on your phone. ([guide](wiki/user/settings-guide.md#mindpresence_forecastreachable)) |
| `mind.presence_forecast.visitors` | `false` | Avoid usual busy hours | An add-on's usual busy hours also lower the forecast there a little (never a block). ([guide](wiki/user/settings-guide.md#mindpresence_forecastvisitors)) |
| `mind.presence_forecast.within_min` | `60` | Furthest a call moves | How far (minutes) a check-in or a call may move to a likelier hour. ([guide](wiki/user/settings-guide.md#mindpresence_forecastwithin_min)) |
| `mind.promises.answers` | `true` | Track promises in answers | Promises in its answers to you, its side of a call and what it says at the desk are tracked too, not only in messages it starts. ([guide](wiki/user/settings-guide.md#mindpromisesanswers)) |
| `mind.promises.on` | `true` | Track its own promises | Its own promises ("I'll check back at 6") are noticed, kept, or owned up to first. ([guide](wiki/user/settings-guide.md#mindpromiseson)) |
| `mind.read.asks_per_week` | `2` | Ask about heavy weeks | How many times a week, at most, it may ask whether the week felt heavier than usual. ([guide](wiki/user/settings-guide.md#mindreadasks_per_week)) |
| `mind.read.on` | `true` | Read how you're doing | Brain's read of how you're doing, from numbers about your days; in shadow mode it only watches. ([guide](wiki/user/settings-guide.md#mindreadon)) |
| `mind.read.skipped_classes` | `true` | Count skipped classes | The read counts the hours of classes you said you'd skip that day. ([guide](wiki/user/settings-guide.md#mindreadskipped_classes)) |
| `mind.read.snoozes` | `true` | Count alarm snoozes | The read counts how often you snoozed the wake-up alarm (Later on its call). ([guide](wiki/user/settings-guide.md#mindreadsnoozes)) |
| `mind.register.on` | `true` | Temperament sets message length | One temperament: its mood and arousal set how long its unprompted words are, its call openers and Voice's pace. ([guide](wiki/user/settings-guide.md#mindregisteron)) |
| `mind.register.templates` | `true` | Shorten ready-made messages | Its ready-made unprompted messages keep the register's 2, 3 or 4 sentences too, not only what the AI writes. ([guide](wiki/user/settings-guide.md#mindregistertemplates)) |
| `mind.senses.activity` | `false` | Watch your computer activity | The activity stream: the app in front, hashed window titles, saves and commits (never keystrokes, the screen or URLs). ([guide](wiki/user/settings-guide.md#mindsensesactivity)) |
| `mind.senses.intero` | `true` | Watch this computer's health | Its own machine's state every minute: temperatures, memory, battery, disk, AI limits. ([guide](wiki/user/settings-guide.md#mindsensesintero)) |
| `mind.senses.phone` | `"(computed)"` | Phone sensors | Each of your phone's sensors, off until you switch it on (here and in the phone app). ([guide](wiki/user/settings-guide.md#mindsensesphone)) |
| `mind.senses.places_to_addons` | `true` | Share places with add-ons | A fresh arrival at or leaving of a place you saved on the phone also reaches add-ons that ask for it. ([guide](wiki/user/settings-guide.md#mindsensesplaces_to_addons)) |
| `mind.senses.quiet_line` | `true` | Flag a silent sense | One health line when a sense that was working has given nothing for a day. ([guide](wiki/user/settings-guide.md#mindsensesquiet_line)) |
| `mind.senses.state` | `true` | Show sense health | Show beside each sense whether it's working, and its latest reading on this computer. ([guide](wiki/user/settings-guide.md#mindsensesstate)) |
| `mind.skills.from_demos` | `false` | Offer skills from habits | Also offer skills from what you do over and over (asked once). ([guide](wiki/user/settings-guide.md#mindskillsfrom_demos)) |
| `mind.skills.on` | `true` | Turn solved tasks into skills | Solved tasks become tested, reusable skills; each new one starts out asking first. ([guide](wiki/user/settings-guide.md#mindskillson)) |
| `mind.sleep.desk_after_min` | `15` | Sleep after you leave | With desk_holds: how many minutes after you leave the desk its sleep starts. ([guide](wiki/user/settings-guide.md#mindsleepdesk_after_min)) |
| `mind.sleep.desk_holds` | `true` | Stay awake while you're here | While you're at this computer, Kurooto doesn't fall asleep: its night starts after you leave. ([guide](wiki/user/settings-guide.md#mindsleepdesk_holds)) |
| `mind.sleep.follow_bedside` | `false` | Bedside mode starts night | Opening bedside mode on your phone starts Kurooto's night there; closing it is you being up. ([guide](wiki/user/settings-guide.md#mindsleepfollow_bedside)) |
| `mind.sleep.follow_desk` | `true` | Desk talk wakes it | Starting a talk at the desk wakes Kurooto, and you at the desk near the night's end is you being up. ([guide](wiki/user/settings-guide.md#mindsleepfollow_desk)) |
| `mind.sleep.follow_external` | `false` | Add-on says you're asleep | An add-on's reading that you're asleep (a dark, quiet room, you away) starts Kurooto's night there. ([guide](wiki/user/settings-guide.md#mindsleepfollow_external)) |
| `mind.sleep.follow_owner` | `true` | Follow your sleep | Its sleep follows yours: bedtime to the alarm, refined by your phone (screen off, dark, charging; first use). ([guide](wiki/user/settings-guide.md#mindsleepfollow_owner)) |
| `mind.sleep.on` | `true` | Sleep at night | Kurooto sleeps in your sleep window: nothing it starts by itself is sent or said aloud until morning. ([guide](wiki/user/settings-guide.md#mindsleepon)) |
| `mind.sleep.senses_off` | `true` | Camera and mic off asleep | Asleep, Kurooto's camera and microphone are off: Face presence pauses and Voice stops listening. ([guide](wiki/user/settings-guide.md#mindsleepsenses_off)) |
| `mind.sleep.wake_minutes` | `20` | Dozes off again after | Woken by its name or a message at night, it dozes off again after this many quiet minutes. ([guide](wiki/user/settings-guide.md#mindsleepwake_minutes)) |
| `mind.sleep.window` | `""` | Fixed sleep hours | Set Kurooto's sleep by hand, like 00:30-08:00 (empty: follow your night). ([guide](wiki/user/settings-guide.md#mindsleepwindow)) |
| `mind.status.on` | `true` | Publish one status feed | One status stream: focus, asleep, messages held, the one thing it's uneasy about, its own mood and arousal. ([guide](wiki/user/settings-guide.md#mindstatuson)) |
| `mind.stimulation.addons` | `true` | Add-on sensor readings | Let an add-on feed another device's sensors into its body (light, motion, battery, loudness...). ([guide](wiki/user/settings-guide.md#mindstimulationaddons)) |
| `mind.stimulation.jolt` | `true` | React to sudden changes | Something sudden (a pickup, something close, a loud room) is felt at once: a jolt, and a fresh look at its mind. ([guide](wiki/user/settings-guide.md#mindstimulationjolt)) |
| `mind.stimulation.on` | `true` | Feel senses as body | Its senses felt as a body (heat, load, touch), for its feelings and the dashboard. ([guide](wiki/user/settings-guide.md#mindstimulationon)) |
| `mind.story.on` | `true` | Keep a life story | One life story every part of Kurooto reads first: a fixed core, then its recent weeks. ([guide](wiki/user/settings-guide.md#mindstoryon)) |
| `mind.story.tokens` | `800` | Story summary length | The life story's summary is at most this many tokens (about 4 characters each). ([guide](wiki/user/settings-guide.md#mindstorytokens)) |
| `mind.study_push.frontier` | `false` | Prefer ready concepts | Between subjects it's equally uneasy about, the one with concepts you're ready for wins, and the line names one. ([guide](wiki/user/settings-guide.md#mindstudy_pushfrontier)) |
| `mind.study_push.horizon_days` | `7` | Deadlines looked at within | How far ahead a deadline can be for Brain to be uneasy about it. ([guide](wiki/user/settings-guide.md#mindstudy_pushhorizon_days)) |
| `mind.study_push.minutes` | `25` | Study stretch offered | How long a study stretch the morning line offers. ([guide](wiki/user/settings-guide.md#mindstudy_pushminutes)) |
| `mind.study_push.on` | `true` | Nudge the worrying subject | One morning line about the subject Brain is most uneasy about (due date, minutes logged, cards due), with Yes and Later. ([guide](wiki/user/settings-guide.md#mindstudy_pushon)) |
| `mind.study_push.start_timer` | `true` | Start timer with reminder | The reminder a Yes sets carries Start 25 min (Study mode's timer for that deadline), and Study mode opens on that subject. ([guide](wiki/user/settings-guide.md#mindstudy_pushstart_timer)) |
| `mind.study_push.when` | `"daily 07:55"` | Nudge time | When the morning line comes. ([guide](wiki/user/settings-guide.md#mindstudy_pushwhen)) |
| `mind.talk.met` | `true` | Count add-on room chats | An add-on's chat with someone in the room is a smaller reward for Brain (at most 0.05 a day, 6 meetings). ([guide](wiki/user/settings-guide.md#mindtalkmet)) |
| `mind.talk.on` | `true` | Talking counts as reward | Being talked to is a small reward for Brain (at most 0.2 a day; nothing for answers to its own pings). ([guide](wiki/user/settings-guide.md#mindtalkon)) |
| `mind.tom.attention` | `false` | Hold during deep work | Hold a message (at most 15 minutes) while you're deep in one project. ([guide](wiki/user/settings-guide.md#mindtomattention)) |
| `mind.tom.false_beliefs` | `true` | Correct outdated beliefs | When something you were told turns out wrong, tell you once, with the evidence. ([guide](wiki/user/settings-guide.md#mindtomfalse_beliefs)) |
| `mind.tom.from_chat` | `true` | Learn goals from chat | Goals, due dates and exam results you mention in your messages go into Brain's model of you. ([guide](wiki/user/settings-guide.md#mindtomfrom_chat)) |
| `mind.tom.on` | `true` | Model what you know | A model of what you know, believe, want and prefer, each row with its source (`/model`). ([guide](wiki/user/settings-guide.md#mindtomon)) |
| `mind.tone.calls` | `true` | Tag tone on calls | With tone on, what you say on a call is tagged too, by the model on this computer. ([guide](wiki/user/settings-guide.md#mindtonecalls)) |
| `mind.tone.on` | `false` | Tag your messages' tone | Tag each message you write with one word (calm, tired…), using the model on this computer only. ([guide](wiki/user/settings-guide.md#mindtoneon)) |
| `mind.tools.feelings` | `true` | AI can ask its feelings | Your AI, calls and desk Live can ask how Kurooto feels and why: its own feeling, what it's about, its plan and its top concerns. ([guide](wiki/user/settings-guide.md#mindtoolsfeelings)) |
| `mind.tools.on` | `true` | AI can read plans | Your AI and calls can read Brain's plan, when you're likely free (in words) and your precedents; "call me when I'm free" works. ([guide](wiki/user/settings-guide.md#mindtoolson)) |
| `mind.trust.from_asked_undo` | `false` | Undo lowers trust | An Undo of a change you asked for also lowers its trust in that kind of action. ([guide](wiki/user/settings-guide.md#mindtrustfrom_asked_undo)) |
| `mind.trust.from_wrong` | `false` | Wrong taps lower trust | A Wrong on what a request did counts as a complaint against that kind of action, so Kurooto asks first before doing it on its own. ([guide](wiki/user/settings-guide.md#mindtrustfrom_wrong)) |
| `mind.values.on` | `true` | Learn what helps | Brain learns which kinds of things help (values), never affecting a choice in the shadow days. ([guide](wiki/user/settings-guide.md#mindvalueson)) |
| `mind.values.shadow_days` | `21` | Watch-only days for values | Days learned values are only counted, never used for a choice. ([guide](wiki/user/settings-guide.md#mindvaluesshadow_days)) |
| `mind.why.console_link` | `true` | Link reasons to console | Why? ends with a link that opens that message's decision in the Brain console. ([guide](wiki/user/settings-guide.md#mindwhyconsole_link)) |
| `mind.why.on` | `true` | Why button on messages | "Why this?" under a message Kurooto started says what Brain's gate and door did with it, what it expected, and how many it has sent today. ([guide](wiki/user/settings-guide.md#mindwhyon)) |
| `mind.why.to_ai` | `true` | Give AI the reasons | A message that asks why also gives your AI the plain reasons for Kurooto's own last few messages. ([guide](wiki/user/settings-guide.md#mindwhyto_ai)) |
| `mind.workspace.arbiter` | `true` | One door for messages | One door for everything Kurooto says by itself: each message bids, and only winners are sent. ([guide](wiki/user/settings-guide.md#mindworkspacearbiter)) |
| `mind.workspace.break_after_min` | `25` | Long stretch before break | Minutes in one window before switching to another counts as a natural break. ([guide](wiki/user/settings-guide.md#mindworkspacebreak_after_min)) |
| `mind.workspace.breaks` | `true` | Wait for natural breaks | A winner that isn't urgent waits for a natural break: a window switch after a long stretch, a phone pickup, a session ending. ([guide](wiki/user/settings-guide.md#mindworkspacebreaks)) |
| `mind.workspace.capacity` | `3` | Things on its mind | How many things can be on Brain's mind at once (1 to 3). ([guide](wiki/user/settings-guide.md#mindworkspacecapacity)) |
| `mind.workspace.cycle_s` | `30` | Gap between thinking rounds | The least gap in seconds between two cycles (events poke it sooner). ([guide](wiki/user/settings-guide.md#mindworkspacecycle_s)) |
| `mind.workspace.deep_hold` | `true` | Respect deep focus | While an add-on says you're deep in one thing, a winner waits even at a break (never past max_hold_min). ([guide](wiki/user/settings-guide.md#mindworkspacedeep_hold)) |
| `mind.workspace.fold_h` | `6` | Give up and bundle after | Hours a message may keep losing at the door before it goes into the evening bundle instead. ([guide](wiki/user/settings-guide.md#mindworkspacefold_h)) |
| `mind.workspace.item_fatigue` | `false` | Repeat reminders tire too | Deadline, class and quiz reminders also tire at the door, and need their item to be on Brain's mind, like its promises. ([guide](wiki/user/settings-guide.md#mindworkspaceitem_fatigue)) |
| `mind.workspace.max_hold_min` | `90` | Longest wait for break | The longest a winner waits for a break, in minutes (unless Kurooto is asleep). ([guide](wiki/user/settings-guide.md#mindworkspacemax_hold_min)) |
| `mind.workspace.on` | `true` | Compete before speaking | A small "now" stage that parts compete to enter; only what wins may start a message or act on its own. ([guide](wiki/user/settings-guide.md#mindworkspaceon)) |
| `mind.yield.on` | `true` | Wait when you're busy | The Brain's heavy work waits while your jobs use the graphics card, during a call, on battery or when hot. ([guide](wiki/user/settings-guide.md#mindyieldon)) |
| `mind.yield.prefer_sleep` | `true` | Heavy work while asleep | The Brain's nightly work also waits for Kurooto to be asleep (until that night's window ends). ([guide](wiki/user/settings-guide.md#mindyieldprefer_sleep)) |

### `modules`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `modules.enabled` | `[]` | Features turned on | The features that are on. The Features page changes it. ([guide](wiki/user/settings-guide.md#modulesenabled)) |

### `notes`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `notes.layout` | `"kurooto"` | Notes folder layout | How your notes folder is laid out: Kurooto's folders, or a Zettelkasten. ([guide](wiki/user/settings-guide.md#noteslayout)) |
| `notes.links` | `"wiki"` | Link style | How Kurooto links notes: `[[wikilinks]]` or Markdown links. ([guide](wiki/user/settings-guide.md#noteslinks)) |
| `notes.open_with` | `""` | Program to open notes | The program that opens a note from the dashboard; empty uses the system's. ([guide](wiki/user/settings-guide.md#notesopen_with)) |
| `notes.paths` | `{}` | Your own note places | Your own place for a kind of note, over the layout's. ([guide](wiki/user/settings-guide.md#notespaths)) |

### `notes_sync`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `notes_sync.after_jobs` | `2` | Upload after AI writes | Minutes after an AI request finishes that the notes it wrote go up; 0 waits for the timer. ([guide](wiki/user/settings-guide.md#notes_syncafter_jobs)) |
| `notes_sync.api` | `"https://api.github.com"` | Git host address | The Git host's API address. Leave it alone. ([guide](wiki/user/settings-guide.md#notes_syncapi)) |
| `notes_sync.branch` | `"main"` | Sync branch | The branch your notes sync to (filled in from the repository). ([guide](wiki/user/settings-guide.md#notes_syncbranch)) |
| `notes_sync.every` | `"every 10m"` | Sync interval | How often your notes sync. ([guide](wiki/user/settings-guide.md#notes_syncevery)) |
| `notes_sync.on_conflict` | `"keep both"` | When both sides changed | When a note changed in two places at once: keep both versions, or stop and wait for you. ([guide](wiki/user/settings-guide.md#notes_syncon_conflict)) |
| `notes_sync.remote` | `""` | Local test repository | For tests only: a local repository instead of GitHub. ([guide](wiki/user/settings-guide.md#notes_syncremote)) |
| `notes_sync.repo` | `""` | GitHub notes repository | The private GitHub repository your notes sync to. ([guide](wiki/user/settings-guide.md#notes_syncrepo)) |
| `notes_sync.share_with_calls` | `true` | Calls can read notes | Let your call line read notes from your repository during a call while this computer is off. ([guide](wiki/user/settings-guide.md#notes_syncshare_with_calls)) |

### `notify`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `notify.app_chat` | `false` | Show messages in app chat | With Telegram on, Kurooto's own messages also show in the phone app's chat. ([guide](wiki/user/settings-guide.md#notifyapp_chat)) |
| `notify.app_kinds` | `["call", "question", "approval"]` | What the phone app gets | Which kinds of message also reach your phone app. ([guide](wiki/user/settings-guide.md#notifyapp_kinds)) |
| `notify.calm.bundle_one` | `false` | Bundle as one message | Send the evening bundle as one long message instead of one by one. ([guide](wiki/user/settings-guide.md#notifycalmbundle_one)) |
| `notify.calm.calls` | `null` | Unprompted calls a day | A limit on the calls a day that come by themselves; empty (the default): no limit. ([guide](wiki/user/settings-guide.md#notifycalmcalls)) |
| `notify.calm.decline_settles` | `true` | Drop declined calls until tomorrow | A call of Kurooto's own that you decline doesn't ring again about the same thing until the next day. ([guide](wiki/user/settings-guide.md#notifycalmdecline_settles)) |
| `notify.calm.evening` | `[]` | Kinds saved for evening | Kinds of message that always wait for the evening bundle. ([guide](wiki/user/settings-guide.md#notifycalmevening)) |
| `notify.calm.evening_at` | `"20:00"` | Evening bundle time | When the evening bundle comes with everything that waited today. ([guide](wiki/user/settings-guide.md#notifycalmevening_at)) |
| `notify.calm.fewer` | `{}` | Daily limit per kind | Kinds of message limited to a number a day; more wait for the evening. ([guide](wiki/user/settings-guide.md#notifycalmfewer)) |
| `notify.calm.habituate` | `{}` | Quiet unanswered kinds | After this many of a kind go unanswered in a row, they wait for the evening until you answer one. ([guide](wiki/user/settings-guide.md#notifycalmhabituate)) |
| `notify.calm.lighter_after` | `true` | Lighter day after heavy one | After an exam or a heavy day, the next day's limit is halved. ([guide](wiki/user/settings-guide.md#notifycalmlighter_after)) |
| `notify.calm.messages` | `6` | Unprompted messages a day | How many messages a day may come by themselves; the rest wait for the evening bundle. ([guide](wiki/user/settings-guide.md#notifycalmmessages)) |
| `notify.calm.monthly` | `true` | Monthly check on ignored questions | Once a month, it names a kind of question you hardly ever answer and offers to turn it off. ([guide](wiki/user/settings-guide.md#notifycalmmonthly)) |
| `notify.calm.night_bedside` | `false` | Wait while bedside is open | With bedside mode open on your phone at the evening bundle's time, the bundle waits until it closes. ([guide](wiki/user/settings-guide.md#notifycalmnight_bedside)) |
| `notify.calm.on` | `true` | Explain and limit messages | Calm: each message Kurooto sends by itself says why, has Why? and Less of this, and there's a daily limit. ([guide](wiki/user/settings-guide.md#notifycalmon)) |
| `notify.calm.recheck` | `"rewrite"` | Update messages that waited | A message that waited says what changed meanwhile when it goes out ("done 14:10", "class skipped"). ([guide](wiki/user/settings-guide.md#notifycalmrecheck)) |
| `notify.calm.stopped` | `[]` | Kinds you stopped | Kinds of message you stopped with Less of this → Stop. ([guide](wiki/user/settings-guide.md#notifycalmstopped)) |
| `notify.calm.talk` | `true` | Tune messages by talking | Tune these messages in plain words: "why did you send that?", "less of this", "send me what's waiting". ([guide](wiki/user/settings-guide.md#notifycalmtalk)) |
| `notify.calm.voice_stops` | `true` | Learn from saying stop | "Stop" said over something Kurooto said aloud by itself is noted; after a few, it offers to stop that kind. ([guide](wiki/user/settings-guide.md#notifycalmvoice_stops)) |
| `notify.calm.windows` | `{}` | Hours per kind | Hours a kind of message may come in; outside them it waits for the evening bundle. ([guide](wiki/user/settings-guide.md#notifycalmwindows)) |
| `notify.desk_first` | `false` | Pop up everything at desk | While you're at the desk, every message also pops up on the desktop, not only `notify.desktop_kinds`. ([guide](wiki/user/settings-guide.md#notifydesk_first)) |
| `notify.desk_silent_phone` | `false` | Silent Telegram at your desk | While you're at the desk, Telegram's copy comes without a sound (urgent ones, calls and approvals still ring). ([guide](wiki/user/settings-guide.md#notifydesk_silent_phone)) |
| `notify.desktop` | `true` | Pop-up notifications | Pop-up notifications on this computer. ([guide](wiki/user/settings-guide.md#notifydesktop)) |
| `notify.desktop_kinds` | `["call", "question", "approval", "deadline", "update"]` | What pops up | Which kinds of message pop up on this computer. ([guide](wiki/user/settings-guide.md#notifydesktop_kinds)) |
| `notify.desktop_retract` | `true` | Close answered pop-ups | A desktop pop-up for a question closes once you've answered it anywhere, and one held while you were away doesn't show. ([guide](wiki/user/settings-guide.md#notifydesktop_retract)) |
| `notify.follow_me` | `false` | Send to phone when away | Follow me: while Face presence says you've stepped away, messages that pop up on the desktop also go to the phone app. ([guide](wiki/user/settings-guide.md#notifyfollow_me)) |
| `notify.guests_hold` | `false` | Hide text when others present | With someone else at the desk, the desktop pop-up only says "A message from Kurooto". ([guide](wiki/user/settings-guide.md#notifyguests_hold)) |
| `notify.markdown` | `true` | Format its messages | Kurooto's own messages in the chat are formatted: headings, labels and times in bold, lists, commands as code. ([guide](wiki/user/settings-guide.md#notifymarkdown)) |
| `notify.presence.after_min` | `10` | Only after being away | How long Kurooto must be away before going offline or coming back is worth a message. ([guide](wiki/user/settings-guide.md#notifypresenceafter_min)) |
| `notify.presence.channels` | `["telegram"]` | Send these to | Where the offline and back-online messages go. ([guide](wiki/user/settings-guide.md#notifypresencechannels)) |
| `notify.presence.line` | `true` | Call line says when offline | While this computer can't speak (asleep, crashed, offline), your call line tells you so. ([guide](wiki/user/settings-guide.md#notifypresenceline)) |
| `notify.presence.line_telegram` | `null` | Call line may use Telegram | Whether your call line may keep your bot's token, so it can tell you on Telegram while the computer is away. ([guide](wiki/user/settings-guide.md#notifypresenceline_telegram)) |
| `notify.presence.on` | `true` | Say when it goes offline | Tell you when Kurooto goes offline, and again when it's back with what it caught up on. ([guide](wiki/user/settings-guide.md#notifypresenceon)) |
| `notify.respect_phone_dnd` | `false` | Follow phone's Do Not Disturb | While your phone is on Do Not Disturb, what isn't urgent waits (as during focus) and calls Kurooto places by itself wait too. ([guide](wiki/user/settings-guide.md#notifyrespect_phone_dnd)) |

### `notinterested`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `notinterested.filter.frontier` | `false` | Brain's frontier cards | The Brain's frontier cards about a topic you skip are made last, and such text counts half on your frontier. ([guide](wiki/user/settings-guide.md#notinterestedfilterfrontier)) |
| `notinterested.filter.integrate` | `false` | Concept graph reading | The concept graph reads class material about a topic you skip after the rest. ([guide](wiki/user/settings-guide.md#notinterestedfilterintegrate)) |
| `notinterested.filter.quiz_links` | `false` | Link cards | Link cards about a topic you skip come after the others, tagged. ([guide](wiki/user/settings-guide.md#notinterestedfilterquiz_links)) |
| `notinterested.filter.research` | `false` | New paper digests | New-paper digests put papers about a topic you skip last, tagged. ([guide](wiki/user/settings-guide.md#notinterestedfilterresearch)) |
| `notinterested.filter.retro` | `false` | Nightly look back | The nightly look back offers ideas about a topic you skip last, tagged. ([guide](wiki/user/settings-guide.md#notinterestedfilterretro)) |
| `notinterested.tell_ai` | `true` | Tell AI skipped topics | Every AI request, call and desk talk is told your not-interested topics, so it doesn't bring them up. ([guide](wiki/user/settings-guide.md#notinterestedtell_ai)) |

### `overlay`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `overlay.code` | `true` | Run add-on code | Also run the Python add-ons in its modules/ folder (off: only skills, prompts and settings). ([guide](wiki/user/settings-guide.md#overlaycode)) |
| `overlay.path` | `""` | Your add-ons folder | The full path of your add-ons folder. ([guide](wiki/user/settings-guide.md#overlaypath)) |

### `persona`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `persona.avoid` | `""` | Things to leave out | Things answers should never have, such as emojis or motivational lines. ([guide](wiki/user/settings-guide.md#personaavoid)) |
| `persona.boundaries` | `true` | Leave big decisions to you | Health, relationship and money decisions stay yours: Kurooto names who to ask instead. ([guide](wiki/user/settings-guide.md#personaboundaries)) |
| `persona.call_me` | `""` | What it calls you | What the AI calls you: a nickname, your first name, or nothing. ([guide](wiki/user/settings-guide.md#personacall_me)) |
| `persona.length` | `""` | Length of answers | How long answers should be, in your own words. ([guide](wiki/user/settings-guide.md#personalength)) |
| `persona.register` | `true` | Match your message length | A short message gets a short answer, a voice note a spoken-style one. ([guide](wiki/user/settings-guide.md#personaregister)) |
| `persona.templates` | `true` | Use persona in ready-made lines | Rule-made words (the desk greeting, "Good morning" after "I'm awake", check-in messages) use your persona card's name and avoid line. ([guide](wiki/user/settings-guide.md#personatemplates)) |
| `persona.tone` | `""` | Tone of answers | The tone you want answers in, in your own words. ([guide](wiki/user/settings-guide.md#personatone)) |

### `phone`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `phone.bedside.signal` | `true` | Tell computer about bedside | Your phone tells this computer when bedside mode opens or closes (a flag, no sensor). ([guide](wiki/user/settings-guide.md#phonebedsidesignal)) |

### `power`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `power.on_battery` | `"saver"` | While on battery | What Kurooto does on battery: put off heavy work, carry on as usual, or pause. ([guide](wiki/user/settings-guide.md#poweron_battery)) |

### `presence`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `presence.owner_here.dashboard` | `true` | Using the dashboard | Using the dashboard (buttons, Ctrl+K, journal, capture, Study mode) counts as you at the desk. ([guide](wiki/user/settings-guide.md#presenceowner_heredashboard)) |
| `presence.owner_here.face` | `true` | Your face seen | Face presence seeing your face counts as you being here (Brain's sense of your day, the forecast). ([guide](wiki/user/settings-guide.md#presenceowner_hereface)) |
| `presence.owner_here.phone` | `true` | Using the phone app | Using the phone app (chat, buttons, answers, Today) counts as you being around, not at the desk. ([guide](wiki/user/settings-guide.md#presenceowner_herephone)) |
| `presence.owner_here.voice` | `true` | Your voice heard | Voice ID calling a voice yours, even talk not to Kurooto, counts as you at the desk. ([guide](wiki/user/settings-guide.md#presenceowner_herevoice)) |

### `privacy`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `privacy.allow_hosts` | `[]` | Extra allowed hosts | More hosts Kurooto may reach, besides its list and the addresses you set up yourself. ([guide](wiki/user/settings-guide.md#privacyallow_hosts)) |
| `privacy.egress` | `"record"` | Internet request check | Count every request Kurooto makes on the internet, also refuse hosts not on the list, or neither. ([guide](wiki/user/settings-guide.md#privacyegress)) |
| `privacy.gist_days` | `0` | Delete summaries after | Gists are deleted after this many days; 0 keeps them until you `/forget all`. ([guide](wiki/user/settings-guide.md#privacygist_days)) |
| `privacy.gist_model` | `false` | Richer call summaries | A model on this computer adds a sentence to a call's gist. ([guide](wiki/user/settings-guide.md#privacygist_model)) |
| `privacy.keep_days` | `0` | Delete records after | Transcripts, AI requests and answers, chats and logs are deleted after this many days; 0 keeps them. ([guide](wiki/user/settings-guide.md#privacykeep_days)) |
| `privacy.keep_gist` | `true` | Keep one-line summaries | As a conversation's words fade, it settles into one line of what it decided (`/gists`). ([guide](wiki/user/settings-guide.md#privacykeep_gist)) |

### `profile`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `profile.after_changes` | `10` | Save after changes | Minutes after you change a setting (or turn a feature on or off) that the profile is saved. ([guide](wiki/user/settings-guide.md#profileafter_changes)) |
| `profile.branch` | `"(computed)"` | Branch holding your profile | The branch your saved profile lives on (set by Kurooto). ([guide](wiki/user/settings-guide.md#profilebranch)) |
| `profile.remote` | `""` | Local test repository | For tests only: a local repository instead of GitHub. ([guide](wiki/user/settings-guide.md#profileremote)) |
| `profile.repo` | `""` | Profile sync repository | Your private GitHub repository for Profile sync; empty uses the one Notes sync uses. ([guide](wiki/user/settings-guide.md#profilerepo)) |
| `profile.when` | `"daily 04:40"` | Profile save time | When your profile is saved each day. ([guide](wiki/user/settings-guide.md#profilewhen)) |

### `projects`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `projects.chat.on` | `true` | Project instructions and memory | A project's chats get its own instructions, files and memory (/project new, /project use, the Projects page). ([guide](wiki/user/settings-guide.md#projectschaton)) |
| `projects.check_timeout_s` | `300` | Stop checks after | Seconds a project check may run before it's stopped. ([guide](wiki/user/settings-guide.md#projectscheck_timeout_s)) |
| `projects.checks` | `{}` | Project check commands | A command that checks a project (its tests, a LaTeX build), run after the AI's changes. ([guide](wiki/user/settings-guide.md#projectschecks)) |
| `projects.effort` | `"high"` | Effort for project work | How hard your AI thinks about project work. ([guide](wiki/user/settings-guide.md#projectseffort)) |
| `projects.files_to_notes` | `"text"` | Where project text goes | Where a project's text files go: your notes (small ones), or only the files folder. ([guide](wiki/user/settings-guide.md#projectsfiles_to_notes)) |
| `projects.folders` | `{}` | More project folders | More project folders of yours, by name. ([guide](wiki/user/settings-guide.md#projectsfolders)) |
| `projects.help` | `[]` | Projects AI may help | The projects your AI may help with (none until you say so). ([guide](wiki/user/settings-guide.md#projectshelp)) |
| `projects.inline_chars` | `24000` | Files sent in full | A project's files go into each request in full while they fit this many characters; the rest is listed. ([guide](wiki/user/settings-guide.md#projectsinline_chars)) |
| `projects.instructions_chars` | `6000` | Instructions sent per request | At most this many characters of a project's instructions go with each request. ([guide](wiki/user/settings-guide.md#projectsinstructions_chars)) |
| `projects.memory.budget_chars` | `2000` | Memory sent per request | At most this many characters of a project's memory go with each request. ([guide](wiki/user/settings-guide.md#projectsmemorybudget_chars)) |
| `projects.memory.on` | `true` | Keep project memory | Projects keep their own memory lines (what the AI kept for them, or you added). ([guide](wiki/user/settings-guide.md#projectsmemoryon)) |
| `projects.memory.suggest` | `true` | Suggest lines to keep | A project chat quiet for 30 minutes: one short request picks lines worth keeping, kept at once with Undo. ([guide](wiki/user/settings-guide.md#projectsmemorysuggest)) |
| `projects.notes_file_kb` | `512` | Largest text into notes | A text file bigger than this many KB stays in the files folder, not your notes. ([guide](wiki/user/settings-guide.md#projectsnotes_file_kb)) |
| `projects.search.embed` | `true` | Search by meaning | search_project also finds by meaning, with Ollama's nomic-embed-text on this computer, when it's there. ([guide](wiki/user/settings-guide.md#projectssearchembed)) |
| `projects.voice` | `true` | Projects on calls | Projects on calls and at the desk: "work in my thesis project" gives the call its instructions and memory. ([guide](wiki/user/settings-guide.md#projectsvoice)) |

### `proposals`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `proposals.inline_lines` | `30` | Show changes inside message | A change up to this many lines is shown inside the message; a bigger one comes as a file. ([guide](wiki/user/settings-guide.md#proposalsinline_lines)) |
| `proposals.keep_days` | `7` | Keep proposals for | Days an unanswered proposal is kept, with its scratch folder. ([guide](wiki/user/settings-guide.md#proposalskeep_days)) |
| `proposals.max_files` | `60` | Most files per proposal | A change touching more files than this isn't proposed. ([guide](wiki/user/settings-guide.md#proposalsmax_files)) |
| `proposals.max_kb` | `400` | Largest proposed change | A bigger change than this (KB) isn't proposed: ask for a smaller part. ([guide](wiki/user/settings-guide.md#proposalsmax_kb)) |
| `proposals.morning` | `"daily 07:30"` | Morning proposals time | When the night's proposals are told, if Dreaming is off (else in Dreaming's message). ([guide](wiki/user/settings-guide.md#proposalsmorning)) |
| `proposals.notes_edits` | `true` | Propose changes to notes | A change to text already in your notes comes as a proposal (Apply / Change / Discard). ([guide](wiki/user/settings-guide.md#proposalsnotes_edits)) |
| `proposals.pull_requests` | `true` | Offer pull requests | A proposal for a git repository gets Pull request: a new branch, pushed, and a pull request opened with gh. ([guide](wiki/user/settings-guide.md#proposalspull_requests)) |

### `quests`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `quests.days` | `7` | Quests run for | How many days the first-week quests run. ([guide](wiki/user/settings-guide.md#questsdays)) |
| `quests.when` | `"daily 18:00"` | Daily quest time | When the day's first-week quest comes. ([guide](wiki/user/settings-guide.md#questswhen)) |

### `quiz`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `quiz.by_call` | `false` | Quizzes as calls | /quiz, "quiz me" and quiz check-ins ring you instead of coming as text. ([guide](wiki/user/settings-guide.md#quizby_call)) |
| `quiz.call_frontier` | `false` | Ready concepts first on calls | On a call, the due questions on concepts you're ready for (Brain's frontier, or partly known) come first. ([guide](wiki/user/settings-guide.md#quizcall_frontier)) |
| `quiz.call_min` | `10` | Quiz call length | Minutes a quiz call is meant to take. ([guide](wiki/user/settings-guide.md#quizcall_min)) |
| `quiz.exam_daily` | `""` | Daily exam practice time | In exam mode, a practice check-in every day at this time; empty: never. ([guide](wiki/user/settings-guide.md#quizexam_daily)) |
| `quiz.exam_per_session` | `6` | Questions per exam quiz | Questions in one quiz while exam mode is on. ([guide](wiki/user/settings-guide.md#quizexam_per_session)) |
| `quiz.learning_now` | `true` | Add one current concept card | A quiz session ends with one extra card on a concept you're learning now (marked by another feature). ([guide](wiki/user/settings-guide.md#quizlearning_now)) |
| `quiz.links` | `false` | Send link recall cards | Recall cards from the links in your concept graph come by themselves. ([guide](wiki/user/settings-guide.md#quizlinks)) |
| `quiz.links_at` | `"daily 11:00,16:00,20:00"` | Link card times | When a link card may come (never during a class, focus time or the night). ([guide](wiki/user/settings-guide.md#quizlinks_at)) |
| `quiz.links_check` | `false` | Check link card answers | A model on this computer says how close your answer to a link card came. ([guide](wiki/user/settings-guide.md#quizlinks_check)) |
| `quiz.links_frontier` | `false` | Ready concepts' cards first | Of the link cards due the same day, those on concepts you're ready for (Brain's frontier) come first. ([guide](wiki/user/settings-guide.md#quizlinks_frontier)) |
| `quiz.links_per_day` | `3` | Most link cards daily | The most link cards in a day (at most 5). ([guide](wiki/user/settings-guide.md#quizlinks_per_day)) |
| `quiz.offer_at` | `"19:00"` | Offer practice from | The evening before a quiz or exam, practice is offered from this time; empty: never. ([guide](wiki/user/settings-guide.md#quizoffer_at)) |
| `quiz.per_session` | `3` | Questions per quiz | Questions in one quiz. ([guide](wiki/user/settings-guide.md#quizper_session)) |
| `quiz.to_doubts` | `true` | Missed questions become doubts | After a call, the quiz questions you missed on it (graded below 3) are offered as doubts, in one message. ([guide](wiki/user/settings-guide.md#quizto_doubts)) |

### `quota`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `quota.background_pct` | `70` | Share for background work | The share of an AI's daily limit background work may use before it waits for the reset. ([guide](wiki/user/settings-guide.md#quotabackground_pct)) |
| `quota.limits` | `{}` | Your own daily limits | Your own daily limits per AI, which win over the ones Kurooto learned. ([guide](wiki/user/settings-guide.md#quotalimits)) |
| `quota.local` | `"quick"` | Work for local model | What a model on this computer takes over to spare the free limit. ([guide](wiki/user/settings-guide.md#quotalocal)) |
| `quota.on` | `true` | Save some free limit | Keep part of each AI's free limit for what you're waiting on, so background work never uses it all. ([guide](wiki/user/settings-guide.md#quotaon)) |
| `quota.soft` | `"learned"` | Which limits only warn | Whether a limit Kurooto only measured makes background work wait, or is just shown. ([guide](wiki/user/settings-guide.md#quotasoft)) |

### `remember`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `remember.offer_settings` | `true` | Offer matching settings | A line you ask it to remember with a time rule ("I hate calls before 8") offers the setting that does it, with Set it / No. ([guide](wiki/user/settings-guide.md#rememberoffer_settings)) |
| `remember.recheck_days` | `90` | Ask if still true | A kept line that hasn't come up in this many days gets one "Still true?"; 0: never. ([guide](wiki/user/settings-guide.md#rememberrecheck_days)) |

### `reminders`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `reminders.addon_buttons` | `true` | Add-on buttons on reminders | Let an add-on put its own buttons under a reminder as it fires (for example Order on Zepto under "buy milk"). ([guide](wiki/user/settings-guide.md#remindersaddon_buttons)) |
| `reminders.place_names` | `false` | Share your place names | The phone app shares the names of the places you saved, so "the lib" finds "Library". ([guide](wiki/user/settings-guide.md#remindersplace_names)) |
| `reminders.places` | `false` | Location reminders | Location reminders: "remind me when I reach the library to …". ([guide](wiki/user/settings-guide.md#remindersplaces)) |
| `reminders.repeat` | `true` | Repeating reminders | Repeating reminders: "remind me every day at 22:15 to …", "on weekdays", "every Monday and Thursday", with "until <date>". ([guide](wiki/user/settings-guide.md#remindersrepeat)) |
| `reminders.wait_for_break` | `false` | Hold reminders during focus | During a Study mode focus, your reminders wait for its break; a pause or reset brings them at once. ([guide](wiki/user/settings-guide.md#reminderswait_for_break)) |

### `repair`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `repair.on` | `true` | Ask when a request's unclear | When a short request could mean either of two things, ask which with both as buttons. ([guide](wiki/user/settings-guide.md#repairon)) |

### `reply_drafts`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `reply_drafts.ask_days` | `3` | Draft question stays open | Days the Send / Edit / Discard question on a draft stays open. ([guide](wiki/user/settings-guide.md#reply_draftsask_days)) |
| `reply_drafts.per_day` | `5` | Most reply drafts daily | The most reply drafts written in a day. ([guide](wiki/user/settings-guide.md#reply_draftsper_day)) |

### `repo_projects`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `repo_projects.github_extras` | `true` | Include GitHub details | With gh signed in: the repository's description, topics, open issues and milestones too. ([guide](wiki/user/settings-guide.md#repo_projectsgithub_extras)) |
| `repo_projects.max_mb` | `50` | Most repository files read | The most of a cloned repository's files that are checked out to be read, in MB (history isn't counted). ([guide](wiki/user/settings-guide.md#repo_projectsmax_mb)) |
| `repo_projects.on` | `true` | Projects from repositories | Set a project up from its repository: `/project add` and "set up my project from github.com/…". ([guide](wiki/user/settings-guide.md#repo_projectson)) |
| `repo_projects.refresh` | `true` | Nightly repository refresh | Each night, watched repositories are looked at again: README, docs, releases, milestones. ([guide](wiki/user/settings-guide.md#repo_projectsrefresh)) |
| `repo_projects.refresh_at` | `"daily 04:20"` | Refresh time | When the nightly repository refresh runs. ([guide](wiki/user/settings-guide.md#repo_projectsrefresh_at)) |

### `research`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `research.about` | `""` | What you work on | What you work on, in a sentence or two: the AI uses it to pick papers for you. ([guide](wiki/user/settings-guide.md#researchabout)) |
| `research.endpoints.arxiv` | `"https://export.arxiv.org/api/query"` | arXiv address | arXiv's API address. Leave it alone. ([guide](wiki/user/settings-guide.md#researchendpointsarxiv)) |
| `research.endpoints.biorxiv` | `"https://api.biorxiv.org/details"` | bioRxiv address | bioRxiv's API address. Leave it alone. ([guide](wiki/user/settings-guide.md#researchendpointsbiorxiv)) |
| `research.endpoints.pubmed` | `"https://eutils.ncbi.nlm.nih.gov/entrez/eutils"` | PubMed address | PubMed's API address. Leave it alone. ([guide](wiki/user/settings-guide.md#researchendpointspubmed)) |
| `research.feeds` | `[]` | Paper sources | Where papers come from: arXiv categories with keywords, RSS feeds, and more. ([guide](wiki/user/settings-guide.md#researchfeeds)) |
| `research.idle_days` | `4` | Ask about quiet projects | After this many days without commits, ask about a project; 0: never. ([guide](wiki/user/settings-guide.md#researchidle_days)) |
| `research.idle_when` | `"daily 18:00"` | Quiet project check time | When the quiet-project check runs. ([guide](wiki/user/settings-guide.md#researchidle_when)) |
| `research.log_when` | `"daily 23:30"` | Project log time | When the day's commits and runs are written into your project logs. ([guide](wiki/user/settings-guide.md#researchlog_when)) |
| `research.max_papers` | `8` | Most papers per digest | The most papers in one digest (1 to 30). ([guide](wiki/user/settings-guide.md#researchmax_papers)) |
| `research.papers` | `"weekly mon 08:00"` | Paper digest time | When the paper digest comes. ([guide](wiki/user/settings-guide.md#researchpapers)) |
| `research.projects` | `{}` | Project for each repository | Which project each repository belongs to (its notes go in research/<project>/). ([guide](wiki/user/settings-guide.md#researchprojects)) |
| `research.rank` | `true` | AI picks the papers | Your AI picks the papers and says why; off, the newest come as they are. ([guide](wiki/user/settings-guide.md#researchrank)) |
| `research.remind_by_call` | `true` | Remind by call tomorrow | "Remind me tomorrow" on a quiet-project question is a call at 18:00. ([guide](wiki/user/settings-guide.md#researchremind_by_call)) |
| `research.repo_runs` | `"runs"` | Runs folder name | The folder in each repository where your scripts keep their runs (its index.csv); empty: don't read. ([guide](wiki/user/settings-guide.md#researchrepo_runs)) |
| `research.repos` | `[]` | Your code repositories | Your code repositories on this computer, for project logs and quiet-project questions. ([guide](wiki/user/settings-guide.md#researchrepos)) |
| `research.save_note` | `false` | Save digests to notes | Keep each paper digest as a note in your inbox too. ([guide](wiki/user/settings-guide.md#researchsave_note)) |
| `research.topics` | `[]` | Old arXiv keywords | Old-style keywords searched across all of arXiv; `research.feeds` is the newer way. ([guide](wiki/user/settings-guide.md#researchtopics)) |
| `research.window_days` | `7` | Digest looks back | How far back each digest looks, in days. ([guide](wiki/user/settings-guide.md#researchwindow_days)) |
| `research.zotero` | `"auto"` | Zotero buttons | Put papers into Zotero with one tap: the app here, the web API with your key, or no Zotero buttons. ([guide](wiki/user/settings-guide.md#researchzotero)) |
| `research.zotero_links` | `true` | Link notes to Zotero | Notes that link a paper you put in Zotero get a link to its Zotero item. ([guide](wiki/user/settings-guide.md#researchzotero_links)) |

### `research_addon`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `research_addon.latex` | `true` | LaTeX build tracker | The LaTeX tracker: a nightly build of the documents you attach with `/latex add`. ([guide](wiki/user/settings-guide.md#research_addonlatex)) |
| `research_addon.latex_morning` | `"daily 08:00"` | Morning build report | When the morning line comes (only when a build broke or you wrote something). ([guide](wiki/user/settings-guide.md#research_addonlatex_morning)) |
| `research_addon.latex_repos` | `[]` | Attached LaTeX documents | The LaTeX documents you attached with `/latex add`. ([guide](wiki/user/settings-guide.md#research_addonlatex_repos)) |
| `research_addon.latex_timeout_min` | `15` | Stop builds after | Minutes a build may take before it's stopped and counted as an error. ([guide](wiki/user/settings-guide.md#research_addonlatex_timeout_min)) |
| `research_addon.latex_when` | `"daily 03:30"` | LaTeX build time | When your attached LaTeX documents are built each night. ([guide](wiki/user/settings-guide.md#research_addonlatex_when)) |
| `research_addon.members_off` | `[]` | Research parts switched off | Parts of the Research add-on you switched off on its card (they stay off when it's turned on). ([guide](wiki/user/settings-guide.md#research_addonmembers_off)) |
| `research_addon.run_compare` | `true` | Compare experiment runs | Run compare: `/runs` and `kurooto runlog diff A B` (part of the Research add-on). ([guide](wiki/user/settings-guide.md#research_addonrun_compare)) |

### `reserve`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `reserve.today` | `true` | Today file for AI | Keep today.md in the reserve folder: today's alarm, classes, what's due today and tomorrow and events, for every AI request to read. ([guide](wiki/user/settings-guide.md#reservetoday)) |

### `retro`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `retro.case_text` | `true` | Read Wrong-marked requests | The nightly look back also reads the requests you marked Wrong (what you wrote, what Kurooto did, your note). ([guide](wiki/user/settings-guide.md#retrocase_text)) |
| `retro.fixes` | `true` | Fix obvious data problems | Make data fixes it's sure of (two copies of one deadline become one), with Undo. ([guide](wiki/user/settings-guide.md#retrofixes)) |
| `retro.journal` | `true` | Read today's journal | The look back reads today's journal note. ([guide](wiki/user/settings-guide.md#retrojournal)) |
| `retro.max_proposals` | `3` | Most changes proposed | The most changes one look back proposes. ([guide](wiki/user/settings-guide.md#retromax_proposals)) |
| `retro.no_days` | `30` | Remember a No for | How long a No keeps an idea away, in days. ([guide](wiki/user/settings-guide.md#retrono_days)) |
| `retro.observe_days` | `7` | Observe longer for | How long Observe longer (and `/observe` without a length) watches, in days. ([guide](wiki/user/settings-guide.md#retroobserve_days)) |
| `retro.routine_weeks` | `3` | Weeks before a routine | On how many different weeks something must happen before it's a routine. ([guide](wiki/user/settings-guide.md#retroroutine_weeks)) |
| `retro.routines` | `true` | Suggest routines | Propose a routine it sees in your records (the same thing at the same time, 3+ weeks). ([guide](wiki/user/settings-guide.md#retroroutines)) |
| `retro.transcripts` | `true` | Read call transcripts | The look back reads today's call transcripts. ([guide](wiki/user/settings-guide.md#retrotranscripts)) |
| `retro.when` | `"daily 23:50"` | Look-back time | When the nightly look back runs; `weekly sun 21:00` looks back over the whole week instead. ([guide](wiki/user/settings-guide.md#retrowhen)) |

### `ring`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `ring.ask_first` | `true` | Show the cost first | Show who sits and how many requests it takes, and wait for Go. ([guide](wiki/user/settings-guide.md#ringask_first)) |
| `ring.chair` | `"claude:opus@medium"` | The chair | The AI that reads the whole discussion and writes the result. ([guide](wiki/user/settings-guide.md#ringchair)) |
| `ring.knows_you` | `true` | The panel knows you | Give the panel your profile and memory. Off: only the question. ([guide](wiki/user/settings-guide.md#ringknows_you)) |
| `ring.page` | `true` | Ring mode on Arena page | Show Ring mode on the dashboard's Arena page (Alt+X), as it happens. ([guide](wiki/user/settings-guide.md#ringpage)) |
| `ring.rounds` | `3` | How many rounds | 2: ideas and answers. 3: their picks too. 4: a second round of answers before the picks. ([guide](wiki/user/settings-guide.md#ringrounds)) |
| `ring.seats` | `["claude:sonnet@medium", "agy@medium", "claude:opus@medium"]` | Who sits | Who sits on the panel, in order: Maker, Skeptic, Outsider, Reader, Researcher. ([guide](wiki/user/settings-guide.md#ringseats)) |

### `runall`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `runall.on` | `true` | Run all nightly jobs | `/run all` and `kurooto run all`: every nightly process that's on, now, one after another. ([guide](wiki/user/settings-guide.md#runallon)) |

### `selfbuild`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `selfbuild.add_itself` | `false` | Add its own by itself | Add a plugin it made for itself without your tap, when it needs nothing but its own sandbox: no internet, no programs, none of your files. ([guide](wiki/user/settings-guide.md#selfbuildadd_itself)) |
| `selfbuild.folder` | `""` | Folder for built plugins | Where the plugins you had built keep their code, one git repository each. Empty: Kurooto's own data folder. ([guide](wiki/user/settings-guide.md#selfbuildfolder)) |
| `selfbuild.github` | `true` | Keep them on GitHub | When you add a plugin that was built for you, also put its code in a repository on your GitHub. ([guide](wiki/user/settings-guide.md#selfbuildgithub)) |
| `selfbuild.repo_name` | `"kurooto-{name}"` | Repository name | What the repository of a plugin built here is called on your GitHub. ([guide](wiki/user/settings-guide.md#selfbuildrepo_name)) |
| `selfbuild.switch_off` | `true` | Switch off a failing one | Switch a plugin built here off when it fails three times within an hour, and offer to fix it. ([guide](wiki/user/settings-guide.md#selfbuildswitch_off)) |
| `selfbuild.wishes` | `true` | Make things for itself | What Kurooto wishes it could do, while it thinks on its own, may become a plugin it makes for itself. ([guide](wiki/user/settings-guide.md#selfbuildwishes)) |

### `skills`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `skills.auto_pack` | `"ask"` | Revision pack before exams | The evening before a quiz or exam, a revision pack: ask first, build it, or never. ([guide](wiki/user/settings-guide.md#skillsauto_pack)) |
| `skills.auto_pack_after` | `"16:00"` | Offer packs after | Revision packs aren't offered before this time of day (12 to 36 hours before the exam). ([guide](wiki/user/settings-guide.md#skillsauto_pack_after)) |

### `sorter`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `sorter.ai` | `true` | Ask AI when unsure | Ask your AI about a note the rules can't place; off, rules only. ([guide](wiki/user/settings-guide.md#sorterai)) |
| `sorter.at` | `"daily 03:30"` | Nightly sorting time | When the nightly sorting pass runs (`/sort now` runs one any time). ([guide](wiki/user/settings-guide.md#sorterat)) |
| `sorter.by_class` | `false` | Use class as hint | A note written in or just after a class gets that class's folder as a hint: in the AI's request, and the first Move button if it waits. ([guide](wiki/user/settings-guide.md#sorterby_class)) |
| `sorter.duplicates` | `true` | Ask about copied notes | A note in the scratch folder that copies one you have is asked about, not filed. ([guide](wiki/user/settings-guide.md#sorterduplicates)) |
| `sorter.folder` | `"inbox"` | Inbox folder | The scratch folder inside your notes: what lands here is sorted into place. ([guide](wiki/user/settings-guide.md#sorterfolder)) |
| `sorter.learn` | `true` | Learn from your moves | A note you move again after it was filed teaches the sorter where such notes go. ([guide](wiki/user/settings-guide.md#sorterlearn)) |
| `sorter.min_conf` | `0.75` | Confidence needed to move | How sure a guess must be (0 to 1) before a note is moved; below it, you get Move buttons. ([guide](wiki/user/settings-guide.md#sortermin_conf)) |
| `sorter.per_night` | `20` | Most notes moved daily | The most notes the sorter moves in one day. ([guide](wiki/user/settings-guide.md#sorterper_night)) |
| `sorter.read_files` | `false` | Turn documents into notes | Documents dropped in the scratch folder (PDF, Word, slides, text) become notes. ([guide](wiki/user/settings-guide.md#sorterread_files)) |
| `sorter.read_mb` | `25` | Biggest file read | The biggest file the sorter reads, in MB. ([guide](wiki/user/settings-guide.md#sorterread_mb)) |
| `sorter.recheck` | `true` | Weekly second look | Weekly: a note it moved that now clearly fits another folder moves once more (with Undo). ([guide](wiki/user/settings-guide.md#sorterrecheck)) |
| `sorter.settle_min` | `10` | Leave recent notes alone | A note touched in the last this-many minutes is left alone (you may still be writing it). ([guide](wiki/user/settings-guide.md#sortersettle_min)) |

### `sources`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `sources.budget` | `24000` | Most source text per answer | Characters of notes, books and class material in all, per answer. ([guide](wiki/user/settings-guide.md#sourcesbudget)) |
| `sources.cap.book` | `12000` | From books | The most characters from books in one answer. ([guide](wiki/user/settings-guide.md#sourcescapbook)) |
| `sources.cap.classroom` | `10000` | From class material | The most characters from class material in one answer. ([guide](wiki/user/settings-guide.md#sourcescapclassroom)) |
| `sources.cap.own` | `12000` | From your notes | The most characters from your own notes in one answer. ([guide](wiki/user/settings-guide.md#sourcescapown)) |
| `sources.mix` | `"(computed)"` | Weight of each source | How much each kind of source counts in answers: your notes, books, class material. ([guide](wiki/user/settings-guide.md#sourcesmix)) |
| `sources.prefer` | `[]` | Source priority order | An order of sources instead of the mix: the first counts most. ([guide](wiki/user/settings-guide.md#sourcesprefer)) |
| `sources.subjects` | `{}` | Different mix per subject | A different mix or order for one subject. ([guide](wiki/user/settings-guide.md#sourcessubjects)) |

### `space`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `space.backups_max_age_days` | `0` | Delete backups older than | Backup zips older than this (days) go; 0: no limit (`backups.keep` still applies). ([guide](wiki/user/settings-guide.md#spacebackups_max_age_days)) |
| `space.backups_max_gb` | `3.0` | Most space for backups | The most the backup zips may take in all (GB); 0: no limit. The newest is never removed. ([guide](wiki/user/settings-guide.md#spacebackups_max_gb)) |
| `space.cache_days` | `14` | Delete downloads older than | Downloads, made zips and cut-off downloads older than this (days) go. ([guide](wiki/user/settings-guide.md#spacecache_days)) |
| `space.jobs_days` | `60` | Forget finished requests after | Finished AI requests older than this (days) are forgotten. ([guide](wiki/user/settings-guide.md#spacejobs_days)) |
| `space.log_mb` | `20` | Trim logs above | A log file bigger than this (MB) is cut to its newest part. ([guide](wiki/user/settings-guide.md#spacelog_mb)) |
| `space.undo_days` | `30` | Keep graph undo copies | The concept graph's before-copies and unfinished work files older than this (days) go. ([guide](wiki/user/settings-guide.md#spaceundo_days)) |
| `space.when` | `"weekly sun 04:30"` | Cleanup time | When the Space keeper clears Kurooto's own leftovers by itself. ([guide](wiki/user/settings-guide.md#spacewhen)) |

### `startby`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `startby.ask_exams` | `true` | Ask about new exam subjects | The first time a subject has an exam, ask how long its exams take you to prepare for. ([guide](wiki/user/settings-guide.md#startbyask_exams)) |
| `startby.count_study` | `true` | Count study already done | "Time to start" says the study the tracker counted for it, with Count it to set the size to what's left. ([guide](wiki/user/settings-guide.md#startbycount_study)) |
| `startby.crunch_weeks` | `4` | Look ahead for crunch | Weeks the Sunday summary looks ahead for crunch weeks (more work due than free time); 0: none. ([guide](wiki/user/settings-guide.md#startbycrunch_weeks)) |
| `startby.exam_by_subject` | `{}` | Exam hours by subject | Hours to prepare for a subject's exams, where it differs from the usual. ([guide](wiki/user/settings-guide.md#startbyexam_by_subject)) |
| `startby.horizon_days` | `35` | Plan deadlines this far | Deadlines due this far ahead (in days) get a start-by date. ([guide](wiki/user/settings-guide.md#startbyhorizon_days)) |
| `startby.learn_from_model` | `false` | Plan around your usual subjects | A deadline's hours, and the study push's offered time, go first into the hours you usually work on its subject. ([guide](wiki/user/settings-guide.md#startbylearn_from_model)) |
| `startby.learn_share` | `false` | Offer a better share | Once a week, when your real pace says a different share of free time goes to deadlines, an offer to use it. ([guide](wiki/user/settings-guide.md#startbylearn_share)) |
| `startby.learn_window` | `true` | Learn your free hours | Once a week, move the window to when you're actually up, with one line and Undo. ([guide](wiki/user/settings-guide.md#startbylearn_window)) |
| `startby.learned_estimates` | `false` | Use learned time automatically | Use that learned time by itself in place of the guessed size (never a size you set). ([guide](wiki/user/settings-guide.md#startbylearned_estimates)) |
| `startby.learned_line` | `true` | Show how long it took | "Time to start" says how long the subject's last deadlines of the kind really took, with a button to use it. ([guide](wiki/user/settings-guide.md#startbylearned_line)) |
| `startby.min_gap_min` | `30` | Shortest usable gap | Gaps between classes and events shorter than this (minutes) don't count as free time. ([guide](wiki/user/settings-guide.md#startbymin_gap_min)) |
| `startby.miss_risk` | `true` | Show chance of missing | "Time to start" and the Sunday summary say Brain's chance of missing a deadline at your usual pace. ([guide](wiki/user/settings-guide.md#startbymiss_risk)) |
| `startby.negotiate` | `true` | Reshape slipping deadlines | A deadline that keeps slipping gets a reshaped plan once a day instead of the same reminder again. ([guide](wiki/user/settings-guide.md#startbynegotiate)) |
| `startby.share` | `40` | Free time for deadlines | The share of your free time (in %) that goes to deadlines; the rest is for everything else. ([guide](wiki/user/settings-guide.md#startbyshare)) |
| `startby.sizes.exam` | `10` | Exams | Hours to prepare for an exam, unless its subject has its own. ([guide](wiki/user/settings-guide.md#startbysizesexam)) |
| `startby.sizes.other` | `2` | Everything else | Hours any other deadline takes. ([guide](wiki/user/settings-guide.md#startbysizesother)) |
| `startby.sizes.problem_set` | `3` | Problem sets | Hours a problem set or homework takes. ([guide](wiki/user/settings-guide.md#startbysizesproblem_set)) |
| `startby.sizes.quiz` | `2` | Quizzes | Hours to prepare for a quiz. ([guide](wiki/user/settings-guide.md#startbysizesquiz)) |
| `startby.sizes.report` | `12` | Reports and projects | Hours a report, essay, project or presentation takes. ([guide](wiki/user/settings-guide.md#startbysizesreport)) |
| `startby.tell` | `true` | Say when to start | A message on a deadline's start-by day (only when that's two days or more before it's due). ([guide](wiki/user/settings-guide.md#startbytell)) |
| `startby.when` | `"daily 08:00"` | When start messages come | When the day's "Time to start" messages come (they wait out quiet hours). ([guide](wiki/user/settings-guide.md#startbywhen)) |
| `startby.window` | `"09:00-22:00"` | Free hours each day | The hours of each day that count as free time for planning deadlines. ([guide](wiki/user/settings-guide.md#startbywindow)) |

### `study`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `study.break_min` | `5` | Break length | Minutes of break the Study mode timer gives after each focus session. ([guide](wiki/user/settings-guide.md#studybreak_min)) |
| `study.daily_note` | `"23:45"` | Write study hours at | When the day's study hours go into your daily note; none: never. ([guide](wiki/user/settings-guide.md#studydaily_note)) |
| `study.edit` | `true` | Delete counted study time | Take counted study time out again: `/study delete`, "delete my study times" and edit in the Study pane. ([guide](wiki/user/settings-guide.md#studyedit)) |
| `study.face` | `false` | Camera helps count study | Face presence helps the tracker: "on paper?" when it sees you without typing, a pause offer when you step away in a focus. ([guide](wiki/user/settings-guide.md#studyface)) |
| `study.focus_min` | `25` | Focus length | Study mode's timer: minutes of focus (calls and messages wait, the time is logged). ([guide](wiki/user/settings-guide.md#studyfocus_min)) |
| `study.idle_min` | `5` | Stop counting after idle | Minutes without activity before study time stops counting. ([guide](wiki/user/settings-guide.md#studyidle_min)) |
| `study.keywords` | `{}` | Extra subject words | Extra words per subject that count a window for it. ([guide](wiki/user/settings-guide.md#studykeywords)) |
| `study.notes_workflow` | `true` | Notes from uploaded scans | "Study notes from my upload" as one request: read the scan, build a study pack, write, compile and file the PDF. ([guide](wiki/user/settings-guide.md#studynotes_workflow)) |
| `study.places` | `false` | Offer study at places | Arriving at a place you saved in the phone app offers a study session there; leaving ends one that offer started. ([guide](wiki/user/settings-guide.md#studyplaces)) |
| `study.places_labels` | `[]` | Places that offer study | The places (their names in the phone app) where an arrival offers a session; empty: any you saved. ([guide](wiki/user/settings-guide.md#studyplaces_labels)) |
| `study.research_paths` | `[]` | Windows counted as research | Words or folders whose windows count as Research time. ([guide](wiki/user/settings-guide.md#studyresearch_paths)) |
| `study.sample_s` | `30` | Check the window every | Seconds between looks at the window you're working in. ([guide](wiki/user/settings-guide.md#studysample_s)) |
| `study.seen` | `true` | Add-on study time | Let an add-on add minutes it saw you on a subject's topic, kept apart as "seen". ([guide](wiki/user/settings-guide.md#studyseen)) |
| `study.timer_ends_mode` | `false` | End Study mode after focus | When a focus ends, Study mode ends too, instead of starting a break. ([guide](wiki/user/settings-guide.md#studytimer_ends_mode)) |
| `study.undo_days` | `7` | Undo deleted time within | How many days a deleted study time can be put back. ([guide](wiki/user/settings-guide.md#studyundo_days)) |

### `studypack`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `studypack.cited_pages` | `400` | Cited reading pages | Pages of the readings your class cites ("B&D S2.3") a study pack takes whole, past the usual 250; `0`: off. ([guide](wiki/user/settings-guide.md#studypackcited_pages)) |
| `studypack.extra` | `""` | Extra study pack rules | Your own rules for the other AI, added to the end of every study pack's prompt. ([guide](wiki/user/settings-guide.md#studypackextra)) |
| `studypack.instructions` | `true` | Your extra pack instructions | Your own extra lines and a format phrase ("pdf too") go into the study pack's prompt. ([guide](wiki/user/settings-guide.md#studypackinstructions)) |

### `subjects`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `subjects.attend_by_place` | `false` | Ask if you attended | The phone arriving at a place you saved during a class asks "went to it?"; Went means no catch-up for it. ([guide](wiki/user/settings-guide.md#subjectsattend_by_place)) |
| `subjects.catch_up` | `true` | Catch up missed classes | A class you missed gets a catch-up task and a lecture note to fill in. ([guide](wiki/user/settings-guide.md#subjectscatch_up)) |
| `subjects.exam_periods` | `[]` | Exam date ranges | Exam periods: no classes then, exams instead. ([guide](wiki/user/settings-guide.md#subjectsexam_periods)) |
| `subjects.holidays` | `[]` | Days without classes | Days with no classes. ([guide](wiki/user/settings-guide.md#subjectsholidays)) |
| `subjects.list` | `[]` | Your subjects | Your subjects: each one's name, short names and notes folder. ([guide](wiki/user/settings-guide.md#subjectslist)) |
| `subjects.margin_min` | `5` | Quiet time around classes | Minutes around a class when calls already wait (walking in, settling down). ([guide](wiki/user/settings-guide.md#subjectsmargin_min)) |
| `subjects.no_calls_in_class` | `true` | Hold calls during class | No calls while a class is on. ([guide](wiki/user/settings-guide.md#subjectsno_calls_in_class)) |
| `subjects.term_ends` | `""` | Last day of classes | The last day of classes; no classes are expected after it. ([guide](wiki/user/settings-guide.md#subjectsterm_ends)) |
| `subjects.term_note` | `""` | Note with term dates | The note that holds your term's dates and timetable, read whenever it changes. ([guide](wiki/user/settings-guide.md#subjectsterm_note)) |
| `subjects.timetable` | `[]` | Weekly timetable | Your weekly classes: subject, day, start and end. ([guide](wiki/user/settings-guide.md#subjectstimetable)) |

### `telegram`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `telegram.allowed_users` | `[]` | Who may use the bot | The Telegram accounts that may use your bot (set when you pair). ([guide](wiki/user/settings-guide.md#telegramallowed_users)) |
| `telegram.api_base` | `"https://api.telegram.org"` | Telegram service address | Telegram's API address. Leave it alone. ([guide](wiki/user/settings-guide.md#telegramapi_base)) |
| `telegram.chat_id` | `null` | Your Telegram chat | Your chat with the bot (set when you pair; don't change by hand). ([guide](wiki/user/settings-guide.md#telegramchat_id)) |
| `telegram.menu` | `true` | Command menu in bot | The bot's "/" menu lists the commands of the features you have on. ([guide](wiki/user/settings-guide.md#telegrammenu)) |
| `telegram.silent_kinds` | `["call"]` | Send without sound | Kinds of message sent to Telegram without a sound. ([guide](wiki/user/settings-guide.md#telegramsilent_kinds)) |

### `terminal`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `terminal.default` | `false` | Make it default terminal | Make Kurooto Terminal your default terminal (turning it off undoes it). ([guide](wiki/user/settings-guide.md#terminaldefault)) |
| `terminal.default_opens` | `"shell"` | Default launch opens | As your default terminal, what a launch opens: one shell tab, or the whole window. ([guide](wiki/user/settings-guide.md#terminaldefault_opens)) |
| `terminal.font_size` | `11` | Text size in terminal | The Kurooto Terminal's font size. ([guide](wiki/user/settings-guide.md#terminalfont_size)) |
| `terminal.kitty` | `true` | Use kitty terminal | Linux and macOS: use kitty (yours, or Kurooto's copy); off uses your usual terminal, a window per tab. ([guide](wiki/user/settings-guide.md#terminalkitty)) |
| `terminal.opacity` | `1.0` | Terminal background opacity | How solid the Kurooto Terminal's background is in kitty: 1 hides what's behind the window. ([guide](wiki/user/settings-guide.md#terminalopacity)) |
| `terminal.screen` | `true` | Kurooto's terminal screen | The terminal's first tab is Kurooto's own screen: talk to it there and use the dashboard's pages. ([guide](wiki/user/settings-guide.md#terminalscreen)) |
| `terminal.screen_brain` | `true` | Brain on terminal screen | Kurooto's brain on its terminal screen, drawn in dots, above its eyes. ([guide](wiki/user/settings-guide.md#terminalscreen_brain)) |
| `terminal.screen_clock` | `true` | Clock on terminal screen | The time in big figures on Kurooto's terminal screen, with the day and the date. ([guide](wiki/user/settings-guide.md#terminalscreen_clock)) |
| `terminal.screen_eyes` | `true` | Eyes on terminal screen | Kurooto's eyes on its terminal screen, drawn in plain characters: they follow your mouse and your typing. ([guide](wiki/user/settings-guide.md#terminalscreen_eyes)) |
| `terminal.screen_motion` | `true` | Movement on terminal screen | The brain and the eyes on the terminal screen move while the window is in front. ([guide](wiki/user/settings-guide.md#terminalscreen_motion)) |
| `terminal.screen_voice` | `true` | Voice on terminal screen | While you talk to Kurooto aloud, its terminal screen shows whether it's listening, the sound as a wave, your words and its own. ([guide](wiki/user/settings-guide.md#terminalscreen_voice)) |
| `terminal.shell` | `"auto"` | Shell it runs | Which shell the terminal runs: fish if you have it, else yours, or one you name. ([guide](wiki/user/settings-guide.md#terminalshell)) |
| `terminal.tabs` | `["home", "shell", "logs"]` | Tabs to open | The Kurooto Terminal's tabs, in order: Kurooto's own screen, your shell, the log, and others you add. ([guide](wiki/user/settings-guide.md#terminaltabs)) |
| `terminal.top` | `"tab"` | Where top appears | Where `kurooto top` goes: a column beside the first tab, a tab of its own, or nowhere. ([guide](wiki/user/settings-guide.md#terminaltop)) |

### `threads`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `threads.a_day` | `20` | New threads per day | How many threads may be started in one project in a day, by you or by Kurooto. ([guide](wiki/user/settings-guide.md#threadsa_day)) |
| `threads.agent` | `true` | Agents for projects | Allow projects to have an agent that looks after them. Each project's own is off until you turn it on. ([guide](wiki/user/settings-guide.md#threadsagent)) |
| `threads.ai_a_day` | `60` | Project AI requests a day | How many AI requests a project may make in a day without you typing them. ([guide](wiki/user/settings-guide.md#threadsai_a_day)) |
| `threads.ask_first` | `true` | Propose threads first | Show the threads it wants to start, with a Start button, before any begins. Off: it starts them right away. ([guide](wiki/user/settings-guide.md#threadsask_first)) |
| `threads.at_once` | `3` | Working at the same time | How many threads work at the same time. The rest wait their turn. ([guide](wiki/user/settings-guide.md#threadsat_once)) |
| `threads.brief_at` | `"08:30"` | Time of the briefing | When the morning briefing comes. It's skipped if this computer is off for five hours after. ([guide](wiki/user/settings-guide.md#threadsbrief_at)) |
| `threads.briefing` | `true` | Morning briefing for projects | One message in the morning about your projects that have an agent, only when there's something to say. ([guide](wiki/user/settings-guide.md#threadsbriefing)) |
| `threads.everything` | `true` | Agent chat | Keep an Agent chat at the top of the Chat page that can start threads in any project. ([guide](wiki/user/settings-guide.md#threadseverything)) |
| `threads.new_projects` | `true` | Threads in new projects | Give every new project a main chat and threads from the start. ([guide](wiki/user/settings-guide.md#threadsnew_projects)) |
| `threads.overview` | `true` | Overview beside the chat | Show the overview beside a project's chats: what waits for you, what's at work, what's ready. ([guide](wiki/user/settings-guide.md#threadsoverview)) |
| `threads.pick_up` | `true` | Pick up what's open | Once a day, let a project's agent look at what's open and move it on with threads. ([guide](wiki/user/settings-guide.md#threadspick_up)) |
| `threads.remind` | `true` | Remind about waiting threads | Remind you once about a thread that has waited for your answer too long. ([guide](wiki/user/settings-guide.md#threadsremind)) |
| `threads.remind_h` | `24` | Hours before a reminder | How many hours a thread waits for you before you're reminded. ([guide](wiki/user/settings-guide.md#threadsremind_h)) |
| `threads.scheduled` | `true` | Scheduled threads | Allow threads that run on a schedule, like every Monday at 9:00. ([guide](wiki/user/settings-guide.md#threadsscheduled)) |
| `threads.start` | `true` | Main chat starts threads | Let a project's main chat start threads when your message is work for one. Off: only you start them. ([guide](wiki/user/settings-guide.md#threadsstart)) |
| `threads.suggest` | `true` | Suggest threads by itself | Let it suggest threads by itself. Off: only when your message says so, like "in a thread". ([guide](wiki/user/settings-guide.md#threadssuggest)) |
| `threads.voice` | `true` | Threads by voice | Start and check threads by voice: "start a thread in thesis: check the references". ([guide](wiki/user/settings-guide.md#threadsvoice)) |

### `tidy`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `tidy.by_itself` | `true` | Remove duplicates without asking | Sort out duplicates without asking: look-alike and copied notes, repeated lines and deadlines. /tidied lists each, with Undo. ([guide](wiki/user/settings-guide.md#tidyby_itself)) |

### `tools`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `tools.latex` | `true` | Compile LaTeX to PDF | Your AI can compile a LaTeX file to a PDF with the compile_latex tool (shell escape off). ([guide](wiki/user/settings-guide.md#toolslatex)) |

### `turnon`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `turnon.offer` | `true` | Offer to turn features on | When you ask for something a feature that's off would do, offer to turn it on. ([guide](wiki/user/settings-guide.md#turnonoffer)) |

### `uninstall`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `uninstall.offer` | `true` | Offer to remove leftovers | When you turn a feature off, ask whether to remove what Kurooto installed for it (a model, a program), with its size. ([guide](wiki/user/settings-guide.md#uninstalloffer)) |
| `uninstall.with_programs` | `true` | Uninstall added programs too | `kurooto uninstall` also removes the programs and models Kurooto installed for you, not only Kurooto itself. ([guide](wiki/user/settings-guide.md#uninstallwith_programs)) |

### `updates`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `updates.channel` | `"stable"` | Release channel | Stable releases, or beta for every version the day it's signed. ([guide](wiki/user/settings-guide.md#updateschannel)) |
| `updates.exam_hold` | `true` | No installs during exams | Nothing installs in an exam period or within a day of a quiz or exam. ([guide](wiki/user/settings-guide.md#updatesexam_hold)) |
| `updates.mode` | `"night"` | How updates happen | How updates happen: by themselves at night, after asking you, or not at all. ([guide](wiki/user/settings-guide.md#updatesmode)) |
| `updates.staged` | `false` | Wait before new releases | Wait until a release has been out a while (and not during exams) before installing it; critical ones don't wait. ([guide](wiki/user/settings-guide.md#updatesstaged)) |
| `updates.wait_hours` | `48` | Wait after release | Hours a new version must have been out before it's installed. ([guide](wiki/user/settings-guide.md#updateswait_hours)) |
| `updates.window` | `["03:00", "05:00"]` | Update hours | The hours an automatic update may switch versions. ([guide](wiki/user/settings-guide.md#updateswindow)) |

### `voice`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `voice.addons.chat` | `true` | Chat with guests | Let an add-on have Kurooto chat with someone who isn't you, the guest way: no tools, none of your data. ([guide](wiki/user/settings-guide.md#voiceaddonschat)) |
| `voice.addons.guest_name` | `true` | Name a recognised guest | Let an add-on that recognises a guest name them: a greeting by name, the name to a local guest AI only. ([guide](wiki/user/settings-guide.md#voiceaddonsguest_name)) |
| `voice.addons.listen` | `true` | Take one spoken phrase | Let an add-on take one stretch of speech at a time through the microphone (written out here, never sent). ([guide](wiki/user/settings-guide.md#voiceaddonslisten)) |
| `voice.answers_questions` | `true` | Answer questions aloud | After the greeting's "Want to go through them?", a yes said aloud reads the waiting questions one by one and takes your spoken answers. ([guide](wiki/user/settings-guide.md#voiceanswers_questions)) |
| `voice.audio.backend` | `"auto"` | Sound system | How Kurooto plays and records sound: PipeWire's own tools, or the PortAudio library inside Kurooto. ([guide](wiki/user/settings-guide.md#voiceaudiobackend)) |
| `voice.captions.desktop` | `false` | Captions on the desktop too | The captions also as one notification on the desktop, for when no page of Kurooto's is open. ([guide](wiki/user/settings-guide.md#voicecaptionsdesktop)) |
| `voice.captions.on` | `true` | Live captions | Live captions: what Kurooto says aloud, on screen word by word as it says it. ([guide](wiki/user/settings-guide.md#voicecaptionson)) |
| `voice.degrade.ears` | `false` | Switch microphone if lost | The microphone you named goes away: listening carries on from this computer's own microphone within about two seconds. ([guide](wiki/user/settings-guide.md#voicedegradeears)) |
| `voice.degrade.piper` | `true` | Piper if Kokoro fails | Kokoro fails to load or to speak: Piper speaks instead, only when it's already set up. ([guide](wiki/user/settings-guide.md#voicedegradepiper)) |
| `voice.listen.aec` | `"auto"` | Echo cancelling | Echo cancelling: Kurooto's own voice taken out of what the microphone hears, so you can cut in over it. ([guide](wiki/user/settings-guide.md#voicelistenaec)) |
| `voice.listen.after_speak_s` | `6` | Reply window after speaking | Seconds after it spoke during which a question counts as an answer to it. ([guide](wiki/user/settings-guide.md#voicelistenafter_speak_s)) |
| `voice.listen.after_talk` | `true` | Save desk talks | When a talk at the desk ends, its text goes where a call's does: transcripts, open threads, a line in the day's note. ([guide](wiki/user/settings-guide.md#voicelistenafter_talk)) |
| `voice.listen.auto_gain` | `true` | Adjust to room noise | Hearing follows the room: speech must stand above its noise, and a quiet voice is evened up. ([guide](wiki/user/settings-guide.md#voicelistenauto_gain)) |
| `voice.listen.auto_gain_snr_db` | `6` | Loudness above room noise | How far above the room's noise speech must be to count, in dB. ([guide](wiki/user/settings-guide.md#voicelistenauto_gain_snr_db)) |
| `voice.listen.barge_in` | `true` | Talk over it | Talk over Kurooto while it speaks to stop it: "stop", a new question, or anything you want to say. ([guide](wiki/user/settings-guide.md#voicelistenbarge_in)) |
| `voice.listen.barge_owner_stops` | `true` | Your cut-in always stops it | When it's your voice that cut in, Kurooto stops for good, even if it couldn't make out the words. ([guide](wiki/user/settings-guide.md#voicelistenbarge_owner_stops)) |
| `voice.listen.calls` | `false` | Listen during calls | Keep listening while you're on a phone call (off: listening pauses during calls). ([guide](wiki/user/settings-guide.md#voicelistencalls)) |
| `voice.listen.careful_name` | `true` | Need name first nearby others | When someone else may be talking, its name wakes Kurooto only said first, as a call ("Kurooto, what's ..."). ([guide](wiki/user/settings-guide.md#voicelistencareful_name)) |
| `voice.listen.chatter_s` | `60` | Careful after other talk | Speech here that wasn't to Kurooto (any voice) this many seconds ago makes it careful with its name. ([guide](wiki/user/settings-guide.md#voicelistenchatter_s)) |
| `voice.listen.close_s` | `8` | Close conversation after silence | Seconds of nothing said to it before the spoken conversation closes. ([guide](wiki/user/settings-guide.md#voicelistenclose_s)) |
| `voice.listen.conversation_follow_s` | `4` | Reply window in conversation | In conversation mode, a reply to what Kurooto just said counts only this soon after it. ([guide](wiki/user/settings-guide.md#voicelistenconversation_follow_s)) |
| `voice.listen.conversation_mode` | `true` | Stay out of conversations | While another voice is here, Kurooto stays out of people talking: only its name said to it opens a talk. ([guide](wiki/user/settings-guide.md#voicelistenconversation_mode)) |
| `voice.listen.conversation_s` | `60` | Stay out for | Seconds after the other person last spoke before Kurooto stops staying out of the conversation. ([guide](wiki/user/settings-guide.md#voicelistenconversation_s)) |
| `voice.listen.count_voices` | `false` | Spot people talking together | Two faces close to the camera plus a voice that isn't yours: people talking to each other, not to Kurooto. ([guide](wiki/user/settings-guide.md#voicelistencount_voices)) |
| `voice.listen.device` | `""` | Microphone | Which microphone to use; empty is the system's default. ([guide](wiki/user/settings-guide.md#voicelistendevice)) |
| `voice.listen.early` | `true` | Start at first pause | Write the words out at your first short pause, so the turn goes on the moment you've finished. ([guide](wiki/user/settings-guide.md#voicelistenearly)) |
| `voice.listen.face_near` | `0.5` | How close a face counts | How close counts: a face at least this share of your usual face height at the desk (0.5 is about twice as far). ([guide](wiki/user/settings-guide.md#voicelistenface_near)) |
| `voice.listen.face_yaw_deg` | `35` | Face turn allowed | How directly someone must face the camera: turned at most this many degrees away (an estimate). ([guide](wiki/user/settings-guide.md#voicelistenface_yaw_deg)) |
| `voice.listen.fast_brain` | `"same"` | AI for spoken small talk | Which AI answers plain chat said aloud: your AI as usual, the model on this computer, or the quickest. ([guide](wiki/user/settings-guide.md#voicelistenfast_brain)) |
| `voice.listen.fast_live` | `false` | Open Live while speaking | The fast way to Live: your face looking at the camera and talking opens Live while you speak, and the gate judges at your first pause. ([guide](wiki/user/settings-guide.md#voicelistenfast_live)) |
| `voice.listen.follow_s` | `20` | Follow-up without your name | After Kurooto answers, what the same voice says this many seconds after counts as said to it, statements too. ([guide](wiki/user/settings-guide.md#voicelistenfollow_s)) |
| `voice.listen.language` | `""` | Language you speak | The language you speak, e.g. `en` or `hi`; empty works it out each time. ([guide](wiki/user/settings-guide.md#voicelistenlanguage)) |
| `voice.listen.learn_nightly` | `true` | Learn from voice turns | Every night Kurooto learns from how its voice turns went: ones you carried on with, and ones you told off. ([guide](wiki/user/settings-guide.md#voicelistenlearn_nightly)) |
| `voice.listen.levels` | `true` | Show microphone waveform | Show the microphone's loudness as a waveform on the dashboard (numbers only). ([guide](wiki/user/settings-guide.md#voicelistenlevels)) |
| `voice.listen.live` | `false` | Answer through Gemini Live | Your own turns answered by Gemini Live, speech to speech; /voice turns shows how long yours really take. Their sound goes to Google. ([guide](wiki/user/settings-guide.md#voicelistenlive)) |
| `voice.listen.live_after` | `true` | Notice things in Live turns | A turn Gemini Live answered is noticed like a typed message: threads, what you stated, Brain's tone and replies. ([guide](wiki/user/settings-guide.md#voicelistenlive_after)) |
| `voice.listen.live_early` | `false` | Live listens along | Your words go to Gemini Live while you're still saying them, so the answer starts about two seconds sooner. ([guide](wiki/user/settings-guide.md#voicelistenlive_early)) |
| `voice.listen.live_everyone` | `false` | Send everyone to Gemini Live | Every turn said to Kurooto goes to Gemini Live: yours with your tools, anyone else's to a guest session. Their voices go to Google. ([guide](wiki/user/settings-guide.md#voicelistenlive_everyone)) |
| `voice.listen.live_prewarm` | `false` | Open Live connection early | Open Gemini Live's connection ahead when Face presence recognises you looking at it, or your wake word in your voice. ([guide](wiki/user/settings-guide.md#voicelistenlive_prewarm)) |
| `voice.listen.look_anyone` | `true` | Anyone's look counts | Anyone's look opens the conversation, not only yours: a guest looking at it can talk to it too. ([guide](wiki/user/settings-guide.md#voicelistenlook_anyone)) |
| `voice.listen.look_away_s` | `3.0` | Looking away closes after | Looking away this long, before you've said anything, closes it again. ([guide](wiki/user/settings-guide.md#voicelistenlook_away_s)) |
| `voice.listen.look_dwell_s` | `1.0` | Look this long first | How long you look at the camera before it starts listening: a glance shorter than this doesn't count. ([guide](wiki/user/settings-guide.md#voicelistenlook_dwell_s)) |
| `voice.listen.look_gaze` | `true` | Judge looks by your eyes | With your eyes calibrated on the Face page, a look counts by your eyes on the camera, not your head's turn. ([guide](wiki/user/settings-guide.md#voicelistenlook_gaze)) |
| `voice.listen.look_gaze_dwell_s` | `0.0` | Eyes on camera first | By the eyes: how long your eyes must be on the camera before it starts listening (0: at once). ([guide](wiki/user/settings-guide.md#voicelistenlook_gaze_dwell_s)) |
| `voice.listen.look_gaze_pitch_deg` | `10` | Eye angle up and down | By the eyes: how close to the camera's lens your gaze must be, up or down (an estimate in degrees). ([guide](wiki/user/settings-guide.md#voicelistenlook_gaze_pitch_deg)) |
| `voice.listen.look_gaze_yaw_deg` | `10` | Eye angle side to side | By the eyes: how close to the camera's lens your gaze must be, left or right (an estimate in degrees). ([guide](wiki/user/settings-guide.md#voicelistenlook_gaze_yaw_deg)) |
| `voice.listen.look_in_company` | `true` | Look and say its name | With others here, looking at it and saying its name (even misheard) counts as calling it. ([guide](wiki/user/settings-guide.md#voicelistenlook_in_company)) |
| `voice.listen.look_pitch_deg` | `15` | Up-down angle for a look | How straight at the camera your head must point, up or down, judged against your face at enrolment. ([guide](wiki/user/settings-guide.md#voicelistenlook_pitch_deg)) |
| `voice.listen.look_to_talk` | `true` | Look to start talking | Look at the camera for a second and Kurooto starts listening, as if you'd said its name. ([guide](wiki/user/settings-guide.md#voicelistenlook_to_talk)) |
| `voice.listen.look_yaw_deg` | `15` | Side angle for a look | How straight at the camera your head must point, left or right: at most this many degrees (an estimate). ([guide](wiki/user/settings-guide.md#voicelistenlook_yaw_deg)) |
| `voice.listen.model_judge` | `true` | Local model judges unclear speech | When the rules can't tell whether you're talking to it, the model on this computer judges. ([guide](wiki/user/settings-guide.md#voicelistenmodel_judge)) |
| `voice.listen.name_variants` | `[]` | Other name spellings | More spellings of its name to accept (the common mishearings of Kurooto are built in). ([guide](wiki/user/settings-guide.md#voicelistenname_variants)) |
| `voice.listen.need_face` | `true` | Only answer someone facing it | Answer only someone in front of it: a face close to the camera and facing it while they speak. ([guide](wiki/user/settings-guide.md#voicelistenneed_face)) |
| `voice.listen.need_face_fallback` | `"voice"` | When camera can't see | What happens when the camera can't see (paused, covered, busy, no camera): the voice rules alone, or nothing. ([guide](wiki/user/settings-guide.md#voicelistenneed_face_fallback)) |
| `voice.listen.night` | `true` | Listen at night | Keep listening during the night hours. ([guide](wiki/user/settings-guide.md#voicelistennight)) |
| `voice.listen.on` | `false` | Listen through microphone | Listen through the microphone, all on this computer; only what's said to Kurooto leaves it. ([guide](wiki/user/settings-guide.md#voicelistenon)) |
| `voice.listen.own_voice` | `false` | Your voice is enough | Your recognised voice is enough: no need to face the camera to call it by name, go on with a talk or cut in. ([guide](wiki/user/settings-guide.md#voicelistenown_voice)) |
| `voice.listen.phone_away` | `false` | Stop when your phone leaves | Stop listening while your phone is out (it left a place you saved). ([guide](wiki/user/settings-guide.md#voicelistenphone_away)) |
| `voice.listen.phone_call` | `false` | Pause for other apps' calls | Stop listening while the phone app says it's in another call (WhatsApp, Meet), not only during Kurooto's own calls. ([guide](wiki/user/settings-guide.md#voicelistenphone_call)) |
| `voice.listen.stage_deadline_s` | `0` | Give up on slow turns | A turn whose words took longer than this to come through gets "Sorry, I lost you there. Say that again?" instead of a late answer. ([guide](wiki/user/settings-guide.md#voicelistenstage_deadline_s)) |
| `voice.listen.stt_model` | `"base"` | Transcriber size | How big the speech-to-text model is: tiny (75 MB), base (145 MB) or small (484 MB, more accurate). ([guide](wiki/user/settings-guide.md#voicelistenstt_model)) |
| `voice.listen.tap_to_talk` | `true` | Tap a device to talk | A tap on an add-on's device (the Body face) opens the conversation, as its name would. ([guide](wiki/user/settings-guide.md#voicelistentap_to_talk)) |
| `voice.listen.threshold` | `0.7` | Certainty speech is addressed | How sure the local model must be (0 to 1) that speech is said to Kurooto. ([guide](wiki/user/settings-guide.md#voicelistenthreshold)) |
| `voice.listen.timing` | `true` | Time each spoken turn | Time each spoken turn from your last word to Kurooto's first sound, as numbers only. ([guide](wiki/user/settings-guide.md#voicelistentiming)) |
| `voice.listen.told_off` | `true` | Stop when told off | "Stop", "not you", "never mind" and the like, right after it woke or spoke, stop it at once and close the talk. ([guide](wiki/user/settings-guide.md#voicelistentold_off)) |
| `voice.listen.trace` | `true` | Keep turn diagnostics | One numbers-only row per stretch heard, the last 20 in memory: /voice turns, the dashboard, add-ons here. ([guide](wiki/user/settings-guide.md#voicelistentrace)) |
| `voice.listen.wait_unfinished` | `false` | Wait for unfinished sentences | When your words stop on an unfinished note ("and", "so", a trailing comma) it waits up to 1.4 s for the rest. ([guide](wiki/user/settings-guide.md#voicelistenwait_unfinished)) |
| `voice.listen.wake_threshold` | `0.5` | Wake-word certainty | How sure the wake-word model must be (0 to 1). ([guide](wiki/user/settings-guide.md#voicelistenwake_threshold)) |
| `voice.listen.wake_word` | `""` | Your own wake-word file | A wake-word model of your own (an openWakeWord `.onnx` path); empty: its name wakes it. ([guide](wiki/user/settings-guide.md#voicelistenwake_word)) |
| `voice.listen.warm_brain` | `true` | Ready your AI at start | When listening starts, get your AI's program ready on this computer. ([guide](wiki/user/settings-guide.md#voicelistenwarm_brain)) |
| `voice.listen.warm_up` | `true` | Warm up voice at start | When listening starts, warm the transcriber and the voice, so your first turn isn't the slow one. ([guide](wiki/user/settings-guide.md#voicelistenwarm_up)) |
| `voice.live.ack` | `false` | Sound while Live thinks | A soft sound on a Live turn when Live hasn't answered 0.6 s after you stopped, and when it runs a tool. ([guide](wiki/user/settings-guide.md#voiceliveack)) |
| `voice.live.breaker.on` | `false` | Rest after failed connections | After two failed Live connections in 10 minutes, Live rests: turns go the usual way at once instead of waiting 5 s. ([guide](wiki/user/settings-guide.md#voicelivebreakeron)) |
| `voice.live.resume` | `false` | Keep Live context | Live keeps your conversation's context for 10 minutes after it closes (your own session only). ([guide](wiki/user/settings-guide.md#voiceliveresume)) |
| `voice.live.spoken_max_s` | `0` | Longest Live answer | Live stops speaking at the first sentence end past this many seconds; the rest is on screen. ([guide](wiki/user/settings-guide.md#voicelivespoken_max_s)) |
| `voice.mirror_to_chat` | `true` | Copy spoken lines to chat | What Kurooto says aloud by itself also shows in the app's and the dashboard's Chat. ([guide](wiki/user/settings-guide.md#voicemirror_to_chat)) |
| `voice.room_modes.company_h` | `3` | Company mode lasts | Company mode ends by itself after this many hours. ([guide](wiki/user/settings-guide.md#voiceroom_modescompany_h)) |
| `voice.room_modes.night_db` | `-12` | Night volume change | At night every sound Kurooto plays is this much quieter (decibels). ([guide](wiki/user/settings-guide.md#voiceroom_modesnight_db)) |
| `voice.room_modes.night_h` | `10` | Night mode without night hours | Night mode ends at the end of your night hours, or after this many hours without them. ([guide](wiki/user/settings-guide.md#voiceroom_modesnight_h)) |
| `voice.room_modes.on` | `true` | Use room modes | Room modes: alone, company, night or silent, set with /room, the dashboard, the phone app or by saying it. ([guide](wiki/user/settings-guide.md#voiceroom_modeson)) |
| `voice.room_modes.silent_h` | `2` | Silent mode lasts | Silent mode ends by itself after this many hours. ([guide](wiki/user/settings-guide.md#voiceroom_modessilent_h)) |
| `voice.room_modes.spoken` | `true` | Set room mode by voice | Set a room mode by saying it ("night mode", "go silent", "I'm alone"), in your own voice only. ([guide](wiki/user/settings-guide.md#voiceroom_modesspoken)) |
| `voice.speak.ack` | `"tone"` | Heard-you sound | While your AI thinks, a short soft sound says Kurooto heard you. ([guide](wiki/user/settings-guide.md#voicespeakack)) |
| `voice.speak.engine` | `"kokoro"` | Voice engine | The voice made on this computer: Kokoro (natural, about 0.55 GB), Piper (lighter) or off. ([guide](wiki/user/settings-guide.md#voicespeakengine)) |
| `voice.speak.guests_private` | `false` | Keep answers off with guests | With someone else at the desk, an AI answer isn't read aloud by itself: it stays on screen, and a message offers Read it aloud. ([guide](wiki/user/settings-guide.md#voicespeakguests_private)) |
| `voice.speak.join_sentences` | `true` | Join short sentences | Speak short sentences together, up to about 200 characters at a time, instead of each on its own. ([guide](wiki/user/settings-guide.md#voicespeakjoin_sentences)) |
| `voice.speak.live_voice` | `false` | One voice (Gemini Live's) | Say everything in Gemini Live's voice, so Kurooto's voice doesn't change in the middle of a talk. ([guide](wiki/user/settings-guide.md#voicespeaklive_voice)) |
| `voice.speak.max_chars` | `800` | Longest answer read | How much of a long answer is read aloud before it says "the rest is on screen". ([guide](wiki/user/settings-guide.md#voicespeakmax_chars)) |
| `voice.speak.messages` | `false` | Say reminders and questions aloud | A due reminder or a question for you is also said aloud while you're alone at the desk; your spoken answer closes it. ([guide](wiki/user/settings-guide.md#voicespeakmessages)) |
| `voice.speak.numbers_as_words` | `true` | Say numbers naturally | Say numbers as a person would: 21:31 as "nine thirty-one PM", ₹3,000 as "three thousand rupees". ([guide](wiki/user/settings-guide.md#voicespeaknumbers_as_words)) |
| `voice.speak.on` | `true` | Speak out loud | Kurooto speaks through this computer's speakers. ([guide](wiki/user/settings-guide.md#voicespeakon)) |
| `voice.speak.rate` | `1.0` | Speaking speed | How fast it speaks: 1.0 is normal, 0.8 slower, 1.2 faster. ([guide](wiki/user/settings-guide.md#voicespeakrate)) |
| `voice.speak.stop_when_gone` | `false` | Stop reading if you leave | Stop reading an answer when Face presence sees you've left the desk; the rest is offered when you're back. ([guide](wiki/user/settings-guide.md#voicespeakstop_when_gone)) |
| `voice.speak.stream` | `true` | Speak while AI writes | Speak the answer a sentence at a time while your AI is still writing it. ([guide](wiki/user/settings-guide.md#voicespeakstream)) |
| `voice.speak.voice` | `""` | Kokoro voice | Which Kokoro voice it speaks in; empty is `af_heart`. ([guide](wiki/user/settings-guide.md#voicespeakvoice)) |
| `voice.speak.what` | `"voice"` | What gets read aloud | What's read aloud: answers to what you said aloud, every AI answer, or nothing. ([guide](wiki/user/settings-guide.md#voicespeakwhat)) |
| `voice.speaker_id.adapt` | `false` | Improve voice print slowly | Improve over time: turns it was very sure were you refine your voice print, slowly and with undo. ([guide](wiki/user/settings-guide.md#voicespeaker_idadapt)) |
| `voice.speaker_id.adapt_max` | `40` | Most learned turns kept | At most this many learned turns are kept in your voice print (the oldest are replaced). ([guide](wiki/user/settings-guide.md#voicespeaker_idadapt_max)) |
| `voice.speaker_id.adapt_per_day` | `10` | Turns learned per day | A daily cap on how many of your turns may be added to your voice print. ([guide](wiki/user/settings-guide.md#voicespeaker_idadapt_per_day)) |
| `voice.speaker_id.carry` | `true` | Short replies count as you | A short reply right after a turn it knew was you counts as you (not when the voice is clearly someone else). ([guide](wiki/user/settings-guide.md#voicespeaker_idcarry)) |
| `voice.speaker_id.carry_s` | `15` | Short reply window | The window, in seconds, in which a quick reply after you spoke still counts as you. ([guide](wiki/user/settings-guide.md#voicespeaker_idcarry_s)) |
| `voice.speaker_id.carry_talk` | `true` | Stay you through a talk | In a talk Voice ID knew you opened, a voice it's only "not sure" of stays you, so history and tools carry. ([guide](wiki/user/settings-guide.md#voicespeaker_idcarry_talk)) |
| `voice.speaker_id.claim` | `true` | Tap to say it's you | Tap the Body face within 10 s of a turn Voice ID wasn't sure of: it was you, and it's heard again as yours. ([guide](wiki/user/settings-guide.md#voicespeaker_idclaim)) |
| `voice.speaker_id.claim_per_day` | `5` | Most claims per day | At most this many "that was me" claims a day. ([guide](wiki/user/settings-guide.md#voicespeaker_idclaim_per_day)) |
| `voice.speaker_id.claim_s` | `10` | Time to claim a turn | How long after a "not sure" turn a tap can still claim it (seconds). ([guide](wiki/user/settings-guide.md#voicespeaker_idclaim_s)) |
| `voice.speaker_id.face_assist` | `true` | Face confirms unsure voice | When Voice ID is only "not sure" it's your voice and Face presence sees just your face, it counts as you. ([guide](wiki/user/settings-guide.md#voicespeaker_idface_assist)) |
| `voice.speaker_id.gate` | `true` | Check voice before transcribing | Check who's speaking before writing words out: other people not calling Kurooto are never transcribed (unsure voices: once). ([guide](wiki/user/settings-guide.md#voicespeaker_idgate)) |
| `voice.speaker_id.guest_brain` | `"main"` | AI for other voices | Who answers other voices: your AI (none of your data, no tools) or the model on this computer. ([guide](wiki/user/settings-guide.md#voicespeaker_idguest_brain)) |
| `voice.speaker_id.guest_per_hour` | `20` | Guest answers per hour | At most this many answers to other voices an hour. ([guide](wiki/user/settings-guide.md#voicespeaker_idguest_per_hour)) |
| `voice.speaker_id.margin` | `0.05` | Not-sure band width | The 'not sure' band just below the threshold, at most 0.2 wide. Not sure always counts as not you. ([guide](wiki/user/settings-guide.md#voicespeaker_idmargin)) |
| `voice.speaker_id.min_speech_s` | `1.0` | Shortest speech judged | Speech shorter than this counts as you only when it clearly sounds like you; otherwise not sure, never someone else. ([guide](wiki/user/settings-guide.md#voicespeaker_idmin_speech_s)) |
| `voice.speaker_id.mode` | `"owner_only_acts"` | What other voices get | What other voices get: a chat with no actions and none of your data, or just one line saying it only talks with you. ([guide](wiki/user/settings-guide.md#voicespeaker_idmode)) |
| `voice.speaker_id.model` | `"campplus-en"` | Speaker model | The speaker model: campplus-en (English, the most accurate) or campplus-multi. Changing it means enrolling again. ([guide](wiki/user/settings-guide.md#voicespeaker_idmodel)) |
| `voice.speaker_id.on` | `false` | Only your voice acts | Voice ID: only your voice can make Kurooto act; others can only chat, with none of your data. Enrol first. ([guide](wiki/user/settings-guide.md#voicespeaker_idon)) |
| `voice.speaker_id.per_device` | `true` | Learn each microphone's print | Through a microphone you didn't enrol on, Voice ID learns that microphone's own print, used after your yes. ([guide](wiki/user/settings-guide.md#voicespeaker_idper_device)) |
| `voice.speaker_id.per_device_per_day` | `10` | Face-proven turns per microphone | At most this many face-proven turns a day are kept for a microphone's own print. ([guide](wiki/user/settings-guide.md#voicespeaker_idper_device_per_day)) |
| `voice.speaker_id.spoken_enrol` | `true` | Speak enrolment steps | During enrolment Kurooto says each step aloud. Off: the page shows the steps only. ([guide](wiki/user/settings-guide.md#voicespeaker_idspoken_enrol)) |
| `voice.speaker_id.strictness` | `"normal"` | How sure it's you | How sure it must be that it's you: relaxed, normal or strict (strict turns you away more often). ([guide](wiki/user/settings-guide.md#voicespeaker_idstrictness)) |
| `voice.speaker_id.tell_guests` | `true` | Tell guests the limits | Once per conversation, tell others they can chat but only you can make Kurooto act. ([guide](wiki/user/settings-guide.md#voicespeaker_idtell_guests)) |
| `voice.speaker_id.threshold` | `0.0` | Voice match score | 0: worked out from your own samples when you train. A number overrides it, held to 0.30 to 0.95. ([guide](wiki/user/settings-guide.md#voicespeaker_idthreshold)) |

### `voice_notes`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `voice_notes.api_base` | `""` | Voice note service address | Another address for the voice-note model; empty is Google's. ([guide](wiki/user/settings-guide.md#voice_notesapi_base)) |
| `voice_notes.model` | `"gemini-flash-latest"` | Voice note model | Which Gemini model writes out your voice notes. ([guide](wiki/user/settings-guide.md#voice_notesmodel)) |

### `web`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `web.port` | `8770` | Dashboard port | The dashboard's port on this computer (read when Kurooto starts). ([guide](wiki/user/settings-guide.md#webport)) |

### `weekly`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `weekly.call` | `false` | Sunday review call | A Sunday review call after the summary: the week, what went well, next week's priorities. ([guide](wiki/user/settings-guide.md#weeklycall)) |
| `weekly.people` | `true` | Mention project people | One line about the people in your project notes: who you met this week and who's next. ([guide](wiki/user/settings-guide.md#weeklypeople)) |
| `weekly.when` | `"weekly sun 19:00"` | Weekly summary time | When the week's summary comes. ([guide](wiki/user/settings-guide.md#weeklywhen)) |

### `you`

| Setting | Default | Name | What it does |
|---|---|---|---|
| `you.assistant_name` | `"Kurooto"` | Assistant's name | The name your assistant goes by in messages, calls and the dashboard. ([guide](wiki/user/settings-guide.md#youassistant_name)) |
| `you.language` | `"follow"` | Answer language | Which language answers come in: the one you wrote in, or always one you name. ([guide](wiki/user/settings-guide.md#youlanguage)) |
| `you.name` | `""` | Your name | Your name, as Kurooto uses it in messages and calls. ([guide](wiki/user/settings-guide.md#youname)) |
| `you.timezone` | `""` | Your time zone | Your time zone, for every time Kurooto keeps; empty follows this computer's clock. ([guide](wiki/user/settings-guide.md#youtimezone)) |
| `you.workspace` | `""` | Your notes folder | Your notes folder: where Kurooto reads and writes notes, journal and course files. ([guide](wiki/user/settings-guide.md#youworkspace)) |
