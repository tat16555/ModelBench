"""Run the pinned Bilingual 100 experiment with an existing local llama-server."""

import hashlib
import json
import os
import time
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from bench.api import app

MODEL = "Qwen3.5-0.8B-Q4_K_M"
SHA = "bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517"
URL = "http://127.0.0.1:18765/v1"


def main() -> None:
    with Path(f".cache/{MODEL}.gguf").open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != SHA:
            raise SystemExit("Unexpected model checksum")
    os.environ.pop("OPENAI_API_KEY", None)
    os.environ["OPENAI_BASE_URL"] = URL
    with httpx.Client(base_url=URL, trust_env=False, timeout=30) as client:
        if MODEL not in [
            m["id"] for m in client.get("/models").raise_for_status().json()["data"]
        ]:
            raise SystemExit("Start the documented llama-server first")
        client.post(
            "/chat/completions",
            json={
                "model": MODEL,
                "messages": [{"role": "user", "content": "Reply only OK"}],
                "temperature": 0,
                "max_tokens": 8,
            },
        ).raise_for_status()
    with TestClient(app, base_url="http://localhost") as api:
        dataset = json.loads(Path("bilingual100.json").read_bytes())
        rev = (
            api.post("/api/datasets", json=dataset)
            .raise_for_status()
            .json()["revision"]
        )
        job = dict(
            revision=rev,
            models=[dict(provider="openai", model=MODEL, temperature=0, stream=False)],
            concurrency=1,
            retries=0,
            timeout=30,
        )
        key = api.post("/api/runs", json=job).raise_for_status().json()["id"]
        path = "/api/runs/" + key
        while True:
            run = api.get(path).raise_for_status().json()
            print(run["status"], len(run["results"]), flush=True)
            if run["status"] != "running":
                break
            time.sleep(2)
        if run["status"] != "completed" or len(run["results"]) != 100:
            raise SystemExit("Incomplete run")
        fields = "case passed error evaluation_error provider_ms input_tokens output_tokens text".split()
        rows = [
            {k: r.get(k) for k in fields}
            for r in sorted(run["results"], key=lambda r: r["case"])
        ]
        report = dict(model_sha256=SHA, job=job, results=rows)
        output = Path(".cache") / f"results-{key}.json"
        output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(output, sum(bool(r["passed"]) for r in rows), "passed")


if __name__ == "__main__":
    main()
