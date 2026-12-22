# Project threads

*0.13.0. Off; Features → Project threads. Needs [Phone calls](calls.md), whose chats these are.*

A project gets one **main chat** and any number of **threads**. A thread is a separate chat that works on one thing, and
several work at the same time. You write in the main chat; it answers, passes your message to the thread it belongs to,
or starts new ones, and says which it did. What a thread came to is brought back in a line or two.

- [Turn an existing project into this](#turn-an-existing-project-into-this)
- [The main chat](#the-main-chat)
- [Threads](#threads)
- [The overview](#the-overview)
- [On a schedule](#on-a-schedule)
- [The project's agent](#the-projects-agent)
- [The Agent chat, for everything](#the-agent-chat-for-everything)
- [Every switch](#every-switch)
- [What leaves your computer](#what-leaves-your-computer)
- [When something looks wrong](#when-something-looks-wrong)

## Turn an existing project into this

Projects page → **Convert this project**, the project's Threads sheet in the phone app, or `/project convert <name>`.
You see what it does first.

- It gets a main chat. Its chats become threads: the same chats, with everything said in them.
- Its instructions, memory and files aren't touched.
- **Convert all** (or `/project convert all`) does every project.
- **Back to plain chats** (or `/project back <name>`) undoes it whenever you like. Threads are ordinary chats again and
  nothing said since is lost. Converting later picks up where it was.

New projects start this way (`threads.new_projects`).

## The main chat

> I need a summary of the 2015 papers, and separately the figure for chapter 2.

It answers short things itself. For work that takes a while or splits into parts, it shows the threads it would start,
with **Start** and **Not now**. In a project where you'd rather not be asked, turn off **Propose threads first**: then it
starts them, up to the limits. More than can work at once are always shown first.

"Tell the figure thread to use the newer data" goes to that thread. You can also just open it and write there.

## Threads

| You want to | On the pages and the phone | In a chat |
|---|---|---|
| start one | the box in the overview | `/thread <task>`, `/thread in <project>: <task>` |
| steer it | open it and write | the same, or tell the main chat |
| stop it | **Stop** | `/thread stop <thread>` |
| finish with it | **Done** (**Open again** brings it back) | `/thread done <thread>`, `/thread open <thread>` |
| see them all | the overview | `/thread`, `/thread list <project>` |

By voice: "start a thread in thesis: check the references", on a call or at the desk.

**When it changes the project's files** it works in a copy of its own, and you get the change as a
[proposal](proposals.md). Nothing in your files changes until you tap Apply. The project must allow it
(`/project help on <name>`).

**An ordinary chat can join:** the chat's menu → **Copy into a project as a thread**. The original stays as it is.

## The overview

Beside the chat on the dashboard, and in **Threads in <project>** on the phone (the chat's menu, or the project's name in
the list of chats).

| State | Means |
|---|---|
| Waiting on you | it asked something, or has a change for you to look at |
| Working | an AI is at it now |
| Ready to look at | there's something you haven't read |
| Idle | nothing going on |
| Done | you, or the main chat, closed it |

Below it: a box to start a thread, the schedule, the project's latest files, its switches and today's limits.

## On a schedule

`/thread every monday 9:00 look for new papers on basal sliding`, or **On a schedule** in the overview. It runs in the
same thread each time, so it knows what it said before. **Take off** ends it.

## The project's agent

Off for every project until you turn it on: **The project's agent** in its switches, or `/project agent <name> on`. Then:

- **In the morning** (08:30, `threads.brief_at`) one message about all such projects: what waits for you, what's ready,
  what went on. Nothing to say, no message.
- **Once a day** it looks at a project where something changed and moves what's open on, with threads. It proposes them
  first unless you turned that off.
- **It reminds you once** about a thread that has waited for you a day (`threads.remind_h`).

Its messages come through [Calm](messages-it-sends.md), so they keep to your quiet hours. It never sends, publishes, pays
or changes your files by itself: those wait for your tap, as everywhere in Kurooto.

## The Agent chat, for everything

**Agent**, at the top of the chats. It knows how every project stands, starts threads in any of them, and its overview
shows them all. `threads.everything` turns it off.

## Every switch

Each has one for all projects (Settings → Project threads) and most have one per project. Off for all wins.

| Switch | For all | One project |
|---|---|---|
| the whole mode | Features → Project threads | Convert, Back to plain chats |
| the main chat starting threads | `threads.start` | |
| propose first | `threads.ask_first` | yes; the project's own answer wins |
| suggesting threads by itself | `threads.suggest` | yes |
| the overview | `threads.overview` | yes |
| the agent | `threads.agent` | yes (off until you turn it on) |
| its morning briefing, picking up, reminders | `threads.briefing`, `.pick_up`, `.remind` | yes |
| scheduled threads | `threads.scheduled` | yes |
| the Agent chat | `threads.everything` | |
| by voice | `threads.voice` | |
| new projects start with threads | `threads.new_projects` | |

In a chat: `/project threads <name>` lists a project's, `/project threads <name> overview off` changes one.

**Limits:** 3 threads at once (`threads.at_once`), 20 started a day in a project (`threads.a_day`), and 60 AI requests a
day in a project that you didn't type yourself (`threads.ai_a_day`). Every thread uses your AI's own limits too.

## What leaves your computer

A thread is a chat in the project: your AI gets the same as in any chat there, plus the thread's task. The main chat
also gets the project's list of threads with their last lines; the Agent chat, that of every project. The phone gets the
overview sealed, so your call line can't read it. Nothing else goes anywhere.

## When something looks wrong

| You see | Do |
|---|---|
| No Threads part on the Projects page | Turn on Project threads in Features. It needs Phone calls with separate chats on (`calls.chat_sessions`). |
| "may not work on its files yet" | `/project help on <name>`; the project needs a folder of its own. |
| "That's over the 20 threads a day" | Raise `threads.a_day`, or do it in the chat you're in. |
| It starts threads for small things | Turn off **Suggest threads by itself**; it then starts one only when you say "thread". |
| It's too much | **Back to plain chats**. Nothing is lost. |

See also: [Projects](projects.md), [Proposals](proposals.md), [Sub-agents](arena.md#sub-agents) (several AIs on one task,
one answer, no chats of their own).
