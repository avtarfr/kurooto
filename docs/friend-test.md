# Friend test: the guided session

For whoever runs a first-time install with a friend, sitting next to them or on a video call. The friend does
everything themselves; you only watch, note times and say where to click when they're stuck. Two sessions, about 30
and 45 minutes.

## Before the session
- Make sure the friend has: their laptop (charger in), their phone, and their Google account password at hand. For the
  phone app also a free Cloudflare account (they can make it on the way).
- A notes file for you: a table with *step*, *start*, *end*, *stuck on*, *what they said*.
- Have `docs/MANUAL.md` open to point at sections.

## Session 1: install, AI, chat (target: a reply from Kurooto within 15 minutes)
| # | Step | Expect | Note |
|---|---|---|---|
| 1 | Paste the install line for the **beta** (Windows: PowerShell) | "Free space: … Fine", then the setup page opens | time from paste to page |
| 2 | Wizard: You | name, time zone pre-filled | |
| 3 | Wizard: Your computer | the hardware read correctly (e.g. a 4 GB graphics card → small-gpu) | did they understand the ★ |
| 4 | Wizard: AI → Antigravity (agy) ★ → Install → sign in → Test; then a Gemini API key (Google AI Studio → Create API key → paste → Save), which calls and voice notes need | "Working: it answered in N s" | did they read the free-tier note; sign-in and key friction; how long Test took |
| 5 | Wizard: Features → Starter | storage total shown | |
| 6 | Wizard: Chat → the Kurooto phone app (Cloudflare sign-in, then scan the QR), or Other ways → Telegram (@BotFather → token → link → Start) | "Your call line is live" and a paired phone, or "Telegram is connected" | the most likely place to get stuck |
| 7 | Done → `/help` in chat | the command list | **stop the clock** |
| 8 | Try: "remind me in 2 minutes to stretch" | a reminder 2 minutes later | |
| 9 | Try: a question for the AI | "On it.", then an answer | |
| 10 | `kurooto doctor` | all ok | |

If anything blocks for more than 3 minutes: `kurooto doctor --bundle`, save the zip, move on.

## Session 2: calls and phone
| # | Step | Expect |
|---|---|---|
| 1 | Gemini key: already saved in session 1 (the AI step). Only if they picked another AI: aistudio.google.com/apikey into the Features step | "Gemini key saved" |
| 2 | If they picked Telegram: Features → Phone calls → Set up (the phone app's step in session 1 did this already) | packages, then Cloudflare sign-in in the browser, then "Your call line is live" |
| 3 | Pair the phone: dashboard → Phone → Pair → scan the QR | Android: download, install (unknown apps, Play Protect), Pair the app |
| 4 | The app's checklist → fix every ✗ (battery!) | all ✓ |
| 5 | Dashboard → Ring my phone | it rings like a call; answer; say hello |
| 6 | On the call: "what's due this week?", "remind me at 9 to call home" | it answers from Deadlines; a reminder appears |
| 7 | Hang up; "call me in 3 minutes about stretching" in chat | a call 3 minutes later |
| 8 | Optional: Morning alarm (/alarm in 5 minutes), Stay awake on charger | the alarm rings on the alarm volume |
| 9 | Optional: Google (Calendar link first; Classroom only if they want it) | /today shows their events |
| 10 | A question on the phone: in a terminal, `kurooto ask-me "Did this reach your phone?" --choices "yes\|no"` | Android: a notification with Reply and the two choices; iPhone: tap it → Waiting for you. Answer there; `/q` in chat no longer lists it |

## Session 3 (optional): what 0.2.0 adds, about 20 minutes
Only the parts they want; each feature is off until they turn it on.

| # | Step | Expect |
|---|---|---|
| 1 | Features → Skills, then `/journal` and a line about their day | the line in today's note (`journal/`), in their words |
| 2 | Features → Backups → pick a folder (an external drive or a synced cloud folder) → `/backup` | "Backing up now", then a message when it's done, and a zip in that folder |
| 3 | With Notes sync on: Features → Profile sync → a passphrase of a few words (10 characters or more) → `/profile save`, then `/profile` | what it holds and when it was saved; a `kurooto-profile` branch on GitHub |
| 4 | Check-ins: give the night check-in a time (Settings → Check-ins → `times`) if they want one | it shows in `/checkins` |
| 5 | `kurooto top` in a terminal | the status board; `q` quits |

## Session 4 (optional): its mind and its own life, about 20 minutes and then a week
| # | Step | Expect |
|---|---|---|
| 1 | Features → Brain, then Alive | the dashboard's being wakes; `/alive` says the level |
| 2 | Settings → Alive → Let it think, after reading what it uses of their AI's limits | `/thoughts` fills over the day; `/walk` sends it out now |
| 3 | `/alive quiet`, `normal` or `max` | did they find the level they wanted without help |
| 4 | After a week: what did it tell them that they liked, and what was a nuisance? | write their words down |

## Afterwards
- Write down every place they hesitated, with the time it cost, and what would have helped.
- Collect any diagnostics zips (they send them; nothing is sent automatically).
- A week later: did the night-time update happen? (`kurooto --version`, the notice in chat.) Any crashes or rollbacks?
