"""Face, gaze and head measures from the student's video (MediaPipe Face Landmarker).

Outputs observable behaviour only: smiles, brow lowering, gaze region, nods, head shakes,
head turned away/down, leaning in/back, face not visible. No emotion labels.
"""

from __future__ import annotations

import math
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import vision
from mediapipe.tasks.python.core.base_options import BaseOptions

MODEL = Path(__file__).resolve().parents[2] / "models" / "face_landmarker.task"
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
    "face_landmarker/float16/latest/face_landmarker.task"
)


@dataclass
class Track:
    """Per-frame measures. Angles in degrees; head pitch > 0 = head down, yaw > 0 = turned to the student's right."""

    t: np.ndarray
    found: np.ndarray
    yaw: np.ndarray
    pitch: np.ndarray
    roll: np.ndarray
    eye_h: np.ndarray  # eye-in-head horizontal, >0 = looking to the student's right
    eye_v: np.ndarray  # eye-in-head vertical, >0 = looking up
    smile: np.ndarray
    brow: np.ndarray
    scale: np.ndarray  # outer-eye-corner distance, fraction of frame width
    fps: float

    def save(self, path: Path) -> None:
        np.savez_compressed(path, **{k: v for k, v in self.__dict__.items()})

    @classmethod
    def load(cls, path: Path) -> "Track":
        d = np.load(path)
        return cls(**{k: (float(d[k]) if k == "fps" else d[k]) for k in d.files})


def _ensure_model() -> Path:
    if not MODEL.exists():
        MODEL.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(MODEL_URL, MODEL)
    return MODEL


def _angles(m: np.ndarray) -> tuple[float, float, float]:
    r = m[:3, :3]
    pitch = math.degrees(math.atan2(r[2, 1], r[2, 2]))  # nose down → positive (checked on stock footage)
    yaw = math.degrees(math.asin(max(-1.0, min(1.0, -r[2, 0]))))
    roll = math.degrees(math.atan2(r[1, 0], r[0, 0]))
    return yaw, pitch, roll


def track(video: Path, step: int = 1) -> Track:
    """Run the face landmarker on every `step`-th frame."""
    opts = vision.FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(_ensure_model())),
        running_mode=vision.RunningMode.VIDEO,
        num_faces=1,
        output_face_blendshapes=True,
        output_facial_transformation_matrixes=True,
    )
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    rows: list[tuple] = []
    nan = float("nan")
    with vision.FaceLandmarker.create_from_options(opts) as lm:
        i = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if i % step:
                i += 1
                continue
            t = i / fps
            img = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            r = lm.detect_for_video(img, int(t * 1000))
            if r.face_landmarks:
                b = {c.category_name: c.score for c in r.face_blendshapes[0]}
                yaw, pitch, roll = _angles(np.array(r.facial_transformation_matrixes[0]))
                p = r.face_landmarks[0]
                scale = math.dist((p[33].x, p[33].y), (p[263].x, p[263].y))
                eye_h = (b["eyeLookInLeft"] + b["eyeLookOutRight"] - b["eyeLookOutLeft"] - b["eyeLookInRight"]) / 2
                eye_v = (b["eyeLookUpLeft"] + b["eyeLookUpRight"] - b["eyeLookDownLeft"] - b["eyeLookDownRight"]) / 2
                smile = (b["mouthSmileLeft"] + b["mouthSmileRight"]) / 2
                brow = (b["browDownLeft"] + b["browDownRight"]) / 2
                rows.append((t, 1, yaw, pitch, roll, eye_h, eye_v, smile, brow, scale))
            else:
                rows.append((t, 0, nan, nan, nan, nan, nan, nan, nan, nan))
            i += 1
    cap.release()
    a = np.array(rows, dtype=float).reshape(-1, 10)
    return Track(*(a[:, k] for k in range(10)), fps=fps / step)


# ---------------------------------------------------------------- events


