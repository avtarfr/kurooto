# Alive

*New in 0.11.0. Off until you turn it on (Features → Alive). It needs [Brain](mind.md).*

Without it, Kurooto mostly speaks on a timetable: the morning plan, check-ins, reminders. With it, Kurooto reacts when
something happens, does what it said it would, talks like itself, and can think on its own time. Each part has its own
switch (Settings → Alive).

## How much it speaks up: Quiet, Normal, MAX

One control, on the Alive page (Alt+V), in Settings or by `/alive max`:

| | What it brings up |
|---|---|
| **Quiet** | only what really can't wait; the rest is kept for when you talk |
| **Normal** | what matters, and a call when it can't wait |
| **MAX** | everything worth knowing as it happens, calls sooner, and (0.15.0) no more limits that only keep it quiet or small |

Focus, classes, the night and your call rules hold at every level: it never rings in class, and it wakes you only for
something that matters a great deal and can't wait until morning.

### What MAX lifts

*New in 0.15.0, on (`alive.no_limits`).* Kurooto had many small caps: three nudges a day, one worry a day, two duplicates
a morning. At MAX they go away or get much bigger; on Normal or Quiet they're back at once. `/alive limits` and the Alive
page show each with its normal value and the one that holds now. A value you set yourself always stays yours, and
`/alive limits off` keeps the limits at MAX too.

