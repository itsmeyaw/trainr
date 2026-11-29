// Copied from kit/web/avatar2-photo.js on the branch feat/avatar, where the slider page avatar2.html tries it out.
// The photo figure: the Patient as a photograph whose eyes and mouth change.
//
// One portrait was turned into two grids of frames offline (LivePortrait, scripts/avatar_frames.py on feat/avatar): an eye
// region (brows, gaze up/down, gaze sideways, eyelids) and a mouth region (corners, opening). Here the
// regions are laid over the base photo. Two axes of each region are blended between neighbouring frames,
// the others snap to the nearest frame, as eyes do in a saccade, with a short crossfade. A blended axis that
// stops moving settles on its nearest frame, so a face at rest never shows two frames at once. A lowered
// head has frames of its own (`poses` in the manifest: base, eyes and mouth again at a pitch), blended the
// same way while the head moves. Tears are drawn over the lower lids, whose outline the manifest gives.
// Other body movement is small moves of the whole picture.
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
  // Below 0 a frown, the inner ends pulled down (the grid's lowered brows since the frown frames): -1 is the strongest.
  brow: (p) => clamp((p.brow > 0 ? 20 : 35) * p.brow + 12 * p.raise, -35, 20),
  // Eyelids from `rest`: on the photo a lowered gaze already lowers the lids.
  eye: (p, s, r0) => { const l = clamp(p.rest * s.eyelids, 0, 1.3); return l <= 1 ? r0 * l : r0 + (l - 1) / 0.3 * (0.47 - r0); },
  smile: (p) => clamp((p.mouth > 0 ? 0.9 : 0.6) * p.mouth, -0.6, 0.5),
  // Below 0 the lips press together (-1 fully); speech opens them, which wins.
  lip: (p) => (p.open < 0.08 ? -clamp(p.press ?? 0, 0, 1) : 0.36 * clamp(p.open, 0, 1)),
};
// pose.pitch (avatar2.js, + is the head lowered) -> degrees of the lowered-head frames.
const PITCH = (p) => clamp(14 * p.pitch, 0, 12);

