// Copied from kit/web/avatar2-photo.js on the branch feat/avatar, where the slider page avatar2.html tries it out.
// The photo figure: the Patient as a photograph whose eyes and mouth change.
//
// One portrait was turned into two grids of frames offline (LivePortrait, scripts/avatar_frames.py on feat/avatar): an eye
// region (brows, gaze up/down, gaze sideways, eyelids) and a mouth region (corners, opening). Here the
// regions are laid over the base photo. Two axes of each region are blended between neighbouring frames,
// the others snap to the nearest frame, as eyes do in a saccade, with a short crossfade. A blended axis that
// stops moving settles on its nearest frame, so a face at rest never shows two frames at once. Head and
// body movement are small moves of the whole picture.
//
//   import { photoFigure } from './photo.js';
//   const av = createAvatar(element, { figure: photoFigure('/avatar/jordan_hayes/') });
//
// EVERY NUMBER IN THIS FILE IS A STARTING VALUE FOR A MENTOR TO CHECK, like those of avatar.js.

const clamp = (x, a, b) => Math.min(b, Math.max(a, x));

// Pose (avatar2.js units) -> the grid's units (LivePortrait's slider values).
const UNITS = {
  gx: (p) => 26 * p.gx,
  gy: (p) => (p.gy > 0 ? -38 * p.gy : clamp(-40 * p.gy, 0, 16)),
  brow: (p) => clamp((p.brow > 0 ? 20 : 30) * p.brow + 12 * p.raise, -24, 20),
  // Eyelids from `rest`: on the photo a lowered gaze already lowers the lids.
  eye: (p, s, r0) => { const l = clamp(p.rest * s.eyelids, 0, 1.3); return l <= 1 ? r0 * l : r0 + (l - 1) / 0.3 * (0.47 - r0); },
  smile: (p) => clamp((p.mouth > 0 ? 0.9 : 0.6) * p.mouth, -0.6, 0.5),
  lip: (p) => (p.open < 0.08 ? 0 : 0.36 * clamp(p.open, 0, 1)),
};
const BLEND = { eyes: ['brow', 'eye'], mouth: ['smile', 'lip'] };
const FADE = 0.045;     // s, crossfade when a snapped axis moves to another frame
const SETTLE = 0.15;    // s without movement before a blended axis settles on its nearest frame

// Where `v` falls between the axis values: [lower index, upper index, fraction].
function locate(values, v) {
  if (v <= values[0]) return [0, 0, 0];
  for (let i = 1; i < values.length; i++) {
    if (v <= values[i]) return [i - 1, i, (v - values[i - 1]) / (values[i] - values[i - 1])];
  }
  return [values.length - 1, values.length - 1, 0];
}

function region(name, spec, images, r0) {
  const axes = Object.keys(spec.axes);
  const values = axes.map((a) => spec.axes[a].map((v) => (v === null ? (a === 'eye' ? r0 : 0) : v)));
  const stride = axes.map((_, i) => values.slice(i + 1).reduce((n, v) => n * v.length, 1));
  const [x, y, w, h] = spec.rect;
  const make = () => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
  let cur = make(), prev = make(), key = '', t0 = -1;
  const pos = {};   // blended axis -> { g: continuous grid position, still: s, shown }

  function blit(ctx, k, alpha) {
    const img = images[Math.floor(k / spec.per_atlas)], i = k % spec.per_atlas;
    ctx.globalAlpha = alpha;
    ctx.drawImage(img, (i % spec.cols) * w, Math.floor(i / spec.cols) * h, w, h, 0, 0, w, h);
  }

  return function draw(ctx, p, s, dt) {
    const snapped = [], blended = [];
    axes.forEach((a, i) => {
      const [lo, hi, fr] = locate(values[i], UNITS[a](p, s, r0));
      if (!BLEND[name].includes(a)) { snapped.push(fr < 0.5 ? lo : hi); return; }
      const g = lo + fr, q = (pos[a] ??= { g, still: 0, shown: g });
      if (Math.abs(g - q.g) > 1e-3) { q.still = 0; q.shown = g; } else if ((q.still += dt) > SETTLE) {
        q.shown += (Math.round(g) - q.shown) * (1 - Math.exp(-dt / 0.12));
      }
      q.g = g;
      blended.push([a, i]);
    });
    // Frames of the blended axes around their shown positions, with bilinear weights.
    let parts = [[0, 1]];
    let si = 0;
    axes.forEach((a, i) => {
      const b = blended.find(([n]) => n === a);
      if (!b) { parts = parts.map(([k, wt]) => [k + snapped[si] * stride[i], wt]); si++; return; }
      const sh = pos[a].shown, lo = Math.floor(sh), hi = Math.min(lo + 1, values[i].length - 1), fr = sh - lo;
      parts = parts.flatMap(([k, wt]) => [[k + lo * stride[i], wt * (1 - fr)], [k + hi * stride[i], wt * fr]]);
    });
    const ck = snapped.join(',');
    if (ck !== key) { [cur, prev] = [prev, cur]; t0 = key ? s.t : -1; key = ck; }
    const c = cur.getContext('2d');
    c.clearRect(0, 0, w, h);
    let sum = 0;
    for (const [k, wt] of parts) {
      if (wt < 0.004) continue;
      sum += wt;
      blit(c, k, wt / sum);
    }
    c.globalAlpha = 1;
    const fade = t0 < 0 ? 1 : clamp((s.t - t0) / FADE, 0, 1);
    if (fade < 1) ctx.drawImage(prev, x, y);
    ctx.globalAlpha = fade;
    ctx.drawImage(cur, x, y);
    ctx.globalAlpha = 1;
  };
}