| Limit | Normal | MAX | Setting |
|---|---|---|---|
| Small human touches a day: a worry, a find, a feeling | 3 | no limit | `mind.gate.touches_per_day` |
| Sentences a week about how it feels | 3 | no limit | `mind.gate.feelings_per_week` |
| Messages a day by itself (Brain) | 12 | no limit | `mind.gate.max_per_day` |
| Messages an hour by itself (Brain) | 3 | no limit | `mind.gate.max_per_hour` |
| Messages a day by itself (Calm) | 6 | no limit | `notify.calm.messages` |
| Things that can win its attention at once | 3 | 6 | `mind.workspace.capacity` |
| Longest a message waits for a good moment | 90 min | 20 min | `mind.workspace.max_hold_min` |
| Hours before a waiting message goes to the evening bundle | 6 | no limit | `mind.workspace.fold_h` |
| Greetings at the desk a day | 3 | no limit | `face.greet.per_day` |
| Time between two greetings | 60 min | 20 min | `face.greet.gap_min` |
| How long you must be away for a greeting | 20 min | 10 min | `face.greet.after_absent_min` |
| Days of silence before it asks how you are | 2 | 1 | `availability.absence_days` |
| A call you miss rings again after | 3, 6 min | 3, 6, 15 min | `calls.realert_min` |
| Time between two steps of its thinking | 20 min | 10 min | `alive.think_min` |
| How much of an AI's daily limit its own work may use | 70% | 90% | `quota.background_pct` |
| Exploring its own questions, a night | 20 min | 90 min | `mind.play.minutes_per_night` |
| Dream cards a night | 3 | 10 | `mind.dream.cards_max` |
| Duplicates to settle in one morning message | 3 | 8 | `dreaming.consolidate_max` |
| Lines about you to settle in one morning message | 3 | 8 | `dreaming.fold_max` |
| Guesses about you in one morning message | 1 | 4 | `dreaming.fold_inferred_max` |
| Facts it keeps a night | 3 | 10 | `learning.remember_max` |
| Ideas from the nightly look back | 3 | 6 | `retro.max_proposals` |
| Lessons it takes into a call | 12 | 30 | `calls.lessons_max` |
| Longest spoken answer at the desk, in characters | 800 | 2000 | `voice.speak.max_chars` |
| Quiet seconds before a desk conversation closes | 8 | 15 | `voice.listen.close_s` |
| Requests at once: yours, its own, its checks | 1, 1, 1 | 3, 2, 2 | `jobs.parallel` |
| Agents in a team | 4 | 6 | `jobs.agents_max` |
| Rounds in a loop | 4 | 10 | `jobs.loop_rounds` |
| Longest loop | 30 min | 120 min | `jobs.loop_minutes` |
| Project threads at once | 3 | 6 | `threads.at_once` |
| Project threads a day | 20 | 100 | `threads.a_day` |
| AI requests a project makes a day | 60 | 300 | `threads.ai_a_day` |
| Longest request: usual, hard | 15 min, 30 min | 30 min, 60 min | `brain.timeout_min` |
| Adds a plugin it made for itself without a tap, when it needs only its sandbox | no | yes | `selfbuild.add_itself` |
| Share of your AI's window for reading at night | 60% | 80% | `integrate.share_pct` |
| Notes linked a day | 40 | 120 | `integrate.garden_per_day` |
| Copies sorted out a day | 3 | 10 | `integrate.duplicates_per_day` |
| Notes sorted a night | 20 | 60 | `sorter.per_night` |
| Papers in a digest | 8 | 15 | `research.max_papers` |
| Reply drafts a day | 5 | 15 | `reply_drafts.per_day` |
| Looking at Classroom | every 3h | every 1h | `google.classroom_every` |
| A message you leave unanswered counts against its kind | yes | no |  |
| A kind you mostly leave unanswered goes quiet for two weeks | yes | no |  |
| One thing at a time after you wake, for | 15 minutes | 5 minutes |  |
| Between two worries or excitements | 1 day | none |  |
| How sure it must be to say one | 80% | 60% |  |
| The same worry again after | never | 3 days |  |
| Mentions a day before a subject is worn out | 3 | 8 |  |
| Days before the same event may come up again | 14 | 2 |  |
| Things kept for when you next talk | 8 | 30 |  |
| Hours they're kept | 36 | 96 |  |
| Between two hellos at the desk | 45 minutes | 15 minutes |  |
| Length of a hello, in characters | 200 | 350 |  |
| Things in a hello | 1 | 2 |  |
| Questions it follows at once | 5 | 12 |  |
| Steps on one question | 12 | 30 |  |
| Steps with nothing new before it lets go | 2 | 4 |  |
| How long a thought stays on its mind | 14 days | 60 days |  |
| It tells you when it settles a question of its own | no | yes |  |
| Questions it explores a night | 3 | 20 |  |
| Days before it explores the same one again | 14 | 3 |  |
| Lessons from a day | 3 | 8 |  |
| Times you ask about something before it wonders about a note | 3 | 2 |  |
| Days before a subject comes back in the morning | 30 | 7 |  |
| Curious lines, and lines from the past, a morning | 1 | 3 |  |
| How old something from the past may be, in days | 10 to 30 | 3 to 365 |  |
| Between two warnings that the plan is at risk | 6.5 days | 1.9 days |  |
| Requests looked at as possible skills a day | 5 | 20 |  |
| Skills written a night | 2 | 5 |  |
| Between two looks at a project with news | 1 day | 4 hours |  |
| Threads it may start in one look | 2 | 4 |  |
| Questions from its AI requests waiting for you | 3 | 8 |  |
| Rounds of tools in one request with an API key | 16 | 40 |  |
| Tries at a plugin before it gives up | 3 | 6 |  |
| Between two looks at what it would like for itself | 2 days | 4 hours |  |
| Things it wants at once | 1 | 4 |  |
| Plugins of its own | 6 | 25 |  |
| Start-by nudges a day | 3 | no limit |  |
| The same “start a session here?” again after | 1 day | 3 hours |  |
| Unsure notes your AI settles a night | 8 | 20 |  |
| Clear copies of notes merged a day | 6 | 20 |  |
| Second opinions on duplicates a night | 8 | 20 |  |
| Second looks at lines about you a night | 8 | 20 |  |
| Lines your AI looks at in one pass | 10 | 20 |  |
| Between two walks on the web | 4 hours | 45 minutes |  |
| Between two walks through your notes | 5 hours | 1 hour |  |
| How much it must want to tell something, 1 to 5 | 4 | 3 |  |
| How long a find waits for a good moment before it's a message | 6 hours | 45 minutes |  |
| Between two “Huh.”s at the desk | 3 hours | 20 minutes |  |
| Between two digs into its obsession | 20 hours | 2 hours |  |
| Between two looks back at what it told you | 1 day | 6 hours |  |
| Before the same shared memory comes up again | 21 days | 7 days |  |
| Of the calls you start, one in this many opens with something of its own | 3 | 2 |  |
| Between two new things on its bench | 12 hours | 2 hours |  |
| Between two versions of one | 20 minutes | 5 minutes |  |
| Between two bets it offers | 4 days | 1 day |  |
| Bets running at once | 2 | 6 |  |

**What stays, at every level,** because it protects something: the night, sleep, class, focus time and deep work; a call
you declined isn't repeated; one change to its own settings a night, so you can tell which one helped; the trial it goes
through before it may act alone; what a night may cost with an API key; the hours of your graphics card; giving up after
the same failure three times; ten minutes for a quick request; and everything about health, money and other people.

Two more things change at MAX: a message you just don't answer no longer counts against its kind (only "Less of this" does),
and your requests can run side by side, though one chat always stays in order. Looking at Classroom every hour starts with
the next start of Kurooto.

## What it reacts to

- **A deadline was moved** by Classroom, your calendar or a note (not by you): what it was, what it is now.
- **Work no longer fits** before it's due, by [Start-by](reminders-and-deadlines.md)'s estimate.
- **It's time to leave** for an event with a place: set how long you usually need (`alive.leave_min`, 0 until you do).
- **A request failed**: it starts it again once by itself and tells you, if it hadn't done anything yet.
- **A thought of its own** changes something today (see below).

