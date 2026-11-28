# The judge answers checks; code verifies them and computes the levels

Each criterion is split into observable yes/no checks, which are scored in three steps:

1. The judge, or a measurement in code, answers each check as present, partial, absent or not observable, citing utterance and event IDs.
2. Code verifies every citation: it exists, the quote matches, it lies in the cue's time window, and it shows the student's own behaviour.
3. Fixed rules, never the model, turn the verified answers into a 1–5 level, domain scores and the A–E grade.

LLM judges agree with clinicians on concrete checklist items (κ 0.83–0.88) but not on holistic ratings of communication or empathy (ICC 0.29 and 0.15). Code-checked citations also make every reason verifiable (`docs/research/06`, `docs/research/08` C7).

## Considered options

- **A holistic 1–5 rating per criterion from the LLM:** low agreement with humans, and its reasons cannot be checked.
- **OpenAI's Decisions API**, which gives a typed answer with a probability per question: it returns no rationale or evidence, it ranked 25th of 27 decision models in independent tests, and identical reruns add nothing to abstention (`docs/research/07`, `docs/research/08` C23). Allowed only as an experiment on mock data.

## Consequences

- Each check is answered in three judge runs, combined by ordinal median. A flat disagreement becomes "unverified", and a criterion with too few answerable checks is "insufficient evidence" instead of a guess.
- When runs disagree on something countable, the check moves into code. For example, stacked questions are counted from question marks.
- An LLM scorer may replace the rules for a criterion only if the rules cannot match the expert panel on the pilot, and then only from verified evidence.
