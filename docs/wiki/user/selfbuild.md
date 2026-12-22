# Build plugins: new abilities on request

*0.12.0, off until you turn it on (Features → Build plugins). It needs Claude Code or Antigravity set up, because the AI
writes and runs code.*

Ask for something Kurooto can't do, and your AI writes it as a plugin of yours:

> build a log of how much water I drink into yourself

- [How it goes](#how-it-goes)
- [Private, public or only here](#private-public-or-only-here)
- [Changing one](#changing-one)
- [When one breaks](#when-one-breaks)
- [What it makes for itself](#what-it-makes-for-itself)
- [What keeps it safe, and what doesn't](#what-keeps-it-safe-and-what-doesnt)
- [Commands and settings](#commands-and-settings)
- [When something looks wrong](#when-something-looks-wrong)

## How it goes

1. **You say it,** in chat, on a call, with `/build <what it should do>`, or on the dashboard: Plugins (Alt+L) →
   **Build one**.
2. **It checks that it can't do it already.** If it can, it says how. **Build it anyway** if you still want your own.
3. **You get a card:** what the plugin will do, its commands, which sites it may reach, which programs it may start,
   the example it will be tried on, and where its code will be kept. Tap **Build it**, **Change** (say what should be
   different) or **No**. Nothing is written before your tap.
4. **Your AI writes it** in a folder of its own, with tests. This takes some minutes. You can go on using Kurooto.
5. **Kurooto checks it:** it reaches nothing beyond the card, it loads, its tests pass, your example gets an answer,
   and there are no keys or personal details in it. What's wrong goes back to the AI, up to three tries.
6. **You see the result:** what your example answered, and the card once more. **Try it** sends it something else.
   **Add** switches it on. **Change** and **Drop** do what they say.

*Undo* under the message that says it's added takes the plugin out again. Its code stays in its repository.

## Private, public or only here

Each plugin has a git repository of its own, in `my-plugins` in Kurooto's data folder (`selfbuild.folder` moves it).

With GitHub's `gh` signed in on this computer (`gh auth login` in a terminal), **Add** also puts the code on your
GitHub as `kurooto-<name>` (`selfbuild.repo_name` changes the pattern, 0.14.0):

- **Build it (private)**: only you can see it. This is the first button unless you asked for a public one.
- **Build it (public)**, or "... into a public repo" in what you ask: anyone can read it and add it by its link.

Without `gh`, or with `selfbuild.github` off, it stays on this computer. **Push again** puts it on GitHub later.

Nothing is pushed while there's anything in it that looks like a key, a password, an email address, a phone number,
your name or your home folder. Your data (the water log's numbers) is never part of the code, so it's never pushed.

## Changing one

> make the water log also count coffee

Your AI changes the same repository and you see what's new, then **Update**. The plugin you have keeps working until
then. If the change needs a new site or program, its card comes first.

## When one breaks

A plugin built here that fails three times within an hour is switched off, and you get the error with **Fix it** and
**Switch it on**. `selfbuild.switch_off` off leaves it on.

## What it makes for itself

*New in 0.15.0. It needs [Alive](alive.md) with Let it think on.* While it thinks on its own, Kurooto may come to want
something it can't do, and make it: one at a time, at the back of the queue, so your requests go first.

- **One that needs nothing runs in a sandbox of its own, for good:** a separate process with no internet, no programs and
  none of your files, notes or settings. It can have commands, AI tools, timed jobs, messages to you and a file of its own.
- **At Alive's level MAX it adds such a one without asking,** and tells you: "I made myself something", with **Undo** and
  **Put it on my GitHub**. On Normal and Quiet you get a card first, unless you turn `selfbuild.add_itself` on.
- **Anything more is always a card first:** a site, a program, or something of yours it would read.
- One that keeps failing it mends once by itself. One neither of you used for a month goes again, with **Bring it back**.
- Without a working sandbox (Linux with bubblewrap), it always asks.

What it would like, and what came of it: `/wants`, or the Alive page. The Plugins page says "Made itself" beside each.

## What keeps it safe, and what doesn't

- It's tried in a sandbox that can't see your files, settings or keys, and has no network unless its card names sites.
  On Linux that's bubblewrap; without a sandbox it isn't tried, and the card says so.
- Once added, it reaches only the sites and starts only the programs on its card, as any [plugin](add-ons.md).
- The AI can only make a plan. Building, adding and pushing each need your tap. The one exception is what Kurooto
  [makes for itself](#what-it-makes-for-itself) and keeps in a sandbox; pushing always needs the tap.
- **One you asked for runs inside Kurooto, as you.** The card stops mistakes, not code written to do harm. Read the code if
  anything about it surprises you.
- It can't change Kurooto itself. That takes a signed release.

## Commands and settings

| Command | What it does |
|---|---|
| `/build <what>` | plan something new |
| `/built` | the plugins built here, and how far each is |
| `/wants` | what Kurooto would like for itself |

| Setting | What it does |
|---|---|
| `selfbuild.folder` | where the repositories are |
| `selfbuild.github` | keep them on your GitHub too (on) |
| `selfbuild.repo_name` | what its repository there is called (`kurooto-{name}`) |
| `selfbuild.wishes` | it may make things for itself (on, with Let it think) |
| `selfbuild.add_itself` | add those without a tap when they need only their sandbox (off; on at MAX) |
| `selfbuild.switch_off` | switch one off that keeps failing (on) |

## When something looks wrong

| What you see | What to do |
|---|---|
| "Building a plugin needs Claude Code or Antigravity set up here" | Set one up in Settings → AI. A key alone can't write and run code. |
| "I couldn't build ...: it still doesn't work after 3 tries" | The message says what was wrong. **Change** with a smaller or clearer wish often helps; **Try again** starts from what's there. |
| "It hasn't been tried: this computer has no sandbox" | Install bubblewrap (`bwrap`) on Linux and build it again, or read its code before you tap Add. |
| "It works here, but pushing it failed" | Check `gh auth status` in a terminal, then **Push again**. |
| "its repository changed while this was being built" | You (or a program) committed to it meanwhile. Ask for the change again; it starts from what's there now. |
