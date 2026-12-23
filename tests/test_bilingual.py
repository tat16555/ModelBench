import json
from collections import Counter
from pathlib import Path

from sqlalchemy import create_engine

from bench import storage
from bench.domain import Dataset, Job
from bench.evaluation import evaluate


def load(name: str) -> Dataset:
    return Dataset.model_validate_json(Path(name).read_bytes())


def test_dataset():
    data = load("bilingual100.json")
    assert len({case.prompt for case in data.cases}) == len(data.cases) == 100
    assert Counter(c.language for c in data.cases) == {"th": 32, "en": 68}
    assert Counter(c.category for c in data.cases) == {
        "Thai": 20,
        "English": 15,
        "Reasoning": 15,
        "Code": 15,
        "JSON": 15,
        "Instructions": 10,
        "Grounding": 10,
    }
    for c in data.cases:
        answer = (
            json.dumps(json.loads(c.expected)["const"])
            if c.metric == "schema"
            else c.expected
        )
        assert evaluate(c, answer) and not evaluate(c, "wrong")


def test_legacy_hash(monkeypatch):
    monkeypatch.setattr(storage, "db", create_engine("sqlite://"))
    storage.meta.create_all(storage.db)
    assert (
        storage.save(load("sample.json"))
        == "8ee654c3b82744871454b8f70ef88559979cc6673f0a7f01802ed2065ce8301f"
    )


def test_replay(monkeypatch):
    monkeypatch.setattr(storage, "db", create_engine("sqlite://"))
    storage.meta.create_all(storage.db)
    data = load("bilingual100.json")
    report = json.loads(Path("reports/qwen35.json").read_bytes())
    assert Job(**report["job"]).revision == storage.save(data)
    rows = report["results"]
    assert [r["case"] for r in rows] == list(range(len(data.cases)))
    for c, r in zip(data.cases, rows, strict=True):
        assert r["error"] is None and r["evaluation_error"] is None
        assert evaluate(c, r["text"]) is r["passed"]
    assert sum(r["passed"] for r in rows) == 39
    assert sum(r["input_tokens"] for r in rows) == 3560
    assert sum(r["output_tokens"] for r in rows) == 565
