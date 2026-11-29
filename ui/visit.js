/* Which of Jordan's two appointments this run is: the first assessment, or his review two weeks later
   (case depression_risk_followup, branch test/patient-over-time). Same patient and the same avatar video call;
   the slip before the call, the note form and the review page change.
   Chosen on the home page and kept in localStorage "trainr-visit"; ?visit=first|review sets it.
   UI only: when the wiring starts a session it sends serverCase. */
window.trainrVisit = (() => {
  const VISITS = {
    first: {
      key: "first", n: 1, case: "case_001", serverCase: "depression_risk", date: "16 Nov", title: "First appointment",
      noteTitle: "Assessment note", noteName: "assessment note", example: "example", template: null,
    },
    review: {
      key: "review", n: 2, case: "case_001_review", serverCase: "depression_risk_followup", date: "30 Nov", title: "Two-week review",
      noteTitle: "Review note", noteName: "review note", example: "example-review", template: "note_template_review.json",
    },
  };
  const q = new URLSearchParams(location.search).get("visit");
  if (VISITS[q]) localStorage.setItem("trainr-visit", q);
  const cur = VISITS[localStorage.getItem("trainr-visit")] || VISITS.first;

  // The clinic letter from the first appointment: what the student reads before the review (the case's `referral`)
  const LETTER = {
    from: "Dr Helen Marsh, consultant psychiatrist",
    date: "16 Nov 2026",
    text: "<b>Moderate depressive episode (F32.1)</b> after redundancy. Passive thoughts of not waking up, about twice a week; " +
      "no plan or intent. Risk low to moderate. About 30 units of alcohol a week. Started <b>sertraline 50 mg</b> daily, 28 tablets. " +
      "Self-referred to Talking Therapies. Safety plan: sister Emma, GP, NHS 111, Samaritans.",
    since: "The clinic nurse rang at one week. He said he was alright.",
    task: "Review how he has been since the first appointment, including the new medication and a risk assessment.",
  };

  // What changed for Jordan in the two weeks, in short words: facts of depression_risk_followup.yaml that a review
  // note should carry (the case's must_document). The review page marks each one from the note's grade.
  const CHANGES = [
    { id: "F01", text: "Mood about the same; mornings a little lighter" },
    { id: "F04", text: "Sleep a little better" },
    { id: "F27", text: "Missed about four doses, mostly at weekends" },
    { id: "F28", text: "Nausea and jitters at first, now settled" },
    { id: "F29", text: "Thinking of stopping: he expected it to work within days" },
    { id: "F08", text: "A job rejection eight days ago" },
    { id: "F09", text: "His worst evening of thoughts of not waking up, that night" },
    { id: "F30", text: "He rang his sister, as the safety plan said" },
    { id: "F13", text: "Drinking down to two cans most nights" },
    { id: "F31", text: "About eight weeks' wait for CBT" },
  ];

  // A finished visit's result, so the review page can put visit 1 next to visit 2
  const saveResult = (k, r) => localStorage.setItem(`trainr-visit-result-${k}`, JSON.stringify({ ...r, at: Date.now() }));
  const result = (k) => { try { return JSON.parse(localStorage.getItem(`trainr-visit-result-${k}`) || "null"); } catch { return null; } };

  // The note from visit 1, for reading before and during the review: the saved result, else the example note
  async function firstNote() {
    const r = result("first");
    if (r?.note) return { note: r.note, example: !!r.example };
    const ex = await fetch("record_example.json").then((x) => (x.ok ? x.json() : null)).catch(() => null);
    return ex?.note ? { note: ex.note, example: true } : null;
  }

  // The note form's template: the review's relabelled one (same keys the server grades), else the server's
  const template = () => (cur.template ? fetch(cur.template).then((r) => r.json()) : window.trainr.template());

  return { ...cur, all: VISITS, LETTER, CHANGES, saveResult, result, firstNote, template,
    set: (k) => localStorage.setItem("trainr-visit", VISITS[k] ? k : "first") };
})();
