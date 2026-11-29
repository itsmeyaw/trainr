"""Bedrock models through langchain-aws, with every call priced and counted against one generation's budget."""

from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

from pydantic import BaseModel

SONNET = os.environ.get("CASEGEN_MODEL", "us.anthropic.claude-sonnet-5-5")  # classifies, picks, checks, judges
# Writes and rewrites the case. A different model from the checker, so the checks are not the writer marking itself;
# Opus also passed every check on its first draft where Sonnet needed rewrites (docs/case-generator.md).
WRITER = os.environ.get("CASEGEN_WRITER_MODEL", "us.anthropic.claude-opus-5-5")
HAIKU = "us.anthropic.claude-haiku-5-5"  # the live patient's model (agent PATIENT_MODEL), for the test interview only
PATIENT_MODEL = os.environ.get("PATIENT_MODEL", HAIKU)
REGION = "us-east-1"

# USD per million tokens: input, output, 5-minute cache write, cache read. AWS price list for us-east-1, regional
# ("Standard") endpoint, published 2026-11-23; the us. inference profiles bill at the regional rate.
PRICES = {
    "us.anthropic.claude-sonnet-5-5": (2.20, 11.00, 2.75, 0.11),
    "us.anthropic.claude-opus-5-5": (4.40, 22.00, 5.50, 0.22),
    "us.anthropic.claude-haiku-5-5": (0.11, 0.55, 0.1375, 0.011),
}

T = TypeVar("T", bound=BaseModel)
log = logging.getLogger("trainr.casegen")


STOP_AT = 8.0  # USD per generation, under the 10 USD ceiling: the call that crosses it is the last one
TIME_LIMIT = 15 * 60  # seconds per generation


class BudgetExceeded(RuntimeError):
    """Over the money or time limit: the job fails and is not retried."""


def cost(model: str, usage: dict) -> float:
    """USD for one call from langchain's usage_metadata. Its input_tokens include cache reads and writes."""
    p_in, p_out, p_write, p_read = PRICES[model]
    d = usage.get("input_token_details") or {}
    read = d.get("cache_read") or 0
    write = (d.get("cache_creation") or 0) + (d.get("ephemeral_5m_input_tokens") or 0) + (d.get("ephemeral_1h_input_tokens") or 0)
    fresh = max(0, (usage.get("input_tokens") or 0) - read - write)
    return (fresh * p_in + (usage.get("output_tokens") or 0) * p_out + write * p_write + read * p_read) / 1e6


@dataclass
class Budget:
    """Spend so far. `stop_at` is the hard limit: the call that crosses it is the last one. `deadline` (unix time)
    stops a job that runs too long. `on_charge` saves the spend after every call, so a crash cannot lose it."""
    stop_at: float
    spent: float = 0.0
    calls: list[dict] = field(default_factory=list)
    deadline: float | None = None
    on_charge: Callable[[Budget], None] | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def charge(self, step: str, model: str, usage: dict) -> None:
        c = cost(model, usage)
        with self._lock:
            self.spent += c
            d = usage.get("input_token_details") or {}
            self.calls.append({"step": step, "model": model, "usd": round(c, 5),
                               "input": usage.get("input_tokens", 0), "output": usage.get("output_tokens", 0),
                               "cache_read": d.get("cache_read") or 0,
                               "cache_write": (d.get("cache_creation") or 0) + (d.get("ephemeral_5m_input_tokens") or 0)})
        if self.on_charge:
            self.on_charge(self)

    def check(self) -> None:
        if self.spent >= self.stop_at:
            raise BudgetExceeded(f"spent {self.spent:.2f} USD, limit {self.stop_at:.2f} USD")
        if self.deadline and time.time() > self.deadline:
            raise BudgetExceeded("the job ran longer than its time limit")


class Bedrock:
    """The two kinds of call the pipeline makes. Tests pass an object with the same methods."""

    def __init__(self, budget: Budget):
        from botocore.config import Config

        self.budget = budget
        self.cfg = Config(retries={"max_attempts": 8, "mode": "adaptive"}, read_timeout=600)

    def _llm(self, model: str, max_tokens: int):
        from langchain_aws import ChatBedrockConverse

        return ChatBedrockConverse(model=model, region_name=REGION, max_tokens=max_tokens, config=self.cfg)

    def structured(self, step: str, model: str, system: list, prompt: str, schema: type[T], max_tokens: int) -> T:
        from langchain_core.messages import HumanMessage, SystemMessage

        self.budget.check()
        t0 = time.time()
        log.info("%s: calling %s", step, model)
        r: Any = self._llm(model, max_tokens).with_structured_output(schema, method="json_schema", include_raw=True).invoke(
            [SystemMessage(content=system), HumanMessage(content=prompt)])
        self.budget.charge(step, model, r["raw"].usage_metadata or {})
        log.info("%s: %.0f s, %s USD so far", step, time.time() - t0, round(self.budget.spent, 3))
        if r["parsing_error"] is not None or r["parsed"] is None:
            raise RuntimeError(f"{step}: the model's answer did not fit the schema: {r['parsing_error']}")
        return r["parsed"]

    def reply(self, step: str, model: str, system: str, turns: list[tuple[str, str]], max_tokens: int = 2000) -> str:
        """A plain-text reply to a conversation of (role, text) turns, role 'user' or 'assistant'. Thinking counts
        against `max_tokens` (it cannot be turned off on Haiku 5.5), so the limit leaves room for it."""
        from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

        self.budget.check()
        msgs = [SystemMessage(content=system)] + [HumanMessage(content=t) if r == "user" else AIMessage(content=t)
                                                  for r, t in turns]
        m = self._llm(model, max_tokens).invoke(msgs)
        self.budget.charge(step, model, m.usage_metadata or {})
        return m.text if isinstance(m.text, str) else str(m.content)
