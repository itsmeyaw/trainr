// The end of the Student's speech, found in the browser from their own microphone level, so that the photo figure
// leaves "listening" about a second before the agent's `thinking` state arrives (docs/live-patient-direction.md 2.5:
// the delay reads as the Patient's). Pure: it is fed one level a frame and keeps no clock of its own.
//
// The microphone is raw (no gain control, no noise suppression), so the thresholds sit above a noise floor that
// follows the room: down fast, up slowly. Hysteresis between `on` and `off` and the hangover keep a word's own dips
// and the short gaps between words from ending the turn.
//
// EVERY NUMBER HERE IS A STARTING VALUE, like those of avatar.js.

export const SPEECH = {
  on: 12, // dB over the noise floor that counts as voice
  off: 6, // dB over the floor below which the voice has stopped (hysteresis)
  minOn: -60, // dBFS: never call quieter than this voice
  onset: 0.1, // s above `on` before it counts as speech (a click or a knock is shorter)
  minSpeech: 0.5, // s of speech before a stop ends a turn: "mm" or a cough does not
  hang: 0.35, // s below `off` before the voice has stopped
  floorDown: 0.1, // s, the floor follows a quieter room this fast
  floorUp: 3, // s, and a louder one this slowly; the dips between syllables keep it under the voice
  noReply: 5, // s after the stop without the agent taking the turn: the figure goes back to listening
};

/** quiet: no turn to end; talking: the Student is speaking; ended: they stopped after a turn of their own. */
export type Speech = "quiet" | "talking" | "ended";

export function createSpeechEnd(o = SPEECH) {
  let floor: number | null = null;
  let state: Speech = "quiet";
  let before: Speech = "quiet"; // the state a too-short sound returns to
  let above = 0; // s above `on` while not talking
  let talked = 0; // s of this turn's speech, the gaps between words included
  let gap = 0; // s below `off` while talking
  let silence = 0; // s since the voice stopped; meaningful while ended

  return {
    /** One frame: the microphone's level in dBFS and the seconds since the last frame. */
    step(db: number, dt: number): Speech {
      if (!(db > -100)) db = -120; // digital silence: a track that has not started yet sets no floor
      if (floor === null) {
        if (db === -120) return state;
        floor = db;
      }
      floor += (db - floor) * (1 - Math.exp(-dt / (db < floor ? o.floorDown : o.floorUp)));
      const on = Math.max(floor + o.on, o.minOn), off = on - (o.on - o.off);
      silence += dt;
      if (state === "talking") {
        if (db >= off) {
          talked += gap + dt;
          gap = 0;
        } else if ((gap += dt) >= o.hang) {
          // A turn of speech ends it; a short sound after the end leaves the time since the end running.
          state = talked >= o.minSpeech ? "ended" : before;
          if (talked >= o.minSpeech) silence = gap;
        }
      } else {
        above = db >= on ? above + dt : 0;
        if (above >= o.onset) {
          before = state;
          state = "talking";
          talked = above;
          gap = above = 0;
        }
      }
      return state;
    },
    /** Forget the turn, as when the Patient starts to speak. */
    reset() {
      state = before = "quiet";
      above = talked = gap = silence = 0;
    },
    get state() {
      return state;
    },
    /** Seconds since the Student's voice stopped, while `ended`. */
    get silence() {
      return silence;
    },
  };
}

/** The figure's turn from the agent's lk.agent.state and the Student's speech. */
export function figureTurn(agent: string, speech: Speech, silence: number, o = SPEECH): "listening" | "waiting" | "speaking" {
  if (agent === "speaking") return "speaking";
  if (speech === "talking") return "listening"; // the Student goes on, or starts again
  if (agent === "thinking") return "waiting";
  return speech === "ended" && silence < o.noReply ? "waiting" : "listening";
}

/** dBFS of a block of samples. */
export function levelDb(buf: Float32Array) {
  let sum = 0;
  for (const x of buf) sum += x * x;
  return 10 * Math.log10(sum / buf.length + 1e-12);
}
