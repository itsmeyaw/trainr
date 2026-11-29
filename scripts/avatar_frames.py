"""Pre-render the photo Avatar's frames from one portrait with LivePortrait's image retargeting.

Not part of the package: it needs a LivePortrait checkout (KwaiVGI/LivePortrait, tested at 9b294b3) with its
weights and its own Python environment (Python 3.10, torch 2.3; on Apple Silicon run with MPS fallback on).
The source is prepared once (crop, features, keypoints); each frame then only edits the keypoints and decodes.
The edits are those of LivePortrait's own retargeting sliders (src/gradio_pipeline.py), without gradio, except the
lowered brows (a frown, see `frame`).

    # try the sliders on a portrait: one sheet per slider
    PYTORCH_ENABLE_MPS_FALLBACK=1 <lp>/.venv/bin/python scripts/avatar_frames.py probe --lp <lp> --image face.jpg --out probe
    # the grids web/src/lib/avatar/photo.js composites, then the fine head-pitch bases (about 47 min on an M2 Pro)
    PYTORCH_ENABLE_MPS_FALLBACK=1 <lp>/.venv/bin/python scripts/avatar_frames.py grid --lp <lp> \
        --image scenarios/faces/jordan_hayes.jpg --out web/public/avatar/jordan_hayes
    # only the fine bases and the mouth cut, on a grid made before them
    ... scripts/avatar_frames.py fine --lp <lp> --image scenarios/faces/jordan_hayes.jpg --out web/public/avatar/jordan_hayes
"""
import argparse
import os
import sys
import time

import cv2
import numpy as np
import torch


