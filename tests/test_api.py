import time

from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from bench.api import app, s


def test_workflow(tmp_path, monkeypatch):
    monkeypatch.setattr(
        s, "db", create_engine("sqlite:///" + str(tmp_path / "test.db"))
    )
    s.meta.create_all(s.db)
    with TestClient(app) as c:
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
