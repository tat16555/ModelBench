"""Run one local llama.cpp process at a time and persist a single comparison."""

import asyncio
import hashlib
import json
import os
import subprocess
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

import httpx
from sqlalchemy import insert

from bench import storage
from bench.domain import Dataset, Job, Model
from bench.engine import single

CACHE = Path(".cache")
URL = "http://127.0.0.1:18766/v1"
FLAGS = [
    "--host",
    "127.0.0.1",
    "--port",
    "18766",
    "-t",
    "4",
    "-np",
    "1",
    "-c",
    "2048",
    "--reasoning",
    "off",
    "--no-webui",
    "--cache-ram",
    "0",
    "-n",
    "96",
]


@asynccontextmanager
async def server(model: Model, path: Path):
    executable = CACHE / "llama" / "llama-server.exe"
    with (CACHE / f"{model.model}.log").open("wb") as log:
        process = subprocess.Popen(
            [str(executable), "-m", str(path), "--alias", model.model, *FLAGS],
            stdout=log,
            stderr=log,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            async with httpx.AsyncClient(trust_env=False, timeout=30) as client:
                for _ in range(120):
                    if process.poll() is not None:
                        raise RuntimeError(f"Startup failed for {model.model}")
                    try:
                        response = await client.get(URL + "/models")
                        if response.is_success:
                            if [x["id"] for x in response.json()["data"]] != [
                                model.model
                            ]:
                                raise RuntimeError("Unexpected model")
                            break
                    except httpx.ConnectError:
                        pass
                    await asyncio.sleep(0.5)
                else:
                    raise TimeoutError(model.model)
                warm = await client.post(
                    URL + "/chat/completions",
                    json=dict(
                        model=model.model,
                        messages=[dict(role="user", content="Reply only OK")],
                        max_tokens=8,
                        temperature=0,
                    ),
                )
                warm.raise_for_status()
                yield client
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=15)


async def main() -> None:
    os.environ.pop("OPENAI_API_KEY", None)
    specs = json.loads(Path("reports/models.json").read_bytes())
    files = []
    for spec in specs:
        path = CACHE / spec["file"]
        with path.open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != spec["sha256"]:
                raise ValueError(path)
        files.append(path)
    data = Dataset.model_validate_json(Path("hard100.json").read_bytes())
    models = [
        Model(provider="openai", model=path.stem, temperature=0) for path in files
    ]
    job = Job(
        revision=storage.save(data), models=models, concurrency=1, timeout=30, retries=0
    )
    key = uuid.uuid4().hex
    config = dict(
        **job.model_dump(),
        urls=[URL] * len(models),
        sha256=[s["sha256"] for s in specs],
        flags=FLAGS,
    )
    storage.write(
        insert(storage.runs).values(
            id=key,
            created=datetime.now(UTC).isoformat(),
            status="running",
            config=config,
        )
    )
    status = "failed"
    rows = []
    try:
        for j, model in enumerate(models):
            print("Loading", model.model, flush=True)
            async with server(model, files[j]) as client:
                for i, case in enumerate(data.cases):
                    result = await single(client, model, case, URL, job)
                    row = dict(case=i, model=j, **result)
                    if not row["error"] and row["raw"][0]["model"] != model.model:
                        raise ValueError("Wrong model")
                    storage.write(insert(storage.results).values(run_id=key, data=row))
                    fields = "case model passed error evaluation_error provider_ms input_tokens output_tokens text".split()
                    rows.append(
                        {k: row.get(k) for k in fields}
                        | {
                            "finish": None
                            if row["error"]
                            else row["raw"][0]["choices"][0]["finish_reason"]
                        }
                    )
                    if (i + 1) % 10 == 0:
                        print(
                            len(rows),
                            "completed",
                            sum(bool(x["error"]) for x in rows),
                            "errors",
                            flush=True,
                        )
        output = CACHE / f"hard-{key}.json"
        output.write_text(
            json.dumps(
                dict(job=job.model_dump(), results=rows), ensure_ascii=False, indent=2
            )
            + "\n",
            encoding="utf-8",
        )
        print(output)
        status = "completed"
    finally:
        storage.finish(key, status)


if __name__ == "__main__":
    asyncio.run(main())
