"""Readers turn a prompt into a structured draft: Claude through the Messages API with a forced tool, or any
OpenAI-compatible endpoint (OpenAI, Azure OpenAI, vLLM) with a strict JSON schema. Plain HTTP over httpx, so tests
replace the transport and no test needs a key or a network."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, replace
from typing import Protocol

import httpx
from pydantic import BaseModel, ValidationError

from ..domain import Clause, CriteriaDraft

SCHEMAS: dict[str, type[BaseModel]] = {"criteria": CriteriaDraft}
TOOLS = {"criteria": "submit_criteria"}

SYSTEM = """You turn one change in a payment scheme rulebook into acceptance criteria.
Use only the clauses given. For every rule the clause states, return one criterion with:
- element_id: the catalogue id of the element (message type, a colon, then the path);
- rule: mandatory, max_length, code_add, code_remove, max_amount or not_allowed;
- value: the new length, amount or code (null for mandatory and not_allowed);
- conditional: true only if the clause applies the rule under a condition;
- clause_id and quote: the clause you used and its sentence, copied exactly.
If the clauses do not state the change, return an empty list. Do not use clauses from other versions or messages."""


@dataclass(frozen=True)
class Prompt:
    task: str
    system: str
    user: str
    attempt: int = 0
    previous_error: str | None = None


@dataclass(frozen=True)
class Reply:
    text: str
    tokens_in: int
    tokens_out: int
    seconds: float


class Reader(Protocol):
    def read(self, prompt: Prompt) -> Reply: ...


def _note(p: Prompt) -> str:
    if p.attempt == 0 or not p.previous_error:
        return ""
    return "\n\nYour previous reply did not match the schema:\n" + p.previous_error[:600] + "\nReply again through the tool."


@dataclass
class AnthropicReader:
    api_key: str
    model: str
    max_tokens: int = 1200
    client: httpx.Client | None = None
    url: str = "https://api.anthropic.com/v1/messages"

    def read(self, prompt: Prompt) -> Reply:
        client = self.client or httpx.Client(timeout=60)
        tool = TOOLS[prompt.task]
        body = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": [{"type": "text", "text": prompt.system, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": prompt.user + _note(prompt)}],
            "tools": [{"name": tool, "description": f"Submit the {prompt.task}.", "input_schema": SCHEMAS[prompt.task].model_json_schema()}],
            "tool_choice": {"type": "tool", "name": tool},
        }
        start = time.monotonic()
        r = client.post(self.url, json=body, headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01"})
        r.raise_for_status()
        data = r.json()
        blocks = [b for b in data.get("content", []) if b.get("type") == "tool_use"]
        usage = data.get("usage", {})
        return Reply(json.dumps(blocks[0]["input"]) if blocks else "", int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0)), time.monotonic() - start)


@dataclass
class OpenAICompatibleReader:
    api_key: str
    model: str
    base_url: str = "https://api.openai.com/v1"
    client: httpx.Client | None = None

    def read(self, prompt: Prompt) -> Reply:
        client = self.client or httpx.Client(timeout=60)
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": prompt.system}, {"role": "user", "content": prompt.user + _note(prompt)}],
            "response_format": {"type": "json_schema", "json_schema": {"name": prompt.task, "schema": SCHEMAS[prompt.task].model_json_schema()}},
        }
        start = time.monotonic()
        r = client.post(self.base_url.rstrip("/") + "/chat/completions", json=body, headers={"Authorization": f"Bearer {self.api_key}"})
        r.raise_for_status()
        data = r.json()
        usage = data.get("usage", {})
        return Reply(
            data["choices"][0]["message"].get("content") or "",
            int(usage.get("prompt_tokens", 0)),
            int(usage.get("completion_tokens", 0)),
            time.monotonic() - start,
        )


@dataclass(frozen=True)
class DraftContext:
    item_id: str
    title: str
    lang: str
    version: str
    retrieved: list[Clause]


class Drafter(Protocol):
    def draft(self, ctx: DraftContext) -> CriteriaDraft | None: ...


def render_prompt(ctx: DraftContext) -> Prompt:
    clauses = "\n".join(f"[{c.id}] (version {c.version}) {c.text}" for c in ctx.retrieved)
    user = f"Change: {ctx.title}\nRelease version: {ctx.version}\nLanguage: {ctx.lang}\n\nClauses:\n{clauses}"
    return Prompt("criteria", SYSTEM, user)


@dataclass
class LLMDrafter:
    """A real model behind the same interface the simulation uses. One repair with the validation error, then None."""

    reader: Reader
    max_repairs: int = 1
    tokens_in: int = 0
    tokens_out: int = 0

    def draft(self, ctx: DraftContext) -> CriteriaDraft | None:
        prompt = render_prompt(ctx)
        err: str | None = None
        for attempt in range(self.max_repairs + 1):
            reply = self.reader.read(replace(prompt, attempt=attempt, previous_error=err) if attempt else prompt)
            self.tokens_in += reply.tokens_in
            self.tokens_out += reply.tokens_out
            try:
                return CriteriaDraft.model_validate_json(reply.text)
            except ValidationError as e:
                err = str(e)[:600]
        return None
