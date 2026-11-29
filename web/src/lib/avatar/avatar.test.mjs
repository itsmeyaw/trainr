import assert from "node:assert/strict";
import test from "node:test";
import { BEHAVIOURS, createAvatar } from "./avatar.js";

const DT = 1 / 60; // one animation frame
const LOW = { gaze_contact: 0.35, face_range: 0.45, face_mouth: -0.15, move_speed: 0.75 }; // the low-mood face of depression_risk

// A figure that draws nothing and keeps the last pose, and the events the engine sent.
function figure(signals = LOW) {
  const seen = { pose: null, events: [] };
  const av = createAvatar({}, { seed: 1, figure: () => ({ draw: (p) => { seen.pose = { ...p }; } }),
    onEvent: (e) => seen.events.push(e) });
  av.set(signals);
  run(av, seen, 10, () => {});
  return { av, seen };
}

function run(av, seen, s, each) {
  for (let i = 0; i < Math.round(s / DT); i++) {
    av.step(DT);
    av.draw();
    each(seen.pose);
  }
}

// The largest rise of each pose key over its value before the behaviour.
function peaks(id, signals) {
  const { av, seen } = figure(signals);
  const before = seen.pose, top = {};
  av.play(id);
  run(av, seen, 6, (p) => { for (const k in p) top[k] = Math.max(top[k] ?? -Infinity, p[k] - before[k]); });
  return { top, before };
}

test("glide moves a signal there gradually and sends one event", () => {
  const { av, seen } = figure();
  seen.events.length = 0;
  av.set({ gaze_contact: 0.6 }, { glide: 6 });
  run(av, seen, 3, () => {});
  const mid = av.signals.gaze_contact;
  assert.ok(mid > 0.4 && mid < 0.55, `halfway it is between: ${mid}`);
  run(av, seen, 3.1, () => {});
  assert.equal(av.signals.gaze_contact, 0.6);
  assert.deepEqual(seen.events.filter((e) => e.type === "signals").map((e) => e.signals), [{ gaze_contact: 0.6 }]);
});

test("set without glide is at once and cancels a glide", () => {
  const { av, seen } = figure();
  av.set({ face_range: 0.75 }, { glide: 6 });
  run(av, seen, 1, () => {});
  av.set({ face_range: 0.3 });
  assert.equal(av.signals.face_range, 0.3);
  run(av, seen, 6, () => {});
  assert.equal(av.signals.face_range, 0.3);
});

test("the held-back smile shows a smile, then pressed lips, and ends with the gaze down", () => {
  const { top } = peaks("held_smile");
  assert.ok(top.mouth > 0.4, `corners rise visibly on a low-mood face: ${top.mouth}`);
  assert.ok(top.press > 0.4, `lips press: ${top.press}`);
  const seg = BEHAVIOURS.held_smile.seg;
  const end = (s) => (s.at ?? 0) + (s.in ?? 0.25) + s.hold + (s.out ?? 0.4);
  assert.ok(end(seg[0]) < end(seg[1]), "the smile is gone before the lips let go");
  assert.ok(seg[2].gaze[1] > 0.5, "looks down after");
});

test("a more open face shows the held-back smile larger", () => {
  assert.ok(peaks("held_smile", { ...LOW, face_range: 0.75 }).top.mouth > peaks("held_smile").top.mouth);
});

test("the nod is small: a few degrees of head pitch", () => {
  const deg = 14 * peaks("nod").top.pitch; // photo.js: PITCH, degrees per unit of pose.pitch
  assert.ok(deg > 1.5 && deg < 5, `${deg} degrees`);
});
