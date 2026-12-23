import asyncio

import httpx

from bench.domain import Case, Model
from bench.evaluation import evaluate
from bench.providers import generate


def test_mock():
    async def run():
        async with httpx.AsyncClient() as c:
            a = await generate(
                c, Model(provider="mock", model="extract"), "ตอบ: ไทย", "local"
            )
            assert a.text == "ไทย" and a.input_tokens is None

    asyncio.run(run())


def test_metrics():
    case = Case(prompt="x", expected="Ab")
    assert not evaluate(case, "ab")
    assert evaluate(case.model_copy(update={"metric": "contains"}), "abc")
    schema = Case(prompt="x", metric="schema", expected='{"type":"integer"}')
    assert (
        evaluate(schema, "1")
        and not evaluate(schema, "1.2")
        and not evaluate(schema, "bad")
    )
