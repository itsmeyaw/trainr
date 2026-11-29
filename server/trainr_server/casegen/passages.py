"""Source passages and the code check that a quote really is in one."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass
from xml.etree import ElementTree as ET

MIN_QUOTE_WORDS = 5  # shorter quotes ("low mood") would match almost any passage
MAX_QUOTE_WORDS = 80


@dataclass(frozen=True)
class Passage:
    id: str  # unique within one generation, e.g. "SP3.12"
    source: str  # statpearls | europepmc | medlineplus
    doc: str  # document title
    section: str
    url: str
    license: str
    text: str

    def dict(self) -> dict:
        return asdict(self)


_DASHES = dict.fromkeys(map(ord, "‐‑‒–—―−"), "-")
_QUOTES = {ord(c): "'" for c in "‘’‚‛′"} | {ord(c): '"' for c in "“”„‟″"}


def normalise(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).translate(_DASHES).translate(_QUOTES).lower()
    s = re.sub(r"\[\d+(?:[-,]\d+)*\]", " ", s)  # citation marks such as [3] or [4,5]
    s = re.sub(r"[^\w%'.,;:()/+-]+", " ", s)
    return re.sub(r"\s+", " ", s).strip(" .,;:")


def quote_problem(quote: str, passage: Passage | None) -> str | None:
    """Why `quote` cannot count as evidence from `passage`, or None if it is a verbatim, long enough excerpt."""
    if passage is None:
        return "the passage id does not exist"
    n = len(quote.split())
    if n < MIN_QUOTE_WORDS:
        return f"the quote has {n} words; quote at least {MIN_QUOTE_WORDS}"
    if n > MAX_QUOTE_WORDS:
        return f"the quote has {n} words; quote at most {MAX_QUOTE_WORDS}"
    if normalise(quote) not in normalise(passage.text):
        return "the quote is not word for word in the passage"
    return None


# ---------------------------------------------------------------- JATS / BITS XML (StatPearls, Europe PMC)

_SKIP = {"xref", "table-wrap", "fig", "disp-formula", "inline-formula", "fn", "label"}


def xml_text(el: ET.Element) -> str:
    """Readable text of an element without citation marks, tables or figures."""
    out: list[str] = []

    def walk(e: ET.Element) -> None:
        if _local(e.tag) in _SKIP:
            if e.tail:
                out.append(e.tail)
            return
        if e.text:
            out.append(e.text)
        for c in e:
            walk(c)
        if e.tail:
            out.append(e.tail)

    if el.text:
        out.append(el.text)
    for c in el:
        walk(c)
    return re.sub(r"\s+", " ", "".join(out)).strip()


def _local(tag) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


_DSM = re.compile(r"\bDSM\b|DSM-|Diagnostic and Statistical Manual", re.IGNORECASE)


def sections(body: ET.Element, skip_titles: re.Pattern) -> list[tuple[str, str]]:
    """(section title, paragraph or list text) for every paragraph and list under `body`, in order.

    DSM criteria are APA content that may not be fed to a model (docs/case-generator.md, sources): a paragraph that
    names the DSM is dropped, and so is every list that follows it in the same section, since that list is usually the
    criteria themselves.
    """
    out: list[tuple[str, str]] = []

    def walk(sec: ET.Element, title: str) -> None:
        after_dsm = False
        for child in sec:
            tag = _local(child.tag)
            if tag == "sec":
                t = child.find("title")
                sub = xml_text(t) if t is not None else title
                if not skip_titles.search(sub):
                    walk(child, sub if title == "" else f"{title} / {sub}")
            elif tag == "p":
                if child.find(".//list") is not None:  # a paragraph that wraps a list
                    walk(child, title)
                    continue
                text = xml_text(child)
                after_dsm = bool(_DSM.search(text))
                if text and not after_dsm:
                    out.append((title, text))
            elif tag == "list":
                items = [xml_text(i) for i in child if _local(i.tag) == "list-item"]
                text = " ".join(f"• {i}" for i in items if i)
                if text and not after_dsm and not _DSM.search(text):
                    out.append((title, text))

    walk(body, "")
    return out
