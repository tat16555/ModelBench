import asyncio

import httpx
import pytest

from bench.domain import Case, Job, Model
from bench.engine import single


@pytest.mark.parametrize("provider", ["ollama", "openai"])
def test_stream_retry(provider):
    responses = iter([503, 200])

    def handle(request: httpx.Request) -> httpx.Response:
        if provider == "ollama":
            body = '{"message":{"content":"ok"},"done":true,"prompt_eval_count":2,"eval_count":1}\n'
        else:
            body = 'data: {"choices":[{"delta":{"content":"ok"},"finish_reason":"stop"}],"usage":{"prompt_tokens":2,"completion_tokens":1}}\n\ndata: [DONE]\n'
        return httpx.Response(next(responses), text=body)

    async def check():
        m = Model(
            provider=provider,
            model="fixture",
            stream=True,
            input_usd_per_million=1,
            output_usd_per_million=2,
        )
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            r = await single(
                client,
                m,
                Case(prompt="x", expected="ok"),
                "https://example.invalid",
                Job(models=[m], revision="test"),
            )
            assert r["attempts"] == 2 and r["passed"]
            assert r["ttft_ms"] >= 0 and r["estimated_usd"] == 4e-6

    asyncio.run(check())


def test_timeout():
    async def slow(request):
        await asyncio.sleep(1)
        return httpx.Response(200)

    async def check():
        m = Model(provider="ollama", model="fixture")
        async with httpx.AsyncClient(transport=httpx.MockTransport(slow)) as client:
            r = await single(
                client,
                m,
                Case(prompt="x", expected="ok"),
                "https://example.invalid",
                Job(models=[m], revision="test", timeout=0.1, retries=0),
            )
            assert r["error"] == "TimeoutError" and not r["passed"]

    asyncio.run(check())
