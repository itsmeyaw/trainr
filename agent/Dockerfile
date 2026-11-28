# The live patient (LiveKit agent). Build from the repo root: docker build -f agent/Dockerfile .
FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1
WORKDIR /app/agent
COPY agent/pyproject.toml agent/uv.lock ./
RUN uv sync --frozen --no-dev
ENV PATH=/app/agent/.venv/bin:$PATH
RUN python -m livekit.agents download-files
COPY agent/trainr_agent ./trainr_agent
COPY scenarios /app/scenarios
CMD ["python", "-m", "livekit.agents", "start", "trainr_agent/main.py", "--log-format", "colored"]
