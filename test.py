"""Check that your Anthropic (Claude) API key works.   Run:  python test.py            (uses the default prompt)
       python test.py "Explain SQL joins in two sentences"

The key is read from the ANTHROPIC_API_KEY environment variable or from the .env file next to this script. Do not paste the key into this file:
it is tracked by git. Uses only the standard library."""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

URL = "https://api.anthropic.com/v1/messages"
MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")


def load_env() -> dict:
    values = {}
    env = Path(__file__).with_name(".env")
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                values[k.strip()] = v.split(" #")[0].strip().strip("\"'")
    return values


DEFAULT_PROMPT = "Explain what a SQL JOIN is in two sentences."


def main() -> int:
    prompt = " ".join(sys.argv[1:]).strip() or DEFAULT_PROMPT
    env = load_env()
    key = (os.environ.get("ANTHROPIC_API_KEY") or env.get("ANTHROPIC_API_KEY", "")).strip()
    model = os.environ.get("ANTHROPIC_MODEL") or env.get("ANTHROPIC_MODEL") or MODEL
    if not key:
        print("No key found. Set ANTHROPIC_API_KEY in the environment or in .env.")
        return 1
    print(f"Prompt: {prompt}")
    print(f"Key found ({key[:7]}...{key[-4:]}), model {model}")

    body = json.dumps({"model": model, "max_tokens": 1024, "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(URL, data=body, method="POST",
                                 headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        message = json.loads(e.read() or b"{}").get("error", {}).get("message", "")
        hint = {401: "the key is wrong or revoked", 402: "no credit on the account", 403: "the key is not allowed to use this model",
                404: "the model name is wrong or retired", 429: "rate limited, try again shortly"}.get(e.code, "")
        print(f"FAIL: HTTP {e.code} {hint}\n{message}")
        return 1
    except urllib.error.URLError as e:
        print(f"FAIL: could not reach the API ({e.reason})")
        return 1

    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text").strip()
    usage = data.get("usage", {})
    print(f"\nResponse:\n{text}\n\nOK ({usage.get('input_tokens', 0)} in, {usage.get('output_tokens', 0)} out tokens)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
