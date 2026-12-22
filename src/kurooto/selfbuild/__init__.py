"""Build X into yourself (0.12.0): you ask for something Kurooto can't do, and it becomes a plugin of yours.

    plan.py      your words -> a check that it can't already -> a card: what it will do, reach and be called
    make.py      your yes -> your AI writes it in a scratch folder, with tests and a README -> it's tried -> your Add
    tryout.py    runs inside a sandbox: loads the plugin in a pretend Kurooto, runs its tests and your example
    testing.py   that pretend Kurooto (kurooto.selfbuild.testing.Plugin), for the plugin's own tests too
    scan.py      keys and personal details in its files: nothing is added or pushed while there are any
    publish.py   its repository on your GitHub, private unless you said public
    store.py     the builds, <state>/builds.json

A plugin is an add-on (core/addons.py): a git repository with a card, pinned at one commit, off its card's limits it
can't go (core/fence.py). What's here only writes one and hands it to the same Add as anyone else's. The feature is
modules/selfbuild.py; docs/wiki/dev/selfbuild.md has the design.
"""
