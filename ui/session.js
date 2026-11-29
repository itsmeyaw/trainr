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
  const s = (path = "") => `/api/sessions/${encodeURIComponent(id)}${path}`;

  return {
    id,
    // page links keep the session, so a reload or a shared link opens the same one
    link: (page) => (id ? `${page}?session=${encodeURIComponent(id)}` : page),
    template: () => call("/api/note-template").catch(() => fetch("note_template.json").then((r) => r.json())),
    session: () => call(s()),
    putNote: (note) => call(s("/note"), "PUT", note),
    submit: () => call(s("/submit"), "POST"),
    regrade: () => call(s("/regrade"), "POST"),
    debrief: () => call(s("/debrief")),
    file: (path) => s(`/files/${path}`),
  };
})();
