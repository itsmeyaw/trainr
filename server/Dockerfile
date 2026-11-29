# The API and the grading worker: trainr's full pipeline (ffmpeg, MediaPipe, Praat, Silero) plus FastAPI.
# Build from the repo root: docker build -f server/Dockerfile .
FROM python:3.12-slim-bookworm AS build
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
# praat-parselmouth has no Linux ARM wheel, so ARM builds compile it
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake curl && rm -rf /var/lib/apt/lists/*
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY server/pyproject.toml server/uv.lock ./server/
RUN cd server && uv sync --frozen --no-dev
RUN mkdir -p models && curl -fsSL -o models/face_landmarker.task \
    https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task

FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libgl1 libglib2.0-0 libegl1 libgles2 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=build /app /app
COPY scenarios ./scenarios
COPY server/trainr_server ./server/trainr_server
# the patient's controller, so the server can replay an Interview's turns (trainr_server/replay.py)
COPY agent/trainr_agent/__init__.py agent/trainr_agent/controller.py ./agent/trainr_agent/
ENV PATH=/app/server/.venv/bin:$PATH PYTHONUNBUFFERED=1 DATA_DIR=/data TRAINR_ASR=elevenlabs
WORKDIR /app/server
EXPOSE 8000
CMD ["uvicorn", "trainr_server.api:app", "--host", "0.0.0.0", "--port", "8000"]
