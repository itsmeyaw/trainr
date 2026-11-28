# Live patient: where the build starts

Status: written on 2026-11-28 at the end of the planning session, for whoever writes the code, and revised the same day when the build was started. The working branch is `feat/live-patient`, cut from `ground-truth` with `main` merged in. `docs/live-patient-work.md` on that branch says who is building what. The decisions are in [live-patient-direction.md](live-patient-direction.md). This note says in which order to build, where each change goes in the code, and what the code already checks. Where the two notes differ, that one holds.

Line numbers refer to the `ground-truth` branch at `bbcdd5a`. Those of `kit/web/index.html` refer to `feat/live-patient` at `0ec49be`.

## Read first

| What | Where |
|---|---|
| The decisions table, and sections 2.7, 2.9, 2.11 and 2.12 | `docs/live-patient-direction.md`, branch `docs/live-patient-direction` |
| What the Student practises, and the evidence for it | `docs/psychiatry-priorities.md` and `docs/problem.md`, branch `docs/practice-gap` |
| What each file of the case format does, and its commands | `src/ground_truth/README.md`, branch `ground-truth` |
| Terms, and words to avoid | `GLOSSARY.md` and `docs/adr/`, branch `main` |
| The brief, and how it is judged | `docs/challenge.md`, branch `main` |

## Where things stand

- **Decided:** psychiatry; the direction that is hardest to reach by prompting alone; a few disorders; a small avatar without lip-sync; building on the `ground-truth` branch; decisions about extending that branch are ours; the practice priorities; the nine points on the case format (decisions 1–3, 7, 9, 12, 15–17).
- **Proposed:** direction 01, the voice Patient, as the centre (5); the live Patient as that branch's patient engine (13); findings first (14); the order of disorders (8); the avatar's signals (10). None was confirmed point by point. The go-ahead to build stage 1 was given on 2026-11-28, and stage 1 rests on 5 and 13.
- **Open:** how many practice priorities fit the weekend; which services write the Patient's words and recognise speech; the deadline; who does what; English or German.

## Order of work

The build follows the stages of the direction note (2.9). The go-ahead to start it was given on 2026-11-28.

1. **Stage 1 comes first: a Patient that talks.** It is built in two steps.
   - **The patient engine, in text.** It reads case 001, decides from what the Student says which facts the Patient may reveal, and logs their ids. It passes when the Student's side of each Script in `tests/transcripts/` is replayed and the facts revealed are those under `expected.facts_revealed`. In `case_001_missed_risk.json` and `case_001_poor.json` that leaves out `fact_passive_si`, the suicidal thoughts. This step needs no cloud service.
   - **Voice.** Speech recognition, the engine and TTS in the kit's playback loop, as 2.9 describes.
2. **Then stage 2,** the turn-taking controller.
3. **Three tracks are built alongside,** each in a session of its own (next section): the changes to the case format, the findings-to-voice table of stage 3, and the avatar.

What stage 1 needs to know about the kit is under "The live Patient" below.

## Working in several sessions at once

The tracks are built at the same time, each in a session of its own. Each session works in a worktree of its own, on a branch of its own, and edits only its track's files, so that the branches merge without conflicts.

| Track | Branch cut from | Its files | It leaves alone |
|---|---|---|---|
| Stages 1 and 2: patient engine, voice, turn-taking | It is `feat/live-patient` | The engine, `kit/patient.py`, `kit/server.py` | `src/ground_truth/` |
| Case format | `ground-truth` | `src/ground_truth/`, `scenarios/ground_truth/`, `tests/test_ground_truth.py` | `kit/` and the engine |
| Findings-to-voice table | `feat/live-patient` | A new module and a test file of its own | `kit/patient.py`, `src/ground_truth/` |
| Avatar | `feat/live-patient` | The Patient tile in `kit/web/index.html` | `kit/patient.py`, `kit/server.py`, the rest of the page |

- **A track that needs a change in another track's files asks that track's session,** and does not make the change itself.
- **Create each branch without an upstream:** `git worktree add --no-track -b <branch> <folder> origin/<base>`. A branch that tracks `origin/ground-truth` or `origin/feat/live-patient` sends a plain `git push` to that branch.
- **Tracks are merged into `feat/live-patient` by the session that has it.** The other sessions push only their own branch.
- **The two personalities of stage 3 belong to the case-format track.** They are a second case file and a check across two files (2.12 b), and both edit that track's files.

