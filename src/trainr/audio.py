"""Student audio: speech activity (Silero VAD), words with times (Amazon Transcribe or ElevenLabs), voice measures (Praat)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import time
import urllib.request
import uuid
import wave
from pathlib import Path

import numpy as np

SR = 16000
BUCKET = "trainr-poc-{account}-{region}"


def to_wav(src: Path, dst: Path, channel: int | None = None) -> Path:
    """Decode any media to 16 kHz mono 16-bit WAV. `channel` picks one channel of a multichannel file."""
    af = f"pan=mono|c0=c{channel}," if channel is not None else ""
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-af", f"{af}aresample={SR}", "-ac", "1", "-sample_fmt", "s16", str(dst)]
    subprocess.run(cmd, check=True)
    return dst


def read_wav(path: Path) -> np.ndarray:
    with wave.open(str(path)) as w:
        if w.getframerate() != SR or w.getnchannels() != 1:
            raise ValueError(f"{path}: expected {SR} Hz mono")
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768


def speech_segments(wav: Path) -> list[tuple[float, float]]:
    """Speech spans in seconds (Silero VAD)."""
    import torch
    from silero_vad import get_speech_timestamps, load_silero_vad

    x = torch.from_numpy(read_wav(wav))
    ts = get_speech_timestamps(
        x, load_silero_vad(), sampling_rate=SR, threshold=0.5,
        min_speech_duration_ms=120, min_silence_duration_ms=200, speech_pad_ms=30, return_seconds=True,
    )
    return [(float(t["start"]), float(t["end"])) for t in ts]


# ---------------------------------------------------------------- Amazon Transcribe


def _sha1(p: Path) -> str:
    return hashlib.sha1(p.read_bytes()).hexdigest()


PSYCH_TERMS = """anhedonia SSRI SNRI sertraline fluoxetine citalopram escitalopram mirtazapine venlafaxine duloxetine lithium
quetiapine olanzapine aripiprazole risperidone clozapine haloperidol benzodiazepine diazepam lorazepam zopiclone psychosis
psychotic schizophrenia bipolar hypomania mania delusion delusional hallucination paranoia paranoid antidepressant antipsychotic
psychotherapy psychoeducation CBT PTSD OCD ADHD agoraphobia insomnia suicidal self-harm overdose ideation rumination
dissociation akathisia serotonin mood-stabiliser detox withdrawal Samaritans crisis-team""".split()


def _phrase(term: str) -> str | None:
    """Transcribe custom-vocabulary phrase syntax: hyphens between words, acronyms as S.S.R.I."""
    term = term.strip()
    if term.isupper() and term.isalpha() and len(term) <= 6:
        return ".".join(term) + "."
    p = re.sub(r"[^A-Za-z'\-. ]", "", term).strip().replace(" ", "-")
    return p or None


def ensure_vocabulary(terms: list[str], region: str = "us-east-1") -> str | None:
    """Create (once) and return a Transcribe custom vocabulary for psychiatric terms plus the case's own terms."""
    import boto3

    phrases = sorted({p for p in map(_phrase, PSYCH_TERMS + list(terms)) if p})
    name = "trainr-" + hashlib.sha1("|".join(phrases).encode()).hexdigest()[:12]
    tx = boto3.client("transcribe", region_name=region)
    try:
        state = tx.get_vocabulary(VocabularyName=name)["VocabularyState"]
    except tx.exceptions.BadRequestException:
        try:
            tx.create_vocabulary(VocabularyName=name, LanguageCode="en-US", Phrases=phrases)
        except tx.exceptions.ConflictException:  # created concurrently by another session
            pass
        state = "PENDING"
    for _ in range(120):
        if state != "PENDING":
            break
        time.sleep(5)
        state = tx.get_vocabulary(VocabularyName=name)["VocabularyState"]
    return name if state == "READY" else None


def transcribe(wav: Path, cache: Path, region: str = "us-east-1", vocabulary: str | None = None) -> list[dict]:
    """Words with start/end times and confidence. Results are cached by audio hash and vocabulary."""
    import boto3

    digest = _sha1(wav)
    key_id = f"{digest}|{vocabulary or ''}"
    if cache.exists():
        cached = json.loads(cache.read_text())
        if cached.get("key") == key_id:
            return cached["words"]
    account = boto3.client("sts", region_name=region).get_caller_identity()["Account"]
    bucket = BUCKET.format(account=account, region=region)
    s3 = boto3.client("s3", region_name=region)
    try:
        s3.head_bucket(Bucket=bucket)
    except s3.exceptions.ClientError:
        kw = {} if region == "us-east-1" else {"CreateBucketConfiguration": {"LocationConstraint": region}}
        s3.create_bucket(Bucket=bucket, **kw)
    key = f"audio/{digest}.wav"
    s3.upload_file(str(wav), bucket, key)
    tx = boto3.client("transcribe", region_name=region)
    job = f"trainr-{digest[:12]}-{uuid.uuid4().hex[:6]}"
    settings = {"ShowAlternatives": False}
    if vocabulary:
        settings["VocabularyName"] = vocabulary
    tx.start_transcription_job(
        TranscriptionJobName=job, LanguageCode="en-US", MediaFormat="wav",
        Media={"MediaFileUri": f"s3://{bucket}/{key}"}, Settings=settings,
    )
    while True:
        st = tx.get_transcription_job(TranscriptionJobName=job)["TranscriptionJob"]
        if st["TranscriptionJobStatus"] in ("COMPLETED", "FAILED"):
            break
        time.sleep(3)
    if st["TranscriptionJobStatus"] == "FAILED":
        raise RuntimeError(f"Transcribe failed: {st.get('FailureReason')}")
    with urllib.request.urlopen(st["Transcript"]["TranscriptFileUri"]) as r:
        result = json.load(r)
    words = parse_transcribe(result)
    cache.write_text(json.dumps({"key": key_id, "job": job, "words": words}))
    return words


