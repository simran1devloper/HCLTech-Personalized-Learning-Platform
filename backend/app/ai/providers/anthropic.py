"""Anthropic (Claude) adapter: the native Messages API (https://docs.anthropic.com/en/api/messages).

The key is read from ``ANTHROPIC_API_KEY`` (settings / .env) and is never logged or returned to clients. The Messages API has no JSON mode, so a
structured call adds an instruction to answer with JSON only; the reply is parsed and validated against the schema like every other provider's."""
from __future__ import annotations

import json
from typing import AsyncIterator

import httpx

from app.ai.providers.base import BaseHTTPProvider, classify_http_error
from app.ai.types import GenerationParams, ModelCapabilities, StreamEnd, TokenUsage
from app.core.exceptions import ProviderError

DEFAULT_BASE_URL = "https://api.anthropic.com/v1"
API_VERSION = "2023-06-01"
JSON_ONLY = "Reply with a single valid JSON value and nothing else: no prose, no markdown fences."


def _error(r: httpx.Response):
    """The shared classification, with Anthropic's own explanation for a rejected request (it never contains the key)."""
    err = classify_http_error(r.status_code, headers=r.headers)
    try:
        detail = (r.json().get("error") or {}).get("message")
    except ValueError:
        detail = None
    if detail and r.status_code not in (401, 402, 403, 429) and r.status_code < 500:
        err.args = (f"{err.args[0]}: {detail[:200]}",)
    return err


class AnthropicProvider(BaseHTTPProvider):
    name = "anthropic"

    def __init__(self, model: str, api_key: str, base_url: str = DEFAULT_BASE_URL, capabilities: ModelCapabilities | None = None, client=None):
        super().__init__(model, base_url, api_key,
                         capabilities or ModelCapabilities(structured_output=True, local=False, relative_cost=0.6, relative_latency=0.7, quality_tier=3), client)

    def _headers(self) -> dict:
        return {"x-api-key": self.api_key, "anthropic-version": API_VERSION, "content-type": "application/json"}

    def _body(self, prompt: str, p: GenerationParams, json_mode: bool, stream: bool = False) -> dict:
        system = "\n\n".join(x for x in (p.system, JSON_ONLY if json_mode else "") if x)
        body = {"model": self.model, "max_tokens": p.max_output_tokens, "stream": stream,   # no temperature: current Claude models reject it
                "messages": [{"role": r if r in ("user", "assistant") else "user", "content": c} for r, c in p.history] + [{"role": "user", "content": prompt}]}
        if system:
            body["system"] = system
        return body

    async def _call(self, prompt, params, json_mode):
        r = await self._client.post(f"{self.base_url}/messages", headers=self._headers(), json=self._body(prompt, params, json_mode), timeout=params.timeout_s)
        if r.status_code >= 400:
            raise _error(r)
        d = r.json()
        text = "".join(b.get("text", "") for b in d.get("content") or [] if b.get("type") == "text")
        u = d.get("usage") or {}
        finish = {"end_turn": "stop", "max_tokens": "length"}.get(d.get("stop_reason"), d.get("stop_reason"))
        return text, TokenUsage(u.get("input_tokens", 0), u.get("output_tokens", 0)), finish

    async def _stream(self, prompt, params) -> AsyncIterator[str]:
        async with self._client.stream("POST", f"{self.base_url}/messages", headers=self._headers(),
                                       json=self._body(prompt, params, params.json_mode, True), timeout=params.timeout_s) as r:
            if r.status_code >= 400:
                await r.aread()
                raise _error(r)
            tokens_in = tokens_out = 0
            finish = None
            async for line in r.aiter_lines():
                if not line.startswith("data:"):
                    continue
                try:
                    event = json.loads(line[5:].strip())
                except json.JSONDecodeError:
                    continue
                kind = event.get("type")
                if kind == "error":
                    raise ProviderError(f"{self.name} reported an error while streaming")
                if kind == "message_start":
                    tokens_in = (event.get("message", {}).get("usage") or {}).get("input_tokens", 0)
                elif kind == "content_block_delta":
                    if text := (event.get("delta") or {}).get("text"):
                        yield text
                elif kind == "message_delta":
                    tokens_out = (event.get("usage") or {}).get("output_tokens", tokens_out)
                    reason = (event.get("delta") or {}).get("stop_reason")
                    finish = {"end_turn": "stop", "max_tokens": "length"}.get(reason, reason) or finish
                elif kind == "message_stop" and params.on_stream_end:
                    params.on_stream_end(StreamEnd(self.name, self.model, finish, tokens_in, tokens_out))

    async def health_check(self) -> bool:
        try:
            r = await self._client.get(f"{self.base_url}/models", headers=self._headers(), timeout=5)
            return r.status_code < 400
        except httpx.HTTPError:
            return False
