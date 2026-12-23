import asyncio
import csv
import io
import json
import logging
import os
import uuid
from contextlib import aclosing, asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import insert, select, update

from . import storage as s
from .domain import Dataset, Job
from .engine import run
from .providers import endpoint

active: dict[str, asyncio.Task] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    s.write(
        update(s.runs).where(s.runs.c.status == "running").values(status="interrupted")
    )
    s.save(Dataset.model_validate_json(Path("sample.json").read_bytes()))
    s.save(Dataset.model_validate_json(Path("bilingual100.json").read_bytes()))
    s.save(Dataset.model_validate_json(Path("hard100.json").read_bytes()))
    yield
    tasks = list(active.values())
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


app = FastAPI(title="ModelBench", version="0.3.0", lifespan=lifespan)


@app.middleware("http")
async def local_requests(request: Request, call_next):
    if request.url.hostname not in {"localhost", "127.0.0.1", "::1"}:
        return Response("Local hosts only", status_code=400)
    origin = request.headers.get("origin")
    if (
        request.method == "POST"
        and origin
        and origin != f"{request.url.scheme}://{request.url.netloc}"
    ):
        return Response("Cross-origin write rejected", status_code=403)
    return await call_next(request)


@app.get("/api/datasets")
def datasets() -> list[dict]:
    return [
        dict(
            revision=r["revision"],
            name=r["data"]["name"],
            count=len(r["data"]["cases"]),
        )
        for r in s.rows(select(s.datasets))
    ]


@app.post("/api/datasets")
def add(data: Dataset) -> dict:
    return {"revision": s.save(data)}


@app.get("/api/runs")
def history() -> list[dict]:
    return s.rows(select(s.runs).order_by(s.runs.c.created.desc()))


async def worker(key: str, job: Job, data: Dataset, urls: list[str]) -> None:
    status = "failed"
    try:
        async with aclosing(run(job, data, urls)) as stream:
            async for row in stream:
                s.write(insert(s.results).values(run_id=key, data=row))
        status = "completed"
    except asyncio.CancelledError:
        status = "cancelled"
    except Exception:
        logging.exception("Worker failed %s", key)
    finally:
        s.finish(key, status)


@app.post("/api/runs", status_code=202)
async def start(job: Job) -> dict:
    if active:
        raise HTTPException(409, "A benchmark is already running")
    data = s.dataset(job.revision)
    if not data:
        raise HTTPException(404, "Unknown revision")
    urls = [endpoint(m.provider) for m in job.models]
    for m, url in zip(job.models, urls):
        if m.provider == "mock":
            if m.model not in ("echo", "extract"):
                raise HTTPException(422, "Choose echo or extract")
            continue
        try:
            parsed = urlsplit(url)
            _ = parsed.port
        except ValueError as exc:
            raise HTTPException(422, "Invalid provider URL") from exc
        key_value = os.getenv("OPENAI_API_KEY")
        if key_value and key_value in url:
            raise HTTPException(422, "Remove API keys from provider URLs")
        if (
            m.provider == "openai"
            and key_value
            and parsed.scheme == "http"
            and parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
        ):
            raise HTTPException(422, "Use HTTPS for remote API keys")
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username is not None
            or parsed.query
            or parsed.fragment
        ):
            raise HTTPException(422, "Configure a credential-free backend base URL")
    key = uuid.uuid4().hex
    s.write(
        insert(s.runs).values(
            id=key,
            created=datetime.now(UTC).isoformat(),
            status="running",
            config=dict(**job.model_dump(), urls=urls),
        )
    )
    active[key] = asyncio.create_task(worker(key, job, data, urls))
    active[key].add_done_callback(lambda _: active.pop(key, None))
    return {"id": key}


@app.post("/api/runs/{key}/cancel")
async def cancel(key: str) -> dict:
    if key not in active:
        raise HTTPException(409, "Run is inactive")
    task = active[key]
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    if task.cancelled():
        s.finish(key, "cancelled")
    return detail(key)


@app.get("/api/runs/{key}")
def detail(key: str) -> dict:
    found = s.rows(select(s.runs).where(s.runs.c.id == key))
    if not found:
        raise HTTPException(404, "Unknown run")
    record = found[0]
    return dict(
        **record,
        dataset=s.dataset(record["config"]["revision"]),
        results=[
            r["data"]
            for r in s.rows(select(s.results.c.data).where(s.results.c.run_id == key))
        ],
    )


@app.get("/api/runs/{key}/export/{kind}")
def export(key: str, kind: str) -> Response:
    data = detail(key)
    if kind not in ("json", "csv"):
        raise HTTPException(404)
    headers = {"Content-Disposition": f'attachment; filename="{key}.{kind}"'}
    if kind == "json":
        return Response(
            json.dumps(data, default=lambda x: x.model_dump(), ensure_ascii=False),
            headers=headers,
            media_type="application/json",
        )
    buf = io.StringIO()
    writer = csv.writer(buf)
    fields = [
        "case",
        "model",
        "passed",
        "error",
        "latency_ms",
        "provider_ms",
        "attempts_ms",
        "evaluation_ms",
        "evaluation_error",
        "attempts",
        "input_tokens",
        "output_tokens",
        "ttft_ms",
        "estimated_usd",
        "text",
        "raw",
    ]
    writer.writerow(
        [
            "revision",
            "model_config",
            "run_status",
            "category",
            "language",
            "prompt",
            "metric",
            "expected",
            *fields,
        ]
    )
    for row in data["results"]:
        case = data["dataset"].cases[row["case"]]
        values = [
            data["config"]["revision"],
            data["config"]["models"][row["model"]],
            data["status"],
            case.category,
            case.language,
            case.prompt,
            case.metric,
            case.expected,
            *[row.get(f) for f in fields],
        ]
        writer.writerow(
            [
                json.dumps(v, ensure_ascii=False)
                if isinstance(v, (dict, list))
                else "'" + v
                if isinstance(v, str) and v.lstrip().startswith(("=", "-", "+", "@"))
                else v
                for v in values
            ]
        )
    return Response("\ufeff" + buf.getvalue(), headers=headers, media_type="text/csv")


if Path("dist").exists():
    app.mount("/", StaticFiles(directory="dist", html=True))
