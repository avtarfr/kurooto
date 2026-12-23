# Requested

Bugs and features people have asked for, in one list. Done ones are struck through with the version that has them;
the rest are open. (Ideas nobody has asked for yet are in [ROADMAP.md](ROADMAP.md).)

To ask for something: open an issue on GitHub, or tell your own Kurooto in chat: "add to the requested list: …".

## Always
Standing plans, never struck through.
- **The site keeps up with every release**: the landing page, changelog, both wikis, the feature list and screenshots
  are updated with each version, so what the site says is what Kurooto does.
- **Kurooto knows itself**: every feature, command and setting is in `/help` and the wikis the day it ships.

## Open
- **A local wake word** (asked 2026-12-23): "why don't we give it a wake word powered on a local model and then let the rest
  be sent to Google. Kurooto is not an everyday word." Planned; see [ROADMAP.md](ROADMAP.md).

## Built since 0.8
- ~~**Kurooto knows its owner's voice**: "I want a method so it can recognise my voice separately. So no one else can
  run it and only chat to it." With an entire enrolment and training process for my voice, all local.~~ (0.8.10: Voice
  ID: `voice.speaker_id.on`, the Your voice page `/voice-id` and `/voice enrol`; only your voice can make it act,
  anyone else can only chat, with none of your data)
- ~~**A notes sorter**~~ (0.7.4: Features → Notes sorter; see Notes sorter in the user wiki): notes dropped in a scratch folder are moved by Kurooto into the right zettelkasten or
  Kurooto-style folders, with Undo, a limit a night and never overwriting; it needs a permission to move files in your notes,
  which will be a switch, off until you turn it on.
- ~~**Study pack: your own instructions for the prompt** (0.8.0): today the prompt that comes in the zip is fixed. A setting for lines of your own
  ("Markdown only, no PDF or zip", or "also give me a PDF"), a template of your own, and a phrase in the command, so the other AI is told exactly what to hand back.~~ (built in 0.8.0)
- ~~**The notes sorter notices duplicates** (0.8.0): today it only numbers a taken file name ("note 2") and never overwrites; it doesn't see that a note
  in the scratch folder is the same as one you already have. Detect an exact copy (same text) and a near copy (same title, most of the text), leave it, and say
  so with Keep both / Merge / Skip, each with Undo.~~ (built in 0.8.0)
- ~~**The book reader notices duplicates** (0.8.0): the same PDF in two folders or two subjects (or sent twice) is read twice today (only class material is
  keyed by its text). Hash each book's pages, read a book once, and link its other copies to it.~~ (built in 0.8.0)
- ~~**Settings as drop-downs wherever the choices are known** (0.8.0): a setting with a fixed set of values (`quota.soft`, `quota.local`, the Look switches,
  a brain's effort, a time zone, a schedule's day) shows a drop-down in Settings, on the dashboard and in the phone app, instead of a box to type in; a free-text
  box only where any text is valid.~~ (built in 0.8.0)
- ~~**Every setting explained in a tooltip** (0.8.0): hover over a setting's name in Settings (dashboard) and a tooltip says what it does and what its
  values mean (long-press in the phone app). The words are the ones `docs/SETTINGS_GUIDE.md` already has from the code's own comments; a setting without one
  fails a test, so none ships unexplained.~~ (built in 0.8.0)
- ~~**Find and send me a file** (0.8.0): an opt-in index of folders you choose (Downloads, Documents) kept on this computer, with no AI: names, dates and,
  for text, Markdown, code, PDFs (Poppler) and Office files, their words, in SQLite full-text search like the history index. `/find thermodynamics quiz pdf` lists matches
  with a **Send** button that sends that one file to you; contents never go to an AI (a plain-English ask can give the AI only the list of file names and short snippets, and
  that is its own switch, off by default). Folders you list, patterns it never reads (keys, `.env`, hidden folders), size limits, and a drop-down for what to index.~~ (built in 0.8.0)
