"""core/dress.py (notify.markdown, 0.16.1): Kurooto's own messages set in Markdown, no word changed; and only its own,
only in the chat."""

import re

import pytest

from kurooto.core.dress import dress


def bare(s: str) -> str:
    """What's left without marks, spacing and the punctuation a heading or a list replaces."""
    return re.sub(r"[*`:;.()\s-]", "", s)


def test_headings_labels_and_lists():
    got = dress(
        "While you slept:\n- Read 12 stretches of your books.\n• Last night's log: runs/2026-01-02-nightly.md\n\n"
        "Two notes changed (your edit wins):\n1. Limits, 12 Dec\n\n\n\nSay /inbox to see them."
    )
    assert got == (
        "**While you slept**\n- Read 12 stretches of your books.\n- **Last night's log:** `runs/2026-01-02-nightly.md`"
        "\n\n**Two notes changed** (your edit wins)\n1. Limits, 12 Dec\n\nSay `/inbox` to see them."
    )


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("Reminder: call Sam", "**Reminder:** call Sam"),
        ("14:30 Linear Algebra, room 204\n16:00-17:00 Lab", "**14:30** Linear Algebra, room 204\n**16:00-17:00** Lab"),
        ("Weekly review\nIt went well.\n\nTo do\nThe form", "**Weekly review**\nIt went well.\n\n**To do**\nThe form"),
        ("Done.", "Done."),
        ("Is it at 5?", "Is it at 5?"),
        ("", ""),
        # left alone: links, either/or, a path inside a link, marks of its own, code
        ("https://example.com/a/b.md and/or this", "https://example.com/a/b.md and/or this"),
        ("**Mine:** see `/help`", "**Mine:** see `/help`"),
        ("```\nNote: /help\n```", "```\nNote: /help\n```"),
        ("[the page](https://example.com): a/b.md", "[the page](https://example.com): a/b.md"),
        ("2 * 3 = 6, so x_1: fine", "2 * 3 = 6, so x_1: fine"),
    ],
)
def test_small_ones(text, want):
    assert dress(text) == want


def test_a_bracket_that_is_a_list_becomes_one():
    got = dress(
        "3 problems need a look (2 links to pages that aren't there any more; 9 notes nobody links to; 1 heading you "
        "may have renamed). /link reports has them all."
    )
    assert got.split("\n") == [
        "**3 problems need a look**", "- 2 links to pages that aren't there any more", "- 9 notes nobody links to",
        "- 1 heading you may have renamed", "", "`/link` reports has them all.",
    ]  # fmt: skip


def test_a_wall_of_sentences_is_broken_up_and_no_word_is_lost():
    wall = (
        "The run died last night and I read the code it came from. It stops when the first file is empty, because the "
        "mean of nothing is nan. Two lines would fix that. Prof. Rao's version checks for it before the loop. I "
        "haven't changed anything, since it's your repository. Say so and I'll do it now."
    )
    got = dress(wall)
    assert got.count("\n\n") == 2 and "Prof. Rao's" in got
    assert got.split() == wall.split()


def test_twice_is_the_same_as_once():
    for t in (
        "Today:\n- 09:30 Lab\n- Due: the form\n\nSee /today.",
        "3 things (one that is long enough to count; another that is long enough; a third that is long enough too, "
        "yes; x). And a line after it.",
    ):
        assert dress(dress(t)) == dress(t) and bare(dress(t)) == bare(t)


def test_the_chat_gets_it_dressed_and_an_ai_answer_as_it_is(env):
    from kurooto.core.notify import Message
    from kurooto.modules.calls.chat import PhoneChat

    class C:
        app = env.app
        _dressed = PhoneChat._dressed

    c = C()
    assert c._dressed(Message("Due:\n- the form")) == "**Due**\n- the form"
    assert c._dressed(Message("Due:\n- the form", tail="_12 s_")) == "Due:\n- the form"
    env.app.settings.set("notify.markdown", False)
    assert c._dressed(Message("Due:\n- the form")) == "Due:\n- the form"
