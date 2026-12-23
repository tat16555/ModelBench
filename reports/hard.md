# Hard 100 · Four local models

50 problems, each asked in English and Thai. Each model answered all 100 prompts once. Scores count only the final text. A pair passes when both translations pass.

[Prompts and reference answers](../hard100.json) · [400 recorded outputs](hard-results.json) · [Model sources and SHA-256](models.json)

| Model | Strict /100 | Trimmed /100 | English /50 | Thai /50 | Both /50 | Length limit | Request errors |
|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen3.5-0.8B-Q4_K_M | 4 | 4 | 1 | 3 | 0 | 7 | 0 |
| gemma-3-1b-it-Q4_K_M | 0 | 5 | 0 | 0 | 0 | 4 | 0 |
| LFM2.5-1.2B-Instruct-Q4_K_M | 1 | 1 | 1 | 0 | 0 | 3 | 0 |
| smollm2-1.7b-instruct-q4_k_m | 4 | 4 | 4 | 0 | 0 | 53 | 0 |

Strict is the original score. The supplementary trimmed check removes only leading and trailing whitespace. For example, a trailing newline after NO fails a literal match. JSON checks parse the full response and compare the value, including all keys. Length limits reflect the server finish reason. Truncated text is graded as returned.

## Strict passes by task, out of 10

| Task | Qwen3.5-0.8B-Q4_K_M | gemma-3-1b-it-Q4_K_M | LFM2.5-1.2B-Instruct-Q4_K_M | smollm2-1.7b-instruct-q4_k_m |
|---|---:|---:|---:|---:|
| Routing | 0 | 0 | 0 | 1 |
| Scheduling | 0 | 0 | 0 | 0 |
| Packing | 0 | 0 | 0 | 0 |
| Python | 0 | 0 | 0 | 0 |
| Overlap | 2 | 0 | 0 | 1 |
| Reconciliation | 0 | 0 | 0 | 0 |
| Dependencies | 0 | 0 | 0 | 0 |
| Windows | 0 | 0 | 0 | 0 |
| Entailment | 2 | 0 | 1 | 2 |
| Counting | 0 | 0 | 0 | 0 |

## Provider measurements

| Model | Mean ms | P50 ms | P95 ms | Input tokens | Output tokens |
|---|---:|---:|---:|---:|---:|
| Qwen3.5-0.8B-Q4_K_M | 485.3 | 325.0 | 1700.8 | 9625 | 1328 |
| gemma-3-1b-it-Q4_K_M | 857.5 | 621.2 | 2887.3 | 9970 | 1223 |
| LFM2.5-1.2B-Instruct-Q4_K_M | 1089.4 | 1266.7 | 2076.8 | 23884 | 1042 |
| smollm2-1.7b-instruct-q4_k_m | 2884.4 | 2804.5 | 5582.9 | 25516 | 5464 |

## Reading low scores

At least one model passed 8 of 100 prompts under strict grading. A constant reply of `NO` would pass 4 prompts in the entailment family. This is a sanity check on class balance, not a trained baseline. Treat small score differences cautiously.

For example, the first graph has the path A → C → B → D → E → F with cost 2 + 1 + 3 + 1 + 3 = 10. In the first Python task the two unmodified references still point to the same list after the middle list is replaced, so the total is 4 + 7 + 4 = 15.

### Strict passes by one-based prompt number

- **Qwen3.5-0.8B-Q4_K_M** — 18, 50, 57, 70
- **gemma-3-1b-it-Q4_K_M** — none
- **LFM2.5-1.2B-Instruct-Q4_K_M** — 57
- **smollm2-1.7b-instruct-q4_k_m** — 1, 17, 29, 77

![Local comparison dashboard](hard-dashboard.png)

## Method and limits

All models used Q4_K_M weights, llama.cpp b13665, four CPU threads on a Ryzen 5 8500G, 2,048 context, reasoning off, temperature 0, 96 generated tokens maximum, 30 seconds per call and no retries. One unscored warm-up preceded each model. The runner loads one model at a time in the listed order, with one request in flight. Each prompt uses a fresh conversation. Server prefix caching, different tokenizers, generation length and background load can affect latency. Non-streaming requests provide no TTFT. No price was assigned.

These are 50 paired problems, with five variants per task family. The 100 prompts are correlated. Tiny differences are inconclusive. The suite is deliberately difficult and a near-zero pass rate offers little separation between models. These scores cannot be compared directly with Bilingual 100. No model-generated code was executed.

## Reproduction

Follow the [native setup](../README.md) through migration. Place the four verified files listed in [models.json](models.json) in `.cache` on D and the [Windows CPU runtime](https://github.com/ggml-org/llama.cpp/releases/tag/b13665) in `.cache/llama`. Stop the API first. Run `python hard_benchmark.py` from the activated project environment with local port 18766 free. The runner stores a new SQLite comparison and prints a new results path. It does not replace the published capture.

For offline verification run `python -m pytest tests/test_hard.py`. The [generator](../hard_suite.py) reconstructs the dataset. The [report script](../hard_report.py) recalculates these tables from recorded answers. No model download or inference runs in CI.