def _runs(mask: np.ndarray, t: np.ndarray, min_dur: float, max_gap: float = 0.2) -> list[tuple[float, float]]:
    """Time spans where `mask` holds for at least `min_dur` s, bridging gaps shorter than `max_gap`."""
    spans: list[list[float]] = []
    dt = float(np.median(np.diff(t))) if len(t) > 1 else 0.033
    for ti, m in zip(t, mask):
        if not m:
            continue
        if spans and ti - spans[-1][1] <= max_gap + dt:
            spans[-1][1] = ti
        else:
            spans.append([ti, ti])
    return [(s, e + dt) for s, e in spans if e + dt - s >= min_dur]


def _smooth(x: np.ndarray, n: int) -> np.ndarray:
    if n <= 1:
        return x
    filled = x.copy()
    idx = np.flatnonzero(~np.isnan(filled))
    if len(idx) == 0:
        return filled
    filled = np.interp(np.arange(len(x)), idx, filled[idx])
    k = np.ones(n) / n
    return np.convolve(np.pad(filled, (n // 2, n - 1 - n // 2), mode="edge"), k, mode="valid")


def _pivots(x: np.ndarray, amp: float) -> list[int]:
    """Indices of alternating peaks/troughs that differ from their neighbours by at least `amp`."""
    piv: list[int] = []
    hi = lo = 0
    trend = 0
    for i in range(1, len(x)):
        if x[i] > x[hi]:
            hi = i
        if x[i] < x[lo]:
            lo = i
        if trend != -1 and x[hi] - x[i] >= amp:
            piv.append(hi)
            trend, hi, lo = -1, i, i
        elif trend != 1 and x[i] - x[lo] >= amp:
            piv.append(lo)
            trend, hi, lo = 1, i, i
    return piv


def _oscillations(x: np.ndarray, t: np.ndarray, amp: float, max_half: float) -> list[tuple[float, float, int]]:
    """Back-and-forth movements: ≥ 2 consecutive swings of ≥ `amp`, each taking ≤ `max_half` s.

    Returns (start, end, swings).
    """
    piv = _pivots(x, amp)
    groups: list[list[int]] = []
    for a, b in zip(piv, piv[1:]):
        if t[b] - t[a] <= max_half:
            if groups and groups[-1][-1] == a:
                groups[-1].append(b)
            else:
                groups.append([a, b])
    return [(float(t[g[0]]), float(t[g[-1]]), len(g) - 1) for g in groups if len(g) - 1 >= 2]


@dataclass
class GazeCalibration:
    """Per-target feature means and a pooled covariance, from the session's calibration segments."""

    centroids: dict[str, np.ndarray]
    inv_cov: np.ndarray


EYE_W = 10.0  # eye-in-head blendshape units → roughly degrees, for the fallback rules
ACCEPT = 13.3  # chi-square (4 dof, 99%) on the inflated covariance


def gaze_features(tr: Track) -> np.ndarray:
    """Smoothed [yaw, pitch, eye_h, eye_v] per frame."""
    return np.stack([_smooth(x, 5) for x in (tr.yaw, tr.pitch, tr.eye_h, tr.eye_v)], axis=1)


def calibrate(tr: Track, segments: list[dict]) -> GazeCalibration | None:
    """Mahalanobis targets: lets each session weight head and eye features by how well they separate the targets."""
    f = gaze_features(tr)
    cents: dict[str, np.ndarray] = {}
    resid = []
    for seg in segments:
        m = (tr.t >= seg["t_start"] + 0.5) & (tr.t <= seg["t_end"]) & (tr.found > 0)
        x = f[m]
        x = x[np.isfinite(x).all(axis=1)]
        if len(x) >= 5:
            cents[seg["target"]] = np.median(x, axis=0)
            resid.append(x - x.mean(axis=0))
    if "patient" not in cents:
        return None
    r = np.vstack(resid)
    cov = 4 * np.cov(r.T) + np.diag([1.0, 1.0, 0.003, 0.003])  # inflate: people move more while talking than while calibrating
    return GazeCalibration(cents, np.linalg.inv(cov))


def gaze_regions(tr: Track, cal: GazeCalibration | None) -> np.ndarray:
    """Per-frame gaze region.

    Calibrated: patient / camera / notes (nearest calibration target), else down / side / up / screen.
    Uncalibrated: screen / down / side / up only — the patient tile cannot be told apart from the camera.
    """
    f = gaze_features(tr)
    out = np.full(len(tr.t), "none", dtype=object)
    ref = cal.centroids["patient"] if cal else np.array([0.0, 8.0, 0.0, 0.0])  # screen sits slightly below the camera
    for i in range(len(tr.t)):
        if not tr.found[i] or not np.isfinite(f[i]).all():
            continue
        x = f[i]
        if cal:
            d2 = {k: float((x - c) @ cal.inv_cov @ (x - c)) for k, c in cal.centroids.items()}
            name = min(d2, key=d2.get)
            if d2[name] <= ACCEPT:
                out[i] = name
                continue
        dx = (x[0] - ref[0]) + EYE_W * (x[2] - ref[2])
        dy = (x[1] - ref[1]) - EYE_W * (x[3] - ref[3])
        if dy > 10 and dy >= abs(dx):
            out[i] = "down"
        elif abs(dx) > 12:
            out[i] = "side"
        elif dy < -10:
            out[i] = "up"
        else:
            out[i] = "screen"
    return out


def events(tr: Track, cal: GazeCalibration | None = None) -> list[dict]:
    """Behaviour events with times in seconds. Thresholds are starting values, to be calibrated on labelled sessions."""
    ev: list[dict] = []
    t, ok = tr.t, tr.found > 0
    if len(t) == 0:
        return ev

    def add(kind: str, s: float, e: float, **kw) -> None:
        ev.append({"type": kind, "t_start": round(float(s), 2), "t_end": round(float(e), 2), "source": "video", **kw})

    for s, e in _runs(~ok, t, 1.0):
        add("face_not_visible", s, e)

    smile = _smooth(tr.smile, 5)
    base = np.nanpercentile(tr.smile[ok], 20) if ok.any() else 0.0
    for s, e in _runs((smile > 0.35) & (smile - base > 0.2), t, 0.4):
        m = (t >= s) & (t < e)
        add("smile", s, e, intensity=round(float(np.nanmax(smile[m])), 2))

    brow = _smooth(tr.brow, 5)
    bbase = np.nanpercentile(tr.brow[ok], 20) if ok.any() else 0.0
    for s, e in _runs((brow > 0.3) & (brow - bbase > 0.2), t, 0.5):
        add("brow_lowered", s, e)

    pitch = _smooth(tr.pitch, 3)
    yaw = _smooth(tr.yaw, 3)
    for s, e, n in _oscillations(pitch - _smooth(pitch, int(2 * tr.fps) | 1), t, amp=3.0, max_half=0.7):
        add("nod", s, e, count=(n + 1) // 2)
    for s, e, n in _oscillations(yaw - _smooth(yaw, int(2 * tr.fps) | 1), t, amp=5.0, max_half=0.7):
        add("head_shake", s, e, count=(n + 1) // 2)

    region = gaze_regions(tr, cal)
    # Looking at the patient or the camera is the default state; it is summarised per listening window, not emitted as events.
    for name, min_dur in (("down", 1.0), ("side", 1.0), ("up", 1.0), ("notes", 1.0)):
        for s, e in _runs(region == name, t, min_dur):
            add(f"gaze_{name}", s, e)

    scale = _smooth(tr.scale, 9)
    med = np.nanmedian(tr.scale[ok]) if ok.any() else np.nan
    if np.isfinite(med):
        for s, e in _runs(scale > 1.12 * med, t, 1.0):
            add("lean_in", s, e)
        for s, e in _runs(scale < 0.88 * med, t, 1.0):
            add("lean_back", s, e)
    return sorted(ev, key=lambda x: x["t_start"])


def gaze_share(tr: Track, region: np.ndarray, s: float, e: float) -> dict[str, float]:
    """Share of frames per gaze region within [s, e)."""
    m = (tr.t >= s) & (tr.t < e)
    n = int(m.sum())
    if n == 0:
        return {}
    vals, counts = np.unique(region[m].astype(str), return_counts=True)
    return {str(v): round(c / n, 2) for v, c in zip(vals, counts)}
