import assert from "node:assert/strict";
import test from "node:test";
import { createUploader } from "./uploader.ts";

const json = (status, body) => new Response(JSON.stringify(body), { status });
const noWait = async () => {};

// Like POST /api/sessions/{id}/recording: appends the slice at the expected seq, else 409 {detail: {expected_seq}}.
function server() {
  const stored = [];
  const post = async (seq, slice) => {
    if (seq !== stored.length) return json(409, { detail: { expected_seq: stored.length } });
    stored.push(await slice.text());
    return json(200, { parts: stored.length });
  };
  return { stored, post };
}

test("uploads slices in order", async () => {
  const srv = server();
  const up = createUploader(srv.post, () => {}, noWait);
  for (const x of ["a", "b", "c"]) up.push(new Blob([x]));
  await up.drain();
  assert.deepEqual(srv.stored, ["a", "b", "c"]);
});

test("retries transient failures without storing a slice twice", async () => {
  const srv = server();
  let calls = 0;
  const flaky = async (seq, slice) => {
    calls++;
    if (calls === 2) {
      await srv.post(seq, slice); // stored, but the response is lost
      throw new TypeError("network error");
    }
    if (calls === 3) return json(503, {});
    return srv.post(seq, slice);
  };
  let last;
  const up = createUploader(flaky, (s) => (last = s), noWait);
  for (const x of ["a", "b", "c"]) up.push(new Blob([x]));
  await up.drain();
  assert.deepEqual(srv.stored, ["a", "b", "c"]);
  assert.deepEqual(last, { sent: 3, total: 3, retrying: false, error: null });
});

test("stops when the server refuses the recording", async () => {
  let posts = 0;
  const refuse = async () => (posts++, json(409, { detail: "session is done; this needs interview or note" }));
  let last;
  const up = createUploader(refuse, (s) => (last = s), noWait);
  up.push(new Blob(["a"]));
  up.push(new Blob(["b"]));
  await up.drain();
  assert.equal(posts, 1);
  assert.equal(last.sent, 0);
  assert.match(last.error, /409/);
});
