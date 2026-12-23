# Qwen3.5 local CPU benchmark

**39 of 100 checks passed.** All 100 responses were valid text completions and ended with stop. This is one strict-format experiment with a small quantized model. It cannot establish a general ranking or an English versus Thai ability gap.

![Recorded run in ModelBench](dashboard.png)

The left panel configures the next run. The results on the right come from the saved Qwen run.

| Task | Passed | Cases |
|---|---:|---:|
| Thai comprehension | 7 | 20 |
| English comprehension | 11 | 15 |
| Reasoning | 2 | 15 |
| Code reading | 3 | 15 |
| JSON | 6 | 15 |
| Instructions | 3 | 10 |
| Grounding | 7 | 10 |

[Dataset](../bilingual100.json) · [Per-case measurements and answers](qwen35.json) · [Offline grading replay](../tests/test_bilingual.py)

The dataset has 32 Thai prompts and 68 English prompts across categories. The language sets have different tasks. The 85 exact checks require a literal match. For example, case 36 returned `17*6=102` instead of `102` and failed despite correct arithmetic. In contrast, case 3 returned the wrong time. The 15 JSON tasks use a Draft 2020-12 const schema to check the whole parsed value. Case 71 returned valid content wrapped in Markdown, which fails strict JSON parsing. The grounding subset includes five unanswerable questions and five answerable controls. The model correctly abstained on three of five missing facts. Case numbers here start at 1. The JSON file stores zero-based indices.

## Measurements

| Successful request latency | ms |
|---|---:|
| Mean | 217.48 |
| P50 | 194.88 |
| P95 | 361.76 |
| P99 | 389.08 |

Provider-reported usage totaled 3,560 input and 565 output tokens. No cost rate was configured. TTFT was unavailable in non-streaming mode. Latency covers the local HTTP request and response parsing. Scheduling, prefix caching, CPU load and output length affect timing. One warm-up immediately preceded the scored run. The server had also handled a connectivity check. No retry, one request at a time, 30-second timeout, temperature 0, reasoning off, 96 generated tokens maximum. The recorded server fingerprint was `b13665-868803eb5` on a Ryzen 5 8500G CPU with four inference threads.

## Reproduce on Windows

Follow the [native setup](../README.md) through the database migration. Stop ModelBench before running this script because it starts its own in-process FastAPI instance against the same database. The inference requests use a real HTTP connection to llama.cpp. No model runs in CI.

Place the [pinned Unsloth GGUF](https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF/blob/6ab461498e2023f6e3c1baea90a8f0fe38ab64d0/Qwen3.5-0.8B-Q4_K_M.gguf) in `.cache` and extract [llama.cpp b13665 Windows CPU x64](https://github.com/ggml-org/llama.cpp/releases/tag/b13665) under `.cache/llama`. Check the GGUF SHA-256 against the report before loading it. The runner also checks the file and server alias. Start from the repo root.

```powershell
.\.cache\llama\llama-server.exe -m .cache/Qwen3.5-0.8B-Q4_K_M.gguf --alias Qwen3.5-0.8B-Q4_K_M --host 127.0.0.1 --port 18765 -t 4 -np 1 -c 2048 --reasoning off --no-webui --cache-ram 0 -n 96
```

In a second terminal run `.\.venv\Scripts\python local_benchmark.py`. The script saves the run in SQLite and prints the path to a new report under `.cache`. It does not replace the published evidence. Stop llama.cpp after the run. Start ModelBench to inspect the saved history. To reproduce grading without a model use `.\.venv\Scripts\python -m pytest tests/test_bilingual.py -q`.
