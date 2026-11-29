# Development

- Use `caveman-commit` skill for creating commit.
- Use `implement` skill when implementing something (`.agents/skills/implement/SKILL.md`; it is user-invoked and may be absent from the Skill tool's list, so read the file then).

## Structure

Four independent projects (root, `server/`, `agent/`, `web/`) and no root workspace. `README.md` has the setup and a shorter layout.

- `src/trainr/`: the root package, the scoring pipeline and the `trainr` CLI (`cli.py`).
  - Measure: `session` (Session folder), `audio` (VAD, speech-to-text, Praat), `video` (MediaPipe), `timeline` (numbered utterances `U###` and events `E###`).
  - Score: `rules` (checks computed in code), `judge` (LLM answers checks), `verify` (code checks the answers), `score` (Levels and Grade from `rubric.yaml`), `report` (JSON and HTML).
  - Around it: `ingest` (recording-kit capture to Session folder), `synth` (synthetic Sessions), `evaluate` (accuracy vs labels), `agreement` (vs human raters).
- `server/trainr_server/`: the web app backend.
  - `api.py` (FastAPI), `worker.py` (grading loop), `db.py` (tables), `config.py` (env), `cases.py` (Case loading, `public()`), `record.py` with `record_rubric.yaml` (Record grader).
  - `replay.py` (Patient state rebuilt from stored turns), `drills.py`, `debrief.py`, `asked.py` (was a topic asked), `observed.py` (what the photo figure showed).
  - `casegen/`: the case generator, a LangGraph pipeline (`graph.py`) with its own routes (`api.py`) and worker (`worker.py`). Spec: `docs/case-generator.md`.
- `agent/trainr_agent/`: the live Patient. `main.py` is the LiveKit agent and `controller.py` the state machine over a Case's facts; `avatar`, `fillers`, `pregen`, `tics`, `timing` and `voice` handle the photo figure, filler sounds, pre-made replies, reply cleanup, turn timing and voice tags.
- `web/`: Next.js.
  - `src/app/`: `page.tsx` (dashboard), `sessions/[id]/page.tsx` (one Session), `cases/` (the "Generate a patient" tab), `globals.css` (theme variables).
  - `src/components/`: `session-view.tsx` picks the screen from the Session status; `ui/` is shadcn.
  - `src/lib/`: `api.ts` (API client and types), `case-jobs.ts`, `uploader.ts` (recording slices), `avatar/` (photo figure). `public/avatar/<case>/` holds the figure's frames.
- `scenarios/`: `cases/*.yaml` (Cases; the playable ones have `facts`), `cases/fillers/<case>/` (recorded filler clips), `scripts/` (scripted role-plays), `faces/` (portraits).
- `kit/` (the LiveKit recording kit that `interview-room.tsx` was ported from), `scripts/` (dev tools and public-data checks), `tests/` (root unit tests; `server/tests/` and `agent/tests/` sit beside their code), `docs/` (`design.md`, `results.md`, `rubric.md`, `case-generator.md`, `adr/`, `research/`, `evidence/`).
- `compose.yaml` runs `db`, `api`, `worker`, `casegen`, `agent` and `web`; `compose.ec2.yaml` and `Caddyfile` add HTTPS on EC2.
- `.agents/skills/` holds the skills; `.claude/skills` and `.windsurf/skills` are symlinks to it.
- Gitignored: `data/` (Sessions and eval outputs; `data/app/` is the compose volume with `raw/`, `sessions/` and published generated Cases in `cases/`), `models/` (MediaPipe model, auto-downloaded) and `out/` (generated audio and outputs).

## Checks

No CI and no Python linter or type checker configured (only `eslint` and `tsc` in `web/`). Run the tests of each project you touched, from its own directory:

- Root: `uv run pytest`
- `server/`: `cd server && uv run pytest`
- `agent/`: `cd agent && uv run pytest`
- `web/`: `cd web && npm run lint && npx tsc --noEmit && npm test && npm run build`; one test file: `npm test -- src/lib/uploader.test.mjs`
- The test suites need no credentials or services (`server/` tests use SQLite, compose runs Postgres). Anything that calls Bedrock, Transcribe, Polly, ElevenLabs, Jev or LiveKit costs money: `trainr score|eval|synth` (about $0.2–0.5 per 15-minute Interview), generating a Case (about $1 each) and most of `scripts/` (each docstring says what it calls). Run them only when the task needs it.
- Nothing loads `.env` outside docker compose: run scripts as `set -a; . ./.env; set +a; <venv>/bin/python scripts/<x>.py`.

## Environment

- Python is pinned to 3.12 and each Python project has its own `.venv` and `uv.lock`: use `uv run` or that project's `.venv/bin/python`, never the system `python3`. A script's docstring says which venv runs it; `uv sync --group kit` adds Playwright and LiveKit for `kit/` and `scripts/app_selftest.py`.
- `trainr` shells out to `ffmpeg` and `ffprobe` (not Python dependencies; the Docker image installs them): both must be on PATH.
- After changing dependencies in the root `pyproject.toml`, also run `uv lock` in `server/`: it locks `trainr` as an editable path dependency and `server/Dockerfile` installs with `--frozen`.
- `web/`: read `web/AGENTS.md` (the Next.js 16 docs are in `web/node_modules/next/dist/docs/`) and `web/DESIGN.md` before changing UI. DESIGN.md tags its rules "User confirmed" or "Agent inferred"; do not override a confirmed one.
- `web/`: on a fresh checkout `npx tsc --noEmit` fails ("Cannot find name 'PageProps'") until `npx next typegen` has run. `npm test` is plain `node --test` over `*.test.mjs` that import `.ts` files directly (Node type stripping), so the modules they test cannot use `@/` imports or enums.

## Gotchas

- `scenarios/` is copied into the `api`, `worker`, `casegen` and `agent` images, not mounted: after editing a Case run `docker compose up -d --build`. Published generated Cases are read from the mounted `data/app/cases/` instead.
- `docker compose up` also starts `casegen`, whose first start streams a ~2 GB StatPearls tarball into `data/app/sources/`.
- The server loads `agent/trainr_agent/controller.py` (in `replay.py`, `debrief.py` and `casegen/profiles.py`), and `server/Dockerfile` copies only that file and `__init__.py` from the agent. Keep the controller stdlib-only with a pure `step`; changing it changes how stored Interviews replay.
- After changing a Jev question's wording, threshold or model (in `controller.py`), run `scripts/check_jev.py` (real Jev calls, checks `agent/tests/jev_turns.yaml`): the unit tests only check that its label names exist.
- No migrations: `db.init()` only creates missing tables. A new column also goes in `ADDED` in `server/trainr_server/db.py`.
- `trainr score` reuses `<session>/out/track.npz` while it is newer than the video: after changing the tracking in `video.py`, delete it. The judge cache re-keys itself on timeline, Case, prompt and rubric; `--rejudge` forces a fresh judge.
- After editing `src/trainr/rubric.yaml`, regenerate the rater guide: `uv run trainr rubric-doc > docs/rubric.md`.

## Product rules

Decisions and their reasons are in `docs/adr/`; code and tests enforce several.

- Behaviour, never emotion: describe what the Student said or did, never their feelings, intentions, interest or attention (ADR-0002; `verify.emotion_claims` rejects such wording). This covers UI copy. No "pass" or "fail": feedback is formative and goes only to the Student (ADR-0001). `.out-of-scope/` holds rejected ideas (emotion recognition, micro-expressions, behaviour synchrony).
- The judge model only answers yes/no Checks with quotes that code verifies; fixed rules compute Levels and Grades, and no model watches the video (ADR-0004, ADR-0005).
- Nothing that hints at hidden facts reaches the Student before the Record is submitted: `cases.public()` whitelists Case fields (never `title`, facts or cues; `server/tests/test_api.py` fails on "title" or "suicid") and `api._shown` withholds the Interview result. A Case that reuses a patient needs a `card_label` that describes manner only.
- Drills are practice and never graded (ADR-0010).
- No login by design: a Session's unguessable id is its access and the API never lists Sessions (ADR-0009); `/api/case-jobs` has none either and is bounded by a daily cap and one job at a time. Privacy and consent are deferred on purpose (ADR-0003).
- The case generator makes only first depressive episodes (F32.0–F32.2), because `controller.py` and `record.py` are F32-only, and cites only allow-listed non-commercial sources (ADR-0011): never add NICE, DSM-5-TR, the ICD-10 Blue Book or Cochrane.
- Write prose and UI copy in the terms of `GLOSSARY.md` and avoid the words it lists under _Avoid_ (Student, not user or doctor; Case, not scenario).
