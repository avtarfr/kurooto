# The dashboard

The dashboard is a page on your own computer at **http://127.0.0.1:8770**. It shows what Kurooto is doing, lets you
turn features on and off, change settings, pair a phone, and do everyday things (reminders, deadlines, the alarm, your
journal) on this computer. `kurooto open` opens it in your browser.

This page covers the dashboard, the morning page, the colours, `kurooto top` (the same board in a terminal) and the
two terminal features. For talking to Kurooto in general see [talking-to-kurooto.md](talking-to-kurooto.md).

- [Opening it](#opening-it)
- [Two designs: new and classic](#two-designs-new-and-classic)
- [Two layouts: dense and roomy](#two-layouts-dense-and-roomy)
- [The board (dense layout)](#the-board-dense-layout)
- [Study mode](#study-mode)
- [Ctrl+K: do anything from anywhere](#ctrlk-do-anything-from-anywhere)
- [The pages](#the-pages)
- [Search, hiding features, bigger panes](#search-hiding-features-bigger-panes)
- [Links to other sites](#links-to-other-sites)
- [The morning page](#the-morning-page)
- [Colours](#colours)
- [Keyboard shortcuts](#keyboard-shortcuts)
- [kurooto top: the board in a terminal](#kurooto-top-the-board-in-a-terminal)
- [Terminals (in the dashboard)](#terminals-in-the-dashboard)
- [Kurooto Terminal (a window of its own)](#kurooto-terminal-a-window-of-its-own)
- [When something looks wrong](#when-something-looks-wrong)

---

## Opening it

- Go to `http://127.0.0.1:8770` in any browser, or run `kurooto open` (it prints the address too). `127.0.0.1` means
  "this computer".
- If another program already uses port 8770, Kurooto takes the next free one (it tries 30 in a row). `kurooto paths`
  shows the state folder; `web.json` there says which port is in use. You can pick the starting port with the
  `web.port` setting (default `8770`; Settings → Dashboard, then restart Kurooto).
- The **setup** link in the top bar goes back to the setup page (`/setup`), for example to add more AI accounts to
  [About you](teaching-kurooto.md) or to restore a profile. While setup steps you skipped are waiting, it says
  **finish setup (N)** and opens the first of them.
- If Kurooto isn't running, the page can't load. Start it from your app menu (**Kurooto**) or with `kurooto on`.
- Leaving it open costs little: while the dashboard is in a background tab or a minimised window, Kurooto stops
  reading the computer and your notes for it, and catches up the moment you look again.

**Who can open it.** Only this computer: the page listens on 127.0.0.1 only. Every request needs a key that only the
page Kurooto serves gets, requests from other websites are refused, and the page loads nothing from the internet. On
Linux, where several people can be signed in at once, it also checks that the page and every request come from your
own user account, and refuses them when it can't tell.

## Two designs: new and classic

| Design | Looks |
|---|---|
| **new** (default since 0.5.19) | set in a sans-serif typeface (Public Sans, which comes with Kurooto: nothing is fetched from the internet), with figures that keep their width as they change; monospace only for the terminals, code and file paths. Rounded panes with their name and figures on a header line, a top bar with the name, a status line, **study**, **panes ▾** and the design button; thin-line graphs and bars in the palette's colours |
| **classic** | the look of 0.5.18 and earlier: everything in monospace, thin borders with each pane's name set into its top line, dotted graphs |

Both have the same panes, pages, keys, search and data, and both follow the palette ([Colours](#colours)).

**Switch:** the **classic look** button in the top bar (in classic: **panes ▾** → **new look**, or the top bar in the
roomy layout), or Dashboard → Settings → Look → `look.design`. It changes at once, without a reload, and every browser
gets it (it's a setting). *Undo:* switch back the same way.

## Two layouts: dense and roomy

| Layout | What it is | When you get it |
|---|---|---|
| **dense** (default) | one full-screen board; the pages open over the whole board | windows at least 1280 px wide and 600 px tall |
| **roomy** | the earlier layout: bigger panes and type, with the pages as tabs below | narrower windows get it by themselves; `look.layout` = `roomy` keeps it everywhere |

Both have the same pages, the same Alt keys, the same search and the same way of hiding features.

**Narrow windows** (a window tiled to half the screen, say 940 px of a 1920 px screen) get roomy. It shows every pane:
**STATUS** down the left, **NOTES** wide beside it, **SYSTEMS** and **BRAIN** under NOTES, and the pages as tabs across
the bottom. With the being as your board (`look.board` = `being`), the being takes the place of SYSTEMS and BRAIN (it
draws both), with NOTES and STATUS beside it. A BRAIN pane under 600 px wide keeps its region panel as a drawer (the ‹
at its right edge). If the window is too short for the panes, the page scrolls instead of squeezing them; under 900 px
wide they stack in one column. (Before 0.8.16 the roomy board left STATUS, SYSTEMS and BRAIN no height, and NOTES a
narrow strip, on long pages such as Features.)

Going narrow and back keeps what you had: the page open over the dense board shows as roomy's tab while the window is
narrow, and comes back over the board when it's wide again; with no page open, the board comes back without one. A
tab you pick while the window is narrow opens over the board when it's wide again (Features, Phone, Research, About
you and Settings; after another tab the board comes back without a page). (Before 0.8.17 the board came back with
Features, or roomy's last tab, open, and a page such as Chat closed.)

**Setting:** `look.layout` (`dense` or `roomy`), Dashboard → Settings → Look. The change shows at once.

## The board (dense layout)

Four panes: **STATUS** down the left, **SYSTEMS** and **NOTES** on top, **TERMINAL** below. A top bar shows Kurooto's
name and version, a short status line ("12 features on · 0 AI requests running · cpu 7%"), a **needs a look** badge
when something isn't working, an **update** badge when a new version is ready, and the **setup** link (the new design;
classic shows it only in the roomy layout and keeps **study** and **panes ▾** in the board's top-right corner).

### The being (the board since 0.8.9)

The board shows Kurooto as one body, drawn from what it's really doing; the panes below are still a click away (the
**panes ▾** menu: **board** being, three or classic, or any one pane filling the board, with Esc back to the being).

- **The mind** (the brain): each kind of work sparks in its own region: AI requests in the prefrontal cortex, plans
  beside it, what may reach you in the orbitofrontal cortex, speaking in Broca's area, memory in the hippocampus, and so on
  (the colours' key is top left). Click the brain to open it; click a region for its Brain parts (each with its switch)
  and the features that live there. The sparks show through the brain, in their own colours.
  **At rest** the brain keeps a low trickle of sparks, each from something Kurooto really does all the time: every
  reading of its body (every 2 seconds, more the busier your processor) in the insula, its own processor use in the
  thalamus, a scheduler timer that fired in its feature's region, notes that changed in the hippocampus, sound heard in
  the auditory cortex. Turn it off with `look.being_resting_sparks`; Remove animations and your system's reduced
  motion turn it off too. The fluid round the brain is a pale aqua.
- **The heart** beats faster the busier Kurooto has been in the last ten minutes. Its parts: the pacemaker (what runs
  next), the ventricles (AI requests running), the atria (answers), the aorta (the call line), the coronaries (upkeep:
  backups, updates, sync). Blood (tinted red) carries work out to the organ doing it and back when it reports.
  The vessels stay joined to their organs however you turn them; the brain's enter at its base, by the brainstem.
- **The nerves** leave the brainstem as the spinal cord, run down behind the heart and split into three: to the heart,
  the senses and memory. Each is a bundle of fibres with nerve cells along it; a signal (something heard, notes synced,
  an answer) lights its own fibres in its colour as it passes.
- **The senses**: the eye (your screen and activity), the coil (this computer: click it for every core, memory, swap,
  graphics, disks, battery and temperatures, live), the cilia (your phone in your hand), the cochlea (hearing: the call
  line and Voice), the canals (your phone's motion).
- **Memory** is your notes, in the NOTES map's neighbourhoods, each in a clear colour of its own, laid out by their links (the ones through a
  "Seen in" or a reading list too, a little fainter). Point at a note for its title; click it for a preview and **open it**.
- **Points of light** are the features, on the organ that does their work; they flare when the feature does something.
  Click one for its switch and all its settings, editable right there.

**Turning it:** drag an organ to turn it (a sense on its own); dragging empty space doesn't move anything. Wheel zooms,
right-drag pans. **Every part focuses:** click a region, a heart part, a sense, a neighbourhood, a note or a feature and the
view flies to it; it stays solid, glowing in its colour with a fine ring round it, and the rest of its organ turns to faint
glass so nothing hides it; Esc (or a click on empty space) goes back one level. **The brain's views** (top of the board
while the brain is open): **Solid** (the default), **Cutaway** (the top lifts off to show the inside) and **X-ray** (the
cortex as glass, the thalamus, hippocampus, caudate and corpus callosum inside). **H** (or **hints** top right)
hides the hints: the lines under each name, the help line and the colours' key (`look.being_hints`). **Mute** stops Voice
hearing and speaking. `look.being_theme`: `void` (its own faint colours on black) or `theme` (the page's palette; on a light
palette nothing glows, so the being stays visible). For plain white on black, pick `theme` with the Void palette.
(0.16.3, a fix) Its colours and hints are yours from the first moment: a page that drew it before the settings had come
used the defaults and stayed that way, so it looked as if your settings weren't saved.

**The voice lanes** at the bottom: YOU shows the shape of what you said to Kurooto; speech it heard that wasn't to it
(chatter, a call in the room) shows too, fainter, as "heard, not to Kurooto": only its loudness, never words. While
Voice listens, YOU is live: the microphone's loudness scrolls through it as you speak (the last six seconds, newest at
the right), settles into your turn's outline when the turn ends, and fades out when nothing has come for a moment and a
half. Turn the live trace off with `look.being_live_waveform`; Remove animations and your system's reduced motion keep it
still (it sweeps across instead of scrolling). Both lanes are smooth waveforms, older parts fainter.

**Brain's glance** (0.8.14, with Brain on): the being shows Brain's status. Its eyes shut while focus time is on or
it's asleep, a small number by the heart counts the messages it's holding, and a slow glow sits on the one deadline it's
uneasy about: click it to open the deadline (`look.being_status`). Click the held number to open the **Waiting**
page (0.9.1, Alt+W, `look.being_held_link`): every held message in full, why it waits and since when, with **Send now**
(they go out as the evening bundle would), the "while you were away" card ([face.md](face.md#when-you-step-away)), and
how many questions and proposals wait. Its own mood tints the fluid round the brain and sets
the heart's beat: a low mood is only dimmer and softer, never sad (`look.being_mood`). More: [mind.md](mind.md#one-being-its-status-temperament-and-knobs).

**The talk box** (bottom right, on every board; **Alt+K**): type to Kurooto as in chat; the answer prints in it.
Turn it off with `look.talk_box`. (0.9.1) What you type there and its answers also go to the **Desk** chat (Chat page,
phone app; `calls.chat_desk`), so an answer that comes after you closed the page isn't lost; it never goes to your chat.
`calls.chat_desk_history` (off) lets the talk box follow on from the Desk chat's recent turns.

### STATUS: this computer

A monitor like the program btop, the same as [`kurooto top`](#kurooto-top-the-board-in-a-terminal):

- **Header:** the date and time, how long the computer has been up, today's event count, the battery (percent, time
  left, watts) or "ac", Kurooto's mode ("saving battery" or "paused …"), the update and health badges, and three
  buttons: **pause 1h** (or **resume** while paused), **off** and **setup**.
- **CPU:** a history graph, every core with its own little graph, speed, load, temperatures and fans (where the
  computer reports them).
- **MEM:** used, cached, available, swap. **GPU:** use, its memory, temperature, power and a graph (needs NVIDIA's
  `nvidia-smi`, or an AMD card on Linux; a sleeping laptop graphics card isn't woken to ask).
- **NET:** download above the line, upload below, and totals. **DISKS:** how full, reads and writes per second.
- **PROCESSES:** the busiest programs. Click **cpu** or **mem** in the header to sort (this browser remembers it).
  Kurooto's own processes are marked ✦ (a dot in the new design).
- **STUDY TODAY:** minutes per subject, with the [Study tracker](books-and-study.md) on.
- **PROJECTS:** your git folders with each one's last commit, what isn't pushed yet and what's changed. List the
  folders in `look.projects` (default empty: the repositories you gave [Research](research.md)).

**pause 1h** pauses Kurooto for an hour (Telegram, if on, still answers and keeps what you send; see
[your-computer.md](your-computer.md)). **off** asks first, then turns Kurooto off completely: it stops, won't start at
sign-in, and your call line stops placing scheduled calls until you open Kurooto from your app menu or run
`kurooto on`. The page then only says that Kurooto is off.

### SYSTEMS: the features as living cells

Each feature that's on is a round cell around a beating core labelled with your assistant's name. Pulses run along
the lines between the core and the cells as messages, reminders and AI answers come and go. The hours of the day run
around the ring.

- **A cell's words** sit just outside it: its name and its figures. A feature that runs programs of its own shows
  their cpu and memory ("running · 2.1% · 140M"); one whose programs aren't running turns grey and dashed ("not
  running"); one whose programs only run now and then says "idle". Other features say what they did last ("last 4m
  ago") and when they run next ("next in 2h").
- **Hover over a cell** for its card: events in the last 2 minutes, its processes (cpu, memory, threads, uptime), the
  last event and the next scheduled time. Its nerve lights up and it swells a little. On a very crowded ring a few
  labels may hide; the card always works.
- **In the new design (0.5.21)** SYSTEMS is the largest pane on the board and looks alive: the core is a soft membrane
  with rims that each heartbeat runs out through, every feature is a small neuron whose branches grow with how busy it
  was over the last two minutes (oldest to newest, clockwise), and the nerves are tapered fibres, thick at the core
  and fine at the cell, that flash where a pulse arrives. Classic keeps its round cells and plain lines.

**Using it (both designs, new in 0.5.21):**

| To | Do |
|---|---|
| See what a feature is doing | point at its cell |
| Open its menu | click its cell, or Tab to it and press **Enter** (arrow keys move round the ring; **Esc** closes) |
| Send a pulse to it and back | **ping** in its menu (nothing happens to the feature: it only shows the motion) |
| Sync just that feature | **sync now** in its menu (notes sync, Classroom, calendar, research, the notes brain, backups) |
| Stop it messaging you, but keep it working | **quiet** in its menu; **undo** brings its messages back (it's the same as Calm's "Less of this") |
| Change its settings | **settings** in its menu: the Features page opens with its card |
| See everything it did | **activity** in its menu: the Activity page shows only that feature (**show everything** goes back) |
| Do something (Ctrl+K) | click the core |
| Turn the ring, zoom in | drag anywhere on the pane; scroll on it (dense layout). Both spring back when you let go |

With "reduce motion" set on your computer the cells and the core hold still (pulses still show what happens), and the
turn and zoom don't spring. A screen reader finds the features as a list of buttons, one per cell, each saying what
the cell shows.
- The pane's top line says how many features are on, how many aren't running, Kurooto's own cpu and memory, and
  whether the call line is linked.

**The four corner panels:**

| Corner | Shows |
|---|---|
| top left: **events** | the last five things that happened (newest first; fresh ones are bright) |
| top right: **your AI** | requests running or waiting (title, effort, how long, status), the last few finished ones, the local models loaded and their memory, and how many things are scheduled with the next one |
| bottom left: **today** | classes, calendar events, check-ins and calls still to come today ("now" when one is on), focus time and no-call holds |
| bottom right: **due** | what's due and how soon; overdue ones in red, ones under 24 hours in a warmer colour; "deadlines are off" when the feature is off |

**Folded panels and legends (new in 0.5.8).** To keep the board calm, the four corner panels, the NOTES legend and
the NOTES recent list are folded to their first line, with a count of what's hidden (`▸ 4`). Point at one and it
opens while the pointer is over it. Press **L** to open all of them (or fold them all again). This browser remembers
your choice; another browser starts folded.

### NOTES: a map of your notes

Every note in your notes folder is a dot; links between notes are lines. Notes are grouped into coloured
neighbourhoods by folder: each `sources/<subject>/` folder is one (in the kurooto notes layout, each subject folder
with a `course.md`), each research project (`projects/<name>/` or `research/<name>/`) is one, the other maps and hubs
are the hub ("Maps & hubs"), and any other note joins the neighbourhood most of its links go to (or "Other Notes").
Grouping works best with the zettelkasten notes layout (see [notes-and-concept-graph.md](notes-and-concept-graph.md)).

**Names on the map (new in 0.5.19).** At the usual zoom the map names its regions, the way a map names places: each
course by its course page's title ("MTH201 Linear Algebra") and each research project by its index note's title, in
the region's colour at the middle of its notes. A note's own name shows when you point at it, find it, light the
recent ones (**R**) or zoom in; zoomed in, course pages, hubs and projects are named first, then notes that link
across courses, then the best-linked. A book's index note (`<subject>/books/<book>`) is drawn small and named last:
once the [concept graph](notes-and-concept-graph.md) reads a book, hundreds of notes link to it from their "Seen in"
lines, and before 0.5.19 it took every label and the map read as a list of book titles. The region names step back
while you point at or search for a note.

**What you know, on the map (0.9.0, `look.notes_mastery`, on).** With Brain's model of what you know on
(`mind.tom.on`), concept notes get a ring over their neighbourhood's colour: green for one you know well, sand for one
partly known, and a double peach ring for one you're ready to learn next (its prerequisites are solid). Pointing at a
note says it in words ("Brain: ready to learn next"). It's worked out on this computer and read again every two
minutes; off, or with Brain off, no rings.

**Pointing at a note (0.6.1).** The note and the notes it links to (or that link to it) light up in full colour with
their names raised above everything else, placed so they never overlap (up to 24 neighbours' names, the course
pages, hubs and links you made first); everything else dims and the region names step aside. It eases in over
about a tenth of a second (at once with reduced motion). The keyboard does the same: **Tab** to the map, then the
**arrow keys** move to the linked note in that direction (or the nearest note that way), **Enter** opens it, **Esc**
lets go.

**"Seen in" links don't make hubs (0.6.1).** The links Kurooto writes to say where a concept was read (a concept
note's "Seen in", a book's or class note's "Concepts in ..." list, a course page's "From the books") are still drawn,
but they don't make a dot bigger or get its name shown first: a lecture note or a class post that many concepts were
read from stays a normal-sized dot. Its card says how many such links it has: "3 links (+152 from reading)".

**Research on the map (new in 0.5.21).** A research project's region is its folder's notes, the notes its index links
to, and the topics its line in the research hub (`maps/research.md`, or your layout's research hub) links to, together
with the lines indented under it. It's always named, however few notes its folder has: by its index note's title, or
the hub's line for it ("L96 parameterization" in `- [[projects/l96/index|L96 parameterization]]: ...`). Research
regions and their names are in the accent colour, their names a little bolder. Concept notes (`zettel/`) and any
other note outside a course or project folder join the region most of their links come from, a course or a project
(a tie goes to the course), so the cloud of concept notes splits into named topics; a note with no such links stays
unnamed ("Other Notes").

| To | Do |
|---|---|
| See a note's details | point at it: title, path, links, words, when it was edited |
| Walk the map with the keyboard | Tab to it, then the arrow keys; Enter opens the note, Esc lets go |
| Pin a note's card with its first lines | click it (click empty space to let go) |
| Open a note | double-click it (your default app for Markdown, or your own program: `notes.open_with`) |
| Zoom / move around | mouse wheel / drag empty space |
| Move a note | drag it |
| Find a note by name | `/` or **Alt+/** (or Ctrl+K → `find`), type, **Enter** jumps to the first match, **Esc** closes |
| Highlight notes edited in the last day | **R** (again, or a click on the "Recent" line it shows, turns it off). Notes edited in the last hour get a brighter ring |

The pane's top line counts notes, links and neighbourhoods. The legend (top right) lists the neighbourhoods with
their counts; the bottom-left list shows the notes you edited last. Both are folded until you point at them or press
**L**.

**Opening notes in your own program:** Dashboard → Settings → Notes → `notes.open_with`, for example
`kitty nvim {path}`, `code {path}` or `kurooto term -e nvim {path}`. `{path}` is the note (one argument even with
spaces), `{folder}` your notes folder; without `{path}` the note goes at the end. It runs as a program with
arguments, never through a shell, and the program must open its own window. If the program isn't there, the default
app opens the note. Empty (the default) uses your default app.

### TERMINAL: plain English right in the page

The bottom pane's border holds its tabs. With the [Terminals](#terminals-in-the-dashboard) feature on, there are real
terminals for your AI's own program (agy or Claude Code, one tab for each that's installed), a shell and Kurooto's
log. Without it, there's a **+ terminals** tab that explains the feature.

The tab named after your assistant (**kurooto**) is always there: type to Kurooto as in chat. Quick requests
("push the evening check-in by 30 min", "what's due this week?", "no calls till 6") answer at once; anything bigger goes
to your AI, and its answer prints here, not in chat. Its own words:

| Type | Does |
|---|---|
| `help` | a short list of what works here |
| `check` | whether every feature that's on is working (✓ or ✗ with why) |
| `jobs` | your AI's latest requests |
| `clear` or **Ctrl+L** | a clean screen |
| **↑** / **↓** | what you typed before |

An answer that takes longer than 30 minutes stops being waited for here; see it in the **AI jobs** page.

The pane's header (classic: its border) also lists the pages (today, activity, jobs, schedule, features, phone, research, you, settings),
each with its key letter underlined, and a reminder of the keys.

## Study mode

A calm board for studying: only your notes and the things that help you study. Everything else (STATUS, SYSTEMS,
the terminal, the panes menu) waits, untouched, and comes back exactly as it was when you leave.

**Switch it on or off:** **study** in the top bar (classic design: the board's top-right corner; it reads **leave
study** while it's on), **Alt+M**, Ctrl+K → `study on` / `study off`, or from chat or the kurooto tab
`/study mode on` / `/study mode off` (plain words work too: "study mode", "leave study mode"). The page follows at
once wherever you switch it. It stays on across reloads and in every browser (the setting `look.study_mode`).

What it shows:

- **NOTES**, large on the left: the map, with the chosen subject's notes lit and fitted to the pane. The note you
  pick from the list is centred with its first lines; double-click opens it.
- **STUDY**, on the right:
  - **Timer:** pick a subject, then **start**. A focus (25 minutes, `study.focus_min`) is focus time: calls and
    messages that can wait are held until it ends, and its minutes are logged to that subject in the
    [Study tracker](books-and-study.md#study-tracker). Then a break (5 minutes, `study.break_min`); after it the next
    focus waits for you. **pause** keeps what's left (the minutes so far are logged), **resume** goes on, **reset**
    ends it. The digits show in the tab's title while it runs. It keeps time with the page closed, and your chat says
    when a focus or a break ends.
  - **then leave Study mode:** tick it and Study mode ends when the focus ends, instead of a break
    (`study.timer_ends_mode`).
  - **Today:** minutes per subject.
  - **Due:** quizzes and exams (marked *exam*) and tasks in the next two weeks, and what's time to start
    ([Start-by dates](reminders-and-deadlines.md)).
  - **Recall:** with [Quiz](quiz-and-exams.md) on, up to three cards due for the subject from its exam-prep notes;
    click one to see it. `/quiz <subject>` practises them.
  - **Open** (0.9.0, `look.study_extras`, on): the subject's open doubts from the [Doubt queue](classes-and-timetable.md)
    (with it on), and with Brain's model of what you know on (`mind.tom.on`) the concept it thinks comes next for
    you (a concept not mastered whose prerequisites are; one of this subject's first, else "another subject"). Click it
    to find it on the map. Shown only when there's something to show.
  - **Notes:** the subject's course page, exam prep, doubts and class log, then its lecture and concept notes, newest
    first (wherever your notes layout keeps them).

| Setting | Default | Effect |
|---|---|---|
| `look.study_mode` | off | the board is in Study mode |
| `study.focus_min` | `25` | minutes of focus |
| `study.break_min` | `5` | minutes of break |
| `study.timer_ends_mode` | off | Study mode ends with the focus |
| `look.study_extras` | on | the Open box: open doubts and the next concept (0.9.0) |

The timer needs the Study tracker (and Subjects); without it, Study mode still shows your notes and what's due. A
focus never shortens a `/focus` of yours that lasts longer. `/study stop` (or "done studying") during a focus ends the
timer and logs the time. *Undo:* leave Study mode; reset the timer.

## Ctrl+K: do anything from anywhere

**Ctrl+K** (⌘K on a Mac) opens one line at the top of the board, from wherever you are (except inside a terminal,
where Ctrl+K belongs to the shell). Press it again, **Esc**, or click outside to close it.

| Type | Does | Example |
|---|---|---|
| `ask …` (or anything that isn't a verb) | sends it to Kurooto as if typed in chat | `what's due this week?` |
| `journal …` (or `j …`) | adds a line to today's journal | `j finished the lab report` |
| `note …` (or `. …`) | adds a line to today's inbox note | `. look up Sylow theorems` |
| `remind <when> <what>` (or `! …`) | sets a reminder; the time comes first | `remind 18:30 call mum`, `! in 20m tea` |
| `due <what> <when>` | adds a deadline; the time comes last | `due essay draft fri 17:00` |
| `alarm <time>` | sets the wake-up alarm | `alarm 7:30`, `alarm tomorrow 6:45` |
| `alarm skip [day]` | skips a morning (tomorrow if you name none) | `alarm skip friday` |
| `alarm off` | turns off the next alarm | |
| `alarm daily <time>` / `alarm daily off` | sets or turns off the daily alarm | `alarm daily 7:00` |
| `find <name>` | finds a note on the NOTES map | `find eigenvalues` |
| `open <page>` | opens a page: today, activity, jobs, schedule, features, phone, research, about, settings (the start of a name is enough) | `open set` |
| `study on` / `study off` | [Study mode](#study-mode) | `study on` |

How it behaves:

- As you type, a list shows what Enter would do. **↑ / ↓** pick a line, **Enter** does it, **Tab** puts the
  highlighted verb in front of what you typed.
- A bare word is completed first: `re` then Enter gives `remind `, with a hint of what to type. With something after
  the verb, Enter runs it and the line clears for the next one.
- What happened shows under the line ("Reminder set for 18:30", or why not). For an `ask` that goes to your AI, the
  answer arrives there too, with which AI answered, its effort and how long it took. It waits up to about 20 minutes;
  after that, look in the AI jobs page.
- Times for `remind`: `18:30`, `6pm`, `in 20m`, `in 2 hours`, `tomorrow`, `tomorrow 9am`, `friday 9:00`. Times for
  `due`: a weekday with a time (`fri 17:00`), `tomorrow` (with or without a time), a date (`2026-11-02`, or
  `2026-11-02 17:00`) or `in 3 days`.
- Every action is exactly the one the chat command and the AI's tool do, so they never disagree. A feature that's
  off says "… is off: turn it on in Features". The alarm needs [Phone calls](calls.md).

## The pages

In the dense layout the pages open over the whole board: **Alt** plus the page's underlined letter, a click on its
name in the TERMINAL pane's border, or Ctrl+K → `open`. **Esc** (or **esc back**, or a click on the page's name) goes
back to the board. In the roomy layout they're tabs under the panes.

| Page | Key | What it's for |
|---|---|---|
| Today | Alt+T | the day, with buttons |
| Chat | Alt+H | the phone app's chat, live: Kurooto's messages and answers with their buttons, Waiting for you, and a box to write in it ([below](#chat-alth)) |
| Activity | Alt+A | what happened, newest first (the last 80 events: names, counts and times, never message text) |
| AI jobs | Alt+J | AI requests: when, what, effort, how long, result, and **Cancel** on running or waiting ones; a running one's steps live and **Add to it** |
| Schedule | Alt+C | everything scheduled: reminders, check-ins, calls, syncs, digests |
| Features | Alt+F | turn features on and off, set them up |
| Plugins | Alt+L | (0.10.9) what you added to Kurooto and the official list: add, check, update, remove |
| Arena | Alt+X | (0.12.1) with Competition or Ring mode on: two AIs' answers side by side, a panel as it works ([Arena](arena.md)) |
| Phone | Alt+P | your call line, pairing a phone, a test ring |
| Research | Alt+R | paper sources, the digest, project repositories |
| About you | Alt+Y | your persona card and your profile, to read and edit |
| Settings | Alt+S | every setting, by plain name, grouped |
| Brain console | Alt+O | everything Brain keeps, read-only: decisions and why, the timeline, each part's settings, beliefs, plans... ([Brain](mind.md#the-brain-console-dashboard-and-phone)) |
| Face | Alt+E | Face presence: set up, enrol your face, the report, the live test, manage and forget ([Face presence](face.md)) |
| Projects | Alt+G | (0.10.0, `projects.chat.on`) each project's own context: its instructions (saved to `instructions.md` in your notes), files (drop them on the page), linked folders, memory (edit, forget, add), chats with **New chat here**, and its two switches ([Projects](projects.md)) |
| Memory | Alt+U | (0.9.0, `look.memory_page`) everything Kurooto keeps about you side by side: the memory ledger, open threads, what was set up from what you said, what it learned from its own work, topics you aren't interested in, Brain's model of you (with Wrong and Forget) and what add-ons keep, as counts. Each list's own command changes it, with Undo |

A link to `/#about` (what `/aboutme` in chat sends) opens the About you page directly; any page name works the
same way (`/#settings`).

### Today (Alt+T)

The day, and the everyday things done right there.

- **One box for anything** at the top. Plain words go to Kurooto as if typed in chat (an AI answer shows which AI
  gave it and how long it took). `j …` adds a journal line, `. …` a line to today's inbox note, `! 18:30 call mum` a
  reminder (`! in 20m tea`, `! tomorrow 9am gym`; the time comes first). Press Enter or **↵**.
- **Alarm** (needs the Morning alarm): what's set, a box to set one ("7:30", "tomorrow 6:45"), **skip tomorrow**,
  **turn this one off**, and **daily alarm…** / **change daily** (asks for a time, or `off`).
- **Classes:** today's classes, "(skipping)" on ones you skip. Each has **skip** (you're not going: the same as
  `/skip`, so calls may come then), or **going** on one you skip (the same as `/attend`); 0.9.0,
  `look.today_class_actions` (on) hides them when off.
- **Due:** the next three weeks; **done** ticks one off (and the `- [ ]` box in your notes when it came from one),
  **new date** asks for a date ("tomorrow 23:59"). An add box takes "essay draft fri 17:00" (when it's due goes last).
- **Reminders:** each with **+10 min** and **cancel**.
- **Check-ins:** today's, with **+30 min** and **skip** while they're still to come.
- **Waiting for you:** open questions, with a button per answer and **answer…** for your own words.
- **Journal:** today's entries and a box; **save** (or Ctrl+Enter) adds a "Journal HH:MM" section to today's daily
  note. It also says how many lines went into the inbox note today.

A part whose feature is off says so with a link to Features. Every button does exactly what the command or the AI's
tool does.

**Where things go:** journal lines go into today's daily note (`journal/<date>.md`, or `dailies/<date>.md` in the
zettelkasten layout). `.` lines go into one inbox note per day, `inbox/<date>-captured.md`, one timed line each. This
differs from `/note` in chat, which makes a new note per thought.

### Chat (Alt+H)

The phone app's chat on the dashboard (0.8.14): the same chats and messages as the app, live, so Kurooto's messages
aren't only in your chat apps. Needs [Phone calls](calls.md) on (the chat comes with the phone app); without
it the page says so.

- **The chats** down the left, as in the app: **Kurooto** (its own chat: reminders, check-ins, results, what add-ons
  say) first, then pinned ones and the latest. Each shows its last line, how many of Kurooto's messages you haven't
  read, and "working" while your AI answers in it. **+ new chat** starts one (named after its first words, as in the
  app); **rename**, **pin** and **delete** are at the top of an open chat. (0.10.0) A chat in a [project](projects.md)
  shows its project's name under its last line and at the top, where a list picks or changes its project; the list
  next to **+ new chat** picks the project a new chat starts in. (0.13.0) A project with [threads](threads.md) is a group
  of its own: its main chat, then its threads with a dot for how each stands, and the overview beside the open chat.
- (0.10.1) **How it looks**: the chats on the left (New chat, the project new chats start in, Search, your chats);
  the open chat in a centred column, your messages in soft bubbles on the right and Kurooto's as plain text beside its
  moss circle, with what it used ("Ollama on this computer · high") above and its run receipt below as quiet lines.
  Under a message, hover (or tap, on a touch screen) for its icons: copy, reply, ask again, edit, compare, what was sent,
  branch. The ⋯ at the top right holds call, continue in a terminal, export, save as PDF, keep in your files, rename,
  pin, archive and delete. The box at the foot grows as you write; its + attaches files, its lists pick the chat's AI,
  effort and model, and the round button sends (Enter) or, while the AI works on this chat, stops it. An empty chat
  shows a few of your prompts to start from.
- **The open chat**, newest at the bottom: your messages on the right, Kurooto's on the left with their title, their
  buttons (a tap does exactly what a tap in the app does, so a question settles everywhere), Why? and Less of this
  where the app shows them, files as links (a file from Kurooto opens from your call line, as on the phone; one you
  sent from the phone stays on this computer), quoted replies, and "edited" and "pinned" marks.
- **Answers as they're written, and Stop** (0.10.0, `dashboard.chat_stream`, on): while an AI that can stream
  (Claude Code, a Gemini key, Ollama, an OpenAI-compatible service) answers, a dashed bubble at the foot of the chat
  fills in; the finished answer takes its place. agy's answers come whole. **stop** at the top of a working chat
  cancels the request, ending a running AI program with everything it started. Your phones get the finished answer.
- **Talk to it** (0.10.3, `dashboard.chat_voice`, on, with Voice notes): the microphone by the send button. Click,
  say your message, click again: it's recorded here (2 minutes at most), heard as a voice note ("Heard: …"), and
  answered in the chat; with `dashboard.chat_speak` the answer is read aloud by one of your browser's on-device voices
  (never an online one). The microphone is used only between your two clicks.
- **Ask again** (0.10.0, `dashboard.chat_again`, on): **again** under an answer asks the message it answers once more
  (under your own message, that message), without a second copy of it in the chat; the new answer comes in below. The
  chat's AI and effort apply as set at the top, so switch the AI first to ask another one. A message sent with files is
  asked again by sending it again.
- **Edit and ask again** (0.10.0, with `dashboard.chat_again`): **edit** under your own message changes it (within
  the 15 minutes messages can be edited, everywhere) and asks the new words again; the earlier answer stays above.
- **What was sent** (0.10.0, `jobs.inspect`, on): **context** under an answer opens a side panel: which AI and model
  answered, its effort and time, each AI it tried, the order it would have tried them in, about how many tokens went
  in (characters / 4, an estimate), and the exact text it got: your message as the AI saw it (with the chat's earlier
  turns), the project's part, the remembered items, Kurooto's own docs, and the whole context, plus the tools it could
  use. Only the last 50 requests since Kurooto started are kept, in memory, never on disk. (0.10.1) The remembered
  items it was sent are listed one by one, each with **forget**: that item is forgotten everywhere (as
  `/memory forget`), so no later request gets it.
- **Your prompts** (0.10.0, `dashboard.chat_prompts`, on): `/` and a few letters in an empty message box offers the
  prompts `/prompts` lists (your notes' `prompts` folder and your add-ons'); Enter or Tab puts one in the box with its
  first `<fill this in>` selected. (0.10.1) Then Tab and Shift+Tab move to the next and previous `<...>` spot, until you
  send it.
- **Artifacts** (0.10.0, `dashboard.chat_artifacts`, on): **open** on a code block shows it beside the chat. Its
  versions are every block in that language in this chat's answers (earlier / later), with copy and download; HTML
  and SVG get a preview in a sealed frame (no scripts, nothing from this computer). **save** keeps it in your files
  (your files folder's inbox, or the notes' inbox without one); on LaTeX, **PDF** compiles it the safe way skills do
  (no shell escape; a fragment gets a plain article around it), keeps the PDF and its .tex where LaTeX documents go,
  and opens the PDF. If it fails, the first errors are shown with their lines. (0.10.1) **edit** changes it in place:
  **keep as a new version** adds your edit to its versions (on this page until you save, download or send it), and
  **send to the AI** puts it in the message box as a code block for the AI to work from. A Mermaid diagram gets a
  **preview**, drawn here (no scripts or links in diagrams) in the same sealed frame.
- **Call me about this** (0.10.1, `chat.handoff`, on): **call** at the top of a chat of your own rings you now (held by
  your no-call rules like any call you ask for); the call starts from that chat's last turns, and when it ends what was
  said goes into the chat ("On the call: ...") and its AI context, so typing on afterwards follows on. In Telegram,
  `/chat use <number>` carries a chat on there the same way.
- **Continue in a terminal** (0.10.0, `dashboard.chat_handoff`, on; needs Terminals on): **terminal** at the top of a
  chat writes the chat so far to a file on this computer and opens a terminal tab running agy or Claude Code (the
  chat's AI when it's one of those, else the one you use first), told to read it and carry on. In a project it's also
  told where the project's instructions are. Each hand-off replaces the last "from a chat" tab.
- **Compare** (0.10.0, `dashboard.chat_compare`, on): **compare** under your message lets you tick two or three AIs
  set up here; each gets the message, and their answers sit side by side, titled with the AI's name.
- **Branch** (0.10.0, `dashboard.chat_branch`, on): **branch** under any message starts a new chat, "<name>
  (branch)", with this chat's messages up to there, its project, AI and effort, and the AI remembering those turns, so
  you can try another direction without losing this one. The copies stay on this computer; your phones get the new
  chat and what's said in it from then on.
- **Search, export and archive** (0.10.0): a box above the chats searches every chat's messages (all the words you
  type, any case, newest first; a match opens its chat at that message; `dashboard.chat_search`). **export** at the top
  of a chat downloads it as a Markdown file (`dashboard.chat_export`). **archive** takes one of your chats off the list
  without deleting it; it waits under **archived (n)** and comes back by itself when a new message arrives in it
  (`dashboard.chat_archive`). All of it reads and writes only on this computer.
- (0.10.1) Beside **export**: **PDF** opens a print view of the chat, formatted as here with its maths, for the
  browser's Print or "Save as PDF" (allow pop-ups for the dashboard if it's blocked); **keep** saves the chat's
  Markdown in your files (your files folder's inbox, or the notes' inbox without one).
- **Which AI answers** (0.10.0, `chat.pick_brain`, on): a chat of your own has two lists at the top, the AI that
  answers in it (the ones set up on this computer, your main AI first) and how hard it thinks (auto, low, medium,
  high). (0.10.1) With an AI picked, a third list picks its model: the ones it's set up with, or **other…** to type
  one in. Its messages run on that model; if another AI has to stand in, that one uses its own. In any chat, Telegram too, start a message with **@claude**, **@gemini**, **@agy** or **@local** (or **@opus**, **@sonnet**, **@haiku**: Claude Code with that model, 0.10.4) to send just
  that message to that AI (the @name is taken off; an @word that names no AI stays as you wrote it). Kurooto's own chat
  is shared with Telegram, so it takes the @name only.
- **Formatted answers** (0.10.0, `dashboard.chat_markdown`, on): Kurooto's messages show as they're meant to read:
  headings, lists, quotes, tables, bold and italics, links, code blocks with their language and a **copy** button, and
  maths typeset from LaTeX (`$...$` and `\(...\)` in a line, `$$...$$` and `\[...\]` on their own) with the KaTeX
  copy Kurooto ships, so nothing is fetched from the internet. A price like "$5 and $6" stays text. Your own messages
  stay as you typed them. Off: plain text, as before.
- **The page's height:** the messages fill it, with the box to write in at the bottom (before 0.8.17 they were a
  short box of about 170 px with the rest of the page empty).
- **Waiting for you:** the app's open questions and approvals above the chat, with a button per answer, **answer…**
  for your own words, **later** and **dismiss**. An answer here is the same as one on the phone: the question goes from
  your phones, Telegram and the Today page too.
- **Write** in the box at the bottom: **Enter** sends, **Shift+Enter** is a new line. It goes to Kurooto in the open
  chat exactly as a message typed in the app (the same commands and plain-English requests, the chat's own AI context
  carries), and your phones show it as yours. **reply** under a message quotes it, and a reply to a reminder or a
  check-in goes to the feature that sent it, as in chat.
- **Attach pictures and files** (0.9.0): paste a picture (**Ctrl+V**, a screenshot or a copied image), drop files
  anywhere on the page, or pick them with the paperclip beside the box. They wait above the box with a small preview,
  their name and size; **×** takes one off. They go with your next message (or alone, with no words), up to 10 at a
  time and 20 MB each. Your AI gets them the way it gets a photo or a file you send in chat:
  told where each one is, and a picture as a picture (Claude Code and agy open it; a Gemini key or an Ollama model that
  reads pictures gets it with the request). A picture is told by what's in it, not its name: a file called `.png`
  that isn't a picture isn't attached. They're kept on this computer in Kurooto's state folder (`chat-files/`), never
  in your notes, until you delete them; your phones see the message with each file's name and size, not the file.
  `dashboard.chat_attach` turns attaching off.
- **Live:** new messages, answers, "working" and what's waiting appear without reloading. Opening a chat marks it read
  on your computer, and a chat you read in the app shows as read here. Since 0.8.16 reading here clears the phone's
  unread badge and notification for that chat too (at once when the app is connected straight to your call line, else
  the next time it catches up).

**What is and isn't shown:** what the app's chat holds: everything you wrote in the app or on this page, the answers
to them, and Kurooto's own messages when they go to the app's chat (always without Telegram; with Telegram, when
`notify.app_chat` is on). What you send on Telegram, say to Voice, or type in the talk box or the terminal isn't kept
in the chat, so it isn't here (an answer to it is, when it goes to the app's chat too).

**Older messages** (0.16.11, `dashboard.chat_history`, on): a chat opens at its latest 50 messages, and the ones
before load as you scroll up (or with **Earlier messages** at the top); the terminal does the same. They're kept on this
computer. Search and export cover all of them, and deleting a chat or a message removes it there too. A button on an
old message is gone (what it did has expired); links stay. Off: each chat shows its last 100 messages of the past 7
days, as before. The phone app keeps its own last 300 of each chat and isn't changed. Messages that were already
dropped before 0.16.11 don't come back by themselves.

Nothing new leaves your computer: the page is behind the dashboard's key like every other page, and what you write or
tap reaches your phones through your call line, as when you use the app. A file you attach goes to the AI you picked,
as one sent in chat does. `look.chat_page` turns the page off.

### Activity, AI jobs, Schedule

- **Activity** lists the last 80 events as they happen. Events never hold what you typed, only names, counts and
  times.
- (0.10.0) A running request on **AI jobs** shows its last six tool uses as they happen (`jobs.live_steps`, on;
  0.10.1: how long it has run, and each step's time since it started), and
  an **Add to it** box (`jobs.nudge`, on): what you type there ("also update the tests") goes to the AI with its next
  tool use's result, whatever AI it is. One that takes no more steps never sees it, so for a short answer just ask again.
- (0.10.1) **Usage and limits today** on AI jobs: requests per AI today, each limit Kurooto knows (used of limit, a
  bar, when it resets; "used up, back at ..."), and any AI or Claude account sitting out a limit until when, while
  the next one in the order takes its requests (`brain.fallback`). It refreshes once a minute; `/usage` says the same.
- (0.10.1) A waiting request has **run next** (it goes before the rest of the queue, once power, limits and the
  internet allow it), and **Coming up** under the list shows what's scheduled next (all of it on Schedule). How many
  requests run at once: `jobs.parallel` (per lane: `you` your own, `bg` and `chk` automatic work; 1 each by default,
  at most 4), and `jobs.per_brain` caps one AI (`{"agy": 1}`), in Settings.
- **AI jobs** lists requests with **Cancel** on running and waiting ones (a running agent program is stopped with what
  it started). The same as `/jobs` in chat. Its **from** column (0.9.0, `look.jobs_source`, on) says where each
  came from: Telegram, the phone chat (a link that opens that chat on the Chat page), the talk box or terminal, voice
  at the desk, a routine, or "by itself" for work Kurooto started.
- **Schedule** lists what's coming with its time.

### Features (Alt+F)

Redrawn in 0.10.9, with Plugins and Settings, on one plan: sections down the left, short rows, and a search box.

- **On** lists what's running. The other sections list what's off, by what it's for (Talk to it, Your day, Study and
  classes, Notes and books, Research and projects, Google, How it thinks and learns, Keeping it running). Each row has
  a switch, or **Set up** when something is missing, and says where its data goes ("Stays here", "Your AI", "Google").
- **Everything about it is in its tooltip.** Rest the pointer on a name, move to its **i** with Tab, or tap the **i**:
  what it does, what leaves your computer, what it needs, what turning it off does, and its name in commands. A
  tooltip is never cut short; it scrolls when the window is small. Esc closes it.
- **Click a row** for its panel on the right: turn on or off, set up, its form, its parts, a link to its settings, and
  **Hide from the list** (see [hiding features](#hiding-features)).
- Setup steps you skipped and anything that isn't working are listed at the top, with **Fix** where Kurooto can.

Prefer the old page? Turn off `look.new_pages` (Settings → Dashboard and terminal). It covers Features, Plugins and
Settings together, and stays for one release. The rest of this section describes the old Features page; its buttons do
the same things.

A card for every feature: what it does, what leaves your computer (in a different colour) and a button. The features
that are on come first; the count beside the search box says how many are on. Telegram, which connects on the setup
page, has **Connect on the setup page** while it isn't connected.

| Button or part | Does |
|---|---|
| **Turn on** | turns it on (a feature that needs another one says which, e.g. "Skills needs Chat first") |
| **Turn off** | turns it off at once; its data stays. A feature others need says "turn off X first" |
| **Set up** | installs or connects what it needs, with a progress log; the result (✓ or ✗) stays on the card. Links in the log (such as Cloudflare's sign-in) are clickable |
| A form on the card | the detail it needs: a calendar link, a repository and token, a folder, Google's client file (paste it or pick the file), then **Save**. **Copy** buttons copy values for Google's setup pages |
| **Open Google sign-in** | appears after Save for Google features; sign in, and the card turns on by itself (it watches for up to 15 minutes) |
| Switches on a card | a feature's own parts, e.g. [Exam season](quiz-and-exams.md)'s parts |
| **hide** / **unhide** | takes an off feature off this page (see [hiding features](#hiding-features)) |
| **Finish setting up** box | at the top: the setup steps you skipped for now, each a link back to its step on the setup page (see [getting-started.md](getting-started.md#the-setup-wizard-step-by-step)); a step leaves the box once it's done |
| **Needs a look** box | at the top: what isn't working, with a **Fix** button where Kurooto can fix it (see [your-computer.md](your-computer.md)) |

The Phone calls card also lists its three steps (a Gemini key, a Cloudflare account, pairing) and has a box for the
Gemini key. The Mail digest card links the **Confidential mail** page (mail summarised on this computer; see
[google.md](google.md)). Features from [your add-ons](add-ons.md) are listed separately at the bottom, under "Your
add-ons".

### Plugins (Alt+L)

(0.10.9; before, "Your add-ons" at the bottom of Features.) Plugins are what you add to Kurooto yourself.

- **Installed:** each with its switch, where it came from (the official list, a link, your own folder) and, in its
  panel, the exact version it's pinned to, **Check for an update** and **Remove**. One that didn't load says why.
- **Official:** plugins listed by Kurooto that you don't have. **Add** shows its card first: what it does and which
  sites and programs it may reach. Nothing is added until you say yes to the card.
- **Add from a link:** paste a repository's address; the same card comes first.

A plugin's code runs inside Kurooto, so add ones whose author you trust. More in [add-ons.md](add-ons.md).

### Phone (Alt+P)

Needs [Phone calls](calls.md) on. It shows your call line's address and whether this computer is connected to it.

- **Pair a phone:** a QR code to scan with the phone. The page that opens offers the Android app or Add to Home Screen
  (iPhone), then pairing. The code works for 15 minutes; the page also shows the code and a link. `/phone` on
  chat does the same.
- **Ring my phone (test):** rings every paired phone (only while connected).
- **Paired phones:** name, kind, whether notifications are on, for an Android phone whether it's **connected**
  straight to your call line (0.7.0; when it isn't, ntfy.sh carries its messages), when it was paired, and **Remove**.
- **On the phone:** **Show Systems and the Notes map in the Android app** (0.7.0, off at first): this board's SYSTEMS
  and NOTES map in the app, sealed for each phone (see [phone-app.md](phone-app.md#systems-and-the-notes-map-on-the-phone)).
  Turning it off drops your call line's copies.
- **ntfy.sh (the fallback):** how many rings or messages ntfy refused this week. ntfy limits each internet address and
  counts a free account the same way, so only a paid ntfy plan's token helps; paste one here if you have it (**Remove**
  goes back to none; your call line is updated with it by itself). With the app connected you don't need it.

Details are in [phone-app.md](phone-app.md).

### Research (Alt+R)

What you work on, your paper sources (quick picks, arXiv fields, bioRxiv, medRxiv, PubMed, any journal's feed, with
keywords and a **Preview**), the digest's schedule and size, **Send a digest now**, and the code repositories whose
commits go into your project notes. All of it is explained in [research.md](research.md).

### About you (Alt+Y)

First your **persona card**: what to call you, tone, length and things to avoid, with **Save card** and a preview of
exactly what goes along with every AI request and call. It starts empty; a part that would give Kurooto feelings, a
backstory or "I missed you" is left out when you save, and the page says which
([teaching-kurooto.md](teaching-kurooto.md#your-persona-card)). Then your profile (`about-me/profile.md` in your notes), in an editor: **Save** keeps the previous version beside it
(`profile-<date>.md`), **Revert** goes back to what's saved, and **Preview In brief** shows exactly the part that goes
along with every AI request (the section under `## In brief`; a warning shows when there is none). With no profile
yet, the page links to the setup page's About you step. See [teaching-kurooto.md](teaching-kurooto.md).

### Settings (Alt+S)

Since 0.10.9 every setting has a plain name ("Quiet hours", not `availability.night`) and a control that fits it: a
switch, a list, a number with its unit, a time, a folder. The sections on the left are grouped under You, Reaching you,
Study, What it knows and Kurooto.

- **What a setting does:** rest the pointer on its name, or tap its **i**. The tooltip holds the whole entry: what it
  does, every value it takes (with its limits), the format when there's one to keep to (`HH:MM`, a full path, JSON), the
  default, when you'd change it, what it costs or sends out, what it needs, and its raw name.
- **The order** is A to Z. The box at the top right changes it to by topic, for Features and Plugins too (`look.sort`).
- **Search** looks through names, raw names and the whole entries, in every section at once.
- **Changed by you** lists everything that differs from how Kurooto comes, each with its default and **Reset**.
- A feature's settings show once it's on.

With `look.new_pages` off you get the old page, described below. What's saved is the same.

Settings are grouped by section. The page shows the core sections (you, notifications, availability, updates, AI,
questions, look, power, notes, files, AI limits (`quota`), health checks, AI jobs, sources for answers, skills in other
AI programs (`agents`), this computer (`hardware`), the dashboard's port (`web`), and **Starting**) and the sections of
each feature that's **on**. A feature's settings appear once you turn it on.

- **Change one:** tick a box, pick from a list, or type a value and leave the box (Tab or click elsewhere). It saves at
  once and says "Saved." right under that setting. A setting that takes one of a few values (your AI, its fallback,
  `brain.classify`, `updates.mode`, `updates.channel`, `power.on_battery`, the layouts) is a list to pick from. Lists
  and groups (like `["status"]` or `{"night": "23:15"}`) are shown whole in a box of several lines and typed as JSON;
  if what you typed isn't valid, it says so under the setting and saves nothing.
- **What a setting does:** the line under each setting says it in a sentence (hovering its name shows the same). Click
  that line for its whole entry: what it does, its values and default, when you'd change it, what it costs or sends
  outward, and what it depends on, with a link to it in the [settings guide](settings-guide.md). The search box looks
  through those entries too, so "battery" finds `power.on_battery`, and an entry that matched opens by itself.
  `look.settings_guide` off hides those lines (and the search keeps to the settings themselves).
- **Go back to a default:** type the default value back (every default is in the
  [settings guide](settings-guide.md)), or delete that line from `settings.json`.
- **Starting** has its own choice (when you log in, or on Linux when the computer starts) and says what it did.
- **Settings not on the page** (the features that are on, which the Features page changes, and Telegram's pairing:
  `telegram.chat_id`, `telegram.allowed_users`, `telegram.api_base`) are in `settings.json` in Kurooto's settings
  folder (`kurooto paths` → config), like every other setting. It holds only what you changed; a dotted name like
  `brain.main` is `{"brain": {"main": "…"}}`. Restart Kurooto after editing the file by hand (`kurooto stop`, then
  `kurooto start`).
- Secrets (keys, tokens) are never on this page or in `settings.json`.

## Search, hiding features, bigger panes

### Search

Features and Settings each have a search box at the top. Press **/** or **Ctrl+F** while the page is open (Ctrl+F a
second time is the browser's own find). It filters as you type, ignoring case; every word has to be found somewhere.

- Features are found by name, description, privacy line and their settings. A card found only by a setting says which
  ("its settings: deadlines.ping_h").
- Settings are found by section, name, help text and current value. Each section keeps only the settings that match,
  laid out as without a search (before 0.8.17 one that wasn't its section's first could end up squeezed down the
  right edge).
- The words found are marked, with a count ("3 of 41 features"), or "nothing matches".
- **Esc** empties the box.

### Hiding features

A feature that's off has **hide** on its card: it leaves the Features page and nothing else changes (Telegram, the
setup page and everything else still know it; it stays off). A feature that's on always shows. **Show hidden (N)** at
the bottom lists hidden ones with **Unhide**, and a search still finds them, marked *hidden*. Turning a hidden feature
on from a search unhides it.

**Setting:** `look.hidden_features` (default `[]`). *Undo:* Unhide, or empty the list.

### Bigger panes and the panes menu (dense layout)

- **Fill the board with one pane:** click its name (⤢) or double-click its border. **Esc** or its name again brings
  the others back.
- **panes ▾**, in the top bar (classic: the board's top-right corner), hides STATUS, SYSTEMS, NOTES or TERMINAL (one always stays) and the
  others take the room. It also lists the pages with their keys, and **show them all**.
- What's hidden is the setting `look.panes` (e.g. `["status"]`), so every browser shows the same.
  *Undo:* panes → show them all, or empty `look.panes`.
- Only what's on screen is drawn, so a hidden pane costs nothing.

## Links to other sites

Links to other sites (Google sign-in, a token page, Cloudflare, AI Studio, the guides) open in this computer's default
browser, even when the dashboard is in another browser's app window. Kurooto's own pages stay where they are, and
Ctrl-, Shift-, Alt- or ⌘-click still opens a link in the browser you're in. If the default browser can't be reached,
the link opens here. On Linux and macOS a `$BROWSER` you've set is used.

**Setting:** `look.links_in`: `default` (the default browser) or `here` (the browser showing the page).

## The morning page

`http://127.0.0.1:8770/morning` shows today's plan from your daily note ("## Plan for today"), with your classes
(skipped ones marked), calendar, what's due soon, **Time to start** (from [Start-by dates](reminders-and-deadlines.md)),
check-ins, open questions, the next alarm and today's study hours. **Open today's note** opens the note itself. It is
read-only and refreshes every 5 minutes.

The [Morning alarm](calls.md) opens it in your browser when it rings, if this computer is awake (`alarm.open_page`,
default on). Without a plan yet it says so: with Chat on and the alarm set, one is drafted 20 minutes before the alarm.

## The Proposals page

`http://127.0.0.1:8770/proposals` (the **proposals** link at the top of the dashboard, and on the Help with your
project card) lists every change the AI proposed and is waiting for your OK: its title and summary, the files, whether
its checks passed, and the whole diff, coloured (added lines green, removed red). A proposal that deletes files says so
in red at the top. **Apply**, **Discard**, and **Change** with a box for what you want different; applied ones keep an
**Undo**. With Help with your project on, a box at the top asks the AI to work on one of your projects (those you let
it help with). Under the list, **What I tidied** (folded) lists the [duplicates Kurooto sorted out by
itself](notes-and-concept-graph.md#duplicates-sorted-out-by-themselves) in the last 30 days, each with **Undo**; it's
hidden while there are none. [Projects and proposals](proposals.md) has the details.

## Colours

Kurooto's pages (setup, dashboard, morning page, and the terminal colours) come in three palettes of its own, and
in well-known named themes:

| Palette | Looks |
|---|---|
| **kuro** (default) | deep greens |
| **rose** | the pinks of earlier versions |
| **system** | this computer's own accent colour and light or dark mode, followed as they change (within half a minute, without reloading) |
| a named theme | Catppuccin, Tokyo Night, Rosé Pine, Gruvbox, Nord, Dracula, Everforest, Kanagawa or Solarized, in the project's own colours |

Where **system** looks, best first: on Linux, Material You colours made from your wallpaper by matugen, then pywal,
then KDE's accent colour, GNOME's (47 or later) and your GTK theme's; on Windows the accent colour and app mode
(Settings → Personalization → Colors); on macOS the accent colour and appearance. When nothing is found, the pages look
like kuro until something is. Dashboard → Settings → Look says what was found.

**Your own colours file:** `look.theme_file` = the full path of a kitty theme (lines like `background #1a1110`) or a
matugen or pywal `colors.json`. It's used instead of the desktop's colours and switches the palette to system.

Text always stays readable: a colour that would be hard to read on its background is made lighter or darker until it
passes the WCAG AA contrast level (4.5:1). The dashboard is always dark; the setup and morning pages follow light or
dark mode. Your call line's pages on the phone stay green.

### Named themes

Each theme is a family with a dark flavour and a light one. The dashboard and the terminals are always dark, so they
use the dark flavour you pick; the setup and morning pages use the family's light flavour when your browser is in
light mode. Pick one on the setup page's **Colours** (under "Or a named theme", with a few of its colours) or in
**Settings → Look → `look.palette`** (the dots under it show the dashboard's colours and the light pages').

| `look.palette` | Dashboard and terminals | Light pages |
|---|---|---|
| `catppuccin-mocha`, `catppuccin-macchiato`, `catppuccin-frappe` | Catppuccin Mocha, Macchiato or Frappé | Catppuccin Latte |
| `tokyonight-night`, `tokyonight-storm`, `tokyonight-moon` | Tokyo Night, Tokyo Night Storm or Moon | Tokyo Night Day |
| `rose-pine`, `rose-pine-moon` | Rosé Pine or Rosé Pine Moon | Rosé Pine Dawn |
| `gruvbox` | Gruvbox Dark | Gruvbox Light |
| `nord` | Nord | Nord Light (Nord's own colours as Nord describes them for light designs: Snow Storm backgrounds, Polar Night text) |
| `dracula` | Dracula | Alucard |
| `everforest` | Everforest Dark (medium) | Everforest Light (medium) |
| `kanagawa-wave`, `kanagawa-dragon` | Kanagawa Wave or Dragon | Kanagawa Lotus |
| `solarized` | Solarized Dark | Solarized Light |

The colours are the projects' own, exactly as they publish them. Kurooto still keeps text readable: where a theme's
colour is too faint to read as text on its background (common in light flavours, and in Solarized and Nord), that
colour is made a little darker or lighter, keeping its hue, until it passes 4.5:1; backgrounds and lines are never
changed. The developer notes ([core.md](../dev/core.md#colours-palettes-and-named-themes-corepalettepy-corethemespy))
list every colour that moved.

Credits (the palettes, under their own licences; Kurooto copies only the colour values):

| Theme | By | Source | Licence |
|---|---|---|---|
| Catppuccin | the Catppuccin org | [catppuccin/palette](https://github.com/catppuccin/palette) | MIT |
| Tokyo Night | folke (from enkia's Tokyo Night) | [folke/tokyonight.nvim](https://github.com/folke/tokyonight.nvim) | Apache-2.0 |
| Rosé Pine | the Rosé Pine org | [rose-pine/palette](https://github.com/rose-pine/palette) | MIT |
| Gruvbox | morhetz | [morhetz/gruvbox](https://github.com/morhetz/gruvbox) | MIT/X11 |
| Nord | Sven Greb | [nordtheme/nord](https://github.com/nordtheme/nord) | MIT |
| Dracula | the Dracula Theme org | [dracula/dracula-theme](https://github.com/dracula/dracula-theme) | MIT |
| Everforest | sainnhe | [sainnhe/everforest](https://github.com/sainnhe/everforest) | MIT |
| Kanagawa | rebelot | [rebelot/kanagawa.nvim](https://github.com/rebelot/kanagawa.nvim) | MIT |
| Solarized | Ethan Schoonover | [ethanschoonover.com/solarized](https://ethanschoonover.com/solarized) ([altercation/solarized](https://github.com/altercation/solarized)) | MIT |

| Setting | Default | Effect |
|---|---|---|
| `look.palette` | `kuro` | `kuro`, `rose`, `void`, `system` or a named theme (above); the dashboard reloads to take it |
| `look.motion` | `drift` | Void's background: `drift` (slow colour fields), `still` or `off` |
| `look.dust` | `true` | Void's background: the few twinkling specks |
| `look.theme_file` | empty | a colours file to use instead of the desktop's |

Also on the setup page's "Your computer" step (**Colours**). *Leaves your computer:* nothing.

## Keyboard shortcuts

Shortcuts don't fire while you type in a box, and inside a terminal the terminal keeps its own keys (Alt+F is a word
forward in a shell, Ctrl+K is the shell's). On a Mac, Option+letter in a text box types a character instead of opening
a page.

| Keys | Does | Where |
|---|---|---|
| **Ctrl+K** / ⌘K | open or close the do-anything line | anywhere outside a terminal |
| ↑ ↓, Tab, Enter, Esc | pick, complete, run, close (in the Ctrl+K line) | Ctrl+K |
| **Alt+T** | Today | |
| **Alt+H** | Chat (the phone app's chat) | |
| **Alt+A** | Activity | |
| **Alt+J** | AI jobs | |
| **Alt+C** | Schedule | |
| **Alt+F** | Features | |
| **Alt+L** | Plugins (0.10.9) | |
| **Alt+X** | Arena, with Competition or Ring mode on (0.12.1) | |
| **Alt+P** | Phone | |
| **Alt+R** | Research | |
| **Alt+Y** | About you | |
| **Alt+S** | Settings | |
| **Alt+O** | Brain console | |
| **Alt+E** | Face (Face presence) | |
| **Alt+U** | Memory (0.9.0) | |
| the same Alt key again | closes that page | dense layout |
| **Esc** | closes the panes menu, then the open page, then gives back the panes when one fills the board | dense layout |
| **Alt+M** | Study mode on or off | anywhere outside a terminal |
| **Alt+1** … **Alt+9** | switch the terminal pane's tabs (roomy: the Terminals tab's) | not in Study mode |
| **Alt+/** or **/** | find a note on the NOTES map (Enter jumps, Esc closes) | `/` only outside Features and Settings |
| **/** or **Ctrl+F** | the search box | Features and Settings pages |
| **Esc** | empties the search box | Features and Settings |
| **L** | open or fold every corner panel and legend | the board |
| **R** | highlight notes edited in the last day (Recent) | the board, while the NOTES map is showing (not while you type in a box) |
| **Enter** | send (**Shift+Enter**: a new line on the Chat page) | the kurooto chat tab, the Today box, the Chat page |
| **↑ / ↓** | earlier lines you typed | the kurooto chat tab |
| **Ctrl+L** | clear the chat tab | the kurooto chat tab |
| **Ctrl+Enter** (⌘Enter) | save the journal entry | Today page |
| click a pane's name, or double-click its border | fill the board with it; again (or Esc) to go back | dense layout |

## kurooto top: the board in a terminal

`kurooto top` shows the same board in any terminal (Windows 10 and later, macOS, Linux), laid out like btop: this
computer (processor history and every core, speed, load, temperatures and fans, memory and swap, the graphics card,
network down and up graphs, disks, the battery, the busiest processes) beside Kurooto (running or not, the battery
mode, the call line and its heartbeat, Kurooto's own process and the features' programs, today, what's due, AI
requests, what's next, study today, projects, recent events), with lights for Kurooto, Telegram and the call line,
today's event count and a trace that beats with each event.

| Key | Does |
|---|---|
| `q` (or Esc, Ctrl+C) | quit |
| `r` | refresh now |
| `c` | sort processes by cpu |
| `m` | sort processes by memory |

- `kurooto top --once` prints one screen and exits (for scripts, or a terminal that can't redraw).
- Its colours are your palette, in true colour where the terminal has it. `NO_COLOR=1 kurooto top` turns colours off.
- What a computer can't tell is left out: most Windows and Mac computers give no temperatures or fans; live
  graphics-card figures need `nvidia-smi` (or an AMD card on Linux).
- It only reads, so it's safe to run while Kurooto is busy.

`kurooto logs` shows the end of Kurooto's log (`-n 200` for more lines); `kurooto logs -f` keeps following it
(Ctrl+C stops).

## Terminals (in the dashboard)

**What it does.** Real terminals inside the dashboard: your AI's own program (agy or Claude Code, started in your notes
folder as you'd run it yourself; one tab for each that's installed, the one you use first), your usual shell
(PowerShell on Windows), `kurooto ask` (plain English, as in chat) and Kurooto's log.

**Turn it on:** Dashboard → Features → Terminals → Turn on. **Only turn this on if you're the only person who uses
this computer:** anyone who can open your dashboard can type into these terminals.

**Using them.** In the dense layout they're tabs in the TERMINAL pane's border; in roomy, a **Terminals** tab.
**Alt+1**, **Alt+2** … switch between them. Each starts the first time you open it. They keep running when you close the
page and show where they were when you open it again. One that ended starts again when you press a key in it, or with
**restart** (ends the program in that terminal and starts it again).

**Limits.** On Linux a terminal request from another user account is refused on purpose, and if the computer can't tell
who is connecting (no `/proc/net/tcp`), terminals refuse everyone. What you type into your AI program's terminal goes
to that program's service, as when you run it yourself.

**What leaves your computer:** nothing by itself.

**Turn it off:** Features → Terminals → Turn off (the terminals end).

## Kurooto Terminal (a window of its own)

**What it does.** Kurooto in a real terminal window of its own. The first tab is **Kurooto's own screen** (0.14.0, below):
you talk to Kurooto there and use the dashboard's pages. Then your shell, Kurooto's log and `kurooto top`, a tab each.
Your AI's own program (agy or Claude Code) and the plain chat (`kurooto ask`) are tabs you can add. Everything is in
Kurooto's colours.

### Kurooto's screen in the terminal (0.14.0)

`kurooto home` opens it in any terminal; it's also the window's first tab. It shows the same chats as the dashboard and the
phone app, live: write in one and it's in all of them.

- **Chat.** Your chats on the left, with projects and their threads; answers come in as they're written, with their
  buttons. Drop a file on the window to attach it. `/` lists every command. Point at a message for copy, reply, ask again
  and branch.
- **Pages** along the top: today, activity, jobs, schedule, features, plugins, settings, projects, memory and what's
  waiting for you. Features turn on and off there, and each setting shows the values it takes and how to type them.
  What needs a card to read first (adding a plugin) or a diff (the AI's changes) opens on the dashboard.
- **Formulas** (0.16.5). LaTeX in a message is laid out in characters: fractions, roots, sums with their limits, matrices,
  cases, lined-up equations. `$…$`, `$$…$$`, `\(…\)`, `\[…\]` and `\begin{align}` all work, in what you write too. One it
  can't read stays as LaTeX. Copy gives you the message as it was written.
- **Its brain and its eyes**, beside the chat (both since 0.16.6). The brain turns slowly, and the part that does what
  Kurooto is doing lights up. The big eye follows your mouse, and looks at the line while you type. It's shut while Kurooto
  sleeps, your focus time is on or Kurooto isn't running. Each of the ten small ones is a kind of work and lights up only
  when Kurooto does it; the words underneath say which. Each has its switch: `terminal.screen_brain`,
  `terminal.screen_eyes`.
- **Talking aloud** (0.16.7, `terminal.screen_voice`, with [Voice](voice.md) on). When a talk starts, a panel opens at the
  bottom of whatever page you're on: whether it's listening, thinking or speaking, the sound as a wave (yours in one
  colour, Kurooto's in another), what you said and what it's saying. It goes a few seconds after the talk. **Alt+V** keeps
  it there, and then it also says when it's muted, or not listening and why. In it you can mute Kurooto or stop it
  talking. Your words appear when you've finished a sentence, not while you say it. Talk in the room that wasn't for
  Kurooto moves the wave while the panel is open, but is never written. When it heard you and didn't answer, it says why
  (0.16.8): you weren't facing the camera, or it didn't sound meant for it. While it's muted the top bar says so, on every
  page.
- **The time** in big figures, with the day; under it what Kurooto is doing now and what's on today.
- **A smaller window** gives the room to the chat: under 140 columns the brain, eyes, clock and day go (the time moves
  to the top bar), under 90 the list of chats too. In a low one the brain goes first, then the eyes; your day stays.

| Key | Does |
|---|---|
| **Enter** · **Shift+Enter** (or Ctrl+J) | send · a new line |
| **Alt** + the underlined letter | that page (**Alt+H** is chat) |
| **Ctrl+K** | go to any page or chat |
| **Ctrl+N** · **Ctrl+B** | a new chat · show or hide the chats |
| **/** · **Enter** (on a page) | search it · do the first button (turn on, change) |
| **Esc** | back to chat |
| **Alt+X** | stop the answer being written |
| **Alt+V** | keep the voice panel open, or put it away |
| **Alt+Q** | mute or unmute the voice (0.16.8) |
| **Ctrl+Q** | close the screen; Kurooto keeps running |

**Turn it on:** Dashboard → Features → Kurooto Terminal. It then appears in your app menu (Start menu, Launchpad,
your Linux launcher) as **Kurooto Terminal**. If there's no terminal program at all, **Set up** gets one.

**Open it:**

| Command | Does |
|---|---|
| `kurooto term` | the whole window |
| `kurooto term --shell` | just your shell in Kurooto's colours (also **Kurooto Shell** in the Linux app menu, and Windows Terminal's **Kurooto** profile) |
| `kurooto term -e CMD` | one window in Kurooto's colours running CMD |
| `kurooto term --print` | shows what it would open, opens nothing |
| `kurooto term --install` | gets kitty and fish into Kurooto's own folder |
| `kurooto term --default on/off/status` | make it your default terminal, undo, or say whether it is |

**Per system:**

| | What it uses |
|---|---|
| Linux, macOS | **kitty**: yours if you have it, otherwise `kurooto term` offers once to get the official kitty into Kurooto's folder (about 45 MB, no admin, checksum checked). Tabs switch with Alt+1 to Alt+9 on Linux, Cmd+1 to Cmd+9 on a Mac. Your own `kitty.conf` is read first and never changed. Without kitty, each tab opens in a window of your usual terminal. |
| Windows | **Windows Terminal** (built into Windows 11; free in the Microsoft Store for Windows 10). Turning the feature on adds Kurooto's profiles and colour scheme (no admin); chat, top, logs and your AI appear in Windows Terminal's new-tab menu. Without Windows Terminal, each tab opens in a console window. |
| The shell | **fish** if you have it; otherwise `kurooto term` offers once to get the official fish into Kurooto's folder (Linux 3 MB; Mac the 17 MB fish app, not installed system-wide). If you say no, your own shell (PowerShell on Windows). |

**Settings that matter** (Dashboard → Settings → Kurooto Terminal, once it's on):

| Setting | Default | Effect |
|---|---|---|
| `terminal.tabs` | `["home", "shell", "logs"]` | the tabs, in order: `home` (Kurooto's screen), `shell`, `logs`, `top`, `chat` (plain chat), `agent` (Claude Code or agy) |
| `terminal.screen` | on | the first tab is Kurooto's own screen; off: the window as it was before 0.14.0, with your AI's program first and `kurooto top` beside it |
| `terminal.screen_eyes` | on | its eyes on that screen, under the brain |
| `terminal.screen_brain` | on | its brain on that screen |
| `terminal.screen_motion` | on | the brain and the eyes move while the window is in front |
| `terminal.screen_clock` | on | the time in big figures; off: small, in the top bar |
| `terminal.screen_voice` | on | the voice panel while you talk aloud; off: only the captions |
| `terminal.opacity` | `1` | kitty's background, 0.2 to 1. Solid by default, whatever your own `kitty.conf` says |
| `terminal.top` | `tab` | `tab`: a tab of its own; `left`: a column beside the first tab; `off` |
| `terminal.shell` | `auto` | fish if you have it, else yours; or a program such as `zsh` or `pwsh` |
| `terminal.font_size` | `11` | the font size |
| `terminal.kitty` | on | Linux and macOS: off uses your usual terminal, a window per tab |
| `terminal.default` | off | make Kurooto Terminal your default terminal |
| `terminal.default_opens` | `shell` | what "open a terminal" gives while it's your default: `shell` or `layout` (the whole window); `kurooto term` always opens the whole window |

**Your default terminal** (off unless you turn it on):

| | What changes | Undo |
|---|---|---|
| Linux | Kurooto Shell (or Kurooto Terminal with `default_opens` = `layout`) goes first in `~/.config/xdg-terminals.list`, which newer GNOME and many window managers use for "open a terminal". Your keys and window manager config aren't touched: bind a key to `kurooto term --shell` yourself. | `terminal.default` off or `kurooto term --default off`: the list goes back exactly as it was (or just Kurooto's line comes out if you've changed the list since) |
| Windows | Windows Terminal's default profile becomes **Kurooto** (a backup of its `settings.json` is taken first) | the same: `settings.json` goes back from the backup, or just the default profile if you changed other things since |
| macOS | nothing to change: keep Kurooto Terminal (in your Applications folder) in the Dock | nothing to undo |

Backups of anything Kurooto changed are in the state folder under `terminal/backups`.

**What leaves your computer:** nothing.

**Turn it off:** Features → Kurooto Terminal → Turn off. The app-menu entries and Windows Terminal profiles are
removed and "default terminal" is undone. kitty or fish that Kurooto got stay in its folder until `kurooto uninstall`.

## When something looks wrong

| What you see | What to do |
|---|---|
| The page won't open | Is Kurooto running? Start it from the app menu or `kurooto on`, then `kurooto open`. If the port moved, `web.json` in the state folder says which one. |
| "reconnecting…" in a pane's top line | Kurooto stopped or is restarting; the page reconnects by itself. |
| "Kurooto didn't answer (is it running?)" on Today or Ctrl+K | the same: start it, then try again. |
| A feature's settings aren't on the Settings page | Turn the feature on first; its section then appears. |
| "That isn't valid; it wasn't saved" | A list or group must be valid JSON, e.g. `["pe"]` or `{"night": "23:15"}`. |
| "needs a look" badge | Click it (or open Features): the Needs a look box says what, with a Fix button where Kurooto can fix it. |
| Corner panels show only one line each | They're folded on purpose (0.5.8): point at one, or press **L** to open them all. |
| Ctrl+K does nothing | The cursor is inside a terminal (Ctrl+K belongs to the shell there): click the board first. |
| An Alt key types a character on a Mac | You're in a text box: click outside it first. |
| The NOTES map shows everything as "Other Notes" | Neighbourhoods come from `sources/<subject>/`, `maps/` and `projects/` folders (the zettelkasten layout); with other folders, notes join by their links. |
| Double-clicking a note opens the wrong program | Set `notes.open_with` (e.g. `code {path}`), or empty it for the default app. |
| The system palette doesn't use my colours | Settings → Look says what was found; changes show within half a minute. Point `look.theme_file` at a kitty theme or a matugen or pywal `colors.json`. |
| The Terminals tab says it's off, or a terminal won't type | Features → Terminals → Turn on. On Linux, a terminal from another user account is refused on purpose. |
| Kurooto Terminal opens separate windows instead of tabs | kitty (Linux, macOS) or Windows Terminal isn't there: `kurooto term --install`, or Windows Terminal from the Microsoft Store. `kurooto term --print` says what it found. |
| "kitty didn't start" | kitty needs a graphics driver with OpenGL 3.3 (some virtual machines lack it): set `terminal.kitty` off. kitty's own message is in `terminal/kitty.log` in the state folder. |
| Kurooto Terminal's tabs or colours look old in Windows Terminal | Close every Windows Terminal window and open it again. |

## What the board shows (?)

Press `?` anywhere on the board (not while typing) for a card that explains it: the beating core is Kurooto itself
(faster when busier); each cell is a feature that's on, breathing faster when busy and flashing when something
happens; a dot along a nerve is something arriving (into the core) or Kurooto acting (out to a cell); a ripple is news
for no one feature; a grey dashed cell isn't running. In NOTES each dot is a note (bigger with more links), lines are
links and colours are neighbourhoods (one per course or subject folder). It also says what Study mode is. `?` again
or Esc closes it.

**Processor numbers (0.5.21).** Every processor figure on the board is a share of the whole machine, over a steady window: the CPU total, each process in Processes, "kurooto" in the SYSTEMS header (Kurooto and every program it started: the AI reading your books, the call server, your terminals) and each feature cell's. 100% would be every core busy, so they add up and never pass 100%.