// A continuous position on a grid axis that, once it stops moving, settles on its nearest frame.
function settler() {
  let g = null, still = 0, shown = 0;
  return (x, dt) => {
    if (g === null) { g = shown = x; return shown; }
    if (Math.abs(x - g) > 0.03 * dt) still = 0; else still += dt;   // speed in grid steps a second
    g = x;
    // Follow the value while it moves, the nearest frame once it rests; never jump from one to the other.
    const rest = still > SETTLE;
    shown += ((rest ? Math.round(x) : x) - shown) * (1 - Math.exp(-dt / (rest ? 0.12 : 0.04)));
    return shown;
  };
}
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
  const pos = {};   // blended axis -> settler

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
      blended.push([a, (pos[a] ??= settler())(lo + fr, dt)]);
    });
    // Frames of the blended axes around their shown positions, with bilinear weights.
    let parts = [[0, 1]];
    let si = 0;
    axes.forEach((a, i) => {
      const b = blended.find(([n]) => n === a);
      if (!b) { parts = parts.map(([k, wt]) => [k + snapped[si] * stride[i], wt]); si++; return; }
      const sh = b[1], lo = Math.floor(sh), hi = Math.min(lo + 1, values[i].length - 1), fr = sh - lo;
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

// One head pose: its base photo, its two regions and where its lower lids are.
async function level(dir, m, spec) {
  const [base, eyes, mouth] = await Promise.all([load(dir + spec.base),
    Promise.all(spec.eyes.atlases.map((a) => load(dir + a))), Promise.all(spec.mouth.atlases.map((a) => load(dir + a)))]);
  return { pitch: spec.pitch ?? 0, base, lids: spec.lower_lids ?? null,
    eyes: region('eyes', spec.eyes, eyes, m.eye_ratio), mouth: region('mouth', spec.mouth, mouth, m.eye_ratio) };
}

// A level's eyes and mouth, moved by `off` ([eyes dx, dy, mouth dx, dy]) onto the base photo shown.
function drawParts(ctx, L, off, p, s, dt) {
  ctx.save();
  ctx.translate(off[0], off[1]);
  L.eyes(ctx, p, s, dt);
  ctx.restore();
  ctx.save();
  ctx.translate(off[2], off[3]);
  L.mouth(ctx, p, s, dt);
  ctx.restore();
}

// Tears: the lower lids glisten, then a tear runs down each cheek, the second a little later (as in drawnFigure).
function drawTears(ctx, lids, tears, tear) {
  if (!lids || tears < 0.02) return;
  ctx.save();
  ctx.lineCap = ctx.lineJoin = 'round';
  for (const lid of lids) {
    ctx.beginPath();
    // Only the middle of the lid, where water collects, and faint: a sheen, not a line.
    const mid = lid.slice(2, -2);
    mid.forEach(([x, y], i) => (i ? ctx.lineTo(x, y - 2.5) : ctx.moveTo(x, y - 2.5)));
    ctx.filter = 'blur(1.2px)';
    ctx.strokeStyle = `rgba(220,232,250,${0.2 * tears})`;
    ctx.lineWidth = 2.6;
    ctx.stroke();
    ctx.filter = 'none';
    ctx.strokeStyle = `rgba(255,255,255,${0.16 * tears})`;
    ctx.lineWidth = 0.8;
    ctx.stroke();
  }
  lids.forEach((lid, i) => {
    const x = tear - 1.2 * i;
    if (tear < 0 || x <= 0 || x >= 2.6) return;
    const [x0, y0] = lid[Math.floor(lid.length / 2)], k = (x / 2.6) ** 1.5, a = Math.sin((Math.PI * x) / 2.6);
    const out = i ? 1 : -1, dx = x0 + out * 9 * k, dy = y0 + 4 + 100 * k;
    // A wet streak (faint, blurred) and a small clear drop: lighter in the middle, a touch darker at the rim.
    ctx.filter = 'blur(1px)';
    ctx.strokeStyle = `rgba(225,235,250,${0.12 * a})`;
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    ctx.moveTo(x0, y0 + 3);
    ctx.quadraticCurveTo(x0 + out * 2 * k, (y0 + dy) / 2, dx, dy - 3);
    ctx.stroke();
    ctx.filter = 'blur(0.5px)';
    const g = ctx.createRadialGradient(dx - 0.6, dy - 1, 0.2, dx, dy, 3.6);
    g.addColorStop(0, `rgba(255,255,255,${0.5 * a})`);
    g.addColorStop(0.7, `rgba(215,228,245,${0.22 * a})`);
    g.addColorStop(1, `rgba(90,80,75,${0.12 * a})`);
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.ellipse(dx, dy, 2.4, 3.6, 0, 0, 2 * Math.PI);
    ctx.fill();
    ctx.filter = 'none';
  });
  ctx.restore();
}

const mixLids = (a, b, t) => a && b ? a.map((lid, i) => lid.map(([x, y], j) => [x + (b[i][j][0] - x) * t, y + (b[i][j][1] - y) * t])) : a;
const moveLids = (lids, dx, dy) => lids && lids.map((lid) => lid.map(([x, y]) => [x + dx, y + dy]));
const mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);

// The head's pitch as base photos: `fine` in the manifest (a photo every half degree, with the offsets of every
// level's eyes and mouth from it), else the levels' own base photos.
async function bases(dir, m, levels) {
  if (!m.fine) return levels.map((L) => ({ pitch: L.pitch, img: L.base, off: levels.map(() => [0, 0, 0, 0]) }));
  return Promise.all(m.fine.map(async (F) => ({ pitch: F.pitch, img: await load(dir + F.base), off: F.off })));
}

/** A figure for createAvatar, from a folder with manifest.json, the base photos and the region atlases. */
export function photoFigure(dir, { focus = [512, 380] } = {}) {
  return (container) => {
    container.innerHTML = '';
    const canvas = document.createElement('canvas');
    canvas.style.cssText = 'display:block;width:100%;height:100%';
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label', 'Patient');
    container.append(canvas);
    const ctx = canvas.getContext('2d');
    const pitchAt = settler(), headAt = settler();
    let ready = null, last = null, layer = null;

    const loaded = (async () => {
      const m = await (await fetch(dir + 'manifest.json')).json();
      const levels = await Promise.all([m, ...(m.poses ?? [])].map((spec) => level(dir, m, spec)));
      const fine = await bases(dir, m, levels);
      layer = document.createElement('canvas');
      [layer.width, layer.height] = m.size;
      ready = { m, levels, fine };
      if (last) draw(...last);
    })();
    loaded.catch((e) => console.error('photo figure:', e));

    function draw(p, s) {
      const dt = last ? clamp(s.t - last[1].t, 0, 0.1) : 0;
      last = [p, { ...s }];
      if (!ready) return;
      const dpr = window.devicePixelRatio || 1, W = Math.round(container.clientWidth * dpr), H = Math.round(container.clientHeight * dpr);
      if (!W || !H) return;
      if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; }
      const { m, levels, fine } = ready, [iw, ih] = m.size, breath = Math.sin(1.571 * s.t), posed = levels.length > 1;
      // Cover the tile, centred on the face as far as the photo allows; zoomed in a little so moves never show an edge.
      const k = Math.max(W / iw, H / ih) * (1.06 + 0.05 * p.lean - 0.015 * p.slump);
      const cx = clamp(focus[0], W / 2 / k, iw - W / 2 / k), cy = clamp(focus[1], H / 2 / k, ih - H / 2 / k);
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.fillStyle = '#000';
      ctx.fillRect(0, 0, W, H);
      ctx.translate(W / 2, H / 2);
      ctx.scale(k, k);
      // Moves, in photo pixels: posture shifts, a lean or slump, the head following the gaze, breathing and an
      // in-breath (up, about twice a resting breath). With lowered-head frames the head's own pitch is in the
      // frames, so the picture moves less.
      ctx.translate(-cx + 2.2 * p.sway + 9 * p.yaw, -cy + (posed ? 4 : 14) * p.pitch + 16 * p.slump + 1.2 * breath - 2.6 * (p.inhale ?? 0));
      ctx.translate(iw / 2, ih * 0.75);
      ctx.rotate((0.6 * p.roll * Math.PI) / 180);
      ctx.translate(-iw / 2, -ih * 0.75);
      // The head pose: the two nearest base photos, blended while the head moves. They are close enough that the
      // blend reads as movement.
      const [flo, , ffr] = locate(fine.map((F) => F.pitch), PITCH(p));
      const h = headAt(flo + ffr, dt), fa = Math.floor(h), fb = Math.min(fa + 1, fine.length - 1), ft = h - fa;
      ctx.drawImage(fine[fa].img, 0, 0);
      if (ft > 0.004 && fb !== fa) {
        ctx.globalAlpha = ft;
        ctx.drawImage(fine[fb].img, 0, 0);
        ctx.globalAlpha = 1;
      }
      // Eyes and mouth from the levels nearest that pitch, each moved onto the base photo shown.
      const head = fine[fa].pitch + (fine[fb].pitch - fine[fa].pitch) * ft, shift = (i) => mix(fine[fa].off[i], fine[fb].off[i], ft);
      const [lo, , fr] = locate(levels.map((L) => L.pitch), head);
      const g = pitchAt(lo + fr, dt), a = Math.floor(g), b = Math.min(a + 1, levels.length - 1), t = g - a;
      const sa = shift(a), sb = shift(b);
      drawParts(ctx, levels[a], sa, p, s, dt);
      if (t > 0.004 && b !== a) {
        const c = layer.getContext('2d');
        c.setTransform(1, 0, 0, 1, 0, 0);
        c.clearRect(0, 0, iw, ih);
        drawParts(c, levels[b], sb, p, s, dt);
        ctx.globalAlpha = t;
        ctx.drawImage(layer, 0, 0);
        ctx.globalAlpha = 1;
      }
      const se = mix(sa, sb, t);
      drawTears(ctx, moveLids(mixLids(levels[a].lids, levels[b].lids, t), se[0], se[1]), p.tears, s.tear);
    }
    return { draw, loaded };
  };
}
