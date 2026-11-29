"""The allow-listed clinical sources: StatPearls (local mirror), Europe PMC (open-access reviews) and MedlinePlus.

No general web search. Every passage keeps its source, URL and licence. Network answers are cached on disk, so a
second case about the same diagnosis fetches nothing.
"""

from __future__ import annotations

import hashlib
import html
import json
import logging
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from xml.etree import ElementTree as ET

from .. import config
from . import statpearls
from .passages import Passage, sections

log = logging.getLogger("trainr.casegen")

CACHE = config.DATA / "sources" / "cache"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"
MEDLINEPLUS = "https://wsearch.nlm.nih.gov/ws/query"
UA = "trainr-casegen/0.1 (research prototype)"
# licences that allow quoting short passages in a non-commercial prototype (docs/case-generator.md, sources)
EPMC_LICENSES = ("cc by", "cc0", "cc by-nc", "cc by-sa", "cc by-nc-sa", "cc by-nd", "cc by-nc-nd")
EPMC_KEEP = re.compile(r"introduc|background|clinical|present|symptom|feature|sign|epidemiolog|risk|course|prognos|"
                       r"diagnos|differential|comorbid|assess|onset|natural history|phenomenolog|overview", re.IGNORECASE)
EPMC_SKIP = re.compile(r"method|result|statistic|acknowledg|funding|conflict|author|abbreviat|supplement|availability|"
                       r"reference|limitation|search strategy|declaration|ethic", re.IGNORECASE)


def _get(url: str, params: dict, cache: Path = CACHE) -> bytes:
    full = f"{url}?{urllib.parse.urlencode(params)}" if params else url
    p = cache / f"{hashlib.sha256(full.encode()).hexdigest()[:24]}.bin"
    if p.is_file():
        return p.read_bytes()
    log.info("fetching %s", full[:160])
    last: Exception | None = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(full, headers={"User-Agent": UA}), timeout=60) as r:
                body = r.read()
            cache.mkdir(parents=True, exist_ok=True)
            p.write_bytes(body)
            return body
        except Exception as e:  # 429s and timeouts: back off and retry
            last = e
            time.sleep(2 ** attempt)
    raise RuntimeError(f"could not fetch {url}: {last}")


# ---------------------------------------------------------------- StatPearls


def statpearls_passages(title: str, prefix: str, skip: str | None = None) -> list[Passage]:
    ch = statpearls.find(title)
    if ch is None:
        raise RuntimeError(f"StatPearls chapter '{title}' is not in the local mirror; run python -m trainr_server.casegen.statpearls")
    ps = statpearls.passages(ch["id"], prefix)
    if skip:
        rx = re.compile(skip, re.IGNORECASE)
        ps = [p for p in ps if not rx.search(p.section)]
    return ps


# ---------------------------------------------------------------- MedlinePlus (public domain health topics)


def medlineplus_passages(term: str, prefix: str) -> list[Passage]:
    root = ET.fromstring(_get(MEDLINEPLUS, {"db": "healthTopics", "term": term, "retmax": 1}))
    doc = root.find(".//document")
    if doc is None:
        return []
    fields = {c.get("name"): c.text or "" for c in doc.findall("content")}
    title = re.sub(r"<[^>]+>", "", html.unescape(fields.get("title", term)))
    summary = html.unescape(fields.get("FullSummary", ""))
    out, section = [], ""
    for chunk in re.split(r"(<p>.*?</p>|<ul>.*?</ul>)", summary, flags=re.DOTALL):
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", chunk.replace("<li>", " • "))).strip()
        if not text:
            continue
        if not chunk.startswith(("<p>", "<ul>")):
            section = text  # the question headings between paragraphs ("What causes depression?")
            continue
        out.append(Passage(f"{prefix}.{len(out) + 1}", "medlineplus", f"MedlinePlus: {title}", section, doc.get("url", ""),
                           "Public domain (MedlinePlus.gov, U.S. National Library of Medicine)", text))
    return out


# ---------------------------------------------------------------- Europe PMC (open-access review articles)


def epmc_search(query: str, n: int = 12) -> list[dict]:
    lic = " OR ".join(f'LICENSE:"{x.replace(" ", "-")}"' for x in EPMC_LICENSES)
    q = f'({query}) AND PUB_TYPE:"review" AND OPEN_ACCESS:y AND HAS_FT:y AND ({lic}) AND PUB_YEAR:[2015 TO 2026]'
    d = json.loads(_get(f"{EPMC}/search", {"query": q, "format": "json", "resultType": "core", "pageSize": n}))
    out = []
    for r in d.get("resultList", {}).get("result", []):
        if r.get("pmcid") and (r.get("license") or "").lower() in EPMC_LICENSES:
            out.append({"pmcid": r["pmcid"], "title": r.get("title", ""), "year": r.get("pubYear"),
                        "license": r["license"].upper(), "abstract": re.sub(r"<[^>]+>", "", r.get("abstractText", ""))[:1500]})
    return out


def epmc_passages(article: dict, prefix: str, max_chars: int = 20_000) -> list[Passage]:
    root = ET.fromstring(_get(f"{EPMC}/{article['pmcid']}/fullTextXML", {}))
    body = root.find(".//body")
    if body is None:
        return []
    url = f"https://europepmc.org/article/PMC/{article['pmcid']}"
    out, used = [], 0
    for sec, text in sections(body, EPMC_SKIP):
        top = sec.split(" / ")[0]
        if not EPMC_KEEP.search(sec) or EPMC_SKIP.search(top) or len(text) < 80:
            continue
        if used + len(text) > max_chars:
            break
        used += len(text)
        out.append(Passage(f"{prefix}.{len(out) + 1}", "europepmc", f"{article['title']} ({article['year']})", sec, url,
                           article["license"], text))
    return out
