# Competition and ring mode

*0.12.1. Two features, both off until you turn them on (Features → Competition, Features → Ring mode).*

One asks two AIs the same thing and lets you judge blind. The other seats three AIs that argue a question out and gives
you one result. Both only write text: neither can send, change or schedule anything. Both may search the web.

- [Competition](#competition)
- [Ring mode](#ring-mode)
- [The Arena page](#the-arena-page)
- [Settings](#settings)
- [What leaves your computer](#what-leaves-your-computer)
- [When something looks wrong](#when-something-looks-wrong)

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

Settings → Competition and ring mode. A seat is written as the AI, then its model and effort if you want them:
`claude:sonnet@high`, `agy@high`.

| Setting | What it does |
|---|---|
| `compete.a`, `compete.b` | the two that answer |
| `compete.judge`, `compete.judged` | who judges, and whether an AI judges at all |
| `compete.twice` | judge both ways round |
| `ring.seats`, `ring.chair` | who sits (2 to 5), and who writes the result |
| `ring.rounds` | 2, 3 or 4 |
| `ring.ask_first` | the card with the cost, before anything runs |
| `compete.knows_you`, `ring.knows_you` | give them your profile and memory; off, only the question |
| `compete.page`, `ring.page` | show it on the Arena page |

## What leaves your computer

The question goes to every AI you named, along with your profile and memory unless you turn **knows you** off. In Ring
mode what each AI writes goes to the others and the chair. The judge gets the question and the two answers, and nothing
of yours. The questions and answers are kept in `compete.json` and `ring.json` in Kurooto's state folder, the last 60
of each.

## When something looks wrong

| What you see | Why, and what to do |
|---|---|
| "needs two AIs set up here" | Competition needs two; set the second one up in Settings → AI, or use two models of one AI |
| "couldn't answer this one" | that AI is at its limit or signed out; the AI jobs page (Alt+J) says which |
| Two seats sound the same | give them AIs of different makes in `ring.seats` |
| "A panel is at work already" | one at a time; `/ring stop` ends it |

**Undo:** turn either off on the Features page; delete `compete.json` or `ring.json` to forget what was asked.
