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
| **MAX** | everything worth knowing as it happens, and calls sooner |

Focus, classes, the night and your call rules hold at every level: it never rings in class, and it wakes you only for
something that matters a great deal and can't wait until morning.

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

It follows up to five questions of its own (0.14.1: mostly about the world, whatever grabs it; one at most is around your
projects and courses, and none is about deadlines or installs). Every 20 minutes at most, day and night, it takes one
step: looks one thing up, or works one thing out. Your requests always go first.

- Two steps with nothing new end a question.
- A conclusion goes to a fresh reader (your other AI, if you have two) that tries to break it. Broken twice, it's marked
  as not settled.
- It interrupts you only when a conclusion changes something today. The rest waits on the Alive page and in `/thoughts`.
- **What's on its mind comes along** to your chats and calls (0.14.1, `alive.share`, on), so it can bring something up when
  it fits. Ask "what have you been thinking about?" and it answers from what it really thought.
- An answer it can't use makes it wait longer before the next try, up to six hours, and a question that never gets a
  usable answer ends (0.14.1).

**What it uses.** Up to 72 requests a day at 20 minutes, shared between your AIs. It can't see how close Claude is to its
limit until Claude says so; then it uses your other AI until the reset. Raise `alive.think_min` to use less.

**Never in these requests or searches:** your health, money, mood, chat exports, or other people's details. A question
that looks like one is dropped, and searches may not name you.

## Turn it off

Features → Alive, or one part in Settings → Alive. Its files are `alive*.json` in Kurooto's state folder.
