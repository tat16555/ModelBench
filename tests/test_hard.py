import ast
import json
from collections import Counter
from functools import cache
from pathlib import Path

from sqlalchemy import create_engine

from bench import storage
from bench.domain import Dataset, Job
from bench.evaluation import evaluate
from hard_suite import build


def suite():
    return Dataset.model_validate_json(Path("hard100.json").read_bytes())


def test_pair_integrity():
    data = suite()
    assert data == Dataset.model_validate(build())
    assert len(set(c.prompt for c in data.cases)) == 100
    assert sorted(Counter(c.category for c in data.cases).values()) == [10] * 10
    for en, th in zip(data.cases[::2], data.cases[1::2], strict=True):
        assert (en.language, th.language) == ("en", "th")
        assert (en.category, en.metric, en.expected) == (
            th.category,
            th.metric,
            th.expected,
        )
        assert en.prompt.splitlines()[1] == th.prompt.splitlines()[1]


def test_independent_solutions():
    """Check paths by relaxation, intervals by DP and stairs by top-down recursion."""
    for case in suite().cases[::2]:
        prompt, values, *_ = case.prompt.splitlines()
        if case.category == "Routing":
            distances = dict.fromkeys("ABCDEF", 999)
            distances["A"] = 0
            for _ in range(5):
                for edge in values.split():
                    a, b = edge[:2]
                    distances[b] = min(distances[b], distances[a] + int(edge[3:]))
            assert int(case.expected) == distances["F"]
        elif case.category == "Scheduling":
            jobs = ast.literal_eval(values)
            dp = [0]
            for t in range(1, 12):
                dp.append(max([dp[-1]] + [dp[a] + v for a, b, v in jobs if b == t]))
            assert int(case.expected) == dp[-1]
        elif case.category == "Counting":
            target = int(prompt.split("exactly step ")[1].split("?")[0])
            assert int(case.expected) == count_paths(
                target, tuple(ast.literal_eval(values))
            )
        elif case.category == "Overlap":
            events = Counter()
            for a, b in ast.literal_eval(values):
                events[a] += 1
                events[b] -= 1
            last = active = length = 0
            for t in sorted(events):
                if active >= 2:
                    length += t - last
                active += events[t]
                last = t
            assert int(case.expected) == length


@cache
def count_paths(n, blocked):
    if n < 0 or n in blocked:
        return 0
    if not n:
        return 1
    return count_paths(n - 1, blocked) + count_paths(n - 2, blocked)


def test_hard_replay(monkeypatch):
    monkeypatch.setattr(storage, "db", create_engine("sqlite://"))
    storage.meta.create_all(storage.db)
    data = suite()
    report = json.loads(Path("reports/hard-results.json").read_bytes())
    job = Job(**report["job"])
    assert storage.save(data) == job.revision
    assert len(set(m.model for m in job.models)) == 4
    rows = report["results"]
    assert len(rows) == 400
    assert {(r["model"], r["case"]) for r in rows} == {
        (i, j) for i in range(4) for j in range(100)
    }
    for row in rows:
        if row["error"]:
            assert not row["passed"]
        else:
            assert row["evaluation_error"] is None
            assert evaluate(data.cases[row["case"]], row["text"]) is row["passed"]


def test_report_matches_evidence():
    from hard_report import published_report

    assert published_report() == Path("reports/hard.md").read_text(encoding="utf-8")
