import re

import pytest

from trainr_agent.tics import Tics

CASES = {
    "Honestly, I'm tired.": "I'm tired.",
    "[sighs] Honestly, it's nothing.": "[sighs] It's nothing.",
    "It's fine, honestly.": "It's fine.",
    "I, honestly, don't know.": "I don't know.",
    "I honestly don't know.": "I don't know.",
    "I'm tired. To be honest, I can't sleep.": "I'm tired. I can't sleep.",
    "Not great, to be honest.": "Not great.",
    "If I'm honest, no.": "No.",
    "I feel like a burden, to be honest with you.": "I feel like a burden.",
    # kept: the words carry meaning here, or are not the tic
    "It's hard to be honest with my sister.": "It's hard to be honest with my sister.",
    "Honest, it's fine.": "Honest, it's fine.",
    "I'd sooner talk to someone. If it helps.": "I'd sooner talk to someone. If it helps.",
    "Just... low.": "Just... low.",
}
SPLITS = {
    "chars": list,
    "words": lambda s: re.findall(r"\S+\s*", s),
    "tokens": lambda s: [s[i:i + 3] for i in range(0, len(s), 3)],
    "whole": lambda s: [s],
}


@pytest.mark.parametrize("split", SPLITS)
@pytest.mark.parametrize("reply", CASES)
def test_the_tic_comes_out_however_the_reply_streams(reply, split):
    t = Tics()
    assert "".join(t.feed(p) for p in SPLITS[split](reply)) + t.end() == CASES[reply]


def test_text_is_held_back_only_while_it_could_be_a_tic():
    t = Tics()
    assert t.feed("Not great. ") == "Not great. "
    assert t.feed("To") == ""  # could be "To be honest"
    assert t.feed(" bed late.") == "To bed late."
