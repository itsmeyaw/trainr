// Copied from kit/web/avatar2.js on the branch feat/avatar, where the slider page avatar2.html tries it out.
// The Avatar: the drawn figure in the Patient tile. It has no lip-sync.
//
// It renders what a mental-status examination sees rather than hears, as three continuous signals (gaze,
// facial expression, movement) and momentary behaviours from a fixed vocabulary. Whoever drives it (the
// patient engine, or the sliders of kit/web/avatar2.html) sends target values and behaviour ids. The small
// movements (fixations, blinks, posture shifts) are made here and the figure eases toward the targets,
// so nothing in this file sits in the voice path. The mouth only opens with the loudness of the audio.
// What is drawn is swappable: `figure` turns the pose into pixels (drawnFigure below, or the photo
// figure of photo.js).
//
//   const av = createAvatar(element, { onEvent: (e) => ev('avatar_' + e.type, e) });
//   av.set({ gaze_contact: 0.35, gaze_down: 0.85 });   // continuous signals, any subset
//   av.set({ gaze_contact: 0.5 }, { glide: 6 });      // the same, moving there over 6 s
//   av.play('look_down');                              // a momentary behaviour
//   av.turn('speaking');                               // 'listening' | 'waiting' | 'speaking'
//   av.run(() => loudness);                            // animation loop; loudness 0..1 opens the mouth
//
// The element should clip its content (overflow: hidden): the shoulders run out of its lower edge.
// Names say what is seen ("look_down"), never what it means. EVERY NUMBER IN THIS FILE IS A STARTING VALUE
// FOR A MENTOR TO CHECK (docs/live-patient-direction.md 2.5, on the branch docs/live-patient-direction).

// Continuous signals: key -> [min, max, value with no finding, label, low end, high end].
export const SIGNALS = {
  gaze_contact: [0, 1, 0.7, 'Eye contact while listening', 'none', 'constant'],
  gaze_down: [0, 1, 0.3, 'Where the gaze goes when away', 'to the side', 'down'],
  face_range: [0, 1.5, 1, 'Range of expression', 'unchanging', 'wide'],
  face_brow: [-1, 1, 0, 'Brows at rest', 'lowered', 'inner ends raised'],
  face_mouth: [-1, 1, 0, 'Mouth corners at rest', 'down', 'up'],
  face_lids: [0.5, 1.3, 1, 'Eyelids', 'drooping', 'wide'],
  move_amount: [0, 2, 1, 'Amount of movement', 'still', 'restless'],
  move_speed: [0.4, 2, 1, 'Speed of movement', 'slow', 'fast'],
  move_lean: [-1, 1, 0, 'Posture', 'leans back', 'leans forward'],
  move_slump: [0, 1, 0, 'Shoulders', 'upright', 'dropped'],
};

// Eye contact relative to listening: people look away more while they speak or prepare a reply.
export const TURN_SHARE = { listening: 1, speaking: 0.7, waiting: 0.35 };

