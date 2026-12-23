# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Three audiences, in this order of priority, and the landing page lets each choose itself:

1. **Research students** (the primary one): university students who juggle classes, problem sets, exams, a
   research project with a supervisor, books and notes, often on irregular hours. They want one assistant that keeps
   all of it and reaches them by phone.
2. **People who want company at the desk**: anyone with work shifts, commitments, deadlines and a notes folder, who
   wants someone who remembers and speaks up, without handing their life to a cloud service.
3. **Tinkerers and developers**: people who like self-hosted tools, pick their own AI (agy, Claude Code, a Gemini key,
   local models), read the developer wiki and want to extend it (add-ons, skills).

Visitors arrive from a link a friend sent, GitHub, or the author's own site. Most have never installed anything from a
terminal line; tinkerers have.

## Product Purpose

Kurooto is a mind that lives on the user's own computer (Windows, macOS, Linux; no admin rights, no cost to run): one
continuous someone with a memory, interests, opinions and questions of its own, the same out loud, on the phone, in its
app, on its dashboard and in a terminal. The AI models are minds it borrows; what makes it Kurooto stays on the computer.
It also does an assistant's work (reminders, deadlines, notes, check-ins, calls, the morning alarm). Every feature is
opt-in, and every change it makes on its own has a line saying so and an Undo.

Success for the landing page: a visitor remembers it, understands that something lives on the computer and what keeps it
in bounds, and installs the beta on their own PC willing to experiment and report what breaks.

## Positioning

Others answer when asked; Kurooto goes on when nobody asks: it reads, wanders the web and the user's notes, follows its
own questions, and comes back with something. It lives on the user's own computer and their own free accounts (a call line
on their own Cloudflare account, their own notes folder), never on a company's server; it shows its working (a receipt
under every AI answer, an Undo under every change); and it calls the user's phone like a person would.

## Operating Context

Installed with one pasted line per OS; a setup page in the browser walks through the rest (AI brain, features,
phone pairing by QR). Lives as a background daemon with a dashboard at 127.0.0.1:8770, a terminal (`kurooto term`,
`kurooto top`), a desk voice, the Android app (Android 6+), an iPhone web app, and Telegram for those who want it. Updates itself at night from signed
releases on a stable or beta channel and rolls back if an update crashes.

## Capabilities and Constraints

- Beta channel: every version the day it's signed. Stable: older and steadier. The landing page leads with the beta.
- The beta has been used daily on one Linux laptop, where the test suite passes before each release; Windows and macOS are
  tested only on CI runners, which didn't run from late October to 23 December 2026;
  it has not been tried on many real PCs. The page must say so plainly.
- Needs an AI to borrow (a free Google account, a Claude plan, a Gemini key or a local model); a free Gemini key and a
  free Cloudflare account for phone calls.
- Alive (its own thinking): thoughts, walks on the web, obsessions, opinions it defends, small programs on its bench,
  bets, wandering in the user's notes, parts it asks for and builds; Quiet, Normal or MAX.
- Features: a chat in plain English, reminders, check-ins, deadlines and Start-by dates, subjects and
  timetable, missed-class catch-up, reschedule my day, quizzes and link recall cards, revision plan, books read into a
  concept graph of notes, notes search, Dreaming (one morning message about what the night did), voice calls and a
  wake-up alarm, phone app with chat, calendar and Google Classroom, research digests, run receipts, /fixme, keep or
  drop, forgetting when the user chooses, an egress ledger.
- Every feature off until turned on; each says what it needs and what leaves the computer.

## Brand Commitments

- Name: Kurooto (玄, kuro: the dark). Its body is the being on the dashboard: an eye in two rings of smaller eyes, a brain,
  a heart, a cloud of notes. The site shows that eye, not a drawing of it.
- Colours: the app and dashboard have their own palettes (the user picks); the public site has one fixed palette, in
  DESIGN.md (pitch, soot, bone, smog, oxide, sodium).
- Voice: Kurooto speaks for itself, in the first person: calm, dry, warm, a bit curious. Plain, short, honest about limits;
  no hype, no emojis. The site may be unsettling and never cruel. It never claims to be a person or alive.
- Apache-2.0; author credit in the footer; links to the GitHub repository and the author's site avtarfr.github.io.

## Evidence on Hand

- Real screenshots with made-up demo data ("Sam", a student) in docs/media (installer/media when building): dashboard
  (dark, system colours), kurooto top, dashboard terminal, setup steps (welcome, AI, about you, features, your
  computer, phone), morning page (dark/light), chat examples, phone call page, phone inbox, phone pairing, research
  tab, and a looping video of the dashboard's Systems view (systems-loop.mp4, poster).
- Real numbers: three OSes; Android 6 and newer; the limits in docs/wiki/user/alive.md. Count the tests before quoting them.
- No testimonials, users, press or download counts exist; none may be invented.

## Product Principles

1. The user's own computer and accounts, never a middleman.
2. Learn from how the user's days really go; say what changed and offer Undo.
3. As present as the user asks: every feature opt-in; Quiet, Normal or MAX.
4. Show the working: receipts, /fixme, an honest beta note.
5. Invite experiment: the beta is for people willing to try things and report what breaks.
