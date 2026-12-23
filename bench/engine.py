import asyncio
import time
from collections.abc import AsyncIterator

import httpx

from .domain import Case, Dataset, Job, Model
from .evaluation import evaluate
from .providers import generate


async def single(
    client: httpx.AsyncClient, m: Model, c: Case, url: str, job: Job
) -> dict:
    start = time.perf_counter()
    attempts_ms: list[float] = []
    for attempt in range(job.retries + 1):
        sent = time.perf_counter()
        try:
            async with asyncio.timeout(job.timeout):
                answer = await generate(client, m, c.prompt, url)
        except (
            httpx.HTTPError,
            TimeoutError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            RecursionError,
        ) as exc:
            attempts_ms.append((time.perf_counter() - sent) * 1000)
            status = (
                exc.response.status_code
                if isinstance(exc, httpx.HTTPStatusError)
                else None
            )
            transient = (
                isinstance(exc, (TimeoutError, httpx.TransportError))
                or status == 429
                or (status and status >= 500)
            )
            if transient and attempt < job.retries:
                await asyncio.sleep(0.2 * 2**attempt)
                continue
            error = "InvalidProviderResponse"
            if status:
                error = f"HTTP {status}"
            elif isinstance(exc, (httpx.HTTPError, TimeoutError)):
                error = type(exc).__name__
            result = dict(
                error=error,
                passed=False,
                provider_ms=None,
                evaluation_ms=None,
                evaluation_error=None,
            )
            break
        attempts_ms.append((time.perf_counter() - sent) * 1000)
        cost = None
        if (
            answer.input_tokens is not None
            and answer.output_tokens is not None
            and m.input_usd_per_million is not None
            and m.output_usd_per_million is not None
        ):
            cost = (
                answer.input_tokens * m.input_usd_per_million
                + answer.output_tokens * m.output_usd_per_million
            ) / 1e6
        grading = time.perf_counter()
        evaluation_error = None
        try:
            passed = evaluate(c, answer.text)
        except Exception as exc:
            # Preserve the valid completion even if grading failed.
            passed = None
            evaluation_error = type(exc).__name__
        result = dict(
            **answer.model_dump(),
            passed=passed,
            estimated_usd=cost,
            error=None,
            provider_ms=attempts_ms[-1],
            evaluation_ms=(time.perf_counter() - grading) * 1000,
            evaluation_error=evaluation_error,
        )
        break
    return dict(
        **result,
        attempts=len(attempts_ms),
        attempts_ms=attempts_ms,
        latency_ms=(time.perf_counter() - start) * 1000,
    )


async def run(job: Job, data: Dataset, urls: list[str]) -> AsyncIterator[dict]:
    semaphore = asyncio.Semaphore(job.concurrency)
    async with httpx.AsyncClient(timeout=None, trust_env=False) as client:

        async def execute(i: int, j: int) -> dict:
            async with semaphore:
                return dict(
                    case=i,
                    model=j,
                    **await single(client, job.models[j], data.cases[i], urls[j], job),
                )

        tasks = [
            asyncio.create_task(execute(i, j))
            for i in range(len(data.cases))
            for j in range(len(job.models))
        ]
        try:
            for future in asyncio.as_completed(tasks):
                yield await future
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
