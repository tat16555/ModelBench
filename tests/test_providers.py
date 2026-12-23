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
            assert r["provider_ms"] == r["attempts_ms"][1]
            assert r["latency_ms"] - sum(r["attempts_ms"]) >= 180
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


def completion(payload, provider="openai", stream=False):
    async def check():
        m = Model(provider=provider, model="fixture", stream=stream)

        def handle(request):
            return (
                httpx.Response(200, text=payload)
                if isinstance(payload, str)
                else httpx.Response(200, json=payload)
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            return await single(
                client,
                m,
                Case(prompt="x", expected="ok"),
                "https://example.invalid",
                Job(models=[m], revision="test"),
            )

    return asyncio.run(check())


@pytest.mark.parametrize(
    "payload",
    [
        {"choices": [{"message": {}}]},
        {"choices": []},
        {"choices": [{"message": {"content": " "}}]},
        {"choices": [{"message": {"content": False}}]},
        {"choices": [{"message": {"content": "ok"}}], "usage": {"prompt_tokens": True}},
        {"error": {"message": "private"}},
        "invalid",
    ],
)
def test_invalid_response(payload):
    r = completion(payload)
    assert r["error"] == "InvalidProviderResponse" and r["attempts"] == 1
    assert r["provider_ms"] is None and "private" not in str(r)


def test_truncated():
    assert completion({"done": False, "message": {"content": "ok"}}, "ollama")["error"]
    assert completion('data: {"choices":[{"delta":{"content":"ok"}}]}', stream=True)[
        "error"
    ]


def test_grading_failure(monkeypatch):
    def fail(*args):
        raise ValueError("sensitive")

    monkeypatch.setattr("bench.engine.evaluate", fail)
    r = completion({"choices": [{"message": {"content": "ok"}}]})
    assert r["error"] is None and r["passed"] is None
    assert (
        r["evaluation_error"] == "ValueError"
        and r["text"] == "ok"
        and "sensitive" not in str(r)
    )


def test_echoed_key_not_recorded(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-canary")
    r = completion(
        {
            "choices": [{"message": {"content": "ok"}}],
            "metadata": {"token": "synthetic-canary"},
        }
    )
    assert r["error"] == "InvalidProviderResponse" and "synthetic-canary" not in str(r)


def test_nonfinite_metadata():
    r = completion('{"choices":[{"message":{"content":"ok"}}],"metadata":1e999}')
    assert r["error"] == "InvalidProviderResponse"