class Portrait:
    def __init__(self, lp_dir, image, scale=2.3):
        sys.path.insert(0, os.path.abspath(lp_dir))
        from src.config.crop_config import CropConfig
        from src.config.inference_config import InferenceConfig
        from src.live_portrait_wrapper import LivePortraitWrapper
        from src.utils.camera import get_rotation_matrix
        from src.utils.crop import paste_back, prepare_paste_back
        from src.utils.cropper import Cropper
        from src.utils.io import load_img_online
        from src.utils.retargeting_utils import calc_eye_close_ratio, calc_lip_close_ratio

        self._rot, self._paste = get_rotation_matrix, paste_back
        cfg, crop_cfg = InferenceConfig(), CropConfig()
        crop_cfg.scale = scale
        self.w = LivePortraitWrapper(inference_cfg=cfg)
        cropper = Cropper(crop_cfg=crop_cfg)
        self.cropper, self.crop_cfg = cropper, crop_cfg
        self.img = load_img_online(image, mode="rgb", max_dim=1280, n=2)
        info = cropper.crop_source_image(self.img, crop_cfg)
        if info is None:
            raise SystemExit("no face found in the portrait")
        self.lmk, self.M = info["lmk_crop"], info["M_c2o"]
        self.mask = prepare_paste_back(cfg.mask_crop, self.M, dsize=(self.img.shape[1], self.img.shape[0]))
        with torch.no_grad():
            src = self.w.prepare_source(info["img_crop_256x256"])
            self.info = self.w.get_kp_info(src)
            self.R_s = get_rotation_matrix(self.info["pitch"], self.info["yaw"], self.info["roll"])
            self.f_s = self.w.extract_feature_3d(src)
            self.x_s = self.w.transform_keypoint(self.info)
        self.eye0 = float(calc_eye_close_ratio(self.lmk[None]).mean())
        self.lip0 = float(calc_lip_close_ratio(self.lmk[None])[0][0])

    @torch.no_grad()
    def frame(self, eye=None, lip=None, gx=0.0, gy=0.0, eyebrow=0.0, smile=0.0, wink=0.0,
              lv0=0.0, lv1=0.0, lv2=0.0, lv3=0.0, pitch=0.0, yaw=0.0, roll=0.0, full=True):
        """One frame. eye and lip are target open ratios (None keeps the source's); gx, gy the eyeball direction;
        lv0..lv3 LivePortrait's four lip variations; pitch, yaw, roll relative degrees. Returns RGB uint8."""
        i = self.info
        R_d = self._rot(i["pitch"] + pitch, i["yaw"] + yaw, i["roll"] + roll)
        R = (R_d @ self.R_s.permute(0, 2, 1)) @ self.R_s
        d = i["exp"].clone()
        if gx or gy:
            d[0, 11, 0] += gx * (0.0007 if gx > 0 else 0.001)
            d[0, 15, 0] += gx * (0.001 if gx > 0 else 0.0007)
            d[0, 11, 1] += gy * -0.001
            d[0, 15, 1] += gy * -0.001
            blink = -gy / 2.0
            d[0, 11, 1] += blink * -0.001
            d[0, 13, 1] += blink * 0.0003
            d[0, 15, 1] += blink * -0.001
            d[0, 16, 1] += blink * 0.0003
        if smile:
            for k, a, v in ((20, 1, -0.01), (14, 1, -0.02), (17, 1, 0.0065), (17, 2, 0.003), (13, 1, -0.00275),
                            (16, 1, -0.00275), (3, 1, -0.0035), (7, 1, -0.0035)):
                d[0, k, a] += smile * v
        if wink:
            for k, a, v in ((11, 1, 0.001), (13, 1, -0.0003), (17, 0, 0.0003), (17, 1, 0.0003), (3, 1, -0.0003)):
                d[0, k, a] += wink * v
        if eyebrow > 0:
            d[0, 1, 1] += eyebrow * 0.001
            d[0, 2, 1] += eyebrow * -0.001
        elif eyebrow < 0:
            # A frown: the inner ends of the brows pulled down. LivePortrait's own slider (the brows drawn together,
            # kp 1-2 x) read as worried on Jordan, not as lowered.
            d[0, 1, 1] += eyebrow * 0.001
            d[0, 2, 1] += eyebrow * -0.001
        if lv0:
            d[0, 19, 0] += lv0
        if lv1:
            for k, a, v in ((14, 1, 0.001), (3, 1, -0.0005), (7, 1, -0.0005), (17, 2, -0.0005)):
                d[0, k, a] += lv1 * v
        if lv2:
            for k, a, v in ((20, 2, -0.001), (20, 1, -0.001), (14, 1, -0.001)):
                d[0, k, a] += lv2 * v
        if lv3:
            for k, a, v in ((19, 1, 0.001), (19, 2, 0.0001), (17, 1, -0.0001)):
                d[0, k, a] += lv3 * v
        x_d = i["scale"] * (i["kp"] @ R + d) + i["t"]
        if eye is not None:
            x_d = x_d + self.w.retarget_eye(self.x_s, self.w.calc_combined_eye_ratio([[float(eye)]], self.lmk))
        if lip is not None:
            x_d = x_d + self.w.retarget_lip(self.x_s, self.w.calc_combined_lip_ratio([[float(lip)]], self.lmk))
        x_d = self.w.stitching(self.x_s, x_d)
        out = self.w.parse_output(self.w.warp_decode(self.f_s, self.x_s, x_d)["out"])[0]
        return self._paste(out, self.M, self.img, self.mask) if full else out


def label(img, text):
    img = img.copy()
    cv2.rectangle(img, (0, 0), (img.shape[1], 22), (0, 0, 0), -1)
    cv2.putText(img, text, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1, cv2.LINE_AA)
    return img


