// Plain-JS copy of web/src/lib/room-tone.ts: the quiet of the Patient's flat behind their voice, to the Student's
// speakers only (never into the Recording's merger). sounds/ is web/public/sounds, served next to the pages.
export const ROOM_TONE = { on: true, src: "sounds/room-tone.webm", gainDb: -15, fadeIn: 2 };

export function playRoomTone(ac, o = ROOM_TONE) {
  const gain = ac.createGain();
  gain.gain.value = 0;
  gain.connect(ac.destination);
  let node = null, stopped = false;
  const ready = fetch(o.src)
    .then((r) => { if (!r.ok) throw new Error(`room tone: HTTP ${r.status}`); return r.arrayBuffer(); })
    .then((b) => ac.decodeAudioData(b))
    .then((buffer) => {
      if (stopped || ac.state === "closed") return false;
      node = ac.createBufferSource();
      node.buffer = buffer;
      node.loop = true;
      node.connect(gain);
      node.start();
      gain.gain.setTargetAtTime(10 ** (o.gainDb / 20), ac.currentTime, o.fadeIn / 3);
      return true;
    });
  return {
    ready,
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
