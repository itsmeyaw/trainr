# ground_truth

Ground truth for the virtual psychiatric patients: what is objectively correct for a case, so the patient
engine only says what is true for the case and the scoring can check the student's diagnosis and reasoning.

**Diagnosis first:** code chooses the ICD-10 diagnosis and the met criteria; the story is written to match
(by hand or by the generator), then validated. Never the other way round. Everything is fictional.

| File | Purpose |
|---|---|
| `icd10_rules.py` | ICD-10 rules as data + `evaluate()`. Encoded: F32/F33/F31.3–4, F10.1/F10.2, F41.0, F41.1, F43.1, F43.2, F20.0/F20.9. Each criterion has lay-language questions (with source) and jargon to avoid. |
| `schema.py` | `Case` (case file), `DiagnosisForm` (what the student fills in after the interview, laid out like a psychiatric admission note: history sections, psychopathological findings in the usual section order with leading syndrome, risk at the end, ICD-10-GM diagnoses with certainty G/V/A/Z, assessment, plan; plus the M3 report items of ÄApprO §30: prognosis, epicrisis), `ScoringTranscript` (test transcripts). JSON Schema: `scenarios/ground_truth/case.schema.json`. |
| `validate.py` | Checks a case: schema, evidence, diagnosis = rules, AMDP, references, risk; warnings for gaps. Exit 1 on errors. |
| `form_check.py` | Student's form vs ground truth: psychopathology (AMDP), diagnosis, criteria, differentials, risk (NVL levels), further diagnostics, treatment plan, and **reasoning** (are the answers grounded in facts that came up in the conversation?). Weights are a proposal. |
| `guidelines.py` | Guideline ground truth for diagnostics, treatment and setting, from NVL Unipolare Depression 3.2 (recommendation numbers in `sources`). Depressive episodes only so far. |
| `interview.py` | Must-cover items for every first interview + items derived from a rule. |
| `amdp.py` | AMDP item names with our own definitions. |
| `generate.py` | Generator: sample criteria → LLM writes the case → validate → retry (Bedrock). |
| `export.py` | Case → `scenarios/cases/*.yaml` format read by the trainr scorer. |
| `preview.py` | Readable Markdown preview for mentor review. |

Data: `scenarios/ground_truth/case_XXX.json` (case 001: F32.1, same patient and cues as
`scenarios/cases/depression_risk.yaml`), test transcripts in `tests/transcripts/` (good / poor / missed_risk,
with the student's form, the facts the patient should reveal and expected results).

```sh
uv run pytest tests/test_ground_truth.py
uv run python -m ground_truth.icd10_rules                        # coverage by ICD block F00–F99
uv run python -m ground_truth.validate scenarios/ground_truth/case_001.json [--llm]
uv run python -m ground_truth.preview scenarios/ground_truth/case_001.json
uv run python -m ground_truth.export scenarios/ground_truth/case_001.json
uv run python -m ground_truth.generate F41.0 --seed 1 --dry-run   # without --dry-run: needs AWS Bedrock
```

Status: thresholds, lay questions (licences of C-SSRS and MDQ) and case 001 still need a mentor review
(`reviewed_by_mentor: false`). The generator and the `--llm` check have not yet been run against Bedrock.
