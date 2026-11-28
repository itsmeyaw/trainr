// The live Patient's figure in the Patient tile: a restrained drawn bust, no lip-sync (direction note 2.5).
//
// Three continuous signals, each 0..1, which the page eases toward over about a second:
//   gaze        0 = down, 1 = toward the Student
//   expression  range and reactivity of facial expression (0 = set face, 1 = wide and fast)
//   movement    amount and speed of movement (0 = still and slow, 1 = cannot keep still)
// and one momentary signal: tears | shoulders_drop | lean_forward | fold_arms.
// The mouth only opens with the loudness of the Patient's audio.
//
// Messages on the `trainr` data topic:  {"type": "avatar", "gaze": .., "expression": .., "movement": ..}
//                                       {"type": "avatar_moment", "name": "tears"}
// The values here are starting values; a mentor checks them.

const NS = 'http://www.w3.org/2000/svg';
const SKIN = '#a8998c', SKIN_DARK = '#8c7e72', HAIR = '#3a3330', TOP = '#434a5a', TOP_EDGE = '#373d4b', TEAR = '#a9c2d2';
export const MOMENTS = { tears: [2.0, 6.0, 3.0], shoulders_drop: [1.2, 5.0, 1.8], lean_forward: [0.5, 3.0, 1.2], fold_arms: [0.8, 6.0, 1.0] };  // rise, hold, fall (s)
const EASE_TAU = 0.33;   // s; reaches ~95 % of a new value in about a second

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const approach = (cur, target, tau, dt) => cur + (target - cur) * (1 - Math.exp(-dt / tau));
// smooth noise in -1..1 from incommensurate sines; `p` is an integrated phase so speed changes do not jump
const wave = (p, k) => (Math.sin(p + k) + 0.6 * Math.sin(1.618 * p + 2 * k) + 0.3 * Math.sin(2.718 * p + 3 * k)) / 1.9;

const SVG = `
<defs>
  <clipPath id="av-eye-l"><ellipse cx="-13" cy="-4" rx="6.2" ry="3.7"/></clipPath>
  <clipPath id="av-eye-r"><ellipse cx="13" cy="-4" rx="6.2" ry="3.7"/></clipPath>
</defs>
<g id="av-body">
  <g id="av-torso">
    <path d="M -84 134 C -84 82 -62 64 -26 58 L 26 58 C 62 64 84 82 84 134 Z" fill="${TOP}"/>
    <path d="M -12 56 Q 0 66 12 56" fill="none" stroke="${TOP_EDGE}" stroke-width="3"/>
  </g>
  <rect x="-10" y="30" width="20" height="30" rx="6" fill="${SKIN_DARK}"/>
  <g id="av-arms" opacity="0">
    <rect x="-62" y="86" width="104" height="17" rx="8.5" fill="#4b5263" stroke="${TOP_EDGE}" stroke-width="1.5" transform="rotate(-7 -10 94)"/>
    <ellipse cx="45" cy="88" rx="8" ry="6.5" fill="${SKIN}"/>
    <rect x="-42" y="90" width="104" height="17" rx="8.5" fill="#4b5263" stroke="${TOP_EDGE}" stroke-width="1.5" transform="rotate(7 10 98)"/>
    <ellipse cx="-45" cy="92" rx="8" ry="6.5" fill="${SKIN}"/>
  </g>
  <g id="av-head">
    <ellipse cx="-34" cy="2" rx="4" ry="7" fill="${SKIN_DARK}"/><ellipse cx="34" cy="2" rx="4" ry="7" fill="${SKIN_DARK}"/>
    <ellipse cx="0" cy="0" rx="34" ry="42" fill="${SKIN}"/>
    <path d="M -35 -4 C -40 -54 40 -54 35 -4 C 33 -22 22 -32 0 -31 C -22 -32 -33 -22 -35 -4 Z" fill="${HAIR}"/>
    <g id="av-face">
      <g clip-path="url(#av-eye-l)"><ellipse cx="-13" cy="-4" rx="6.2" ry="3.7" fill="#d9d3cc"/>
        <circle id="av-iris-l" cx="-13" cy="-4" r="2.7" fill="#3a302c"/><rect id="av-lid-l" x="-20" y="-12" width="14" height="5" fill="${SKIN}"/></g>
      <g clip-path="url(#av-eye-r)"><ellipse cx="13" cy="-4" rx="6.2" ry="3.7" fill="#d9d3cc"/>
        <circle id="av-iris-r" cx="13" cy="-4" r="2.7" fill="#3a302c"/><rect id="av-lid-r" x="6" y="-12" width="14" height="5" fill="${SKIN}"/></g>
      <path id="av-lidline-l" fill="none" stroke="${SKIN_DARK}" stroke-width="1.1"/>
      <path id="av-lidline-r" fill="none" stroke="${SKIN_DARK}" stroke-width="1.1"/>
      <g id="av-tears" opacity="0" fill="none" stroke="${TEAR}" stroke-width="1.3" stroke-linecap="round">
        <path d="M -18.5 -1.2 Q -13 1.6 -7.5 -1.2"/><path d="M 7.5 -1.2 Q 13 1.6 18.5 -1.2"/>
        <path id="av-drop" d="M -15 1 q -1.6 3 0 4.2 q 1.6 -1.2 0 -4.2 Z" fill="${TEAR}" stroke="none"/>
      </g>
      <path id="av-brow-l" fill="none" stroke="${HAIR}" stroke-width="2.4" stroke-linecap="round"/>
      <path id="av-brow-r" fill="none" stroke="${HAIR}" stroke-width="2.4" stroke-linecap="round"/>
      <path d="M 0 0 Q 3.5 9 -1 11" fill="none" stroke="${SKIN_DARK}" stroke-width="1.3" stroke-linecap="round"/>
      <path id="av-mouth" fill="#5b3f3b" stroke="#6e4c47" stroke-width="1.6" stroke-linejoin="round"/>
    </g>
  </g>
</g>`;