def probe(p, out):
    os.makedirs(out, exist_ok=True)
    e0, l0 = p.eye0, p.lip0
    sweeps = {
        "eye": [("eye", v) for v in (0.0, 0.1, 0.2, round(e0, 2), 0.5, 0.65)],
        "gx": [("gx", v) for v in (-28, -14, 0, 14, 28)],
        "gy": [("gy", v) for v in (-40, -20, 0, 20, 40, 60)],
        "eyebrow": [("eyebrow", v) for v in (-28, -14, 0, 14, 28)],
        "smile": [("smile", v) for v in (-0.6, -0.3, 0, 0.5, 1.0)],
        "lip": [("lip", v) for v in (0.0, round(l0, 2), 0.2, 0.4, 0.6)],
        "lv3": [("lv3", v) for v in (-80, 0, 40, 80, 120)],
        "lv1": [("lv1", v) for v in (-20, -10, 0, 8, 15)],
        "pose": [("pitch", -12), ("pitch", 12), ("yaw", -12), ("yaw", 12), ("roll", 8)],
    }
    t0 = time.time()
    neutral = p.frame()
    print(f"first frame {time.time() - t0:.2f}s; source eye ratio {e0:.3f}, lip ratio {l0:.3f}; image {p.img.shape}")
    cv2.imwrite(os.path.join(out, "neutral.png"), neutral[:, :, ::-1])
    x0, y0, x1, y1 = face_box(p)
    n, t0 = 0, time.time()
    for name, items in sweeps.items():
        tiles = []
        for key, v in items:
            f = p.frame(**{key: v})
            n += 1
            diff = np.abs(f.astype(np.int16) - neutral.astype(np.int16)).max(axis=2)
            ys, xs = np.where(diff > 18)
            box = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())) if len(xs) else None
            print(f"{key}={v}: changed {100 * (diff > 18).mean():.2f}% box {box}")
            cv2.imwrite(os.path.join(out, f"{key}_{v}.png"), f[:, :, ::-1])
            tiles.append(label(cv2.resize(f[y0:y1, x0:x1], (360, 360), interpolation=cv2.INTER_AREA), f"{key}={v}"))
        cv2.imwrite(os.path.join(out, f"sheet_{name}.png"), np.hstack(tiles)[:, :, ::-1])
    print(f"{n} frames in {time.time() - t0:.1f}s = {(time.time() - t0) / n:.2f}s each")
    print("face box", (x0, y0, x1, y1))


def face_box(p):
    """The square of the original image that LivePortrait re-renders, clipped to the image."""
    c = np.array([[0, 0, 1], [512, 0, 1], [512, 512, 1], [0, 512, 1]], dtype=np.float32) @ p.M[:2].T
    h, w = p.img.shape[:2]
    x0, y0 = np.clip(c.min(axis=0), 0, [w, h]).astype(int)
    x1, y1 = np.clip(c.max(axis=0), 0, [w, h]).astype(int)
    return x0, y0, x1, y1


# The grids the browser composites. Units are LivePortrait's: gx/gy eyeball offsets (gy < 0 is down),
# eye the target eye-open ratio, eyebrow the brow slider, smile the mouth-corner slider, lip the target lip-open ratio.
EYE_AXES = {"brow": [-35, -24, -16, -8, 0, 5, 10, 15, 20], "gy": [-38, -19, 0, 16], "gx": [-26, -13, 0, 13, 26],
            "eye": [0.0, 0.06, 0.12, 0.18, 0.24, 0.30, None, 0.47]}   # None: the portrait's own ratio
# lip: -1 is the lips pressed together (lip variation lv3 -70), 0 closed as in the portrait, above 0 the open ratio.
MOUTH_AXES = {"smile": [-0.6, -0.45, -0.3, -0.2, -0.1, 0, 0.125, 0.25, 0.5], "lip": [-1, -0.5, 0, 0.06, 0.12, 0.18, 0.24, 0.36]}
# Head lowered (LivePortrait pitch in degrees, + is down), each with a smaller eye grid: a lowered head looks down.
POSES = [2, 4, 6, 8, 10, 12]
POSE_EYE_AXES = {"brow": [-24, 0, 5, 10], "gy": [-38, -19, 0], "gx": [-13, 0, 13], "eye": [0.0, 0.08, 0.16, 0.24, None]}
EYE_RECT = (330, 110, 700, 370)     # generous boxes for the 1024 Jordan portrait; the masks narrow them
MOUTH_RECT = (400, 300, 690, 570)


def soft_mask(frames, neutral, rect, sigma=6.0, full=10.0, grow=9):
    """Alpha for a region: where any frame differs from the neutral one, grown and feathered to 0 at the box edge."""
    x0, y0, x1, y1 = rect
    base = neutral[y0:y1, x0:x1].astype(np.int16)
    d = np.zeros(base.shape[:2], np.float32)
    for fr in frames:
        d = np.maximum(d, np.abs(fr.astype(np.int16) - base).max(axis=2).astype(np.float32))
    d = cv2.GaussianBlur(d, (0, 0), sigma)
    a = np.clip(d / full, 0, 1)
    a = cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1, 2 * grow + 1)))
    a = cv2.GaussianBlur(a, (0, 0), grow)
    h, w = a.shape
    edge = np.minimum.outer(np.minimum(np.arange(h), np.arange(h)[::-1]), np.minimum(np.arange(w), np.arange(w)[::-1]))
    return np.clip(a * 1.6, 0, 1) * np.clip(edge / 18.0, 0, 1)


