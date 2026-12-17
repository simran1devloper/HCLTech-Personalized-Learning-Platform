"""Anthropic adapter: request shape, parsing, streaming and the factory, with a fake transport (no key, no network)."""
from __future__ import annotations

import json

import httpx
import pytest

from app.ai.factory import build_router
from app.ai.providers.anthropic import AnthropicProvider
from app.ai.types import GenerationParams
from app.core.config import AppSettings
from app.core.exceptions import ProviderAccountError

SSE = "\n".join(f"data: {json.dumps(e)}" for e in [
    {"type": "message_start", "message": {"usage": {"input_tokens": 7}}},
    {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Hel"}},
    {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "lo"}},
    {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 2}},
    {"type": "message_stop"}]) + "\n"


def provider(handler):
    return AnthropicProvider("claude-sonnet-5-5", "sk-ant-test", client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


@pytest.mark.asyncio
async def test_a_call_uses_the_messages_api_and_reads_text_and_usage():
    seen = {}
    def handler(req):
        seen.update(headers=req.headers, url=str(req.url), body=json.loads(req.content))
        return httpx.Response(200, json={"content": [{"type": "text", "text": "hi"}], "stop_reason": "max_tokens", "usage": {"input_tokens": 3, "output_tokens": 4}})
    r = await provider(handler).generate("Hello", GenerationParams(system="Be brief", max_output_tokens=50))
    assert seen["url"] == "https://api.anthropic.com/v1/messages" and seen["headers"]["x-api-key"] == "sk-ant-test" and seen["headers"]["anthropic-version"]
    assert seen["body"]["system"] == "Be brief" and seen["body"]["max_tokens"] == 50 and seen["body"]["messages"] == [{"role": "user", "content": "Hello"}]
    assert (r.text, r.finish_reason, r.usage.prompt_tokens, r.usage.completion_tokens) == ("hi", "length", 3, 4)


@pytest.mark.asyncio
async def test_a_structured_call_asks_for_json_only():
    seen = {}
    def handler(req):
        seen.update(json.loads(req.content)); return httpx.Response(200, json={"content": [{"type": "text", "text": '{"a": 1}'}], "usage": {}})
    from pydantic import BaseModel
    class S(BaseModel):
        a: int
    obj, _ = await provider(handler).generate_structured("Give a", S)
    assert obj.a == 1 and "valid JSON" in seen["system"]


@pytest.mark.asyncio
async def test_streaming_yields_text_and_reports_usage():
    ended = []
    p = provider(lambda req: httpx.Response(200, text=SSE))
    out = [t async for t in p.generate_stream("Hi", GenerationParams(on_stream_end=ended.append))]
    assert "".join(out) == "Hello" and (ended[0].prompt_tokens, ended[0].completion_tokens, ended[0].finish_reason) == (7, 2, "stop")


@pytest.mark.asyncio
async def test_a_bad_key_is_an_account_error():
    with pytest.raises(ProviderAccountError):
        await provider(lambda req: httpx.Response(401, json={})).generate("Hi")


def test_the_factory_builds_it_only_when_a_key_is_set():
    off = AppSettings(_env_file=None, LLM_PROVIDERS="anthropic,gemini", GEMINI_API_KEY="g")
    assert [p.name for p in build_router(off).providers] == ["gemini"]
    on = AppSettings(_env_file=None, LLM_PROVIDERS="anthropic", ANTHROPIC_API_KEY=" sk-ant-x ")
    p = build_router(on).providers[0]
    assert p.name == "anthropic" and p.api_key == "sk-ant-x" and p.model == "claude-sonnet-5-5"
