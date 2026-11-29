# Case generator

A teacher opens the "Generate a patient" tab (`/cases/new`), sets what matters (severity, sex, age, suicidal thoughts, what
brought it on, how they talk, anything else; each may stay on Any) and presses Generate. The page joins the settings into
one description, which the generator reads like free text, so whatever is left on Any is chosen and listed as an
assumption. There is no login: the tab is for showing the feature. A background job turns the description into a Case knowledge graph
(the same YAML as `scenarios/cases/depression_risk.yaml`). A reviewer then reads a summary and publishes the Case,
discards it or makes it again. Published Cases appear in the case list and the live Patient can play them.

Code: `server/trainr_server/casegen/`. Pages: `web/src/app/cases/`. Worker: `python -m trainr_server.casegen.worker`
(the `casegen` service in `compose.yaml`).

## Scope

- Only a first depressive episode in an adult, ICD-10 F32.0 to F32.2. The Patient's topics (`agent/trainr_agent/controller.py`
  `TOPICS`) and the record grader's checklist (`server/trainr_server/record.py`) cover only F32. To add a diagnosis,
  add a `Profile` in `profiles.py` and make those two read their criteria from the Case.
- English, NHS adult community mental health team.

## Pipeline (`graph.py`, LangGraph)

| Step | Who | What |
|---|---|---|
| classify | Sonnet | Description → diagnosis, severity, duration, age, sex, symptoms named, risk profile, personality, assumptions. Anything that is not a first adult depressive episode stops here. |
| plan | code | Picks the met criteria from the team's ICD-10 rules (`rules.py`, copied from the `ground-truth` branch) so the level matches the severity, and checks it with the rule. Sets the ICD-10 code, the accepted overall risk ratings and the fact slots. The model cannot change these. |
| gather | code + Sonnet | StatPearls chapters from the local mirror, the MedlinePlus topic, and up to three Europe PMC open-access reviews chosen by Sonnet from a search. Split into numbered passages; at most ~170k characters. |
| write | Opus | One fact per slot, the identity, the prose, cues, differentials and a sentence on why the age and sex fit. Every clinical statement carries quotes from passages. |
| verify | code + Sonnet | Code: one fact per planned slot (repeats and unplanned slots are dropped), every required slot is there, each fact has the right kind, and every quote is in its passage word for word (after normalising case, dashes, quotes and citation marks; 5 to 80 words). Sonnet: each quote supports its claim, the patient's words say the same as the fact, persona and absent facts carry no uncited clinical claim, and the prose, the cue lines and the identity add no clinical detail beyond the required facts. Each clinical feature is judged on its own: a named pattern (early waking, worse in the morning, drinking to sleep, a course) must be in the passages; an invented number may only size a feature they state; a passage that only lists questions to ask supports nothing. A second Sonnet call reads the whole draft for parts that contradict each other or the givens (including how well the patient functions at this level of episode) and for hidden concerns the referral already gives away; each clash becomes a problem on the part to rewrite. |
| repair | Opus | Rewrites only what failed; at most two rounds. Same model as write, so the cached passages are reused. |
| settle | code | Drops failed optional parts. If a required part still fails, the job fails and nothing is saved. |
| assemble | code | The Case YAML. Fictional identifiers (NHS 999 range, 07700 900xxx phones), a voice from a fixed ElevenLabs list, and a `generated` block with the description, assumptions, cited passages with licences, what was dropped and the cost. |
| rehearse | Haiku + Sonnet | A scripted 20-turn interview with the live Patient's own controller and model; Sonnet flags contradictions, invented health facts and replies that tell more than was asked. Shown in the review; it does not block publishing. |

"No hallucination" here means: no clinical statement without a quote that code found in a fetched passage and a
second call judged as support. Personal life details are invented on purpose and marked as such.

## Sources

Allow-list only, no general web search. For a non-commercial prototype.

| Source | How | Licence |
|---|---|---|
| StatPearls (NCBI Bookshelf) | The LitArch open-access tarball (~2 GB) streamed once; only psychiatry chapters kept in `DATA_DIR/sources/statpearls`. Bookshelf pages answer scripts with a captcha. | CC BY-NC-ND 4.0 |
| Europe PMC | REST search for open-access reviews, then `fullTextXML`; clinical sections only. No key. | Per article: CC BY, CC0, CC BY-NC, … (stored with each passage) |
| MedlinePlus | Health-topics web service | Public domain |

Not used: NICE (its licence forbids AI use outside a paid syndication licence), DSM-5-TR (the APA forbids putting its
content into generative AI), the ICD-10 Blue Book (all rights reserved), Cochrane. A StatPearls or Europe PMC paragraph
that names the DSM is dropped, and so is the list after it.

## Cost and limits

- Opus 5.5 writes (4.40 / 22.00 USD per million input / output tokens, us-east-1 regional) and Sonnet 5.5 does the
  rest (2.20 / 11.00), so the checks are not the writer marking itself. On one nurse case (same seed): all Sonnet
  0.58 USD with three rewrites; all Opus 0.87 USD with none; Opus writing and Sonnet checking 0.86 USD with one
  round, because Sonnet catches problems Opus's own check passes. Write and rewrite share one output schema
  (`schema.Written`): Bedrock renders the schema ahead of the cached passages, and with a schema of its own the
  rewrite missed the cache (0.42 instead of 0.10 USD). The consistency check adds about 0.03 USD a round: the nurse case came to 0.95 USD (its one rewrite fixed a clash the check found), and a bereaved retired man made through the app 0.96 USD. `CASEGEN_WRITER_MODEL` and `CASEGEN_MODEL` override the two.
  Every call is
  priced from its token usage (`llm.py`) and saved to the job after every call. A job stops at the call that crosses
  8 USD, or after 15 minutes from its start.
- No login, so: at most one job at a time and 20 a day (`jobs.py`).
- Each step is checkpointed in Postgres (`langgraph-checkpoint-postgres`); a restarted worker resumes the job, and an
  error other than the money or time limit is retried once from the checkpoint.
- The sources are licensed for non-commercial use only: see [ADR-0011](adr/0011-case-generator-uses-non-commercial-sources.md).

## Not done

- No clinician has reviewed a generated Case, the rules' thresholds or the overall-risk rule (`profiles.overall_risk`).
- No portrait or avatar frames for a generated Patient.
- Recurrent, bipolar and the other diagnoses in `rules.py`.
