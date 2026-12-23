"""Recompute every published score from the recorded text without inference."""

import json
from pathlib import Path
from statistics import mean

from bench.domain import Dataset
from bench.evaluation import evaluate


def render(report: dict, data: Dataset) -> str:
    names = [m["model"] for m in report["job"]["models"]]
    groups = [
        sorted(
            (r for r in report["results"] if r["model"] == i), key=lambda r: r["case"]
        )
        for i in range(len(names))
    ]
    lines = [
        "# Hard 100 · Four local models",
        "",
        "50 problems, each asked in English and Thai. Each model answered all 100 prompts once. Scores count only the final text. A pair passes when both translations pass.",
        "",
        "[Prompts and reference answers](../hard100.json) · [400 recorded outputs](hard-results.json) · [Model sources and SHA-256](models.json)",
        "",
        "| Model | Strict /100 | Trimmed /100 | English /50 | Thai /50 | Both /50 | Length limit | Request errors |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    passes = []
    for name, rows in zip(names, groups, strict=True):
        if [r["case"] for r in rows] != list(range(100)):
            raise ValueError("Missing or duplicate rows")

        def grade(r, trim=False):
            if r["error"]:
                return False
            return evaluate(
                data.cases[r["case"]], r["text"].strip() if trim else r["text"]
            )

        scores = [grade(r) for r in rows]
        if scores != [r["passed"] for r in rows]:
            raise ValueError("Grading mismatch")
        passes.append(scores)
        en, th = scores[::2], scores[1::2]
        both = sum(a and b for a, b in zip(en, th, strict=True))
        trimmed = sum(grade(r, True) for r in rows)
        capped = sum(r["finish"] == "length" for r in rows)
        errors = sum(bool(r["error"]) for r in rows)
        lines.append(
            f"| {name} | {sum(scores)} | {trimmed} | {sum(en)} | {sum(th)} | {both} | {capped} | {errors} |"
        )

    lines.extend(
        [
            "",
            "Strict is the original score. The supplementary trimmed check removes only leading and trailing whitespace. For example, a trailing newline after NO fails a literal match. JSON checks parse the full response and compare the value, including all keys. Length limits reflect the server finish reason. Truncated text is graded as returned.",
            "",
            "## Strict passes by task, out of 10",
            "",
            "| Task | " + " | ".join(names) + " |",
            "|---|" + "---:|" * len(names),
        ]
    )
    for category in dict.fromkeys(c.category for c in data.cases):
        counts = [
            sum(s[i] for i, c in enumerate(data.cases) if c.category == category)
            for s in passes
        ]
        lines.append(f"| {category} | " + " | ".join(map(str, counts)) + " |")
    lines.extend(
        [
            "",
            "## Provider measurements",
            "",
            "| Model | Mean ms | P50 ms | P95 ms | Input tokens | Output tokens |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for name, rows in zip(names, groups, strict=True):
        times = sorted(r["provider_ms"] for r in rows if not r["error"])

        def tokens(k):
            return (
                sum(r[k] for r in rows)
                if all(r[k] is not None for r in rows)
                else "n/a"
            )

        lines.append(
            f"| {name} | {mean(times):.1f} | {times[(len(times) - 1) // 2]:.1f} | {times[(95 * len(times) - 1) // 100]:.1f} | {tokens('input_tokens')} | {tokens('output_tokens')} |"
        )
    union = sum(any(values) for values in zip(*passes, strict=True))
    constant = sum(evaluate(c, "NO") for c in data.cases)
    lines.extend(
        [
            "",
            "## Reading low scores",
            "",
            f"At least one model passed {union} of 100 prompts under strict grading. A constant reply of `NO` would pass {constant} prompts in the entailment family. This is a sanity check on class balance, not a trained baseline. Treat small score differences cautiously.",
            "",
            "For example, the first graph has the path A → C → B → D → E → F with cost 2 + 1 + 3 + 1 + 3 = 10. In the first Python task the two unmodified references still point to the same list after the middle list is replaced, so the total is 4 + 7 + 4 = 15.",
            "",
            "### Strict passes by one-based prompt number",
            "",
        ]
    )
    for name, scores in zip(names, passes, strict=True):
        indices = ", ".join(str(i + 1) for i, passed in enumerate(scores) if passed)
        lines.append(f"- **{name}** — {indices or 'none'}")
    lines.extend(
        [
            "",
            "![Local comparison dashboard](hard-dashboard.png)",
            "",
            "## Method and limits",
            "",
            "All models used Q4_K_M weights, llama.cpp b13665, four CPU threads on a Ryzen 5 8500G, 2,048 context, reasoning off, temperature 0, 96 generated tokens maximum, 30 seconds per call and no retries. One unscored warm-up preceded each model. The runner loads one model at a time in the listed order, with one request in flight. Each prompt uses a fresh conversation. Server prefix caching, different tokenizers, generation length and background load can affect latency. Non-streaming requests provide no TTFT. No price was assigned.",
            "",
            "These are 50 paired problems, with five variants per task family. The 100 prompts are correlated. Tiny differences are inconclusive. The suite is deliberately difficult and a near-zero pass rate offers little separation between models. These scores cannot be compared directly with Bilingual 100. No model-generated code was executed.",
            "",
            "## Reproduction",
            "",
            "Follow the [native setup](../README.md) through migration. Place the four verified files listed in [models.json](models.json) in `.cache` on D and the [Windows CPU runtime](https://github.com/ggml-org/llama.cpp/releases/tag/b13665) in `.cache/llama`. Stop the API first. Run `python hard_benchmark.py` from the activated project environment with local port 18766 free. The runner stores a new SQLite comparison and prints a new results path. It does not replace the published capture.",
            "",
            "For offline verification run `python -m pytest tests/test_hard.py`. The [generator](../hard_suite.py) reconstructs the dataset. The [report script](../hard_report.py) recalculates these tables from recorded answers. No model download or inference runs in CI.",
            "",
        ]
    )
    return "\n".join(lines)


def published_report() -> str:
    return render(
        json.loads(Path("reports/hard-results.json").read_bytes()),
        Dataset.model_validate_json(Path("hard100.json").read_bytes()),
    )


if __name__ == "__main__":
    Path("reports/hard.md").write_text(published_report(), encoding="utf-8")