const load = (src) => new Promise((ok, fail) => { const i = new Image(); i.onload = () => ok(i); i.onerror = fail; i.src = src; });

/** A figure for createAvatar, from a folder with manifest.json, base.jpg and the region atlases. */
export function photoFigure(dir, { focus = [512, 380] } = {}) {
  return (container) => {
    container.innerHTML = '';
    const canvas = document.createElement('canvas');
    canvas.style.cssText = 'display:block;width:100%;height:100%';
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label', 'Patient');
    container.append(canvas);
    const ctx = canvas.getContext('2d');
    let ready = null, last = null;

    (async () => {
      const m = await (await fetch(dir + 'manifest.json')).json();
      const [base, eyes, mouth] = await Promise.all([load(dir + m.base),
        Promise.all(m.eyes.atlases.map((a) => load(dir + a))), Promise.all(m.mouth.atlases.map((a) => load(dir + a)))]);
      ready = { m, base, eyes: region('eyes', m.eyes, eyes, m.eye_ratio), mouth: region('mouth', m.mouth, mouth, m.eye_ratio) };
      if (last) draw(...last);
    })().catch((e) => console.error('photo figure:', e));

    function draw(p, s) {
      const dt = last ? clamp(s.t - last[1].t, 0, 0.1) : 0;
      last = [p, { ...s }];
      if (!ready) return;
      const dpr = window.devicePixelRatio || 1, W = Math.round(container.clientWidth * dpr), H = Math.round(container.clientHeight * dpr);
      if (!W || !H) return;
      if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; }
      const [iw, ih] = ready.m.size, breath = Math.sin(1.571 * s.t);
      // Cover the tile, centred on the face as far as the photo allows; zoomed in a little so moves never show an edge.
      const k = Math.max(W / iw, H / ih) * (1.06 + 0.05 * p.lean - 0.015 * p.slump);
      const cx = clamp(focus[0], W / 2 / k, iw - W / 2 / k), cy = clamp(focus[1], H / 2 / k, ih - H / 2 / k);
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.fillStyle = '#000';
      ctx.fillRect(0, 0, W, H);
      ctx.translate(W / 2, H / 2);
      ctx.scale(k, k);
      // Moves, in photo pixels: posture shifts, a lean or slump, the head following the gaze, breathing.
      ctx.translate(-cx + 2.2 * p.sway + 9 * p.yaw, -cy + 14 * p.pitch + 16 * p.slump + 1.2 * breath);
      ctx.translate(iw / 2, ih * 0.75);
      ctx.rotate((0.6 * p.roll * Math.PI) / 180);
      ctx.translate(-iw / 2, -ih * 0.75);
      ctx.drawImage(ready.base, 0, 0);
      ready.eyes(ctx, p, s, dt);
      ready.mouth(ctx, p, s, dt);
    }
    return { draw };
  };
}