## Rules for the work

- **Cut the working branch from `ground-truth`** (decision 17, point i). Do not push to `ground-truth` itself unless the team says so.
- **Do not switch branches in a checkout that others share.** Add a worktree for the new branch.
- **New fields are optional, with defaults.** Every model forbids unknown fields (`extra="forbid"`), and `scenarios/ground_truth/case_001.json` has to stay valid as it is.
- **After changing the schema, regenerate its JSON file:** `uv run python -m ground_truth.schema` writes `scenarios/ground_truth/case.schema.json`.
- **Clinical content needs a mentor.** Item names, thresholds and lay questions are starting values, as on the branch. Say so in the rule's `notes`, as the existing rules do.
- **Text in git is English and follows `GLOSSARY.md`.** In the direction note "finding" means a mental-status finding, as in `amdp_findings`. The glossary's **Finding** is something else.

**Baseline, measured on 2026-11-28 at `bbcdd5a`:** `uv run pytest tests/test_ground_truth.py` gives 59 passed, and `uv run pytest` gives 71 passed. Neither needs cloud credentials. The generator without `--dry-run` and the validator's `--llm` check need AWS Bedrock.

## Case format: the first three additions

All three are optional, so case 001 stays valid. They depend only on what is decided (2.12). Stage 3 needs the list of shown findings, and a Case for mania needs the rule.

### 1. Findings that are shown, not told

Why: slowed speech, a narrow range of expression and little eye contact are observed, not said. Today a finding counts only if a fact the Patient tells supports it. The voice and the avatar will be computed from this list, and the Student's observations will be compared with it (direction note 2.3, 2.7 and 2.11).

- **Schema:** add one optional list of item names to `Case` (`src/ground_truth/schema.py`, lines 130–149). A name such as `shown_findings` would do.
- **Validator:** `src/ground_truth/validate.py`, the block `# 4. AMDP` (lines 117–133). Two changes:
  - A finding that is not `absent` is accepted if a fact supports it or if it is on the list. Today only a fact counts (lines 131–133).
  - Every entry on the list must be a known item, must be in `amdp_findings`, and must not be `absent` there. This is the check that stops the Patient from showing what the Case does not have.
- **Tests:** next to `test_validator_catches_amdp_inconsistency` (`tests/test_ground_truth.py`, line 219). A finding that is only shown passes. An entry that the findings do not have fails, so does one marked `absent`, and so does an unknown name. `test_case_001_is_valid` still passes.
- **Also:** show the list in `preview.py`, so that a mentor sees it.
- **Leave case 001 without shown findings for now.** Whether Jordan is slowed or only quiet and hesitant is for a mentor to decide (direction note 2.7).

### 2. The items the practice priorities need

`src/ground_truth/amdp.py`, the `ITEMS` table: name, domain, and a one-line definition in our own words. The manual is copyrighted, so no text is copied from it. The names below are from memory of the AMDP list and are UNVERIFIED; a mentor checks them.

| For | Suggested items | Domain |
|---|---|---|
| Priority 2, whose own example is thought blocking | `blocking` | `formal_thought` (exists) |
| Priority 3b, the confused patient | `lowered_vigilance`, `clouded_consciousness` | `consciousness` (new) |
| Priority 3b | `disoriented_time`, `disoriented_place`, `disoriented_situation`, `disoriented_person` | `orientation` (new) |
| Priority 4, the patient who lacks insight | `lack_of_insight`, `lack_of_feeling_ill` | a new domain for the remaining AMDP items |
| The avatar's first signal | `reduced_eye_contact` | a new domain outside AMDP, as `substance` already is |

`DOMAINS` is derived from `ITEMS`, so new domains need no other change.

### 3. A rule for a manic episode

`src/ground_truth/icd10_rules.py`: one `DisorderRule`, added to `RULES` (line 537). `DEPRESSIVE_EPISODE` (lines 183–271) is the pattern to follow.

The criteria below are from memory of the ICD-10 research criteria and are UNVERIFIED. A mentor has to confirm them, as for the branch's other rules.

