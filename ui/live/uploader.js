// Plain-JS copy of web/src/lib/uploader.ts: MediaRecorder slices uploaded strictly in order (seq 0, 1, 2 …), one at
// a time, so the server can append them to one file. A 409 carries the seq the server expects next.
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export function createUploader(post, onChange, wait = sleep) {
  const state = { sent: 0, total: 0, retrying: false, error: null };
  const update = (patch) => { Object.assign(state, patch); onChange({ ...state }); };
  let seq = 0;
  let chain = Promise.resolve();

  async function send(slice) {
    for (let attempt = 0; !state.error; ) {
      let res;
      try {
        res = await post(seq, slice);
      } catch {
        // offline or timed out: retry below
      }
      const expected = res?.status === 409 ? (await res.json().catch(() => null))?.detail?.expected_seq : undefined;
      const resync = typeof expected === "number";
      if (res?.ok || (resync && expected > seq)) {
        seq = res?.ok ? seq + 1 : expected;
        return update({ sent: state.sent + 1, retrying: false });
      }
      if (resync) {
        seq = expected;
      } else if (res && res.status < 500 && res.status !== 408 && res.status !== 429) {
        return update({ error: `The server refused part of the recording (${res.status}).` });
      } else {
        update({ retrying: true });
        await wait(Math.min(10_000, 1000 * 2 ** attempt++));
      }
    }
  }

  return {
    push(slice) {
      update({ total: state.total + 1 });
      chain = chain.then(() => send(slice));
    },
    drain: () => chain,
    get state() { return { ...state }; },
  };
}
