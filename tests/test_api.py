import time

from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from bench.api import app, s


def test_workflow(tmp_path, monkeypatch):
    monkeypatch.setattr(
        s, "db", create_engine("sqlite:///" + str(tmp_path / "test.db"))
    )
    s.meta.create_all(s.db)
    with TestClient(app, base_url="http://127.0.0.1") as c:
        assert c.post("/api/datasets", json={"cases": []}).status_code == 422
        rev = c.get("/api/datasets").json()[0]["revision"]
        job = dict(
            revision=rev,
            models=[dict(provider="mock", model=m) for m in ["extract", "echo"]],
        )
        path = "/api/runs/" + c.post("/api/runs", json=job).json()["id"]
        for _ in range(100):
            data = c.get(path).json()
            if data["status"] != "running":
                break
            time.sleep(0.03)
        assert data["status"] == "completed" and len(data["results"]) == 60
        assert len(c.get(path + "/export/json").json()["results"]) == 60
        assert "revision" in c.get(path + "/export/csv").text
        path = "/api/runs/" + c.post("/api/runs", json=job).json()["id"]
        assert c.post(path + "/cancel").json()["status"] == "cancelled"


def test_local_boundary(tmp_path, monkeypatch):
    monkeypatch.setattr(
        s, "db", create_engine("sqlite:///" + str(tmp_path / "security.db"))
    )
    s.meta.create_all(s.db)
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-canary")
    with TestClient(app, base_url="http://localhost:8000") as c:
        assert (
            c.get("/api/runs", headers={"host": "example.invalid"}).status_code == 400
        )
        assert (
            c.post(
                "/api/runs", headers={"origin": "https://example.invalid"}, json={}
            ).status_code
            == 403
        )
        rev = c.get("/api/datasets").json()[0]["revision"]
        for url in [
            "http://example.invalid/v1",
            "https://example.invalid/synthetic-canary",
            "https://example.invalid:bad",
            "https://example.invalid?key=x",
        ]:
            monkeypatch.setenv("OPENAI_BASE_URL", url)
            response = c.post(
                "/api/runs",
                json={
                    "revision": rev,
                    "models": [{"provider": "openai", "model": "fixture"}],
                },
            )
            assert (
                response.status_code == 422 and "synthetic-canary" not in response.text
            )
        assert not c.get("/api/runs").json()