- **Mood:** elevated or expansive, or irritable, and clearly abnormal for the person, for at least one week.
- **At least three of nine signs, or four if the mood is only irritable:** more activity or restlessness; more talkative, or pressure to keep talking; flight of ideas or racing thoughts; loss of normal social inhibitions; less need for sleep; inflated self-esteem or grandiosity; distractibility, or constantly changing plans; reckless behaviour, such as spending sprees; marked sexual energy.
- **Codes:** F30.1 without psychotic symptoms and F30.2 with them. With an earlier affective episode it is bipolar: F31.1 and F31.2.
- **Not encoded, to be said in `notes`:** hypomania (F30.0, four days), which would need a rule of its own because the minimum duration is one value per rule; and the exception for a shorter episode that leads to admission.

What the existing tests require of a new rule:

- **Criterion ids are unique across all rules,** and every criterion has at least one lay question with a source (`test_rule_registry_is_consistent`, line 66).
- **A lay question must not contain its own criterion's jargon.** The test matches substrings, without regard to case (line 80).
- **Every code of the rule must be reachable by the sampler** (`test_sampler_always_yields_the_requested_code`, line 280). The sampler randomises only the `Course` fields named in the rule's `course_questions`, plus the duration (`generate._random_course`). If the coding looks at earlier episodes, those fields must be keys of `course_questions`, or F31.1 and F31.2 are never sampled.
- **Every code needs a label** in `form_check.CODE_LABELS` (line 28), or `test_form_options_cover_every_encoded_code_without_revealing_the_case` fails (line 341).
- **The codes must differ** from those of the depressive rule, which already owns F31.3 and F31.4.

"Three signs, or four if only irritable" fits the existing building blocks: two mood criteria, and a level that holds for either `AllOf` of the elevated mood with `AtLeast(3, …)` or `AllOf` of the irritable mood with `AtLeast(4, …)`, joined by `AnyOf`.

### Done when

- The new tests and the old ones pass.
- `uv run python -m ground_truth.validate scenarios/ground_truth/case_001.json` reports no errors, with the case file unchanged.
- `case.schema.json` is regenerated.
- The work is pushed on a branch of our own.

## Case format: the changes after those

All decided in the direction note, 2.12. Letters are the points of its table.

| Point | Change | Where |
|---|---|---|
| b | A second case file names the first. A check across the two files requires the same diagnosis, criteria, course, risk, findings and clinical text of every fact; the Patient's wording, the reveal conditions and the Cues may differ | A new optional field on `Case`; a new function in `validate.py` |
| c | An optional list of observed findings in the diagnosis form, reported beside the points | `DiagnosisForm` in `schema.py` (line 172); `check_form` in `form_check.py` (line 83). `POINTS` stays as it is, so the expected points in `tests/transcripts/` stay valid |
| d | A short list of behaviours on a Cue, from a fixed vocabulary. The free text stays | `Cue` in `schema.py` (line 83); `to_trainr_case` in `export.py` (the Cues, line 39), which drops the behaviour today |
| e | A question outside the facts: the Patient says no, or "not that I know of", adds no fact, and stays consistent for the rest of the Session. The question is logged | The patient engine. No change to the schema |
| f | The disposition decision is judged in the form check | Keep `next_step` as free text, so that existing forms stay valid. Add an optional choice among the four dispositions, and on the Case the choices that are defensible with the facts they rest on. Its points are not decided, so report it beside the points |
| g | A second depression Case with a plan and means | A new case file, starting from S1 in `docs/research/10-psychiatric-interviews.md`. Written by hand or with a model, then validated. A mentor reviews it before use |
| h | A speaker other than the Patient, and a severity that moves during a Session | Not yet. Both wait for priority 3a or 3b |

## The findings-to-voice table: what its session needs to know

Sections 2.3 and 1.7 of the direction note describe it.