// Momentary behaviours: id -> segments. A segment eases in over `in` s, holds for `hold` s and eases out
// over `out` s, starting `at` s into the behaviour. `gaze` [x, y] replaces the fixation (x to the side,
// y down, each -1..1); the other channels add to the continuous signal. brow, mouth, lids and press (lips
// pressed together) are expression, so they scale with face_range; shut (0..1) closes the eyes whatever the range.
// `still` stops blinks and posture shifts.
export const BEHAVIOURS = {
  look_down: { label: 'Looks down', seg: [{ hold: 2.6, gaze: [0.05, 0.9] }] },
  look_away: { label: 'Looks away to the side', either: true, seg: [{ hold: 2.2, gaze: [0.85, 0.05] }] },
  look_up_hold: { label: 'Looks up and holds eye contact', seg: [{ hold: 3, gaze: [0, 0], pitch: -0.12 }] },
  half_smile: { label: 'Brief half-smile', seg: [{ in: 0.2, hold: 0.7, out: 0.5, mouth: 0.55, lids: -0.08 }] },
  // A smile held back, as in depression (Reed, Sayette & Cohn 2007): the corners rise, the lips press together while
  // the smile is still there, the smile is cut short and the gaze drops. Both sides alike: a one-sided tightening
  // reads as contempt. mouth is large because face_range shrinks it on a low-mood face.
  held_smile: { label: 'Smile starts, lips press, smile cut short', seg: [{ in: 0.2, hold: 0.4, out: 0.3, mouth: 1.5 },
    { at: 0.3, in: 0.2, hold: 0.8, out: 0.45, press: 1.4 }, { at: 0.75, in: 0.4, hold: 1.2, out: 0.6, gaze: [0.05, 0.6] }] },
  // One small, slow nod (about 3 degrees), the eyes staying where they are.
  nod: { label: 'Nods slightly', seg: [{ in: 0.4, hold: 0.05, out: 0.5, pitch: 0.25 }] },
  shoulders_drop: { label: 'Shoulders rise, then drop', seg: [{ in: 0.5, hold: 0.3, out: 0.3, slump: -0.25 }, { at: 0.9, in: 0.5, hold: 2.2, out: 1.5, slump: 0.7 }] },
  tears_well: { label: 'Tears well up', seg: [{ in: 2, hold: 7, out: 6, tears: 1, brow: 0.5 }] },
  brow_flash: { label: 'Brows drop for a moment', seg: [{ in: 0.15, hold: 0.9, out: 0.5, brow: -0.9, lids: -0.12, lean: 0.15, gaze: [0, 0] }] },
  lean_in: { label: 'Leans forward suddenly', seg: [{ in: 0.3, hold: 2.5, out: 0.8, lean: 0.8, gaze: [0, 0] }] },
  lean_back: { label: 'Leans back', seg: [{ in: 0.6, hold: 4, out: 1.2, lean: -0.75 }] },
  blank_stare: { label: 'Stops, gaze unfocused', seg: [{ in: 0.1, hold: 2.5, out: 0.3, gaze: [0.12, 0.12], still: true }] },
  glance_aside_hold: { label: 'Gaze drawn to one spot, holds still', seg: [{ in: 0.1, hold: 1.8, out: 0.3, gaze: [-0.9, -0.3], still: true }] },
  scan: { label: 'Looks around', seg: [{ hold: 0.55, gaze: [0.9, -0.15] }, { at: 0.75, hold: 0.5, gaze: [-0.8, -0.2] }] },
  head_bow: { label: 'Lowers the head', seg: [{ in: 0.8, hold: 3.5, out: 1, gaze: [0.05, 0.8], pitch: 1 }] },
  eyes_close: { label: 'Closes the eyes for a moment', seg: [{ in: 0.3, hold: 1.1, out: 0.4, shut: 1, still: true }] },
  sigh: { label: 'Sighs', seg: [{ in: 0.7, hold: 0.2, out: 0.3, slump: -0.3, brow: 0.3, shut: 0.3 },
    { at: 1.2, in: 0.3, hold: 0.5, out: 1, slump: 0.45, shut: 0.55, gaze: [0.05, 0.6] }] },
  lips_press: { label: 'Presses the lips together', seg: [{ in: 0.25, hold: 1.6, out: 0.5, press: 1, mouth: -0.2 }] },
  holds_back_tears: { label: 'Lips pressed, looks down, eyes glisten', seg: [{ in: 0.5, hold: 3, out: 1, press: 1, brow: 0.6, tears: 0.6, gaze: [0.1, 0.75] }] },
  eye_roll: { label: 'Rolls the eyes', seg: [{ in: 0.12, hold: 0.3, out: 0.2, gaze: [0.45, -0.9], brow: 0.15, shut: 0.15 },
    { at: 0.55, in: 0.1, hold: 0.35, out: 0.25, gaze: [-0.6, 0.15] }] },
  // With an irritated line (MOMENTS): the brows drop and the eyes fix on the Student as the words start, the lips
  // tighten for a moment, then the face softens and the gaze drops, as if sorry for it.
  flare_then_drop: { label: 'Brows drop, fixed look, then softens and looks down', seg: [
    { in: 0.12, hold: 1.6, out: 0.7, brow: -1.3, lids: -0.2, lean: 0.3, pitch: -0.12, mouth: -0.2, gaze: [0, 0], still: true },
    { in: 0.1, hold: 0.3, out: 0.25, press: 0.9 },
    { at: 1.7, in: 0.6, hold: 1.9, out: 1.2, brow: 0.35, slump: 0.3, gaze: [0.1, 0.65] }] },
  // With an angry line (MOMENTS): stronger and longer, leaning in with the chin up, then an exhale with the head and
  // gaze going down, still frowning a little. Not a look to the side: the photo cannot turn the head, so the eyes alone
  // swing sideways and read as a side-eye. The look down starts before the glare lets go, so no glance away comes between.
  glare_then_down: { label: 'Leans in glaring, then exhales and looks down', seg: [
    { in: 0.1, hold: 2.6, out: 0.9, brow: -1.6, lids: -0.28, lean: 0.55, pitch: -0.18, mouth: -0.45, gaze: [0, 0], still: true },
    { in: 0.1, hold: 0.35, out: 0.2, press: 1 },
    { at: 2.4, in: 0.9, hold: 2.1, out: 1.4, slump: 0.35, brow: -0.25, pitch: 0.25, gaze: [0.2, 0.7] }] },
  hard_stare: { label: 'Stares without blinking, brows lowered', seg: [{ in: 0.2, hold: 2.5, out: 0.6, gaze: [0, 0], brow: -0.6, lids: -0.12, press: 0.5, still: true }] },
};

