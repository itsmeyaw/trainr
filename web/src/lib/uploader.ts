// Uploads MediaRecorder slices strictly in order, one at a time (seq 0, 1, 2 …), so the server can append them to one file.
export type UploadState = { sent: number; total: number; retrying: boolean; error: string | null };
export type PostSlice = (seq: number, slice: Blob) => Promise<Response>;

const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

export function createUploader(post: PostSlice, onChange: (s: UploadState) => void, wait = sleep) {
  const state: UploadState = { sent: 0, total: 0, retrying: false, error: null };
  const update = (patch: Partial<UploadState>) => {
    Object.assign(state, patch);
    onChange({ ...state });
  };
  let seq = 0;
  let chain = Promise.resolve();

  async function send(slice: Blob) {
    for (let attempt = 0; !state.error; ) {
      let res: Response | undefined;
      try {
        res = await post(seq, slice);
      } catch {
        // offline or timed out: retry below
      }
      const expected = res?.status === 409 ? (await res.json().catch(() => null))?.detail?.expected_seq : undefined;
      const resync = typeof expected === "number";
      if (res?.ok || (resync && expected > seq)) {
        // stored now, or by an earlier attempt whose response was lost
        seq = res?.ok ? seq + 1 : expected;
        return update({ sent: state.sent + 1, retrying: false });
      }
      if (resync) {
        seq = expected; // the server is behind: resend this slice at its seq
      } else if (res && res.status < 500 && res.status !== 408 && res.status !== 429) {
        return update({ error: `The server refused part of the recording (${res.status}).` });
      } else {
        update({ retrying: true });
        await wait(Math.min(10_000, 1000 * 2 ** attempt++));
      }
    }
  }

  return {
    push(slice: Blob) {
      update({ total: state.total + 1 });
      chain = chain.then(() => send(slice));
    },
    /** Resolves once every pushed slice is stored, or an upload failed for good. */
    drain: () => chain,
  };
}
