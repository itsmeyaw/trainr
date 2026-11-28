# Research proof of concept: privacy and commercial use deferred

trainr is a non-commercial research proof of concept, first for medical students doing psychiatric interviews in English. So research-only licences are acceptable, and privacy, consent and data residency are deliberately out of scope for now. Students' audio goes to S3 and Amazon Transcribe, and transcripts with behaviour events go to Bedrock, all in one AWS account in us-east-1 with the account's current Bedrock data-retention setting (`aws_review`). Video is processed on the local machine. Anyone who finds students' voices sent to AWS without safeguards should know this was a choice, not an oversight.

## Consequences

- Moving beyond the proof of concept, or into commercial use, needs two pieces of work:
  - Data protection: region, Bedrock retention mode `none`, consent, retention and deletion, and a data protection impact assessment.
  - A licence review of every model and dataset. The current pipeline uses only permissive or GPL components: MediaPipe, Silero VAD, Praat via parselmouth, PriMock57 (CC BY 4.0) and AnnoMI (public domain).
- The pilot records real students, which normally needs their informed consent and research-ethics approval whatever this decision says.
- Behaviour-only scoring (ADR-0002) and student-only reports (ADR-0001) do not depend on this decision.