// Cue emotions the figure acts out with the line that carries them, as the reply's words start: the agent sends
// {type: 'avatar_moment', name} on topic trainr.avatar (agent/trainr_agent/avatar.py: CUE_MOMENTS, the same table).
export const MOMENTS = { irritability: 'flare_then_drop', anger: 'glare_then_down' };

// Turn-taking movements the engine makes by itself (`turn` below), not cues: smaller than anything in BEHAVIOURS and
// not in that vocabulary, so the patient engine cannot send them and they never read as a Cue. They make the wait
// before a reply read as the Patient's (docs/live-patient-direction.md 2.5). `inhale` lifts chest, shoulders and head
// a little, about twice a resting breath; `down` lowers the gaze on top of the fixation.
const REACTIONS = {
  // The Student has stopped: a small in-breath, with a blink (in `turn`).
  breath_in: { seg: [{ in: 0.45, hold: 0.25, out: 1.1, inhale: 1 }] },
  // Still no reply: the gaze sinks a little further, one slower blink, a posture shift (in `step`). Cut when the
  // reply starts.
  settle: { seg: [{ in: 1.6, hold: 8, out: 0.8, down: 0.15 }, { at: 0.35, in: 0.18, hold: 0.12, out: 0.3, shut: 1 }] },
};
const LONG_WAIT = 1.15;   // s into 'waiting' before settle: ~1.5 s after the voice stopped, which is found 0.35 s late
const BREATH_GAP = 4;     // s, at most one breath_in this often, so pauses mid-sentence do not pump it

const EXPRESSION = new Set(['brow', 'mouth', 'lids', 'press']);
// Seconds to get most of the way to a target. FAST is fixed; SLOW is divided by move_speed.
const FAST = { gx: 0.05, gy: 0.05, lid: 0.07, rest: 0.07, shut: 0.1, tears: 0.2, inhale: 0.15 };
const SLOW = { brow: 0.3, raise: 0.3, mouth: 0.3, press: 0.2, yaw: 0.4, pitch: 0.4, roll: 0.9, sway: 0.9, lean: 0.6, slump: 0.8 };

const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const smooth = (x) => { x = clamp(x, 0, 1); return x * x * (3 - 2 * x); };
const ease = (from, to, dt, tau) => from + (to - from) * (1 - Math.exp(-dt / tau));
const f = (v) => +v.toFixed(3);

function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function envelope(s, x, speed) {
  const a = (s.in ?? 0.25) / speed, r = (s.out ?? 0.4) / speed;
  x -= s.at ?? 0;
  if (x <= 0 || x >= a + s.hold + r) return 0;
  return x < a ? smooth(x / a) : x < a + s.hold ? 1 : smooth(1 - (x - a - s.hold) / r);
}

