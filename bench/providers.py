import asyncio
import json
import os
import time

import httpx

from .domain import Answer, Model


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
                yield json.loads(await response.aread())
                return
            async for line in response.aiter_lines():
                if not ollama:
                    if not line.startswith("data:"):
                        continue
                    line = line[5:].strip()
                    if line == "[DONE]":
                        break
                if line:
                    yield json.loads(line)

        async for item in frames():
            raw.append(item)
            if ollama:
                done = item.get("done", False)
                part = item["message"]["content"]
                usage = item
            else:
                usage = item.get("usage") or usage
                if not item["choices"]:
                    continue
                choice = item["choices"][0]
                done = done or choice.get("finish_reason") is not None
                part = choice["delta" if m.stream else "message"].get("content") or ""
            if part and m.stream and first is None:
                first = (time.perf_counter() - start) * 1000
            pieces.append(part)
    if not pieces or (m.stream and not done):
        raise ValueError("Incomplete response")
    return Answer(
        text="".join(pieces),
        raw=raw,
        ttft_ms=first,
        input_tokens=usage.get("prompt_eval_count" if ollama else "prompt_tokens"),
        output_tokens=usage.get("eval_count" if ollama else "completion_tokens"),
    )
