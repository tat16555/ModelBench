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
    for attempt in range(job.retries + 1):
        try:
            async with asyncio.timeout(job.timeout):
                answer = await generate(client, m, c.prompt, url)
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
            result = dict(
                **answer.model_dump(),
                passed=evaluate(c, answer.text),
                estimated_usd=cost,
                error=None,
            )
            break
        except Exception as e:
            status = (
                e.response.status_code if isinstance(e, httpx.HTTPStatusError) else None
            )
            result = dict(
                error=f"HTTP {status}" if status else type(e).__name__, passed=False
            )
            transient = (
                isinstance(e, (TimeoutError, httpx.TransportError))
                or status == 429
                or (status and status >= 500)
            )
            if not transient or attempt == job.retries:
                break
            await asyncio.sleep(0.2 * 2**attempt)
    return dict(
        **result, attempts=attempt + 1, latency_ms=(time.perf_counter() - start) * 1000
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
