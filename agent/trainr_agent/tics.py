"""Takes the model's verbal tic ("honestly", "to be honest") out of a reply as it streams, before speech and transcript.

Telling the model not to say it made it correct itself aloud, so the words are removed in code instead. Text is held
back only while its end could still be the start of a tic, so a reply is delayed by a word at most.
"""

from __future__ import annotations

import re

PHRASES = ("honestly", "to be honest with you", "to be honest", "if i'm honest", "i'll be honest")
_TIC = r"(?:honestly|to be honest(?: with you)?|if i['’]m honest|i['’]ll be honest)"
_AFTER_COMMA_END = re.compile(rf",\s*{_TIC}(?=\s*[.?!…]|$)", re.I)  # "It's fine, honestly."
_BETWEEN_COMMAS = re.compile(rf",\s*{_TIC}\s*,", re.I)  # "I, honestly, don't know"
_AT_START = re.compile(rf"(\x00\s*|(?<=[.?!…]\s)|(?<=\]\s)){_TIC}\b,?\s*", re.I)  # "Honestly, I'm tired."
_INSIDE = re.compile(r"\s+honestly\b(?!,)", re.I)  # "I honestly don't know"; other tics mid-sentence carry meaning
_CAP = "\x01"


def _norm(s: str) -> str:
    return " ".join(s.replace("’", "'").lower().split())


def _could_grow(tail: str) -> bool:
    """The tail is the start of a tic, or a whole tic waiting for what follows it ("honestly," then "i" of "I'm")."""
    tail = tail[:-1] if tail.endswith(",") else tail
    if not tail or any(p.startswith(tail) for p in PHRASES):
        return True
    whole = next((p for p in PHRASES if tail.startswith(p + ",")), None)
    return bool(whole) and _could_grow(tail[len(whole) + 1:].strip())


class Tics:
    def __init__(self) -> None:
        self.buf = ""
        self.at_start = True  # what was let through so far ends a sentence (or is nothing, or a voice tag)
        self.cap = False  # the next letter let through starts a sentence

    def _hold_from(self) -> int:
        """Where the tail that could still grow into a tic (or into ", honestly.") begins."""
        for m in re.finditer(r",|[^\s,]+", self.buf):
            if _could_grow(_norm(self.buf[m.start():].lstrip(","))):
                start = m.start()
                while start and self.buf[start - 1].isspace():  # with the space before it, which a tic takes along
                    start -= 1
                return start
        return len(self.buf)

    def _clean(self, s: str) -> str:
        s = ("\x00" if self.at_start else "") + s
        s = _AFTER_COMMA_END.sub("", s)
        s = _BETWEEN_COMMAS.sub("", s)
        s = _AT_START.sub(lambda m: m.group(1) + _CAP, s).replace("\x00", "")
        s = _INSIDE.sub("", s)
        if self.cap:
            s = _CAP + s
        s = re.sub(_CAP + r"(\s*)([a-z])", lambda m: m.group(1) + m.group(2).upper(), s)
        self.cap = s.rstrip().endswith(_CAP)
        s = s.replace(_CAP, "")
        if s.strip():
            self.at_start = bool(re.search(r"[.?!…\]]\s*$", s))
        return s

    def feed(self, text: str) -> str:
        self.buf += text
        cut = self._hold_from()
        out, self.buf = self.buf[:cut], self.buf[cut:]
        return self._clean(out) if out else ""

    def end(self) -> str:
        out, self.buf = self.buf, ""
        return self._clean(out) if out else ""
