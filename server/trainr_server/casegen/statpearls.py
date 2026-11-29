"""StatPearls chapters from a local mirror of the NCBI LitArch open-access tarball.

Bookshelf pages answer scripts with a captcha and E-utilities return no chapter text, so the only automated route is
the ~2 GB tarball (CC BY-NC-ND 4.0). `mirror()` streams it once and keeps only the psychiatry chapters, unaltered, in
DATA_DIR/sources/statpearls. Run it with: python -m trainr_server.casegen.statpearls
"""

from __future__ import annotations

import json
import logging
import re
import sys
import tarfile
import urllib.request
from pathlib import Path
from xml.etree import ElementTree as ET

from .. import config
from .passages import Passage, sections, xml_text

log = logging.getLogger("trainr.casegen")

URL = "https://ftp.ncbi.nlm.nih.gov/pub/litarch/3d/12/statpearls_NBK430685.tar.gz"
LICENSE = "CC BY-NC-ND 4.0"
DIR = config.DATA / "sources" / "statpearls"
# chapters worth keeping: the diagnoses the rules cover, suicide risk and the psychiatric interview
KEEP = re.compile(r"depress|suicid|bipolar|mania|alcohol|panic|anxiety|post-?traumatic|ptsd|schizophren|psychosis|"
                  r"adjustment disorder|mental status|psychiatric (history|interview|evaluation)", re.IGNORECASE)
SKIP_SECTIONS = re.compile(r"review questions|references|continuing education|enhancing healthcare team|nursing|"
                           r"interprofessional|disclosure", re.IGNORECASE)


def _title(root: ET.Element) -> str:
    t = root.find("book-part/book-part-meta/title-group/title")
    if t is None:
        t = root.find(".//book-part-meta//title")
    return xml_text(t) if t is not None else ""


def mirror(dest: Path = DIR, url: str = URL) -> list[dict]:
    dest.mkdir(parents=True, exist_ok=True)
    index = []
    with urllib.request.urlopen(url, timeout=120) as r, tarfile.open(fileobj=r, mode="r|gz") as tar:
        for m in tar:
            if not m.name.endswith(".nxml"):
                continue
            raw = tar.extractfile(m).read()
            try:
                title = _title(ET.fromstring(raw))
            except ET.ParseError:
                continue
            if KEEP.search(title) and "(Archived)" not in title:
                aid = Path(m.name).stem
                (dest / f"{aid}.nxml").write_bytes(raw)
                index.append({"id": aid, "title": title})
                log.info("kept %s %s", aid, title)
    (dest / "index.json").write_text(json.dumps(sorted(index, key=lambda x: x["title"]), indent=1))
    return index


def index(dest: Path = DIR) -> list[dict]:
    p = dest / "index.json"
    return json.loads(p.read_text()) if p.is_file() else []


def find(title: str, dest: Path = DIR) -> dict | None:
    """The mirrored chapter with exactly this title (case-insensitive)."""
    return next((c for c in index(dest) if c["title"].lower() == title.lower()), None)


def passages(article_id: str, prefix: str, dest: Path = DIR) -> list[Passage]:
    root = ET.parse(dest / f"{article_id}.nxml").getroot()
    title, body = _title(root), root.find(".//body")
    if body is None:
        return []
    url = f"https://www.ncbi.nlm.nih.gov/books/n/statpearls/{article_id}/"
    return [Passage(f"{prefix}.{i}", "statpearls", f"StatPearls: {title}", sec, url, LICENSE, text)
            for i, (sec, text) in enumerate(sections(body, SKIP_SECTIONS), 1)]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    kept = mirror(Path(sys.argv[1]) if len(sys.argv) > 1 else DIR)
    print(f"kept {len(kept)} chapters")
