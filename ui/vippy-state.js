/* Vippy on the plain page background: loading, waiting, saving, scoring, and things that went wrong.
   One overlay per page. vippyState.show({ mood, title, text, progress, note, actions }) / vippyState.hide().
   mood: "busy" (Vippy bobs, dots run), "oops" (Vippy tilts), "ok" (Vippy waves).
   progress: null, or 0..1 for a bar. actions: [{ label, kind: "primary" | "ghost" | "danger", onClick }]. */
(function () {
  const VIPPY = `<svg class="vs-vippy" viewBox="34 26 196 196" aria-hidden="true">
    <defs><clipPath id="vs-clip"><path d="M40 110 Q40 40 120 40 Q200 40 200 110 Q200 175 125 178 L100 205 L104 176 Q40 170 40 110 Z"/></clipPath></defs>
    <path d="M40 110 Q40 40 120 40 Q200 40 200 110 Q200 175 125 178 L100 205 L104 176 Q40 170 40 110 Z" fill="#AFA9EC"/>
    <path d="M60 95 Q66 62 100 54" stroke="#EEEDFE" stroke-width="8" fill="none" stroke-linecap="round" opacity="0.7"/>
    <g clip-path="url(#vs-clip)">
      <path d="M30 142 L100 142 L120 172 L140 142 L210 142 L210 178 L30 178 Z" fill="#FFFFFF"/>
      <path d="M30 142 L100 142 L120 172 L140 142 L210 142" stroke="#C9C6DC" stroke-width="2" fill="none" stroke-linejoin="round"/>
      <rect x="62" y="154" width="24" height="16" rx="3" fill="none" stroke="#C9C6DC" stroke-width="2"/>
      <rect x="67" y="146" width="4" height="12" rx="1.5" fill="#378ADD"/><rect x="74" y="148" width="4" height="10" rx="1.5" fill="#D85A30"/>
    </g>
    <g class="vs-eyes"><ellipse cx="95" cy="105" rx="11" ry="13" fill="#26215C"/><ellipse cx="145" cy="105" rx="11" ry="13" fill="#26215C"/>
      <circle cx="99" cy="100" r="4" fill="#fff"/><circle cx="149" cy="100" r="4" fill="#fff"/></g>
    <ellipse cx="78" cy="128" rx="10" ry="6" fill="#ED93B1" opacity="0.7"/><ellipse cx="162" cy="128" rx="10" ry="6" fill="#ED93B1" opacity="0.7"/>
    <path class="vs-smile" d="M108 128 Q120 140 132 128" stroke="#26215C" stroke-width="4" fill="none" stroke-linecap="round"/>
    <path class="vs-frown" d="M108 136 Q120 126 132 136" stroke="#26215C" stroke-width="4" fill="none" stroke-linecap="round"/>
    <g class="vs-arm"><path d="M198 120 Q222 104 214 84" stroke="#AFA9EC" stroke-width="14" fill="none" stroke-linecap="round"/></g>
  </svg>`;

  let root = null;
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

  function mount() {
    if (root) return root;
    root = document.createElement("div");
    root.className = "vs";
    root.setAttribute("role", "dialog");
    root.setAttribute("aria-modal", "true");
    root.setAttribute("aria-labelledby", "vsTitle");
    root.innerHTML = `<div class="vs-card">${VIPPY}<div class="vs-dots" aria-hidden="true"><i></i><i></i><i></i></div>
      <h2 id="vsTitle"></h2><p class="vs-text" aria-live="polite"></p>
      <div class="vs-bar" hidden><span></span></div><p class="vs-note" aria-live="polite"></p><div class="vs-actions"></div></div>`;
    document.body.appendChild(root);
    return root;
  }

  function show({ mood = "busy", title = "", text = "", progress = null, note = "", actions = [] } = {}) {
    const r = mount();
    r.dataset.mood = mood;
    r.querySelector("h2").textContent = title;
    r.querySelector(".vs-text").textContent = text;
    const bar = r.querySelector(".vs-bar");
    bar.hidden = progress === null;
    if (progress !== null) bar.firstElementChild.style.width = `${Math.round(100 * Math.min(1, Math.max(0, progress)))}%`;
    r.querySelector(".vs-note").innerHTML = note ? esc(note) : "";
    const box = r.querySelector(".vs-actions");
    box.innerHTML = actions.map((a, i) => `<button type="button" class="vs-btn ${a.kind || "ghost"}" data-i="${i}">${esc(a.label)}</button>`).join("");
    box.querySelectorAll("button").forEach((b) => (b.onclick = () => actions[+b.dataset.i].onClick?.()));
    r.classList.add("on");
    box.querySelector(".primary, .danger, button")?.focus();
  }

  function hide() { root?.classList.remove("on"); }

  window.vippyState = { show, hide };
})();
