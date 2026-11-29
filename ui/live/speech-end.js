// Plain-JS copy of web/src/lib/avatar/speech-end.ts (the static pages cannot load TypeScript). Keep the two the same.
// The end of the Student's speech, found from their own microphone level, so the photo figure leaves "listening"
// about a second before the agent's `thinking` state arrives.

export const SPEECH = {
  on: 12, off: 6, minOn: -60, onset: 0.1, minSpeech: 0.5, hang: 0.35, floorDown: 0.1, floorUp: 3, noReply: 5,
};

export function createSpeechEnd(o = SPEECH) {
  let floor = null, state = "quiet", before = "quiet", above = 0, talked = 0, gap = 0, silence = 0;
  return {
    step(db, dt) {
      if (!(db > -100)) db = -120;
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
    reset() {
      state = before = "quiet";
      above = talked = gap = silence = 0;
    },
    get state() { return state; },
    get silence() { return silence; },
  };
}

export function figureTurn(agent, speech, silence, o = SPEECH) {
  if (agent === "speaking") return "speaking";
  if (speech === "talking") return "listening";
  if (agent === "thinking") return "waiting";
  return speech === "ended" && silence < o.noReply ? "waiting" : "listening";
}

export function levelDb(buf) {
  let sum = 0;
  for (const x of buf) sum += x * x;
  return 10 * Math.log10(sum / buf.length + 1e-12);
}