- ~~**The garden dedupes notes** (0.8.0): today near-duplicate *concept* notes are asked about three pairs each morning (`integrate.duplicates`). Let the garden
  look for duplicates among all your notes as it goes (the same text, the same title with most of the text, the same concept under two names), as many as
  `integrate.garden_per_day` allows, each one a Merge / Keep both / Add alias question with Undo, never merging or deleting anything without your tap. It covers **your old notes too**, not only what arrived
  lately: a one-time pass over every note you already have, then a steady pass over what's new.~~ (built in 0.8.0)
- ~~**Chat sessions in the phone app**: each chat a session with its own memory and context; a new chat starts fresh.~~
  (0.8.10: the app opens on Chat, each chat with its own conversation, memory and context)
- ~~**The whole Brain visible from the phone app**~~ (planned for 0.8.2, asked 2026-10-26): a Brain view next to Systems and the Notes map in the app's
  Views tab, read-only, live while you watch it: what it's thinking, what it did and why, its beliefs and their sources, experiments, proposals,
  skills, senses (counts only), its model of you, plans, what it forgot, stops and limits, the journal and story headings. Sealed with your phone's key.
  (0.8.10, the data side: the "brain" copy in `modules/calls/views.py`, sealed for each phone and sent only while watched, `calls.views_brain`; the
  app's Brain choice in Views comes with the being part. Then the being's organ pages in Views, and the Brain console under More)
- ~~**A guide to every single setting, and a tooltip on every single one**~~ (planned for 0.8.2, asked 2026-10-26): today each setting has a one-line tooltip
  taken from its comment (0.8.0) and the generated settings guide is one table. Add a proper guide as its own page (user wiki, in the app's help and on the site),
  one entry per setting: what it does in plain words, its values and default, when you would change it, what changes when you do, what it costs or sends
  outward, and what it depends on or switches off with it; grouped by feature, searchable, linked from each setting's tooltip. Tooltips for every setting on the
  dashboard and in the phone app (long-press), written for a person and not copied from a code comment, with a test that fails when a setting has no entry. (0.8.10: the user wiki's Settings guide, 707 entries in 26 feature groups (every setting, the phone app's own included),
  written from tools/settings_guide/ by tools/gen_settings_guide.py; on the dashboard each setting's tip sits under it and opens its whole entry, and the
  search looks through the entries (`look.settings_guide` turns both off); the app gets them as an asset with SettingHelp.kt for the Settings pane's long-press; tests fail on a setting with no
  entry or a tip copied from the comment)
- ~~**Feed the Brain its whole past**~~ (started in 0.8.1, asked 2026-10-26): the Brain only knows what happened since it was switched on. A one-time, resumable, read-only
  backfill of what's already on this computer (Kurooto's event history, AI request history, deadlines, reminders, check-ins, quizzes, call counts, the journal and
  notes' structure) into a history table of its own, never counted as reward, used for priors (what a normal day is, your pace, past choices); each source its own switch. (0.8.1 built the first source only: Kurooto's event history, used for deadline moves in the read.) (0.8.7: every source with its own switch, `history.db` with a chain per source witnessed in the log, priors for the read, the forecast, week plans' pace and the model of you; the journal, the notes' structure and the chat log are left out, the stage-14 model reads the first two live and chat counts are an engagement signal; see Feeding Brain its past in the user wiki)