def parse_transcribe(result: dict) -> list[dict]:
    words: list[dict] = []
    for it in result["results"]["items"]:
        alt = it["alternatives"][0]
        if it["type"] == "pronunciation":
            words.append({"w": alt["content"], "start": float(it["start_time"]), "end": float(it["end_time"]),
                          "conf": float(alt.get("confidence", 0))})
        elif words:  # punctuation attaches to the previous word
            words[-1]["w"] += alt["content"]
    return words


# ---------------------------------------------------------------- ElevenLabs Scribe (used by the web app)


def transcribe_elevenlabs(wav: Path, cache: Path, terms: list[str] = (), model: str = "scribe_v3") -> list[dict]:
    """Words with times via ElevenLabs batch speech-to-text, fillers kept and biased to psychiatric terms. Cached like
    transcribe(), under a key of its own so Transcribe caches stay valid."""
    import urllib3

    keyterms = sorted({t for t in PSYCH_TERMS + list(terms) if len(t) <= 50 and len(t.split()) <= 5 and not set(t) & set("<>{}[]\\")})
    key_id = f"elevenlabs:{model}|{_sha1(wav)}|{hashlib.sha1('|'.join(keyterms).encode()).hexdigest()[:12]}"
    if cache.exists():
        cached = json.loads(cache.read_text())
        if cached.get("key") == key_id:
            return cached["words"]
    fields = [("model_id", model), ("language_code", "en"), ("timestamps_granularity", "word"), ("tag_audio_events", "false"),
              ("diarize", "false"), ("no_verbatim", "false"), *(("keyterms", k) for k in keyterms),
              ("file", (wav.name, wav.read_bytes(), "audio/wav"))]
    retry = urllib3.Retry(total=3, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504], allowed_methods=None)
    r = urllib3.PoolManager().request("POST", "https://api.elevenlabs.io/v1/speech-to-text", fields=fields,
                                      headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]}, timeout=600.0, retries=retry)
    if r.status != 200:
        raise RuntimeError(f"ElevenLabs speech-to-text failed ({r.status}): {r.data[:300]!r}")
    words = parse_elevenlabs(json.loads(r.data))
    cache.write_text(json.dumps({"key": key_id, "words": words}))
    return words


def parse_elevenlabs(result: dict) -> list[dict]:
    words: list[dict] = []
    for it in result.get("words", []):
        text = it.get("text", "").strip()
        if it.get("type") != "word" or not text:
            continue
        if words and not re.search(r"\w", text):  # punctuation attaches to the previous word
            words[-1]["w"] += text
            continue
        words.append({"w": text, "start": float(it["start"]), "end": float(it["end"]),
                      "conf": round(float(np.exp(it.get("logprob", 0.0))), 3)})
    return words


# ---------------------------------------------------------------- voice measures


def voice_measures(wav: Path, spans: list[tuple[float, float]]) -> list[dict]:
    """Per span: pitch median and range (semitones re 100 Hz) and mean intensity (dB)."""
    import parselmouth

    snd = parselmouth.Sound(str(wav))
    pitch = snd.to_pitch(time_step=0.01, pitch_floor=75, pitch_ceiling=500)
    f0, ft = pitch.selected_array["frequency"], pitch.xs()
    inten = snd.to_intensity(minimum_pitch=75, time_step=0.01)
    iv, it = inten.values[0], inten.xs()
    out = []
    for s, e in spans:
        m = (ft >= s) & (ft < e) & (f0 > 0)
        st = 12 * np.log2(f0[m] / 100) if m.any() else np.array([])
        im = (it >= s) & (it < e)
        db = iv[im]
        db = db[db > np.percentile(db, 30)] if db.size else db  # skip pauses inside the span
        out.append({
            "f0_median_st": round(float(np.median(st)), 1) if st.size >= 10 else None,
            "f0_range_st": round(float(np.percentile(st, 90) - np.percentile(st, 10)), 1) if st.size >= 10 else None,
            "intensity_db": round(float(np.mean(db)), 1) if db.size else None,
        })
    return out
