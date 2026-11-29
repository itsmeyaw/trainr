import assert from "node:assert/strict";
import test from "node:test";
import { createSpeechEnd, figureTurn, levelDb } from "./speech-end.ts";

const DT = 1 / 60; // one animation frame

// Feeds [dBFS, seconds] pieces frame by frame and returns the state and the time of each change.
function run(pieces, det = createSpeechEnd()) {
  let t = 0;
  const changes = [];
  for (const [db, s] of pieces) {
    for (let i = 0; i < Math.round(s / DT); i++) {
      const before = det.state;
      t += DT;
      if (det.step(db, DT) !== before) changes.push([det.state, +t.toFixed(2)]);
    }
  }
  return { det, changes };
}

test("a turn ends about 0.35 s after the voice stops", () => {
  const { det, changes } = run([[-60, 2], [-30, 1.5], [-60, 1]]);
  assert.equal(changes.length, 2);
  assert.equal(changes[0][0], "talking");
  assert.ok(Math.abs(changes[0][1] - 2.1) < 0.05, `speech found at ${changes[0][1]}`);
  assert.equal(changes[1][0], "ended");
  assert.ok(Math.abs(changes[1][1] - 3.85) < 0.05, `end found at ${changes[1][1]}`);
  assert.ok(Math.abs(det.silence - 1) < 0.05, `silence ${det.silence}`);
});

test("pauses between words do not end the turn", () => {
  const { changes } = run([[-60, 2], [-30, 0.8], [-60, 0.25], [-30, 0.8], [-60, 0.2], [-30, 0.5]]);
  assert.deepEqual(changes.map(([s]) => s), ["talking"]);
});

test("a short sound is no turn: a cough before speech, and one after the end keeps the end", () => {
  assert.deepEqual(run([[-60, 2], [-30, 0.3], [-60, 1]]).changes.map(([s]) => s), ["talking", "quiet"]);
  const { det, changes } = run([[-60, 2], [-30, 1.5], [-60, 1], [-30, 0.25], [-60, 1]]);
  assert.deepEqual(changes.map(([s]) => s), ["talking", "ended", "talking", "ended"]);
  assert.ok(Math.abs(det.silence - 2.25) < 0.05, `the time since the real end runs on: ${det.silence}`);
});

test("the thresholds follow the room: a loud room is not speech, a voice above it is", () => {
  const { changes } = run([[-42, 3], [-22, 1], [-42, 1]]);
  assert.deepEqual(changes.map(([s]) => s), ["talking", "ended"]);
  assert.ok(changes[0][1] > 3, "the room's own level never counted as speech");
});

test("digital silence before the track starts sets no floor", () => {
  const { changes } = run([[-Infinity, 1], [-60, 1], [-30, 1], [-60, 1]]);
  assert.deepEqual(changes.map(([s]) => s), ["talking", "ended"]);
});

test("reset forgets the turn", () => {
  const { det } = run([[-60, 2], [-30, 1.5], [-60, 1]]);
  det.reset();
  assert.equal(det.state, "quiet");
});

test("the figure leaves listening at the local end, before the agent thinks, and comes back when the Student goes on", () => {
  assert.equal(figureTurn("listening", "talking", 0), "listening");
  assert.equal(figureTurn("listening", "ended", 0.4), "waiting");
  assert.equal(figureTurn("thinking", "ended", 1.2), "waiting");
  assert.equal(figureTurn("thinking", "talking", 0), "listening");
  assert.equal(figureTurn("speaking", "talking", 0), "speaking");
  assert.equal(figureTurn("listening", "quiet", 0), "listening");
  assert.equal(figureTurn("thinking", "quiet", 0), "waiting", "no microphone: the agent's state alone");
  assert.equal(figureTurn("listening", "ended", 6), "listening", "the agent never took the turn");
});

test("levelDb", () => {
  assert.ok(Math.abs(levelDb(new Float32Array(512).fill(0.1)) + 20) < 1e-6);
  assert.ok(levelDb(new Float32Array(512)) < -100);
});
