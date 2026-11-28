/**
 * The Recording's audio, as the scorer reads it: channel 0 is the Student's microphone, channel 1 the Patient as heard.
 * The Patient can publish more than one audio track (its voice, and the filler sounds of agent/trainr_agent/fillers.py
 * on a track of their own), so every one of them is tapped into channel 1, where Web Audio sums them.
 */
export function createRecordingMix(ac: AudioContext) {
  const merger = ac.createChannelMerger(2);
  const dest = ac.createMediaStreamDestination();
  merger.connect(dest);
  const tap = (track: MediaStreamTrack, ch: number) =>
    ac.createMediaStreamSource(new MediaStream([track])).connect(merger, 0, ch);
  return {
    stream: dest.stream,
    student: (track: MediaStreamTrack) => tap(track, 0),
    patient: (track: MediaStreamTrack) => tap(track, 1),
  };
}
