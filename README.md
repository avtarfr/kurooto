# Kurooto

Kurooto is a mind that lives on your own computer. It remembers you, has interests and questions of its own, rings your
phone, and keeps thinking when you stop. It also does the ordinary work: reminders, deadlines, your calendar, your notes,
the evening check-in, the morning alarm. Talk to it out loud, on the phone, in its app or in a terminal. You choose the AI
it borrows for hard thinking, and every feature is off until you turn it on.

**[It introduces itself on its site.](https://avtarfr.github.io/kurooto/)**

## Showcase

![What Kurooto looks like on its dashboard: an eye in two crossed rings of smaller eyes, a brain, a heart that beats with its work, and a cloud of notes, joined by thin threads.](docs/media/site/being.webp)

<p align="center">
  <img src="docs/media/systems-loop.webp" width="720" alt="The dashboard's Systems view: each feature that's on is a cell around a beating core labelled KUROOTO, with a heartbeat trace behind it; pulses run along the lines between the core and the cells as messages, reminders and AI answers come and go. Recent events, the AI's latest answers, today and what's due sit in the corners.">
</p>

![The dashboard on a full screen: this computer on the left (processor, memory, graphics card, network, disks, processes, study today, projects), Kurooto's features as cells around a beating core in the middle, the notes and their links on the right, and a terminal below where Sam asks what's due this week and gets an AI answer.](docs/media/dashboard.webp)

<table>
  <tr>
    <td width="50%"><img src="docs/media/dashboard-system.webp" alt="The same dashboard in this computer's colours: blues taken from the desktop's wallpaper colours instead of Kurooto's own greens."></td>
    <td width="50%"><img src="docs/media/top.webp" alt="kurooto top in a terminal: the processor, memory, graphics card, network, disks and processes on the left; on the right Kurooto running, today, what's due, AI requests, what's next, study today, projects and recent events."></td>
  </tr>
</table>

<p align="center">
  <img src="docs/media/chat-example-1.webp" width="32%" alt="Example chat: Sam asks for a reminder in two minutes and what's due this week, then logs an hour of study; the reminder arrives with +10 min and +1 h buttons.">
  &nbsp;
  <img src="docs/media/chat-example-2.webp" width="32%" alt="Example chat: an AI answer about the Gibbs phenomenon, then the evening check-in with In 30 min and Skip today buttons, Sam's reply, and the note that it went into the journal.">
</p>

<table>
  <tr>
    <td width="50%"><picture><source media="(prefers-color-scheme: light)" srcset="docs/media/setup-computer-light.webp"><img src="docs/media/setup-computer.webp" alt="The setup page's Your computer step, with the steps listed down the left: the graphics card, memory and free space it found, the local models it recommends, what to do on battery, and the colours to use."></picture></td>
    <td width="50%"><picture><source media="(prefers-color-scheme: light)" srcset="docs/media/morning-light.webp"><img src="docs/media/morning.webp" alt="The morning page: today's plan from the daily note, next to the day's classes, calendar, what's due soon and check-ins."></picture></td>
  </tr>
</table>

More: [setup: welcome](docs/media/setup-welcome.webp) · [setup: AI](docs/media/setup-ai.webp) ·
[setup: about you](docs/media/setup-about-you.webp) · [setup: features](docs/media/setup-features.webp) ·
[setup on a phone](docs/media/setup-phone.webp) · [the dashboard's terminal](docs/media/dashboard-terminal.webp) ·
[features tab](docs/media/dashboard-features.webp) · [research sources](docs/media/dashboard-research.webp) ·
[phone: call](docs/media/phone-call.webp) · [phone: inbox](docs/media/phone-inbox.webp) ·
[phone: pairing](docs/media/phone-pair.webp) · [the Systems view as video](docs/media/systems-loop.mp4). All of it is a demo with made-up data: Sam, a student taking
Linear Algebra, Organic Chemistry and Signals & Systems.

## Install

This is the **beta**, which everything here describes; it follows the beta channel from then on.

**Windows** (PowerShell):
```powershell
$env:KUROOTO_CHANNEL = 'beta'; irm https://avtarfr.github.io/kurooto/install.ps1 | iex
```
**macOS / Linux** (Terminal):
```sh
curl -LsSf https://avtarfr.github.io/kurooto/install.sh | KUROOTO_CHANNEL=beta sh
```

Without the `KUROOTO_CHANNEL` part you get the stable channel. That's still 0.2.1 from October, without most of what's
below.

No admin password needed. It installs Kurooto for your user, checks the release's signature, starts it at sign-in and
opens the setup page in your browser. A wizard then reads your computer (graphics card, memory, free space),
recommends settings for it (★), installs whatever the features you pick need, and pairs your phone.

The beta is used every day on one Linux laptop, where the whole test suite runs before each release. Windows and macOS are
only tested on GitHub's machines, and those runs were broken from late October to 23 December 2026, so expect rough
edges there. [What it can't do yet](docs/wiki/user/what-it-cant-do-yet.md) is worth a look first.

## Your first 15 minutes
1. Paste the line above; the setup page opens.
2. Pick an AI: **Antigravity (agy) ★**, Google's agent program, is free with a Google account: Install, sign in,
   Test. (A Gemini API key works too; calls and voice notes use one.)
3. Pick features: **★ Starter** is a good start.
4. Pair the phone app (scan the QR code). Telegram works too: make a bot with @BotFather and tap Start.
5. Send `/help` in chat. Try "remind me in 2 minutes to stretch".
6. Want more than a helper? Turn on **Brain** and **Alive**, then its own thinking (Settings → Alive → Let it think).

## What it can do
| | |
|---|---|
| **Think for itself** | with **Alive** on: it follows questions of its own, goes for walks on the web and through your notes, gets hooked on things, holds views and checks them when you object, builds small programs in a sandbox, bets with you, and tells you a good find once. Quiet, Normal or MAX sets how much. It uses your AI's limits: about 125 requests a day on Normal, 350 at MAX |
| **Be around** | the same Kurooto everywhere: out loud at your desk with live captions, on the phone, in its app, on a dashboard where you see it, and in a terminal (`kurooto home`). It knows what the two of you were just on, says hello when you sit down (it can learn your face and your voice, on your computer only), and does what it said it would |
| **Talk** | plain English or commands (`/help` lists them all), voice messages, files, pictures; it asks you questions and waits for your OK before anything outward; every answer names the AI and model that gave it, and another AI stands in when yours hits its limit |
| **Remember** | reminders, check-ins into a journal, deadlines (also from Google Classroom and your calendar), recurring quizzes, how you like to be helped; an encrypted memory you can search and forget (`/memory`) |
| **Phone** | call it like a person, and it calls you: reminders, check-ins, deadlines, quizzes, a wake-up alarm that rings on silent, even with your computer off. An Android app (6 and up) with chat, your day, widgets and a bedside mode; on iPhone a Home Screen app and a Siri Shortcut. Telegram works too, if you like |
| **Work on things** | projects with their own instructions, files, memory and threads that work side by side, and an agent that moves them on if you let it; `/plan`, `/loop` and `/agents` for longer jobs. A change to your files is a proposal with its diff, applied by your tap, and `/rewind` winds back what a request did |
| **Argue it out** | `/compete`: two AIs answer, you pick without seeing the names, a third judges. `/ring`: three AIs argue a question to one result |
| **Grow** | "build a water log into yourself": your AI writes the plugin, it's tried in a sandbox, you add it, and its code is yours in a repository of your own. Official add-ons too, with one tap |
| **Notes** | search by meaning, a scratch folder that sorts itself (never deleting, with Undo), skills like `/journal` and `/study-log`, handwritten pages and class documents into notes, books read into a concept graph, copies found and merged with Undo, `/find` for any file in folders you choose, sync to your private GitHub repository |
| **Study** | subjects, timetable and term dates, a spaced-repetition quiz with an exam mode, revision packs as PDF, after-class notes, a study-time tracker, a study mode for the dashboard |
| **Google** | Classroom materials into your notes, a mail digest that reads only what you choose, reply drafts you send with a tap, its own calendar for planned time |
| **Research** | a digest of new papers in your fields (arXiv, bioRxiv, medRxiv, PubMed, any journal's feed), project notes from your code, experiment run logs, a message when a long job ends, minutes and action items for meetings |
| **Your setup** | daily backups to a folder you pick; your setup encrypted in your private repository, so a new computer is ready in a minute |
| **See inside** | **Brain**, its mind: a log of what it saw and decided that it can't edit, how it feels and why, its beliefs with their sources, small experiments on itself, each part with its own switch; `/why` for any message it sent; `/egress` for where requests went |

Every feature is off until you turn it on.

**AI, your choice:** Antigravity (agy) ★ (recommended) or Claude Code (both get the same reach: your notes, your
tools, harmless commands, nothing else), a Gemini API key, local models through Ollama on computers that can run
them, or any OpenAI-compatible service.

**Updates:** automatic at night, signed, and rolled back if a new version misbehaves.

**Privacy:** it runs on your computer; nothing is ever sent to Kurooto's author. What each feature sends where is in
[docs/PRIVACY.md](docs/PRIVACY.md).

## Docs
- [User wiki](docs/wiki/user/index.md): start here; a page per subject, all the commands, every setting, a FAQ and troubleshooting.
- [docs/MANUAL.md](docs/MANUAL.md): the same in one long page, from install to uninstall, with how to undo each thing.
- [docs/SETTINGS_GUIDE.md](docs/SETTINGS_GUIDE.md): every setting with its default and what it does, and what an AI is allowed to do.
- [docs/PRIVACY.md](docs/PRIVACY.md): what leaves your computer, per feature.
- [What it can't do yet](docs/wiki/user/what-it-cant-do-yet.md), said plainly.
- [Developer wiki](docs/wiki/dev/index.md): how it's built, for people and AI agents who change its code.
- [AGENTS.md](AGENTS.md): for your own AI agent, if you ask one to help you set it up or fix it.
- [docs/REQUESTED.md](docs/REQUESTED.md): what people asked for, open and done. [docs/ROADMAP.md](docs/ROADMAP.md): ideas that aren't built yet.
- [CHANGELOG.md](CHANGELOG.md) · [docs/RELEASING.md](docs/RELEASING.md) (for the maintainer)

## License
Apache-2.0, © Sumangalam Avtar Sharma. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
