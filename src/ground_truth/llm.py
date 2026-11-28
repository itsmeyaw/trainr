"""Minimal Bedrock helper for the LLM parts (contradiction check, generator). Same setup as trainr.judge:
AWS credentials with Bedrock access in us-east-1. Imported lazily, so the rest of the module works offline."""

from __future__ import annotations

import json
import random
import re
import time

MODELS = {
    "sonnet": "us.anthropic.claude-sonnet-5-5",
    "opus": "us.anthropic.claude-opus-5-5",
    "haiku": "us.anthropic.claude-haiku-5-5",
}
DEFAULT_MODEL = "sonnet"


def complete(prompt: str, model: str | None = None, system: str | None = None, max_tokens: int = 8000) -> str:
    import boto3

    client = boto3.client("bedrock-runtime", region_name="us-east-1")
    model_id = MODELS.get(model or DEFAULT_MODEL, model or DEFAULT_MODEL)
    kwargs = {"modelId": model_id, "messages": [{"role": "user", "content": [{"text": prompt}]}],
              "inferenceConfig": {"maxTokens": max_tokens}}
    if system:
        kwargs["system"] = [{"text": system}]
    for attempt in range(6):
        try:
            r = client.converse(**kwargs)
            return "".join(c.get("text", "") for c in r["output"]["message"]["content"])
        except client.exceptions.ThrottlingException:
            time.sleep(min(30, 2**attempt) + random.random())
    raise RuntimeError("Bedrock throttled repeatedly")


def extract_json(text: str) -> dict:
    """Parse the first JSON object in `text` (tolerates ```json fences and prose around it)."""
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    raw = m.group(1) if m else text[text.find("{"): text.rfind("}") + 1]
    return json.loads(raw)


def complete_json(prompt: str, model: str | None = None, system: str | None = None) -> dict:
    return extract_json(complete(prompt, model=model, system=system))
