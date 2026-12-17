"""Verify the LLM configuration end to end:   python scripts/check_llm.py   (run from backend/)

Uses the application's own settings (.env) and router, so a pass means the app reaches its provider the same way. Prints which providers are active, the
reply and the token usage; never prints a key."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ai.factory import build_router  # noqa: E402
from app.ai.types import GenerationParams  # noqa: E402
from app.core.config import AppSettings  # noqa: E402


async def main() -> int:
    s = AppSettings()
    print("LLM_PROVIDERS =", s.LLM_PROVIDERS, "| anthropic key set:", bool(s.ANTHROPIC_API_KEY.strip()), "| openrouter key set:", bool(s.OPENROUTER_API_KEY.strip()))
    try:
        router = build_router(s)
    except RuntimeError as e:
        print("FAIL:", e); return 1
    print("active providers:", [f"{p.name}:{p.model}" for p in router.providers])
    try:
        r = await router.generate("Reply with the single word: ready", GenerationParams(max_output_tokens=20))
    except Exception as e:  # noqa: BLE001
        print("FAIL:", type(e).__name__, e); return 1
    print(f"OK via {r.provider}/{r.model}: {r.text.strip()!r} ({r.usage.prompt_tokens}+{r.usage.completion_tokens} tokens)")
    return 0

sys.exit(asyncio.run(main()))