def atlas(frames, alpha, cols):
    h, w = frames[0].shape[:2]
    rows = -(-len(frames) // cols)
    out = np.zeros((rows * h, cols * w, 4), np.uint8)
    a8 = (alpha * 255).round().astype(np.uint8)
    for k, fr in enumerate(frames):
        r, c = divmod(k, cols)
        out[r * h:(r + 1) * h, c * w:(c + 1) * w, :3] = fr
        out[r * h:(r + 1) * h, c * w:(c + 1) * w, 3] = a8
    return out


def mouth_call(v):
    lip = v["lip"]
    return {"smile": v["smile"], "lip": lip if lip > 0 else None, "lv3": -70.0 * -lip if lip < 0 else 0.0}


def lower_lids(p, frame):
    """The lower lid of each eye in image pixels (LivePortrait landmarks 0-23 and 24-47 are the two eye outlines)."""
    info = p.cropper.crop_source_image(frame, p.crop_cfg)
    pts = np.asarray(info["lmk_crop"][:48], dtype=np.float64)   # despite the name, in image pixels
    lids = []
    for e in (pts[:24], pts[24:]):
        a, b = e[0:13], np.vstack([e[12:24], e[:1]])
        low = a if a[:, 1].mean() > b[:, 1].mean() else b
        lids.append([[round(float(x), 1), round(float(y), 1)] for x, y in low[np.argsort(low[:, 0])]])
    return sorted(lids, key=lambda l: l[0][0])


def grid(p, out):
    import itertools
    import json
    from PIL import Image
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    manifest = None
    for pitch in [0] + POSES:
        pre = f"p{pitch}_" if pitch else ""
        neutral = p.frame(pitch=pitch)
        Image.fromarray(neutral).save(os.path.join(out, pre + "base.jpg"), quality=90)
        level = {"pitch": pitch, "base": pre + "base.jpg", "lower_lids": lower_lids(p, neutral)}
        eye_axes = EYE_AXES if not pitch else POSE_EYE_AXES
        regions = (
            ("eyes", EYE_RECT, eye_axes, lambda v: {"eyebrow": v["brow"], "gy": v["gy"], "gx": v["gx"], "eye": v["eye"],
                                                    "pitch": pitch}, "brow"),
            ("mouth", MOUTH_RECT, MOUTH_AXES, lambda v: {**mouth_call(v), "pitch": pitch}, None),
        )
        for name, rect, axes, call, split in regions:
            x0, y0, x1, y1 = rect
            frames = []
            for combo in itertools.product(*axes.values()):
                frames.append(p.frame(**call(dict(zip(axes, combo))))[y0:y1, x0:x1].copy())
            alpha = soft_mask(frames, neutral, rect)
            if name == "mouth":
                alpha = below_lids(alpha, rect, level["lower_lids"])
            per = len(frames) // len(axes[split]) if split else len(frames)
            files = []
            for k in range(0, len(frames), per):
                fn = f"{pre}{name}{k // per}.webp"
                Image.fromarray(atlas(frames[k:k + per], alpha, 10), "RGBA").save(os.path.join(out, fn), quality=82, method=6)
                files.append(fn)
            level[name] = {"rect": [x0, y0, x1 - x0, y1 - y0], "axes": axes, "cols": 10, "per_atlas": per, "atlases": files}
            if name == "mouth":
                level[name]["below_lids"] = True
            print(f"pitch {pitch} {name}: {len(frames)} frames, {time.time() - t0:.0f}s", flush=True)
        if manifest is None:
            manifest = {"size": [neutral.shape[1], neutral.shape[0]], "eye_ratio": round(p.eye0, 3), **level, "poses": []}
        else:
            manifest["poses"].append(level)
    with open(os.path.join(out, "manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1)
    fine(p, out)


def below_lids(alpha, rect, lids, margin=14, feather=10):
    """Mouth alpha: none at and above the lower lids. The mouth frames carry the portrait's open eyes, and where
    the head is tilted one eye reaches into the mouth box; drawn there, it opens that eye over the eye frames."""
    y_cut = max(y for lid in lids for _, y in lid) + margin
    ys = np.arange(rect[1], rect[3], dtype=np.float32)[:, None]
    return alpha * np.clip((ys - y_cut) / feather, 0, 1)


# Head pitch between the levels: a base photo every FINE_STEP degrees. Two levels 2 degrees apart differ by up to
# 7 px, so a crossfade between them reads as a jump; 0.5 degrees apart they differ by under 2. The eye and mouth
# frames stay at the levels and are moved by `off`: per fine base and level, how far that level's eye and mouth
# regions are from this base (median optical flow inside each region's mask), [eyes dx, dy, mouth dx, dy].
FINE_STEP = 0.5


def region_alpha(out, spec):
    from PIL import Image
    x, y, w, h = spec["rect"]
    return np.asarray(Image.open(os.path.join(out, spec["atlases"][0])))[:h, :w, 3] / 255.0


def region_shift(a, b, rect, alpha):
    x, y, w, h = rect
    g = lambda im: cv2.cvtColor(im[y:y + h, x:x + w], cv2.COLOR_RGB2GRAY)
    fl = cv2.calcOpticalFlowFarneback(g(a), g(b), None, 0.5, 4, 25, 5, 7, 1.5, 0)
    m = alpha > 0.5
    return [round(float(np.median(fl[..., 0][m])), 2), round(float(np.median(fl[..., 1][m])), 2)]


def fine(p, out):
    """Add the fine head-pitch bases and their offsets to a grid in `out`. On a grid made before below_lids,
    cut its mouth atlases too."""
    import json
    from PIL import Image
    path = os.path.join(out, "manifest.json")
    with open(path) as fh:
        m = json.load(fh)
    levels = [m] + m["poses"]
    for L in levels:
        mo = L["mouth"]
        if mo.get("below_lids"):
            continue
        x, y, w, h = mo["rect"]
        cut = below_lids(np.ones((h, w), np.float32), (x, y, x + w, y + h), L["lower_lids"])
        for fn in mo["atlases"]:
            im = np.asarray(Image.open(os.path.join(out, fn))).copy()
            reps = (im.shape[0] // h, im.shape[1] // w)
            im[..., 3] = (im[..., 3] * np.tile(cut, reps)).round().astype(np.uint8)
            Image.fromarray(im, "RGBA").save(os.path.join(out, fn), quality=82, method=6)
        mo["below_lids"] = True
    rgb = lambda fn: np.asarray(Image.open(os.path.join(out, fn)).convert("RGB"))
    bases = [rgb(L["base"]) for L in levels]
    alphas = [(region_alpha(out, L["eyes"]), region_alpha(out, L["mouth"])) for L in levels]
    top = max(L["pitch"] for L in levels)
    m["fine"] = []
    for k in range(int(round(top / FINE_STEP)) + 1):
        pitch = round(k * FINE_STEP, 2)
        same = [L for L in levels if L["pitch"] == pitch]
        if same:
            name, img = same[0]["base"], bases[levels.index(same[0])]
        else:
            img = p.frame(pitch=pitch)
            name = f"f{int(round(pitch * 10))}_base.jpg"
            Image.fromarray(img).save(os.path.join(out, name), quality=90)
        off = [region_shift(bases[i], img, L["eyes"]["rect"], alphas[i][0]) + region_shift(bases[i], img, L["mouth"]["rect"], alphas[i][1])
               for i, L in enumerate(levels)]
        m["fine"].append({"pitch": pitch, "base": name, "off": off})
        print(f"fine {pitch}: {name}", flush=True)
    with open(path, "w") as fh:
        json.dump(m, fh, indent=1)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=["probe", "grid", "fine"])
    a.add_argument("--lp", required=True)
    a.add_argument("--image", required=True)
    a.add_argument("--out", required=True)
    a.add_argument("--scale", type=float, default=2.3)
    args = a.parse_args()
    portrait = Portrait(args.lp, args.image, args.scale)
    {"grid": grid, "fine": fine, "probe": probe}[args.mode](portrait, args.out)
