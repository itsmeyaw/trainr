import assert from "node:assert/strict";
import test from "node:test";
import { createRecordingMix } from "./recording-mix.ts";

// A stand-in for Web Audio that records which track feeds which channel of the merger.
function fakeContext() {
  const wired = [];
  globalThis.MediaStream = class {
    constructor(tracks) {
      this.tracks = tracks;
    }
  };
  const ac = {
    createChannelMerger: () => ({ connect() {} }),
    createMediaStreamDestination: () => ({ stream: "recording" }),
    createMediaStreamSource: (stream) => ({
      connect: (_merger, output, ch) => wired.push({ track: stream.tracks[0], output, ch }),
    }),
  };
  return { ac, wired };
}

test("every Patient audio track, filler sounds included, goes to channel 1 and the microphone to channel 0", () => {
  const { ac, wired } = fakeContext();
  const mix = createRecordingMix(ac);
  mix.patient("filler track"); // published first by the agent, so subscribed first
  mix.student("microphone");
  mix.patient("voice track");
  assert.equal(mix.stream, "recording");
  assert.deepEqual(wired, [
    { track: "filler track", output: 0, ch: 1 },
    { track: "microphone", output: 0, ch: 0 },
    { track: "voice track", output: 0, ch: 1 },
  ]);
});
