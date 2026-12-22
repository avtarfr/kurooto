# Agents, competition and ring mode

*0.12.1. Ways to put more than one AI request on something, from the chat you're in.*

| Type | What happens | Can it change things? | From |
|---|---|---|---|
| `/agents <task>` | the task is split, several AIs work at the same time, one answer | yes, with the usual approvals | on |
| `/loop <goal>` or `/agent <goal>` | one AI works in rounds, another checks, until it's done | yes, with the usual approvals | on |
| `/plan <task>` | steps first, then one AI does them in turn | yes, with the usual approvals | on |
| `/ring <question>` | a panel argues it out and gives one result | no, words only | Features → Ring mode |
| `/compete <question>` | two AIs answer, you judge blind | no, words only | Features → Competition |

- [In the chat you're in](#in-the-chat-youre-in)
- [Sub-agents](#sub-agents)
- [Competition](#competition)
- [Ring mode](#ring-mode)
- [The Arena page](#the-arena-page)
- [Settings](#settings)
- [What leaves your computer](#what-leaves-your-computer)
- [When something looks wrong](#when-something-looks-wrong)

## In the chat you're in

Type any of these in a chat that's already going, on the phone, the dashboard or Telegram.

- The AIs start with what was last said there (at most 8,000 characters), so `/ring which of those two?` works.
- The card with **Go**, the progress and the result come into that chat, not the main one. Sub-agents and the panel keep
  one line there that changes as they go, with **Stop**.
- The result is part of the chat, so "do the second one" works after it.
- In a project's chat, sub-agents, loops and plans work in that project.
- In a [fresh chat](talking-to-kurooto.md#fresh-chats) only `/compete` and `/ring` work, and they get that chat's words
  and nothing of yours. The others need your files, so they say no.

`chat.commands_see` off sends only what you typed after the command.

## Sub-agents

> /agents Read the three papers in my inbox, compare their methods, and draft a one-page summary

1. A short request splits it into at most four parts that don't touch the same files, and says which wait for which.
2. You see the parts, who does them and how many requests it takes. Nothing runs before **Go**.
3. The parts run at the same time, up to three at once. Each is an ordinary request with your AI's tools and approvals.
4. A last request puts the results together. If a part failed, it says so.

`/agents status` shows who is at work; `/agents stop` ends it and gives you what was done by then. `/rewind` winds back
what a part changed. For what works in rounds until it's done, see [`/loop`](ai-brains.md).

This works with any AI. Claude Code can also split one request by itself; that's
[a setting of its own](ai-brains.md) (`brain.claude.subagents`).

## Competition

> /compete Why does the ideal gas law fail near condensation?

1. Both AIs answer at the same time. Out of the box: Claude's Sonnet, and Antigravity's newest model.
2. You get the answers as **A** and **B**. Which is which isn't said, and their order is drawn by lot.
3. A third AI (Claude's Opus) judges them too, without the names. It judges **twice, with the order swapped**, because
   judges lean toward what they read first. If it changes its mind, that counts as a tie.
4. Tap **A**, **B** or **The same**. Then you see who was who and what the judge said. **Just show who's who** skips
   your vote.

`/compete` alone shows the score. Your picks and the judge's are counted apart, with how often you two agreed. If you
rarely agree, go by your own.

"Have Claude and Antigravity compete on: ..." works too. If one of them can't answer (its limit is reached), nothing is
compared and no stand-in takes its place.

## Ring mode

> /ring Which of these two topics should I take for my thesis?

1. A card says who would sit and what it costs, for example 7 requests to Claude Code and 3 to Antigravity. Nothing runs
   before **Go**.
2. **Ideas:** each writes its own without seeing the others'.
   **Answers:** each builds on, corrects or objects to the others' points, by name.
   **Picks:** each names its top three out of everybody's, with the strongest objection to each.
3. The chair reads all of it and writes the result: what to do, every idea, the objections and what became of them, the
   picks, and what they still disagree on.

Under the result: **Keep as a note** puts it in your inbox with the whole discussion. **Another round** has them answer
each other and pick again.

Each seat has an angle of its own: Maker, Skeptic, Outsider, and with more seats Reader and Researcher. `/ring stop`
ends a panel. An AI that can't answer drops out and the rest go on; with fewer than two left it stops and says so.
A panel takes a few minutes. It's worth it for a decision, not for a fact.

## The Arena page

Alt+X on the dashboard. The panel shows as it happens: a column for each seat, a row for each round, newest first.
Below it, Competition's rounds with the two answers side by side. Both can be started there.

## Settings

Settings → Competition and ring mode; `jobs.*` and `chat.*` are under AI. A seat is written as the AI, then its model and effort if you want them:
`claude:sonnet@high`, `agy@high`.

| Setting | What it does |
|---|---|
| `jobs.agents` | `/agents` at all |
| `jobs.agents_max`, `jobs.agents_who` | how many parts (2 to 8), and which AI does them |
| `jobs.agents_ask` | show the parts with **Go** first |
| `chat.commands_see` | start with what was said in the chat |
| `compete.a`, `compete.b` | the two that answer |
| `compete.judge`, `compete.judged` | who judges, and whether an AI judges at all |
| `compete.twice` | judge both ways round |
| `ring.seats`, `ring.chair` | who sits (2 to 5), and who writes the result |
| `ring.rounds` | 2, 3 or 4 |
| `ring.ask_first` | the card with the cost, before anything runs |
| `compete.knows_you`, `ring.knows_you` | give them your profile and memory; off, only the question |
| `compete.page`, `ring.page` | show it on the Arena page |

## What leaves your computer

The question goes to every AI you named, along with the last messages of the chat you asked in (`chat.commands_see`) and
your profile and memory unless you turn **knows you** off. In Ring mode what each AI writes goes to the others and the
chair. The judge gets the question, those messages and the two answers, not your profile or memory. Sub-agents get the
task, those messages, the list of parts and what the parts before theirs wrote. The questions and answers are kept in `compete.json` and `ring.json` in Kurooto's state folder, the last 60
of each; sub-agents' in `agents.json`.

## When something looks wrong

| What you see | Why, and what to do |
|---|---|
| "needs two AIs set up here" | Competition needs two; set the second one up in Settings → AI, or use two models of one AI |
| "couldn't answer this one" | that AI is at its limit or signed out; the AI jobs page (Alt+J) says which |
| Two seats sound the same | give them AIs of different makes in `ring.seats` |
| "A panel is at work already" | one at a time; `/ring stop` ends it |

**Undo:** turn either off on the Features page; delete `compete.json` or `ring.json` to forget what was asked.