export function createAvatar(host, { audioContext } = {}) {
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', '-130 -130 260 260');   // face centre = tile centre (the calibration target)
  svg.setAttribute('aria-label', 'Patient');
  svg.innerHTML = SVG;
  host.appendChild(svg);
  const $ = (id) => svg.querySelector('#av-' + id);
  const el = Object.fromEntries(['body', 'torso', 'arms', 'head', 'face', 'iris-l', 'iris-r', 'lid-l', 'lid-r', 'lidline-l', 'lidline-r',
    'tears', 'drop', 'brow-l', 'brow-r', 'mouth'].map((k) => [k, $(k)]));

  const target = { gaze: 0.7, expression: 0.5, movement: 0.4 };
  const cur = { ...target };
  const moments = {};                       // name -> start time (s)
  let analyser = null, buf = null, level = 0;
  let affectPhase = 0, swayPhase = 0, last = performance.now() / 1000;
  let dartX = 0, dartTarget = 0, nextDart = 0, fidget = 0, fidgetTarget = 0, nextFidget = 0, blinkUntil = 0, nextBlink = 2;

  function set(v) {
    for (const k of ['gaze', 'expression', 'movement']) if (typeof v[k] === 'number' && isFinite(v[k])) target[k] = clamp(v[k]);
  }
  function moment(name) {
    if (!(name in MOMENTS)) return false;
    moments[name] = performance.now() / 1000;
    return true;
  }
  function handle(m) {
    if (m.type === 'avatar') set(m);
    else if (m.type === 'avatar_moment') moment(m.name);
  }
  function listen(track) {                  // the Patient's MediaStreamTrack; only its loudness is read
    if (!audioContext || analyser) return;
    analyser = audioContext.createAnalyser();
    analyser.fftSize = 1024;
    buf = new Float32Array(analyser.fftSize);
    audioContext.createMediaStreamSource(new MediaStream([track])).connect(analyser);
  }
  const env = (name, t) => {                // 0..1 envelope of a momentary signal
    if (!(name in moments)) return 0;
    const [r, h, f] = MOMENTS[name], s = t - moments[name];
    const x = s < r ? s / r : s < r + h ? 1 : s < r + h + f ? 1 - (s - r - h) / f : 0;
    if (s >= r + h + f) delete moments[name];
    return x * x * (3 - 2 * x);
  };

  function frame() {
    const t = performance.now() / 1000, dt = Math.min(0.1, t - last);
    last = t;
    for (const k in cur) cur[k] = approach(cur[k], target[k], EASE_TAU, dt);
    const { gaze: g, expression: e, movement: m } = cur, down = 1 - g;

    // loudness -> mouth opening (fast attack, slower release)
    let loud = 0;
    if (analyser) {
      analyser.getFloatTimeDomainData(buf);
      let s = 0; for (let i = 0; i < buf.length; i++) s += buf[i] * buf[i];
      const db = 20 * Math.log10(Math.sqrt(s / buf.length) + 1e-9);
      loud = clamp((db + 52) / 32);
    }
    level = approach(level, loud, loud > level ? 0.035 : 0.09, dt);

    // movement: slow sway always scaled by m; fidgets (sudden shifts of position) grow with m squared
    swayPhase += dt * (0.25 + 1.6 * m);
    if (t > nextFidget) { fidgetTarget = (Math.random() * 2 - 1) * 6 * m * m; nextFidget = t + 0.6 + (1 - m) * 5 + Math.random() * 2; }
    fidget = approach(fidget, fidgetTarget, 0.25, dt);
    const swayX = wave(swayPhase, 0) * 3.5 * m + fidget, swayY = wave(swayPhase, 1.3) * 1.5 * m;
    const tilt = wave(swayPhase, 2.1) * 4 * m + fidget * 0.4;
    const breath = Math.sin(t * 2 * Math.PI / 4.5) * 0.008;

    // gaze: down lowers the head and the features within it, drops the lids; darting grows with m squared
    if (t > nextDart) { dartTarget = (Math.random() * 2 - 1) * 2.6 * m * m; nextDart = t + 0.35 + (1 - m) * 2.5 + Math.random() * 1.2; }
    dartX = approach(dartX, dartTarget, 0.04, dt);
    if (t > nextBlink) { blinkUntil = t + 0.13; nextBlink = t + 2.5 + Math.random() * 4; }
    const blink = t < blinkUntil ? 1 : 0;

    // expression: a slow walk of brows and mouth corners whose range and speed follow e
    affectPhase += dt * (0.12 + 1.1 * e * e);
    const smile = wave(affectPhase, 0.7) * 1.0 * e + level * 0.3 * e;
    const browUp = wave(affectPhase, 3.3) * 2.6 * e + level * 1.5 * e;
    const browInner = wave(affectPhase, 5.1) * 1.8 * e;

    // momentary signals
    const tears = env('tears', t), drop = env('shoulders_drop', t), lean = env('lean_forward', t), arms = env('fold_arms', t);
    const lowGaze = clamp(down + 0.35 * tears + 0.25 * drop);

    const scale = 1 + 0.13 * lean - 0.03 * arms;
    el.body.setAttribute('transform', `translate(${swayX.toFixed(2)} ${(swayY + 5 * lean + 4 * arms).toFixed(2)}) translate(0 10) scale(${scale.toFixed(4)}) translate(0 -10)`);
    el.torso.setAttribute('transform', `translate(0 ${(8 * drop).toFixed(2)}) translate(0 134) scale(${(1 - 0.05 * drop).toFixed(4)} ${(1 + breath).toFixed(4)}) translate(0 -134)`);
    el.arms.setAttribute('opacity', arms.toFixed(3));
    el.arms.setAttribute('transform', `translate(0 ${(18 * (1 - arms)).toFixed(2)})`);
    el.head.setAttribute('transform', `translate(0 ${(6 * lowGaze + 6 * drop).toFixed(2)}) rotate(${tilt.toFixed(2)} 0 30)`);
    el.face.setAttribute('transform', `translate(0 ${(3.5 * lowGaze).toFixed(2)})`);

    const irisY = -4 + 2.2 * lowGaze, irisX = dartX * (0.4 + 0.6 * g);
    for (const [side, cx] of [['l', -13], ['r', 13]]) {
      el['iris-' + side].setAttribute('cx', (cx + irisX).toFixed(2));
      el['iris-' + side].setAttribute('cy', irisY.toFixed(2));
      const lid = blink ? 3.9 : -4 - 3.7 + 0.8 + 3.6 * lowGaze;   // lower edge of the upper lid
      el['lid-' + side].setAttribute('y', (lid - 6).toFixed(2));
      el['lid-' + side].setAttribute('height', '6');
      el['lidline-' + side].setAttribute('d', `M ${cx - 6.6} ${(-4).toFixed(2)} Q ${cx} ${(lid - 0.6 - (blink ? 0 : 1.6 * (1 - lowGaze))).toFixed(2)} ${cx + 6.6} -4`);
      const s = side === 'l' ? -1 : 1, by = -13.5 - browUp;
      el['brow-' + side].setAttribute('d', `M ${s * 5.5} ${(by - browInner + 0.8 * lowGaze).toFixed(2)} Q ${s * 13} ${(by - 2.6).toFixed(2)} ${s * 20} ${(by + 0.6).toFixed(2)}`);
    }

    el.tears.setAttribute('opacity', (0.85 * tears).toFixed(3));
    el.drop.setAttribute('transform', `translate(0 ${(4 * clamp((tears - 0.6) / 0.4)).toFixed(2)})`);

    const open = 8 * level, cy = 22, w = 9.5 + 1.2 * smile, cy0 = cy - 1.6 * smile;
    el.mouth.setAttribute('d', `M ${-w} ${cy0.toFixed(2)} Q 0 ${(cy + 0.9 * smile - 0.35 * open).toFixed(2)} ${w} ${cy0.toFixed(2)} Q 0 ${(cy + 0.9 * smile + open).toFixed(2)} ${-w} ${cy0.toFixed(2)} Z`);

    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
  return { set, moment, handle, listen, state: () => ({ target: { ...target }, current: { ...cur }, moments: Object.keys(moments), level }) };
}