// Seconds drawn per turn ([all, with eye contact]), seconds of gaze away and of those down, blinks, posture shifts.
const newTally = () => ({ time: 0, listening: [0, 0], speaking: [0, 0], waiting: [0, 0], away: 0, down: 0, blinks: 0, shifts: 0 });
const GAZE_DOWN = 0.35;   // pose.gy above this, away from the Student, counts as looking down

const duration = (def, speed) => Math.max(...def.seg.map((s) => (s.at ?? 0) + ((s.in ?? 0.25) + (s.out ?? 0.4)) / speed + s.hold));

// Head and shoulders, drawn around the face centre (0, 0) so that the face stays in the middle of the tile.
let figures = 0;
const FIGURE = (id) => `
<svg viewBox="-180 -180 360 360" role="img" aria-label="Patient" style="display:block;width:100%;height:100%;overflow:visible">
  <clipPath id="${id}"><path data-r="clip"/></clipPath>
  <g data-r="bust">
    <path data-r="neck" d="M-19,44 L19,44 L25,104 L-25,104Z" fill="#b48f78"/>
    <path data-r="torso" d="M-140,600 C-140,124 -100,99 -45,89 L-24,84 Q0,99 24,84 L45,89 C100,99 140,124 140,600Z" fill="#454f5d"/>
    <g data-r="head">
      <g data-r="ears" fill="#bb977f"><ellipse cx="-51" cy="2" rx="5.5" ry="10"/><ellipse cx="51" cy="2" rx="5.5" ry="10"/></g>
      <path d="M-50,-12 C-52,-78 52,-78 50,-12 C50,22 32,58 0,62 C-32,58 -50,22 -50,-12Z" fill="#c8a48c"/>
      <path data-r="hair" d="M-53,-6 C-62,-94 62,-94 53,-6 C50,-34 36,-52 8,-50 C-14,-48 -42,-40 -53,-6Z" fill="#57463c"/>
      <g data-r="feat">
        ${[-20, 20].map((x) => `<g transform="translate(${x},-8)">
          <path data-r="sclera" fill="#efebe4"/>
          <g clip-path="url(#${id})"><g data-r="iris"><circle r="4.7" fill="#3d3029"/><circle r="2.1" fill="#17110f"/><circle cx="1.3" cy="-1.5" r=".9" fill="#fff" opacity=".7"/></g></g>
          <path data-r="lid" fill="none" stroke="#4d372e" stroke-width="1.5" stroke-linecap="round"/>
          <path data-r="shine" d="M-7,3.4 Q0,6.2 7,3.4" fill="none" stroke="#dcebf7" stroke-width="1.2" stroke-linecap="round" opacity="0"/>
        </g>`).join('')}
        <path data-r="brow" fill="none" stroke="#463730" stroke-width="2.6" stroke-linecap="round"/>
        <path data-r="brow" fill="none" stroke="#463730" stroke-width="2.6" stroke-linecap="round"/>
        <path d="M-3,11 Q.5,14.5 4,11" fill="none" stroke="#a9836d" stroke-width="1.6" stroke-linecap="round"/>
        <path data-r="mouth" stroke="#7d4f47" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        <ellipse data-r="drop" rx="1.5" ry="2.3" fill="#dcebf7" opacity="0"/>
        <ellipse data-r="drop" rx="1.5" ry="2.3" fill="#dcebf7" opacity="0"/>
      </g>
    </g>
  </g>
</svg>`;

// `figure(container)` returns { draw(pose, { t, eyelids, tear }) }. pose: gx, gy (gaze, -1..1, x to the
// viewer's right, y down), lid (eyelids with the droop of a lowered gaze), rest (eyelids without it),
// brow, raise, mouth, press, open, yaw, pitch, roll, sway, lean, slump, tears, inhale. eyelids: 1 open, 0 shut (a blink, or shut).
/**
 * @param {HTMLElement} container
 * @param {{ seed?: number, onEvent?: (e: { t: number, type: string, [k: string]: unknown }) => void, now?: () => number,
 *   figure?: (container: HTMLElement) => { draw: Function, loaded?: Promise<unknown> } }} [options]
 */
export function createAvatar(container, { seed = Date.now(), onEvent, now, figure = drawnFigure } = {}) {
  const fig = figure(container);
  const rand = mulberry32(seed);
  const sig = Object.fromEntries(Object.entries(SIGNALS).map(([k, v]) => [k, v[2]]));
  const pose = { gx: 0, gy: 0, lid: 1, rest: 1, brow: 0, raise: 0, mouth: 0, press: 0, shut: 0, yaw: 0, pitch: 0, roll: 0, sway: 0, lean: 0, slump: 0, tears: 0, inhale: 0, open: 0 };
  let t = 0, turn = 'listening', waitStart = 0, settled = false, lastBreath = -BREATH_GAP, loud = 0, voice = 0, active = [], raf = 0;
  let fix = { contact: true, x: 0, y: 0, until: 0.5 + rand() };          // the current fixation
  let blink = 1, nextBlink = 1 + 3 * rand(), eyelids = 1;                 // seconds since the last blink began
  let shift = { sway: 0, roll: 0, lean: 0 }, nextShift = 3 + 6 * rand();  // the current posture
  let tear = -1;                                                          // seconds since a tear began to fall
  let habits = {};                                                        // behaviour id -> times a minute
  let seen = { time: 0, contact: 0 };                                     // what was drawn since the last change
  let glides = {};                                                        // signal -> { from, to, t0, dur }: set(…, { glide })
  let tally = newTally();                                                 // what was drawn since resetSummary()
  const emit = (e) => onEvent?.({ t: f(now ? now() : t), ...e });

  function step(dt) {
    t += dt;
    for (const [k, g] of Object.entries(glides)) {
      const x = smooth((t - g.t0) / g.dur);
      sig[k] = g.from + (g.to - g.from) * x;
      if (x >= 1) delete glides[k];
    }
    const speed = sig.move_speed, range = sig.face_range;

    // Momentary behaviours: what they add on top of the continuous signals.
    const add = { brow: 0, mouth: 0, lids: 0, press: 0, shut: 0, lean: 0, slump: 0, pitch: 0, tears: 0, inhale: 0, down: 0 };
    let look = null, still = false;
    active = active.filter((b) => {
      const x = t - b.t0;
      if (x >= b.dur) { if (!b.reaction) emit({ type: 'behaviour_end', id: b.id }); return false; }
      for (const s of b.def.seg) {
        const e = envelope(s, x, b.speed);
        if (!e) continue;
        for (const k in add) if (s[k]) add[k] += e * s[k] * (EXPRESSION.has(k) ? range : 1);
        if (e > 0.5 && s.gaze) look = [s.gaze[0] * b.side, s.gaze[1]];
        if (e > 0.5 && s.still) still = true;
      }
      return true;
    });

    // Gaze: fixations alternate between the Student and away, so that eye contact takes its share of the time.
    if (t >= fix.until) {
      const share = clamp(sig.gaze_contact * TURN_SHARE[turn], 0, 1), jitter = 0.6 + 0.8 * rand();
      // A glance at the Student lasts at least 0.3 s: with little eye contact, the time away grows instead.
      let away = clamp(1.4 / speed, 0.35, 4), contact = away * share / (1 - share + 1e-3);
      if (contact < 0.3) { contact = 0.3; away = Math.min(12, 0.3 * (1 - share) / Math.max(share, 0.02)); }
      if (share >= 0.97 || (share > 0.03 && !fix.contact)) {
        fix = { contact: true, x: 0, y: 0, until: t + Math.min(contact, 12) * jitter };
      } else {
        const down = rand() < sig.gaze_down, side = rand() < 0.5 ? -1 : 1;
        fix = { contact: false, until: t + away * jitter,
          x: side * (down ? 0.25 * rand() : 0.55 + 0.4 * rand()), y: down ? 0.6 + 0.35 * rand() : -0.25 + 0.55 * rand() };
      }
    }
    const [gx, gy0] = look ?? [fix.x, fix.y], gy = Math.min(1, gy0 + add.down);

    if (turn === 'waiting' && !settled && t - waitStart >= LONG_WAIT) {
      settled = true;
      react('settle');
      nextShift = t;
    }

    // Habits: behaviours that come by themselves at a rate, never on top of another one.
    if (!active.length) {
      for (const [id, perMinute] of Object.entries(habits)) {
        if (rand() < (perMinute * speed * dt) / 60) { api.play(id); break; }
      }
    }

    if (!still) {
      if (t >= nextBlink) { blink = 0; tally.blinks++; nextBlink = t + (2.5 + 3.5 * rand()) / (1 + pose.tears); }
      if (t >= nextShift) {
        const amount = sig.move_amount;
        shift = { sway: (2 * rand() - 1) * 5.5 * amount, roll: (2 * rand() - 1) * 2.4 * amount, lean: (2 * rand() - 1) * 0.09 * amount };
        nextShift = t + (9 / Math.max(amount, 0.05)) * (0.5 + rand());
        tally.shifts++;
      }
    }
    blink += dt;
    eyelids = blink < 0.07 ? 1 - blink / 0.07 : Math.min(1, (blink - 0.07) / 0.12);

    pose.open = ease(pose.open, loud, dt, loud > pose.open ? 0.035 : 0.1);
    voice = ease(voice, loud, dt, 0.25);   // slow loudness: emphasis lifts the brows and the head a little

    const goal = {
      gx, gy, lid: (sig.face_lids + add.lids) * (1 - 0.38 * Math.max(0, pose.gy)), rest: sig.face_lids + add.lids, tears: add.tears,
      press: clamp(add.press, 0, 1), shut: clamp(add.shut, 0, 1),
      brow: sig.face_brow + add.brow, raise: 0.35 * range * voice, mouth: sig.face_mouth + add.mouth,
      yaw: 0.5 * gx, pitch: (gy > 0 ? 0.6 : 0.3) * gy + 0.3 * sig.move_slump + add.pitch - 0.05 * range * voice,
      roll: shift.roll, sway: shift.sway, lean: sig.move_lean + add.lean + shift.lean, slump: sig.move_slump + add.slump,
      inhale: add.inhale,
    };
    for (const k in goal) pose[k] = ease(pose[k], goal[k], dt, FAST[k] ?? SLOW[k] / speed);

    if (pose.tears > 0.8 && tear < 0) tear = 0; else if (pose.tears < 0.05) tear = -1;
    if (tear >= 0) tear += dt;

    const contact = Math.hypot(pose.gx, pose.gy) < 0.3;
    seen.time += dt;
    if (contact) seen.contact += dt;
    tally.time += dt;
    tally[turn][0] += dt;
    if (contact) tally[turn][1] += dt;
    else { tally.away += dt; if (pose.gy > GAZE_DOWN) tally.down += dt; }
  }

  const draw = () => fig.draw(pose, { t, eyelids: eyelids * (1 - pose.shut), tear });

  const react = (id) => {
    const def = REACTIONS[id], speed = sig.move_speed;
    active.push({ id, def, t0: t, speed, dur: duration(def, speed), side: 1, reaction: true });
  };
  const changed = () => { fix.until = Math.min(fix.until, t + 0.2); seen = { time: 0, contact: 0 }; };
  draw();
  const api = {
    /** Set continuous signals (any subset of SIGNALS); values are clamped to their range. With `glide` (s) each
     * signal moves there gradually over that time instead of at once; the event carries the values it moves to. */
    set(values, { glide = 0 } = {}) {
      const out = {};
      for (const [k, v] of Object.entries(values)) {
        if (!(k in SIGNALS) || !Number.isFinite(v)) continue;
        const x = clamp(v, SIGNALS[k][0], SIGNALS[k][1]);
        if (x === (glides[k]?.to ?? sig[k])) continue;
        out[k] = x;
        if (glide > 0) glides[k] = { from: sig[k], to: x, t0: t, dur: glide };
        else { delete glides[k]; sig[k] = x; }
      }
      if (Object.keys(out).length) { changed(); emit({ type: 'signals', signals: out }); }
    },
    /** Behaviours that come by themselves: { id: times a minute }, replacing the previous ones. */
    habits(rates) { habits = Object.fromEntries(Object.entries(rates ?? {}).filter(([id, r]) => BEHAVIOURS[id] && r > 0)); },
    get habitRates() { return { ...habits }; },
    /** Start a momentary behaviour from BEHAVIOURS. Returns false for an unknown id. */
    play(id) {
      const def = BEHAVIOURS[id];
      if (!def) return false;
      const speed = sig.move_speed;
      active.push({ id, def, t0: t, speed, dur: duration(def, speed), side: def.either && rand() < 0.5 ? -1 : 1 });
      emit({ type: 'behaviour', id });
      return true;
    },
    /** Whose turn it is: 'listening', 'waiting' (the Patient is about to reply) or 'speaking'. */
    turn(state) {
      if (!(state in TURN_SHARE) || state === turn) return;
      if (state === 'waiting') {
        waitStart = t;
        settled = false;
        if (turn === 'listening' && t - lastBreath >= BREATH_GAP) {
          lastBreath = t;
          blink = 0;
          tally.blinks++;
          nextBlink = t + 2.5 + 3.5 * rand();
          react('breath_in');
        }
      } else if (turn === 'waiting') {
        active = active.filter((b) => b.id !== 'settle');   // the reply starts, or the Student goes on
      }
      turn = state;
      fix = { ...fix, until: t, contact: state === 'waiting' || fix.contact };   // about to reply: the gaze leaves first
      changed();
    },
    /** Loudness of the Patient's audio, 0..1. It opens the mouth. */
    level(x) { loud = clamp(x, 0, 1); },
    step, draw,
    /** Animate. `levelFn(t)`, if given, returns the loudness for each frame. */
    run(levelFn) {
      if (raf) return;
      let last = performance.now();
      const frame = (ts) => {
        const dt = Math.min(0.1, (ts - last) / 1000);
        last = ts;
        if (levelFn) loud = clamp(levelFn(t), 0, 1);
        step(dt);
        draw();
        raf = requestAnimationFrame(frame);
      };
      raf = requestAnimationFrame(frame);
    },
    stop() { cancelAnimationFrame(raf); raf = 0; },
    get time() { return t; },
    get signals() { return { ...sig }; },
    /** What was actually drawn since the signals or the turn last changed. */
    get measured() { return { seconds: f(seen.time), eye_contact: seen.time ? f(seen.contact / seen.time) : null }; },
    /** What was drawn since resetSummary(): eye contact while listening and while speaking (shares of that time),
     *  the share of gaze away that went down, blinks and posture shifts a minute, seconds drawn, and the seed. */
    get summary() {
      const share = ([all, part]) => (all ? f(part / all) : null), perMinute = (n) => (tally.time ? f((60 * n) / tally.time) : null);
      return { seconds: f(tally.time), eye_contact_listening: share(tally.listening), eye_contact_speaking: share(tally.speaking),
        gaze_down: share([tally.away, tally.down]), blinks_per_min: perMinute(tally.blinks), shifts_per_min: perMinute(tally.shifts), seed };
    },
    resetSummary() { tally = newTally(); },
    /** Resolves when the figure has what it needs to draw (the photo figure loads its frames). */
    loaded: fig.loaded ?? Promise.resolve(),
  };
  return api;
}

// The drawn figure: head and shoulders in SVG.
export function drawnFigure(container) {
  container.innerHTML = FIGURE(`avatar-eye-${++figures}`);
  const one = (r) => container.querySelector(`[data-r="${r}"]`), all = (r) => [...container.querySelectorAll(`[data-r="${r}"]`)];
  const el = { bust: one('bust'), torso: one('torso'), neck: one('neck'), head: one('head'), ears: one('ears'), hair: one('hair'),
    feat: one('feat'), clip: one('clip'), mouth: one('mouth'), sclera: all('sclera'), iris: all('iris'), lid: all('lid'),
    shine: all('shine'), brow: all('brow'), drop: all('drop') };

  function draw(p, { t, eyelids, tear }) {
    const breath = Math.sin(1.571 * t);
    el.bust.setAttribute('transform', `translate(${f(p.sway)},${f(4 * p.lean)}) translate(0,40) scale(${f(1 + 0.085 * p.lean)}) translate(0,-40)`);
    el.torso.setAttribute('transform', `translate(0,${f(7 * p.slump - 0.8 * breath - 1.6 * p.inhale)}) scale(${f(1 - 0.03 * p.slump)},${f(1 + 0.005 * breath + 0.01 * p.inhale)})`);
    el.neck.setAttribute('transform', `translate(0,${f(4 * p.slump - 1.2 * p.inhale)})`);
    el.head.setAttribute('transform', `translate(${f(3 * p.yaw)},${f(9 * p.slump + 3.5 * p.pitch - 1.2 * p.inhale)}) rotate(${f(p.roll)} 0 50)`);
    el.ears.setAttribute('transform', `translate(${f(-3 * p.yaw)},${f(-2.5 * p.pitch)})`);
    el.hair.setAttribute('transform', `translate(${f(-1.5 * p.yaw)},${f(2.5 * p.pitch)})`);
    el.feat.setAttribute('transform', `translate(${f(7 * p.yaw)},${f(6.5 * p.pitch)}) scale(1,${f(1 - 0.1 * Math.max(0, p.pitch))})`);

    // Eyes. The upper lid comes down onto the lower one: lid 1 is open, 0 is shut, above 1 is wide.
    const lid = clamp(p.lid * eyelids, 0, 1.3), upper = lid <= 1 ? -5.6 * lid + 3.8 * (1 - lid) : -5.6 * lid;
    const arc = `M-9.5,0 Q0,${f(2 * upper)} 9.5,0`, opening = `${arc} Q0,7.6 -9.5,0Z`;
    el.clip.setAttribute('d', opening);
    for (const e of el.sclera) e.setAttribute('d', opening);
    for (const e of el.lid) e.setAttribute('d', arc);
    for (const e of el.iris) e.setAttribute('transform', `translate(${f(4.3 * p.gx)},${f(2.6 * p.gy + 0.2)})`);

    // Brows: above 0 the inner ends rise and draw together, below 0 they come down. `raise` lifts both.
    const b = clamp(p.brow, -1, 1), up = Math.max(0, b), down = Math.max(0, -b), lift = 3 * p.raise - 1.3 * down;
    el.brow.forEach((e, i) => {
      const s = i ? 1 : -1;
      e.setAttribute('d', `M${f(s * (9.5 - Math.abs(b)))},${f(-21.5 - 4.6 * up + 3.4 * down - lift)} Q${s * 21},${f(-24.5 - up + 1.5 * down - lift)} ${s * 32},${f(-20.5 + 1.6 * up - 1.2 * down - lift)}`);
    });

    // Mouth: the corners follow the resting shape, the opening follows loudness only.
    const c = clamp(p.mouth, -1, 1), o = clamp(p.open, 0, 1), w = f(12.5 - 1.5 * o), corner = f(31 - 3.2 * c), mid = 31 + 3.6 * c;
    if (o < 0.04) {
      el.mouth.setAttribute('d', `M${-w},${corner} Q0,${f(mid)} ${w},${corner}`);
      el.mouth.setAttribute('fill', 'none');
    } else {
      el.mouth.setAttribute('d', `M${-w},${corner} Q0,${f(mid - 3 * o)} ${w},${corner} Q0,${f(mid + 16 * o)} ${-w},${corner}Z`);
      el.mouth.setAttribute('fill', '#3a2422');
    }

    // Tears: the lower lids glisten, then one tear runs down each cheek, the second a little later.
    for (const e of el.shine) e.setAttribute('opacity', f(0.7 * p.tears));
    el.drop.forEach((e, i) => {
      const x = tear - 1.2 * i, on = x > 0 && x < 2.6;
      e.setAttribute('opacity', on ? f(0.9 * Math.sin(Math.PI * x / 2.6)) : 0);
      if (on) { e.setAttribute('cx', (i ? 1 : -1) * 25); e.setAttribute('cy', f(-3 + 30 * (x / 2.6) ** 1.5)); }
    });
  }
  return { draw };
}
