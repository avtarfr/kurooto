# Projects with their own context

A **project** is a place with its own instructions, its own files, its own memory and its own chats, on top of
everything Kurooto already tells your AI, like the "Projects" of the AI chat apps. Use one for a thesis, a course, a
research question or a piece of code: say once how you want it handled, put its papers in, and every chat in it starts
from there.

One idea, one name: this is the same `/project` as [Help with your project](proposals.md) and projects set up from a
repository. A project can be empty (`/project new`), or have a repository too. It's on by default and invisible until
you make a project (`projects.chat.on` is the switch).

## What a project holds

| | What it is | Where it lives |
|---|---|---|
| **Instructions** | Its system prompt, plain Markdown, yours to edit anywhere (also on the phone's notes app). "Answer in LaTeX. Cite from refs.bib. Be terse." | `instructions.md` in the project's folder in your notes (`projects/<name>/` in the zettelkasten layout, `research/<name>/` in the default one) |
| **Files** | Text files (`.md` `.txt` `.tex` `.bib` `.csv`, source code) up to 512 KB | your notes, in the project's `files/` folder |
| | PDFs, pictures, Word and PowerPoint files, archives, big text files | your files folder, on this computer only, never synced; with no files folder, Kurooto's own data folder |
| | A folder **linked** to it: read where it is, never copied (a course's `sources/<course>/`) | stays where it is |
| **Memory** | Short lines kept for the project: decisions, facts, preferences | the encrypted memory ledger on this computer; never your notes, never synced |
| **Chats** | Chats in the phone app's chat list (and the dashboard's Chat page) that belong to the project | the same chats as always, with a project tag |

The project's own note (`index.md`) is left as it is, except for one block Kurooto keeps, listing the files.

## What a chat in a project tells your AI

In this order, each within a limit you can change:

1. everything Kurooto always tells your AI (your profile, how you like to be helped, the time, the rules), or, with
   **inherit** off, only the bare frame: who you are, the time and the rules;
2. the project's name and its instructions (the first 6,000 characters, `projects.instructions_chars`);
3. its memory: the lines that share words with your message first, then the newest (2,000 characters,
   `projects.memory.budget_chars`);
4. its files: pinned ones and then the smallest text files in full while they fit 24,000 characters
   (`projects.inline_chars`); every other file listed with its name, size and a one-line summary;
5. what Kurooto remembers of the past when your message points at it (only with inherit on), and the chat's own history.

For the files that aren't there in full, the AI has two tools, only in a project's chats: **search_project** (a keyword
search over its files and linked folders, on this computer) and **read_project_file**. It can't read anything else
through them. Every brain works the same: an agent program (agy, Claude Code) gets them over Kurooto's MCP server, an
API brain through Kurooto's own tool loop.

A file's one-line summary is made when you add it: by the small model on this computer when the offline helper is set
up, else from its first heading or line. Never a cloud request just for a summary.

## Using it

**In Telegram or any chat**

- `/project new <name>`: an empty project.
- `/project instructions <name> [text]`: no text shows them; with text, replaces them (**Undo** puts the previous
  ones back; the previous version is also kept beside the file, the last five). `clear` empties them.
- Reply to a file with `/project add <name>`, or send the file with that as its caption: it's filed in the project (a
  small text file in your notes, the rest in the files folder, and it says which and why). On the phone or the
  dashboard, send the file first, then `/project add <name>`. `/project add <github address | folder>` still sets a
  project up from its repository.
- `/project files <name>`, `/project pin <name> <file>` (a pinned file goes in full with every request),
  `/project remove <name> <file>` (waits in a trash for 30 days; **Undo**).
- `/project link <name> <folder>`: read a folder in place. Only folders inside the places the AI may read: your notes,
  your files folder, Documents.
- `/project memory <name>`: what was kept for it, each line with **Forget**.
- `/project use <name>`: this chat (Telegram, and the app's own chat) works in the project until `/project use none`,
  or two hours without a message. Every reply ends with `(project: <name>)`.
- `/project settings <name>` shows the two switches below; `/project delete <name>` asks first.

**On the dashboard**: the **Projects** page (Alt+G). A list, **New project**, and for each project: the instructions
box (it saves to `instructions.md`), a drop zone for files with pin and remove, linked folders, its memory (edit or
forget a line, or add one), its chats with **New chat here**, and its two switches. The **Chat** page shows which
project the open chat is in, can change it, and a new chat can start in a project.

**On the phone**: the project's chats are in the chat list already, tagged with their project; the app's own project
screens come in a later version.

## Memory: kept by itself, each with Undo

When a chat in a project settles something worth keeping ("we decided the ring has 36 sites"), your AI can keep one
short line for the project (the `remember_in_project` tool). Each line it keeps is said once, under its reply:

> Kept for Ring Model: Decided: the ring has 36 sites
> [Undo]

Health, money and password details are never kept (the same rules as `/remember`). A line that's there already isn't
kept twice, and a project holds 300 lines. Turn it off for one project (`/project settings <name> memory off`, or its
switch on the page) or for all (`projects.memory.on`). Nothing is asked of you at the end of a chat: there is no
review pass in this version.

## Inheriting everything else

By default a project's chats get everything Kurooto tells your AI, plus the project. With **inherit** off
(`/project settings <name> inherit off`, or the page's switch) they get only the project: its instructions, memory
and files, and the bare frame. That's for a project that should stay apart from who you are and what Kurooto
remembers, such as a client's.

## Where things are and why

The rule is simple: text you read and edit is in your notes; binaries stay on this computer; memory stays encrypted.
So `instructions.md` and small text files are ordinary notes (your Markdown app edits them; they sync with your notes
if you sync those), PDFs and big files are in your files folder and never leave the computer, and memory is in the
ledger.

A text file whose name or first lines look like a health, money or password detail goes to the files folder even when it
would fit the notes, and Kurooto says so; it is listed to the AI but not put into a request by itself.
`projects.files_to_notes` = `none` keeps every file out of your notes.

## Privacy

- A project's instructions, memory and files go **only** to the AI you picked, **only** in requests made in that
  project. Another chat, a call, desk voice and a guest's turn never get them. Nothing else leaves the computer.
- Kurooto never rewrites your text in the notes: `instructions.md` is changed only by `/project instructions` and the
  page's editor, and the old version is kept beside it.
- Taking a file or a project out is a tap or a typed command, and the files wait in a trash (a `.trash` folder beside
  the project's files, or in Kurooto's state for a copy in your notes) for 30 days with an **Undo**. A removed project
  keeps your notes as they are.

## Turning it off

`projects.chat.on` = false (Settings → Research, projects and proposals): a project's chat is a normal chat again,
with no project parts and none of the tools; commands and the page say it's off. Nothing is deleted. The other switches:
`projects.files_to_notes`, `projects.notes_file_kb`, `projects.inline_chars`, `projects.instructions_chars`,
`projects.memory.on`, `projects.memory.budget_chars`, and for each project **inherit** and **memory**. All are in the
[settings guide](settings-guide.md).

## Not in this version

Searching by meaning (local embeddings), a pass at the end of a chat that suggests what to keep, project awareness on
calls and desk voice, and the phone app's own project screens (grouping, the picker and a project sheet).
