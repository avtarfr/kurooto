A Kurooto plugin is a folder:

    kurooto-addon.json      its card: what it adds, may reach and may start
    modules/<feature>.py    one Module subclass per feature on the card (a file starting with _ is a helper,
                            imported with "from . import _name")
    tests/test_*.py         unittest tests, using kurooto.selfbuild.testing.Plugin
    README.md               what it does, how to use it, its settings
    skills/<name>/SKILL.md  optional: instructions for the AI

Rules it is held to while it runs:
- Only the features, commands, tools and jobs on its card exist. Its code reaches only the sites under "hosts" and
  starts only the programs under "programs".
- Only Python's standard library, and kurooto itself. Nothing can be installed.
- It never stops Kurooto: catch what can fail (a site that is down, a missing program, a broken file) and answer in
  one plain sentence that says what to do.

What a Module can use:
- id (the feature's id), title, description, privacy (one sentence: what leaves the computer).
- commands() -> [Command(name, help, handler, usage="")]; handler(msg, arg) returns the reply.
- intents() -> [Intent(name, description, match, run, examples=())]; match(text) returns a dict or None and must be
  narrow: only sentences that are clearly this request. run(msg, slots) returns the reply.
- agent_tools() -> [Tool(name, description, fn(args), params={}, required=(), writes=False)], for the AI in the chat;
  a parameter is from kurooto.modules.calls.tools import arg: {"day": arg("which day")}.
- start(): self.every(name, spec, fn) with "every 30m", "hourly", "daily 07:30" or "weekly sun 19:30"; fn(payload).
  The job is "<feature>:<name>" on the card. thread=True when it takes more than a moment. Turned off, its jobs stop.
- register_defaults("<feature>", {...}) for settings, each with a comment; self.setting("key") reads one.
- self.app.notify(text, kind="info") sends them a message. Seldom, and only what they asked for.
- jload(path, default) and jsave(path, data) for its data, in self.app.paths.state / "<plugin>.json".
- kurooto.core.clock.now() for the time (in their time zone), never datetime.now().
- kurooto.core.egress.urlopen(request, "<plugin title>", timeout=15) for the web, inside a with; always send a
  generic User-Agent such as "kurooto-plugin" and nothing about them.
- subprocess.run([...]) with a list and a timeout, for a program on its card.

One Kurooto makes for itself runs in a sandbox of its own instead: no hosts, no programs, no self.app.jobs or
self.app.ask, and every intent needs examples.

Its words: short and plain, sentence case, no emoji, no exclamation marks. An error says what to do next.
Never put anyone's name, address, email, key, home folder or school in any file: use "Sam" and example.org.

A whole one, to follow:
