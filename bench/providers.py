import asyncio
import json
import os
import time

import httpx

from .domain import Answer, Model
from .evaluation import reject


class InvalidProviderResponse(ValueError):
    """A text completion was missing, malformed or truncated."""


def endpoint(provider: str) -> str:
    if provider == "mock":
        return "local"
    return os.getenv(
        provider.upper() + "_BASE_URL",
        "http://localhost:11434" if provider == "ollama" else "",
    ).rstrip("/")


async def generate(
    client: httpx.AsyncClient, m: Model, prompt: str, url: str
) -> Answer:
    if m.provider == "mock":
        await asyncio.sleep(0.02 if m.model == "echo" else 0.04)
        text = prompt if m.model == "echo" else prompt.partition(": ")[2].strip()
        return Answer(text=text, raw=[{"answer": text}])
    ollama = m.provider == "ollama"
    headers = {}
    if not ollama and os.getenv("OPENAI_API_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["OPENAI_API_KEY"]
    body = dict(
        model=m.model, messages=[dict(role="user", content=prompt)], stream=m.stream
    )
    if ollama:
        body["options"] = {"temperature": m.temperature}
    else:
        body["temperature"] = m.temperature
    start = time.perf_counter()
    raw = []
    pieces = []
    first = None
    usage = {}
    done = False
    async with client.stream(
        "POST",
        url + ("/api/chat" if ollama else "/chat/completions"),
        json=body,
        headers=headers,
    ) as response:
        response.raise_for_status()

        async def frames():
            if not m.stream:
                yield json.loads(await response.aread(), parse_constant=reject)
                return
            async for line in response.aiter_lines():
                if not ollama:
                    if not line.startswith("data:"):
                        continue
                    line = line[5:].strip()
                    if line == "[DONE]":
                        break
                if line:
                    yield json.loads(line, parse_constant=reject)

        async for item in frames():
            if not isinstance(item, dict) or "error" in item:
                raise InvalidProviderResponse
            raw.append(item)
            if ollama:
                done = item.get("done", False)
                if type(done) is not bool or (not m.stream and not done):
                    raise InvalidProviderResponse
                part = item["message"]["content"]
                usage = item
            else:
                if item.get("usage") is not None:
                    usage = item["usage"]
                    if not isinstance(usage, dict):
                        raise InvalidProviderResponse
                if not isinstance(item.get("choices"), list):
                    raise InvalidProviderResponse
                if not item["choices"]:
                    if m.stream and usage:
                        continue
                    raise InvalidProviderResponse
                choice = item["choices"][0]
                done = done or choice.get("finish_reason") is not None
                message = choice["delta" if m.stream else "message"]
                part = message.get("content") if m.stream else message["content"]
                if m.stream and part is None:
                    part = ""
            if not isinstance(part, str):
                raise InvalidProviderResponse
            if part and m.stream and first is None:
                first = (time.perf_counter() - start) * 1000
            pieces.append(part)
    text = "".join(pieces)
    # Reject echoed credentials before raw frames can reach persistence or exports.
    key = os.getenv("OPENAI_API_KEY") if not ollama else None
    payload = json.dumps(raw, allow_nan=False, ensure_ascii=False)
    if key and (
        key in text
        or key in payload
        or json.dumps(key, ensure_ascii=False)[1:-1] in payload
    ):
        raise InvalidProviderResponse
    if not text.strip() or (m.stream and not done):
        raise InvalidProviderResponse
    return Answer(
        text=text,
        raw=raw,
        ttft_ms=first,
        input_tokens=usage.get("prompt_eval_count" if ollama else "prompt_tokens"),
        output_tokens=usage.get("eval_count" if ollama else "completion_tokens"),
    )
