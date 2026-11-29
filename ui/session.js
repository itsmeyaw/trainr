// The trainr API (server/trainr_server/api.py), same origin: Caddy or ui/server.py sends /api to the server.
// A Session is opened by its link (?session=<id>); the page remembers the last one. Without a session the pages run
// on example data (UI only), as before the wiring.
window.trainr = (() => {
  const q = new URLSearchParams(location.search);
  if (q.get("session")) localStorage.setItem("trainr-session", q.get("session"));
  const id = q.get("session") || localStorage.getItem("trainr-session") || null;

  async function call(path, method = "GET", body) {
    const res = await fetch(path, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (!res.ok) {
      const detail = (await res.json().catch(() => null))?.detail;
      const err = new Error(typeof detail === "string" ? detail : `Request failed (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return res.json();
  }
  // ?demo=1: the demo video's run (form.html fills DEMO_NOTE); page links carry it like the session
  const demo = q.get("demo") === "1";
  const s = (path = "") => `/api/sessions/${encodeURIComponent(id)}${path}`;

  return {
    id,
    demo,
    // page links keep the session (and ?demo=1), so a reload or a shared link opens the same one
    link: (page) => {
      const p = new URLSearchParams();
      if (id) p.set("session", id);
      if (demo) p.set("demo", "1");
      return p.size ? `${page}?${p}` : page;
    },
    template: () => call("/api/note-template").catch(() => fetch("note_template.json").then((r) => r.json())),
    // Is a trainr server behind /api? Without one (ui/server.py alone) the pages run on example data.
    online: () => fetch("/api/health", { signal: AbortSignal.timeout(4000) }).then((r) => r.ok, () => false),
    create: (caseId, difficulty) => call("/api/sessions", "POST", { case_id: caseId, difficulty }),
    session: () => call(s()),
    connect: () => call(s("/connect"), "POST"),
    putClientLog: (log) => call(s("/client-log"), "PUT", log),
    endInterview: () => call(s("/end-interview"), "POST"),
    putNote: (note) => call(s("/note"), "PUT", note),
    submit: () => call(s("/submit"), "POST"),
    regrade: () => call(s("/regrade"), "POST"),
    debrief: () => call(s("/debrief")),
    file: (path) => s(`/files/${path}`),
  };
})();