- **What it is.** One table in code that turns each finding of a Case, that is an item of `amdp_findings` with its severity, into the speech form: the delay before replying, the rate, the pitch range, the level and a limit on words. A second function reshapes a rendered sentence to those values with Praat. When we tried it (1.7), that took about 25 ms a sentence.
- **Where.** A new module beside `src/trainr/audio.py`. That file has `voice_measures`, which measures the reshaped audio, and it already uses Parselmouth.
- **It needs no cloud service.** The machine's system voice is enough to test with, as in 1.7.
- **It does not wait for case 001.** Case 001 lists no finding that slows speech, so Jordan's voice stays as it is until a mentor decides otherwise (2.7). Test the table on small Cases written for the tests: one with `psychomotor_retardation` and `blunted_affect`, one with `logorrhoea` and `pressured_thinking`.
- **The personality may vary only what no finding governs:** words per turn, hesitation before difficult topics, how the Patient takes an Interruption (2.3).
- **Agree two functions with the session that has stage 1.** One takes a Case and returns the speech form. The other takes a rendered sentence and returns the reshaped one. That session wires them into the voice loop.
- **Done when** the table of target against measured values is complete (2.9, stage 3): for every row, the measured duration, pitch range and level have moved in the intended direction by about the intended amount.
- **Every value is a starting value** for a mentor to check, as in 2.3.

## The avatar: what its session needs to know

Section 2.5 of the direction note describes it.

- **What it is.** A simple drawn figure in the Patient tile, with no lip-sync. It shows three continuous signals (gaze, range of facial expression, amount and speed of movement) and one momentary signal. The mouth only opens with the loudness of the Patient's audio.
- **Where.** `kit/web/index.html`. The tile is `#tile`, and today it holds a circle (`.face`). The Patient's audio track is attached in the page (line 74), so its level can be read there. The Patient's messages arrive on the `trainr` data topic (lines 77–82). Today they are `speaking` and `done`.
- **Keep the tile where it is.** The page logs the tile's position for the gaze measurement and uses its centre as a calibration target (lines 121–131). The face stays in the middle of `#tile`, and the tile keeps its size and place.
- **Build it with sliders standing in for the engine,** on a page of its own. The engine will send values such as gaze, range of expression and movement, and the page eases toward them. Agree the shape of that message with the session that has stage 1 before either side sends or reads it.
- **The values come from the same table as the speech form** (2.3), so that the voice and the figure cannot disagree by accident.
- **Log which signal was shown when,** so that it can be compared with what the Student observed (2.12 c).
- **Set the checkpoint before starting.** If the figure looks wrong at that time, the circle stays (2.5).
- **Before adding a file,** check how `kit/server.py` serves `kit/web/`. If a new file needs a route, ask the session that has `kit/server.py`.

## The live Patient: what stage 1 needs to know

Sections 2.1, 2.2 and 2.9 of the direction note describe it. What a builder needs to know before starting:

- **`kit/patient.py` is the base.** It plays a Script line by line. Audio goes out in 10 ms frames. The Student's turn ends after 0.9 s of quiet (`TurnDetector.wait_turn_end`), and playback stops once the Student has talked over it for 0.4 s. The Patient log keeps what was heard (`played_text`, `interrupted`). The page receives `speaking` and `done` on the `trainr` data topic.
- **What the engine reads from a Case and writes to the log** is listed in 2.7. The form check takes the ids of revealed facts: `check_form(case, form, revealed_facts=...)`.
- **Three parts need no cloud service,** so they can start before the services are settled:
  - The reveal logic, tested by replaying `tests/transcripts/case_001_*.json`. Each Script there lists the facts the Patient should have revealed.
  - The turn-taking benchmark on recorded audio (2.8).
  - The findings-to-voice table with Praat (1.7 has measurements from a prototype).
- **The LiveKit Agents framework cannot share the kit's environment as it is** (1.7). Build on the kit's own loop, or give the framework its own environment.
- **Use headphones.** The kit turns echo cancellation off, so over loudspeakers the Patient hears itself (section 4).

## Still to settle with the team

- Is direction 01 the centre?
- How many practice priorities for the weekend? The estimate in the direction note is depression and mania in depth.
- Which service writes the Patient's words, and which recognises speech?
- The deadline, and who does what.
- English, German, or both?
- Which page the demo uses. `kit/web/call.html` on the branch `malena/game-design` is a second page, with a patient note and a notes panel. It draws its symptoms from ICD-10 criteria in the page itself. Whether the demo uses it, and whether it then reads the case files of `ground-truth`, is to be agreed with its author.
- How many of the form's points the disposition decision gets.
