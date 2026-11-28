# Describe behaviour, never infer emotion or attention

The brief asked trainr to score the student's "mini expressions" (tone, language, responses, facial expression) because they shape the patient's experience. trainr reports only what the student observably said or did, and when ("smiled within 3 s of the patient describing hopelessness", "6 dB louder than their own median"), and never attributes feelings, intentions, attitudes, interest or attention to the student. There are three reasons:

- **Law.** The EU AI Act bans inferring emotions in education and at work (Art. 5(1)(f), since 2 Feb 2025). Recital 18 allows detecting readily apparent expressions such as a smile or a raised voice, and the Commission's guidelines name inferring students' "interest and attention" as banned (C(2025) 5052 ¶¶249, 255).
- **Science.** Facial and vocal signals do not map reliably onto inner states (Barrett et al., 2019).
- **Verifiability.** A rater can verify a behaviour on the recording but not a feeling.

Sources: `docs/research/05`, `docs/research/08` C1–C3.

## Consequences

- This is enforced in code. A judge note that attributes a feeling, intention or attention to the student fails verification and is retried, and validation counts such wording (target: zero).
- Criteria are worded as behaviour, such as "looks toward the patient while they speak", never "attentive" or "caring".
- No detector output that labels emotions is used. This holds even though privacy is out of scope (ADR-0003), because it rests on validity, not privacy.
