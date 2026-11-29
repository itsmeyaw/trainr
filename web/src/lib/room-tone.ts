// Room tone: the quiet of the Patient's flat behind their voice, as on a real video call, so that the wait before a
// reply is a pause in a room rather than dead air. It plays to the Student only: it goes to the speakers of the
// Recording's AudioContext and never into its merger, so the scorer never hears it, and the Student wears wired
// headphones with echo cancellation off, so it never reaches the microphone or the agent.
//
// public/sounds/room-tone.webm: ElevenLabs text-to-sound-effects (eleven_text_to_sound_v2, loop on, 30 s, prompt
// "indoor ambience of a quiet flat: soft steady room air, low faint far-off traffic; no voices, music, ticking,
// animals, footsteps"). Made mono, the last 2 s crossfaded into the start (a 28 s loop with no seam), a high-pass at
// 50 Hz and notches on a 50 Hz comb of tones the model leaves in near-silent output, normalised to -30 dBFS RMS,
// Opus 48 kbps. Nothing in it is rhythmic or eventful: its level stays within a few dB from second to second.
//
// Level: ElevenLabs speech is about -17 dBFS RMS, so GAIN_DB puts the tone near -45 dBFS, 28 dB under the voice.
// docs/live-patient-direction.md 2.4: sounds sparingly, never announced in text, logged with times.

export const ROOM_TONE = {
  on: process.env.NEXT_PUBLIC_ROOM_TONE !== "off", // NEXT_PUBLIC_ROOM_TONE=off at build time turns it off
  src: "/sounds/room-tone.webm",
  gainDb: -15, // on the file's -30 dBFS RMS
  fadeIn: 2, // s
};

/** Start the loop on `ac`'s speakers. `ready` resolves when it plays (false: stopped before it could). */
export function playRoomTone(ac: AudioContext, o = ROOM_TONE) {
  const gain = ac.createGain();
  gain.gain.value = 0;
  gain.connect(ac.destination);
  let node: AudioBufferSourceNode | null = null;
  let stopped = false;
  const ready = fetch(o.src)
    .then((r) => {
      if (!r.ok) throw new Error(`room tone: HTTP ${r.status}`);
      return r.arrayBuffer();
    })
    .then((b) => ac.decodeAudioData(b))
    .then((buffer) => {
      if (stopped || ac.state === "closed") return false;
      node = ac.createBufferSource();
      node.buffer = buffer;
      node.loop = true; // the file's end runs into its start
      node.connect(gain);
      node.start();
      gain.gain.setTargetAtTime(10 ** (o.gainDb / 20), ac.currentTime, o.fadeIn / 3);
      return true;
    });
  return {
    ready,
    /** Fade out and stop. True if it was playing. */
    stop() {
      stopped = true;
      if (!node || ac.state === "closed") return false;
      gain.gain.setTargetAtTime(0, ac.currentTime, 0.15);
      node.stop(ac.currentTime + 1);
      node = null;
      return true;
    },
  };
}
