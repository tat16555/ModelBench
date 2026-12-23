# ModelBench

**[v0.3.0](CHANGELOG.md)** · [Version history](https://github.com/tat16555/ModelBench/tags)

A local bilingual LLM evaluation workbench. Compare multiple model configurations against a single immutable dataset, inspect individual answers and export results. The default comparison runs offline after setup.

## Four-model challenge

[Hard 100 comparison](reports/hard.md) · [400 answers](reports/hard-results.json) · [Paired dataset](hard100.json)

Compare Qwen3.5, Gemma 3, LFM2.5 and SmolLM2 on 50 paired Thai and English tasks. The suite covers graph search, scheduling, constrained selection, Python tracing, interval overlap, reconciliation, dependency chains, sliding windows, logic and path counting. The dashboard shows how many pairs a model solves in both languages. The report separates the original strict score from a whitespace sensitivity check.

![Hard 100 results](reports/hard-dashboard.png)

## Local Qwen3.5 experiment

[View the benchmark report and reproduction steps](reports/README.md) · [100 prompts](bilingual100.json) · [Per-case results](reports/qwen35.json)

Qwen3.5-0.8B Q4_K_M passed **39 of 100** synthetic tasks in one local CPU run. All 100 requests returned valid text. Exact formatting is part of the score. Choose **Bilingual 100** in the dataset menu to compare models by category. The original 30-case mock demo remains the default.

![Dashboard from the Edge workflow](output/playwright/dashboard.png)

## Quick start

With Docker Desktop running, execute `docker compose up --build` and visit [ModelBench](http://127.0.0.1:8000). The first build downloads application dependencies and base images. SQLite lives in the Compose volume. Stop with `docker compose down`.

Alternatively use Python 3.12 and Node 22 LTS in PowerShell from the repository root.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
npm.cmd ci
npm.cmd run build
.\.venv\Scripts\python -m alembic upgrade head
.\.venv\Scripts\python -m uvicorn bench.api:app --host 127.0.0.1 --port 8000
```

Click **Run benchmark** with the two default mocks. Expand a case, inspect its raw response, then export JSON for a complete snapshot or CSV for analysis. Set concurrency to 1 to give yourself more time to cancel. For UI development run `npm run dev` alongside the API.

## Data and evaluation

[sample.json](sample.json) contains 30 synthetic Thai and English cases. Import an object with name and cases, a JSON array of cases, or UTF-8 CSV using **Import JSON / CSV**. Paste or choose a file, then save. CSV parsing happens in the browser.

```csv
prompt,metric,expected
ตอบ: กรุงเทพ,exact,กรุงเทพ
Repeat: Blue sky,contains,blue
Return an integer,schema,"{""type"":""integer""}"
```

* `exact` compares the returned string to the stored expected answer. Input fields are trimmed during validation.
* `contains` checks a case-folded expected substring. It can accept negated answers.
* `schema` parses JSON and checks an inline Draft 2020-12 schema supplied as a string. References are disabled. Use trusted schemas only.
* SHA-256 covers the normalized dataset name and ordered cases. A change creates a new revision. Reimporting identical data reuses it.

## Providers

Mock echo returns the entire prompt. Mock extract returns text following the first colon and space, or an empty string when absent. Neither reads the answer key. Their simulated waits are 20 and 40 ms respectively.

For a native backend set environment variables before starting Uvicorn. Choose the provider and enter its model name in the UI. No models are downloaded. Compose defaults to Mock and configures the Ollama host address only.

| Adapter | Backend settings | Protocol |
|---|---|---|
| ollama | OLLAMA_BASE_URL defaults to http://localhost:11434 | /api/chat, optional NDJSON |
| openai | OPENAI_BASE_URL including the API prefix such as /v1, optional OPENAI_API_KEY | /chat/completions, optional SSE |

Use a trusted HTTPS endpoint for remote calls. Keep credentials out of URLs, files and browser fields. The same backend OpenAI key is sent to the configured compatible endpoint. A real run sends prompts and can incur charges. API clients bypass the UI confirmation. The local server accepts localhost, 127.0.0.1 or ::1 and checks browser Origin on POST. Use HTTPS when sending keys outside loopback. The adapter rejects responses containing the literal configured OpenAI key. This does not sanitize other private data. Never expose this unauthenticated service publicly.

## Architecture and interview notes

```mermaid
flowchart LR
  UI[React + TypeScript] -->|JSON and polling| API[FastAPI]
  API --> D[Pydantic contracts]
  API -->|start and cancel| E[asyncio engine]
  E --> P[Mock / Ollama / Compatible]
  E --> V[Deterministic evaluation]
  E -->|result per case and model| API
  API --> S[SQLAlchemy Core]
  S --> DB[(SQLite)]
  A[Alembic] --> DB
```

1. The API resolves a revision, snapshots parameters and credential-free URLs, and returns a run ID. A single active job avoids overlapping benchmark traffic.
2. The engine interleaves models by case. A semaphore bounds concurrent work. Each attempt has a timeout. Transport failures, 429 and 5xx responses use bounded exponential backoff. Cancellation stops outstanding tasks and preserves committed rows. Remote processing may continue.
3. The engine yields results independently of HTTP routes and storage. A future Rust worker could consume the serialized job and dataset and emit the same case and model indices. A durable queue would also need leases and idempotent writes.
4. Runs store ID, UTC start, state and configuration. Dataset rows store revision and payload. Indexed result rows store run ID and JSON. This simplifies provider-specific metadata at the expense of SQL analytics and strict relational constraints.
5. The UI polls full snapshots. This keeps recovery after refresh simple. For larger runs, paginate case details and aggregate in SQL.

See the [interactive API contract](http://127.0.0.1:8000/docs) while running. Use GET/POST /api/datasets, GET/POST /api/runs, GET /api/runs/{id}, POST /api/runs/{id}/cancel and GET /api/runs/{id}/export/{csv|json}. To repeat a run, submit the exported config without urls and verify the current backend endpoints match. Pin provider model versions separately.

### Measurement boundaries

Pass, success and error percentages use recorded rows per model. Errors count as failed cases. A valid response can fail grading. Partial runs exclude unfinished work. The provider mean, P50, P95 and P99 use only the final successful request per row, including response parsing. Percentiles use nearest rank, so P99 is the maximum for fewer than 100 samples. Timed shows the sample count. Legacy rows have no provider timing. Total latency (latency_ms) includes failed attempts, backoff and grading after semaphore acquisition. attempts_ms lists individual request times. A grading exception preserves the provider success and suppresses the affected pass rate. External providers must return nonblank text. The synthetic extract mock deliberately emits an empty answer for missing delimiters. TTFT approximates time to first nonempty content chunk on the successful streaming attempt. Token counts come only from provider usage. Estimated USD equals the sum of input and output tokens multiplied by their respective user-entered per-million rates, divided by one million. Missing usage or prices stay unavailable. Summaries hide incomplete totals. Failed attempts and hidden provider charges are excluded.

![Expanded case and provider payload](output/playwright/case.png)

## Verification

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\ruff check bench tests migrations
npm.cmd test
npm.cmd run build
$env:PYTHON = "$PWD\.venv\Scripts\python.exe"
npm.cmd run e2e
docker compose config -q
```

The browser script uses installed Edge by default, or Chrome with CHANNEL=chrome. It starts a temporary server on port 8793, leaves an ignored e2e database and refreshes the screenshots.

Local Windows verification with Python 3.12 and Node 22.24.0 passed 25 pytest cases, 6 Vitest tests, Ruff, migration, TypeScript build and one Edge workflow covering comparison, drill-down, both downloads, cancellation, Thai CSV import, refresh and history. Streaming, timeout and retry tests used HTTPX fixtures. Starlette emitted a TestClient deprecation warning. Compose configuration validated. The v0.1.0 GitHub Actions build validated the Docker image build. Container startup remains unverified. Live local inference was tested using llama.cpp.

| Local mock | Recorded | Passed | Request errors |
|---|---:|---:|---:|
| extract | 30 | 24 | 0 |
| echo | 30 | 14 | 0 |

These results exercise the pipeline on copy tasks. They provide no evidence about LLM ability. For a real comparison, freeze the revision, model digest, temperature and concurrency, separate warm-up runs, vary model order across repetitions and report distributions.

## Limits

Single Uvicorn process, local trusted users and small datasets only (500 cases, 8 models). SQLite writes are synchronous. Restart marks unfinished work interrupted. Prompts and successful raw frames persist unencrypted. Errors retain a category or HTTP status without response bodies. Streaming usage depends on the server. No semantic judge, sandbox for untrusted schemas, rate budget, distributed queue or statistical significance testing.