For each, it looks at how much it matters, how soon, whether you can do something about it now, and where you are. Then
it does nothing, keeps it for when you next talk, says it at the desk, sends a message, or calls. Every one is raised
once. `/alive` and the Alive page list the last ones, each with why it came that way.

## Where it thinks you are

`/where` answers in one line, with the reason: asleep, just woke up, in class, walking, out, at the desk, on the phone,
or away. It's worked out from the senses you have on: Brain's sleep and activity, Face presence, your phone's screen,
motion and places, and your timetable. The Alive page says so when one of them has given nothing for a day, and how often each settled the answer in the last
two weeks. It decides when to speak and how. It stays on this computer and is never told to
an AI.

## The hello

When you sit down, one short spoken hello with **the one thing that matters now**: "Morning, Sam. Problem set 3 is due
at 18:00 today." When nothing matters, it only says hello the first time a day. It replaces the list in Face presence's
greeting (`alive.hello` off brings that back). With someone else in view it says nothing about you.

## It does what it says

"I'll check that tonight" becomes a real task: at that time your AI gets the promise and what was said around it, does
it, and the result comes to you. If it can't be done, it says so. The Alive page lists what it still has to do.

## One conversation, one current thing

The last things you dealt with (a file, a request, a call) are remembered for six hours, wherever they were. "Summarise
that file", said at the desk, finds the one you sent from the phone; a call knows what you were just working on.

## Its character

Calm, dry, warm underneath, a bit curious and a bit chaotic, and not too much of any of it. It has opinions and gives
them with the reason, asks when something really makes it curious, and says so once when you're wrong; then it's your
call. It isn't human and doesn't pretend to be, but it has days of its own and talks about them. Its feelings are the ones
[Brain](mind.md) computes from what really happened. They show in how it talks, and it no longer sends messages like "I'm
uneasy about ...". Your persona card comes first.

**On calls too** (0.14.1): who it is comes first in what the voice model is told, on the phone and in a live talk at the
desk, so "what are you thinking about?" gets a real answer.

## Thinking on its own

*Off until you turn it on: it uses your AI's limits.*

It follows up to five questions of its own, twelve at MAX (0.14.1: mostly about the world, whatever grabs it; one at most is around your
projects and courses, and none is about deadlines or installs). Every 20 minutes at most (10 at MAX), day and night, it takes one
step: looks one thing up, or works one thing out. Your requests always go first.

- Two steps with nothing new end a question.
- A conclusion goes to a fresh reader (your other AI, if you have two) that tries to break it. Broken twice, it's marked
  as not settled.
- It interrupts you only when a conclusion changes something today. The rest waits on the Alive page and in `/thoughts`.
- **What's on its mind comes along** to your chats and calls (0.14.1, `alive.share`, on), so it can bring something up when
  it fits. Ask "what have you been thinking about?" and it answers from what it really thought.
- An answer it can't use makes it wait longer before the next try, up to six hours, and a question that never gets a
  usable answer ends (0.14.1).

**What it uses.** Up to 72 steps a day at 20 minutes, shared between your AIs. A question's step is one request; a walk
(0.16.0) is three to six, one through your notes (0.16.2) up to five. With everything on, count on about 125 requests a
day on Normal and 350 at MAX. It can't see how close Claude is to its limit until Claude says so; then it uses your other AI until the reset. Raise `alive.think_min` to use less.

**On one AI only** (0.16.10, `alive.brain`, empty): `/alive ai agy` runs all of its own time on Antigravity, and `/alive ai all`
goes back to your AIs in turns. No other AI steps in: when that one is at its limit or signed out, its own time waits.

**Never in these requests or searches:** your health, money, mood, chat exports, or other people's details. A question
that looks like one is dropped, and searches may not name you.

## What it does with its own time

*New in 0.16.0. It comes with thinking on its own; each has its switch.* It used to follow questions only. Now it also goes
out, gets hooked, builds, bets and argues, and picks what's most due, with a bit of chance.

**It goes for walks** (`alive.walk`). Chance deals it a few pages: Wikipedia's oddities, old and new Hacker News, two dozen
magazines, videos, something near what it liked before, and now and then something from your field. It takes the one that
pulls, reads, and goes on from there, up to four pages. Kurooto opens each page itself and keeps one line from it; a line
that isn't really on the page is thrown away, and a walk with none didn't happen. Then your other AI thinks it over.
`/walks` shows them; `/walk` or "go for a walk" sends it out, `/walk eels` sends it there.