- ~~**A detailed interface for the Brain**~~ (planned for 0.8.2, asked 2026-10-26): beyond the cards, a proper console on the dashboard and the phone:
  open any decision to see its reasons and evidence, a timeline you can filter by part and day, search across what it has logged, each part's
  switches and settings next to what that part is doing, and the same view for its experiments, beliefs, skills and plans. (0.8.10: the dashboard's
  Brain console page, Alt+O, from `mind/console.py` and `GET /api/brain/console`; the same page runs in the phone app's WebView as `views/brain.html`)
- ~~**Uninstall what a feature brought** (planned for 0.8.2): turning a feature off, or a hardware setting that stops
  using a model, offers to remove what it installed (Ollama models, programs like Node or GBrain) with its size, never
  without a tap and never what was there before Kurooto; an install receipt, `kurooto installed` and `kurooto remove`,
  and `kurooto uninstall` that follows the receipt. Today turning a feature off keeps everything it installed.~~
  (0.8.10: the receipt in the program folder (programs with what each install made, Ollama models Kurooto downloaded,
  Voice's parts), `kurooto installed` and `/installed`, `kurooto remove <name>`, Remove / Keep after a feature goes off
  or This computer's setup stops using a model (`uninstall.offer`), `kurooto uninstall` following the receipt
  (`--keep-programs`, `uninstall.with_programs`); guarded `install.remove`)
- ~~**Common features directly usable from the phone app** (and the rest of the dashboard plan:
  ~~check-in and quiz cards~~ (0.6.0: answered on the app's main screen with an answer box and their buttons, through
  the phone outbox while the laptop sleeps)): the dashboard's Today page (0.5.7) and Ctrl+K (0.5.8) are done;
  ~~the app's Today screen, local alarm and notification buttons~~ (0.6.0: Today on the app's first screen with
  Done / +1 on what's due, the wake-up alarm also set on the phone, Done and Snooze on reminder and deadline
  notifications).~~ (0.6.1: nothing left outside the Compose app: its bottom navigation between Today, Inbox and
  Phone is on its own branch; links in the app's chat open with a tap)
- ~~**A /help that lists everything** on Telegram and in the app's chat: every command and request it understands, in
  groups, with a link to the user wiki for the rest.~~ (0.6.1: the requests Kurooto understands by itself ("did I
  finish that thing?", "when did I last talk to ...", "sync everything", "I got a project under ...", "about the
  meeting with ...: ...") in their groups' "Just say"; a test that every command, every feature's request and each of
  those is in /help and understood; the app's chat gets the same index, its wiki links tappable)
- ~~**Dreaming** (0.5.9 has the morning message of the night's work and the loose ends; ~~consolidating memory and
  spotting contradictions across notes~~ (0.6.0: duplicate gists and how-to-help-me lines, and lines that disagree
  across how-to-help-me lines, notes, deadlines and GBrain's contradictions report, in the morning message with
  Keep A / Keep B / Both true; nothing changes until a tap); still to come: folding what it learned into your profile
  note): while you sleep and the laptop is idle, Kurooto goes over the day (chats, calls, AI requests, notes,
  your journal), consolidates what it learned into memory and your profile, spots contradictions and loose ends, and
  tells you in the morning what it tidied.~~ (0.6.1: "For your profile" in the morning message: lasting facts and
  how-to-help lines from your chats, calls, requests and journal, by rules with an optional second look
  (`dreaming.fold`, `fold_ai`), each with Keep / Not that; a Keep writes your words with where they came from into
  Kurooto's own block of your profile or your how-to-help-me note, with Undo; never health, money or other people)
- ~~**Dream RSI (self-improvement while dreaming)** (0.5.9 has the first part: each morning it replays your test cases
  and names any that went wrong since yesterday; 0.5.10 learns a phrasing you twice said again in other words, gated
  by the same replay): the same night pass also looks at what went wrong (failed or
  retried requests, your corrections, call lessons, answers that claimed what they didn't do), changes its own
  prompts, skills and quiet settings to fix it, and keeps a change only if replaying the past cases goes better;
  each change is listed with Undo. It improves the way it improves: the checks themselves are revised the same way.~~
  (0.6.0: the night pass also tunes effort, AI order and Start-by sizes by replay, one change a night with Undo; a
  skill that keeps going wrong gets a proposed fix gated by the AI's replay of those cases and your test cases, Apply
  or No, `dreaming.propose_prompts`; each change's outcome is kept and a kind you undid needs a clearer win) (0.7.0:
  that fix is a proposal with its diff, Apply / Change / Discard, Change reworking it in a scratch folder)
- ~~**Set up from what it sees, not from settings** (0.5.9 has projects with their supervisor, meetings, classes,
  commitments like the gym or a shift, a mail deadline's course and subjects' short names): one pass over chat and the journal (rules first, the AI only on a
  hit) creates projects with whoever they're with ("got a project under Prof X": the project, its supervisor, and
  meetings from then on), classes from "every Monday at 9 I have a lab", routines, a deadline's course, subject
  aliases; one line to say so, and `/inferred` to undo. Alarms, calls and anything outward still need a tap.~~
  (0.6.1: `infer.sweep`, once over the last 30 days when first on, then nightly on what's new: your chats and your
  journal and daily notes as they are in your notes folder; a line the rules can't read but that looks like one gets
  restated by the model on this computer (`infer.sweep_ai`) and kept only if it adds nothing the line doesn't say; one
  line with Undo all, `/inferred scan`)
- ~~**Preview the organic blobs in the phone app**, as in the dashboard.~~ (0.6.0: behind the main screen, in the
  palette or Material You's accents, still with "Remove animations" or battery saver) (0.7.0: a living background in
  the SYSTEMS view's language, a breathing cell and drifting nerves, tinted by the hour, a GPU shader on Android 13+)
- ~~**A better-looking phone app (Material design)**: Material 3 look and components (colour from the wallpaper on
  Android 12+, proper app bar, cards, bottom navigation), still one small APK that works on Android 6.~~ (0.6.0: the
  0.5.16 look carried through the chat, with a top app bar, and the widgets; bottom navigation waits for the Today
  screen) (0.7.0: the main screen in Jetpack Compose with Material 3 Expressive and a bottom navigation bar, Today,
  Inbox, Views (Systems and the Notes map) and Phone; still Android 6+, about 1.4 MB; the other screens stay framework
  views for now)
- ~~**Make the UI more intuitive**, and keep improving the setup wizard's elements. (0.6.0: settings with a few values are lists, JSON
  settings shown whole, "Saved" under the setting changed, features that are on first, the setup page's features step
  shows your picks first with the rest folded, Telegram's card links to its setup step; Claude Code is named "Claude
  Code" everywhere)~~ (0.6.1: walked as a new user in a browser; a new, empty notes folder no longer opens the layout
  editor (it's folded under "Change where each kind of note goes"), the daily message limit comes after the
  features, the hint beside Next has its own line on phones, the channel shown is the one picked, and the current
  step stays readable after a tap on phones)
- ~~**Wiki-level documentation**~~: a user wiki and a developer wiki (for people and for AI agents), each a page on
  the site, covering every nook and cranny; one full read equips someone to use, develop and fix Kurooto. (0.5.8, and kept up with every release since)
- ~~**Use GBrain more**: weekly checkup and contradiction reports in chat, entity and timeline pages for courses,
  queries during calls.~~ (0.6.0: `gbrain.checkup_line`, one weekly line from its doctor; its contradictions report
  in Dreaming's morning section; `gbrain.course_pages`, each course page's key concepts and dated timeline; on calls
  search_notes searches by meaning and note_timeline reads a course's or a note's timeline)
- ~~**Make more add-ons public** (the generic ones: backups, desktop helpers, habits, handwriting).~~ (0.6.0: all four
  are ready in `addons/` with manifests, tests and READMEs, to add by link; 0.6.1: each published as its own
  repository and offered as an official add-on, pinned to its commit: Features → Official add-ons → Add,
  `/addons official`, `kurooto addons add <name>`)
- ~~**Face presence: know my face and greet me at my desk** (asked 2026-10-27: "an OpenCV model that detects my face
  and then uses that to identify me and greet me when I get on my desk and talk to me automatically"; "both should be
  local"; "an entire enrolment and training process for my face").~~ (0.8.10: Face presence: OpenCV's YuNet and SFace
  on this computer's processor, a guided enrolment page with a quality check per frame, honest training (centroids and
  a threshold calibrated on held-out samples), a live test, learning with Undo, `/face forget`; a spoken greeting
  through Calm's rules, then Voice's conversation; never a lock)

## Done
From 0.10.7 to 0.16.3 (December 2026):
- ~~Reset and delete study times~~ (0.10.7: `/study delete …`, "reset my study times", with Undo)
- ~~It doesn't realise when I really sleep~~ (0.10.7: old sleeping hours are dropped when the days say otherwise)
- ~~Stop asking me about notes that might be the same; sort it out yourself~~ (0.10.7: `/tidied`, each with Undo)
- ~~It doesn't call me any more: one call a day~~ (0.10.7: no daily limit on calls unless you set one)
- ~~The senses don't work: phone readings and all~~ (0.10.7: unlocks and places reach the computer; `/senses` says which work)
- ~~Kurooto without Telegram~~ (0.10.8)
- ~~A visual overhaul of the add-ons, plugins and settings pages, with complete tooltips, A to Z~~ (0.10.9)
- ~~Alive like a film's butler: it reacts, keeps its word, thinks on its own time; the loudest setting is called MAX~~ (0.11.0,
  0.15.0)
- ~~"Build XYZ into yourself", in a repository of its own~~ (0.12.0); ~~it asks for and makes what it wants for itself~~ (0.15.0)
- ~~Competition: two AIs answer, a third judges; an agent ring; sub-agents; all of it in a running chat; `/help` with every
  command~~ (0.12.1)
- ~~Projects with threads and an agent, and a way to convert the old ones~~ (0.13.0)
- ~~A terminal screen like the web page, to talk to Kurooto and not to its AI's program~~ (0.14.0)
- ~~On calls it doesn't know who it is, and says it doesn't think~~ (0.14.1)
- ~~No once-a-day limits; they make a feature weak~~ (0.15.0: `/alive limits`)
- ~~A curiosity of its own: it wanders the web, partly around my work, and develops interests~~ (0.16.0); ~~wandering in the
  notes that already exist~~ (0.16.2)
- ~~Watching videos and Shorts~~ (0.16.0, with your Gemini key; not Instagram: it never signs in anywhere)
- ~~A faster voice at the desk~~ (0.15.0: `voice.listen.live_early`)
- ~~Live captions with the voice; readable messages; message buttons that fold; "Took in 11 new books" every morning; slow
  calls; calendar TypeError~~ (0.16.1)
- ~~The voice crackles and stops; the being's colours and hints don't stay; the camera thinks the screen is locked; removed
  projects come back; a site that says what Kurooto is now~~ (0.16.3)

Before that:
- ~~**Set up from what it sees, not from settings**: one pass over chat and the journal creates projects with whoever
  they're with ("got a project under Prof X": the project, its supervisor, and meetings from then on), classes from
  "every Monday at 9 I have a lab", routines, a deadline's course, subject aliases; one line to say so, and
  `/inferred` to undo. Alarms, calls and anything outward still need a tap.~~ (0.5.9 to 0.5.20: projects, meetings,
  classes, commitments, recurring quizzes, short names; a deadline's course from its title. 0.6.0: a thesis or
  dissertation, "my supervisor is Dr X", the person before "project", "on Mondays", "I've got", "I go running every
  morning"; a call with someone is never a routine. Rules alone are enough: no AI pass, nothing leaves the computer)
- ~~Local model on the graphics card without spilling onto the processor~~ (0.5.9: spilled models are unloaded and
  reload fully on the card; one too big is told once; `/models` shows the share)
- ~~Allow safe scripts for agents: named scripts, not a bare `python3`~~ (0.5.8: `agents.scripts`, full paths;
  shells and interpreters refused)
- ~~Check that every button works after a restart~~ (0.5.8: every button's prefix has a handler, checked by a test;
  one from a feature that's off says so)
- ~~Mail digest formatting: shorter, grouped by what needs you~~ (0.5.8: Needs you, Dates, Courses, Worth knowing; about 15 lines)
- ~~Mail about exams is read at once and turned into a schedule~~ (0.5.8: each exam of your subjects becomes a deadline with its time and room; details in the course note)
- ~~A legend for the dashboard's organic view~~ (0.5.8: press ? on the board)
- ~~Handwritten notes linked like any note~~ (0.5.8): a title from what's written, the subject and the lecture it
  was written in, links to the course page and the concepts on it, and its doubts kept findable (`/handwritten link`
  for older ones).
- ~~Learns from its own work, like Hermes Agent: after a request that took many steps, how it did it is saved as a
  skill; a skill improves when you correct its result; it searches its memory of past requests and calls; it suggests
  what's worth remembering~~ (0.5.8, the optional "Learns from its own work": `/history`, `/learned`; the design only,
  none of Hermes Agent's code)
- ~~PDF, Word and PowerPoint to Markdown with MarkItDown~~ (dropped: Books already reads PDFs page by page, with
  OCR for scans, and Classroom keeps text of Office files; the slow part of reading is the AI, not the conversion)
- ~~Drop attendance tracking entirely~~ (0.5.8; skipping a class still works). Exam season becomes an add-on, off by
  default (0.5.8).
- ~~After every call, a stronger model reads the transcript, does what slipped through and improves later calls~~
  (0.5.8, `/lessons`)
- ~~Study packs for one topic, with class material ahead of books~~ (0.5.8, `/studypack pota quiz on thermodynamics`)
- ~~Chat context polluted by other requests' answers~~ (0.5.8)
- ~~A Today page in the dashboard: alarm, due, reminders, check-ins, questions and journal with buttons, and one box for anything~~ (0.5.7)
- ~~A free Gemini key tries the next model of the family when one's daily limit is used up~~ (0.5.7)
- ~~Goodnight sets the wake-up alarm (it already did: /goodnight)~~ (0.5.4)
- ~~Renaming the assistant renames the Telegram bot and says so~~ (0.5.7)
- ~~A guide for AI agents to everything Kurooto, generated from the code (agent-guide.md in the reserve, and the settings guide)~~ (0.5.7)
- ~~Tools installed in ~/.local/bin are found after a reboot ("restic couldn't start")~~ (0.5.7)
- ~~The phone-app QR code always serves the latest app~~ (0.5.7)
- ~~State as Markdown an AI can open: alarms, deadlines, calendar, settings, add-ons and a guide to what it may do~~ (0.5.7)
- ~~Space keeper: old backups and leftovers cleaned off, so Kurooto never takes too much space (`/space`)~~ (0.5.7)
- ~~Every concept of a book integrated with the others in your notes, with good Obsidian links: reasons, relations, no vague links~~ (0.5.6)
- ~~Weaker model for bulk, stronger second look; agy and Claude Code together~~ (0.5.6)
- ~~Messages when Kurooto goes offline and comes back online~~ (0.3.0)
- ~~The setup wizard fills the whole window on desktops~~ (0.3.0)
- ~~Bring every feature of the earlier private version into the public app~~ (0.5.0)
- ~~A terminal like the author's, on every system: your AI's program, a shell, Kurooto chat, the log, a system monitor~~
  (0.4.0, 0.5.0)
- ~~Going offline also on network drops~~ (0.3.0)
- ~~A call fallback using the phone's own speech when Gemini Live is down~~ (0.5.1)
- ~~Links open in your default browser~~ (0.5.1)
- ~~Show and hide panes, search in Settings and Features, hide features~~ (0.5.1)
- ~~Metered-connection toggle~~ (0.5.1)
- ~~An AI request never gets stuck: cancel, watchdog, one at a time~~ (0.5.1)
- ~~Requests to agy no longer fall back to the free Gemini key, which ran out~~ (0.5.1)
- ~~"Call me now" and "due today" understood (weekday bug)~~ (0.5.1)
- ~~Phone rings through the laptop's own push, not only the Cloudflare call line~~ (0.5.1)
- ~~Ringtone picker lists ringtones; calls heads-up with the system ringtone; no crash on some phones~~ (0.5.4)
- ~~`kurooto sync` shows its status~~ (0.5.3)
- ~~Revision packs as PDF on every computer (the computer's own LaTeX when Tectonic isn't there); the Install button~~
  (0.5.5)
- ~~"Send me the files" sends the files, not their paths; several files as one zip~~ (0.5.5)
- ~~A study pack for another AI: notes, course files and a prompt in one zip (`/studypack`)~~ (0.5.5)
- ~~"Do I have any alarms?" answered at once~~ (0.5.5)
- ~~Classroom sync finds everything instead of needing repeated syncs~~ (0.5.5)
- ~~Home and research hubs, so notes aren't separate islands~~ (0.5.5)
- ~~A settings guide~~ (0.5.5, `docs/SETTINGS_GUIDE.md`)
- ~~Books in any folder depth, read on battery when forced, indexed in their own GBrain source~~ (0.5.5)
- ~~Claude Code as a full brain with the same reach as agy; `kurooto open` and the terminal use your own AI program~~
  (0.5.6)
- ~~Drop Codex~~ (0.5.6)
