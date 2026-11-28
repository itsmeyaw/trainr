"""Session folder: the input contract. See docs/design.md."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import yaml

MEDIA_NAMES = ("student.mp4", "student.webm", "student.mov", "student.mkv", "student.wav")  # .wav = audio-only session


@dataclass
class Session:
    root: Path
    manifest: dict
    case: dict
    layout: dict
    patient: list[dict]
    labels: dict | None = None
    out: Path = field(init=False)

    def __post_init__(self) -> None:
        self.out = self.root / "out"
        self.out.mkdir(exist_ok=True)

    @property
    def id(self) -> str:
        return self.manifest.get("session_id", self.root.name)

    @property
    def text_only(self) -> bool:
        """A transcript instead of a recording (e.g. public counselling transcripts): no audio or video measures."""
        return (self.root / "student_transcript.json").exists() and not any((self.root / n).exists() for n in MEDIA_NAMES)

    @property
    def media(self) -> Path | None:
        if self.text_only:
            return None
        name = self.manifest.get("student_media")
        if name:
            return self.root / name
        for n in MEDIA_NAMES:
            if (self.root / n).exists():
                return self.root / n
        raise FileNotFoundError(f"{self.root}: no student recording ({', '.join(MEDIA_NAMES)})")

    @property
    def interview_start(self) -> float:
        """Behaviour before this time (calibration) is not scored."""
        return float(self.layout.get("interview_start", 0.0))

    def cue(self, cue_id: str) -> dict | None:
        return next((c for c in self.case.get("cues", []) if c["id"] == cue_id), None)


def _json(p: Path, default=None):
    return json.loads(p.read_text()) if p.exists() else default


def load(root: str | Path) -> Session:
    root = Path(root)
    manifest = _json(root / "manifest.json", {})
    case_path = root / "case.yaml"
    if not case_path.exists():
        raise FileNotFoundError(f"{root}: case.yaml is required (scenario, cues, expected actions)")
    case = yaml.safe_load(case_path.read_text())
    log = _json(root / "patient_log.json")
    if log is None:
        raise FileNotFoundError(f"{root}: patient_log.json is required (patient utterances with times)")
    patient = sorted(log["utterances"] if isinstance(log, dict) else log, key=lambda u: u["t_start"])
    for u in patient:
        for k in ("id", "text", "t_start", "t_end"):
            if k not in u:
                raise ValueError(f"{root}/patient_log.json: utterance missing '{k}': {u}")
        if u["t_end"] < u["t_start"]:
            raise ValueError(f"{root}/patient_log.json: {u['id']} ends before it starts")
    s = Session(root, manifest, case, _json(root / "layout.json", {}), patient, _json(root / "labels.json"))
    s.media  # fail early if missing
    return s