**It wanders in your notes** (0.16.2, `alive.roam`; needs a [concept graph](notes-and-concept-graph.md) with a dozen notes).
Chance lays a few concept notes in front of it: one untouched for months, a new one, one nothing leads to, one near what
it has been on out there. It takes the one that pulls, sees where that leads, and goes on, up to four notes. Then your
other AI thinks over what hangs together there that nobody wrote down. That comes along to your chats and calls, may
become a question it follows, and now and then is worth telling you. `/roams` shows where it's been; `/roam` or "wander
in my notes" sends it in, `/roam tipping points` sends it there.

- **Two notes that don't agree** become a question it follows until it knows which one is right. Both lines must really
  be in the notes, else it's dropped.
- **A link nobody drew** it draws itself when it's sure (`alive.roam_links`), with the reason, in the Links section. It's
  in `/tidied` with Undo, and one you undo isn't drawn again. Nothing you wrote is changed.
- **What your AI sees:** concept notes only. Never one marked private, never one outside the folders it may read, and no
  line that looks like it's about your health, money, mood or a password.

**Something gets hold of it** (`alive.obsession`). When walks keep leading back to one thing, it's hooked: it digs for better
and better sources until three digs find nothing new, then says what it came away with. One at a time. `/obsession`.

**It has views, and stands by them** (`alive.argue`). Each comes with what would change it. Object, and it doesn't fold to be
nice: it goes and looks, first for what proves you right, and comes back with "you were right", "partly" or "I stand by
it", and the page. It also goes back to things it told you and takes back what was wrong. "Drop it" ends it. `/views`.

**It builds for fun** (`alive.bench`). Small programs that settle a doubt or just look strange, in the same sandbox as
[its plugins](selfbuild.md): no internet, none of your files, two minutes each. It says beforehand what it expects. `/bench`
shows the last, `/bench again with two walkers` has it try your version. The drawings are on the Alive page.

**It bets** (`alive.bets`). Something real with a date that a public page will settle, its odds, and you may take the other
side. Win, and you send it on a walk of your choice; lose, and your terminal's side panel is its own for a day. Never
about money, health, or people you know. `/bets` has the score.

**It looks at runs that died** (`alive.looked`). A run you started with `kurooto watch` or logged with `kurooto runlog` crashed,
or ended with a number far off all the earlier ones, and you left it for 20 minutes: it reads the code and comes back with
the line and what it ruled out. A second AI tries to break that first. It changes nothing and doesn't run anything again.
"Why did it crash?" or `/looked now` has it look at once; `/looked wrong` when it was wrong.

**It tells a good find once** (`alive.told_once`). At the desk just "Huh." (`alive.huh`): say "what?" and you hear it, say
nothing and that's it. Otherwise it comes up on a call or in a chat, or as one message, and is never repeated. "Where was
that?" gives you the page. You send it something it has read: it says so, and how far it got (`alive.been_there`).

**It watches videos** (`alive.watch`, needs a Gemini key). Send a YouTube link or Short, or a reel saved as a file, and ask
about it; some of its walks end at one too. It can't open links to reels on sites that want a sign-in.

**It has a day of its own** (`alive.weather`). A lost bet or a thing that worked colours its wording a little and how much it
goes out, for a day or two. Never how well it works for you.

**It remembers what you two did** (`alive.shared_past`): an argument, a bet, something it told you, with its date, when it
fits. All of it is on the Alive page, each with Delete.

### On calls

- **"Hold on"** (`alive.hold_on`): ask something hard and it gives its guess, looks it up while you talk on, and comes back:
  "Back. Half wrong." Hang up first and it tells you at the desk, or sends a message.
- **"Go on"** (`alive.walk_with`): you wander together, a page at a time, two sentences each. "Boring" ends it.
- **You catch it at something** (`alive.cold_open`): now and then a call you start finds it in the middle of something real.
  It says so in a sentence, and drops it when you speak.

## What it wants for itself

*New in 0.15.0. It comes with thinking on its own.* Now and then Kurooto looks at itself instead of the world: what it can
do, what it couldn't do for you lately, what its thoughts keep running into. What it would like then goes one of two ways:

- **It makes it,** as a small [plugin](selfbuild.md#what-it-makes-for-itself) of its own (needs Build plugins).
- **It asks you,** when only you can give it: an answer, a feature turned on, an account. One question with its reason;
  answer in a few words, or No. A no stays a no. It never asks for a password or a key, and asking gives it nothing by
  itself.

`/wants` and the Alive page list all of it, and a click there strikes one off. `alive.asks` off stops the asking,
`selfbuild.wishes` off stops the making.

## Turn it off

Features → Alive, or one part in Settings → Alive. Its files are `alive*.json` in Kurooto's state folder.
