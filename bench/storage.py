import hashlib
import json
import os

from sqlalchemy import (
    JSON,
    Column,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    insert,
    select,
    update,
)

from .domain import Dataset

db = create_engine(os.getenv("DATABASE_URL", "sqlite:///bench.db"))
meta = MetaData()
datasets = Table(
    "datasets",
    meta,
    Column("revision", String, primary_key=True),
    Column("data", JSON, nullable=False),
)
runs = Table(
    "runs",
    meta,
    Column("id", String, primary_key=True),
    Column("created", String),
    Column("status", String),
    Column("config", JSON),
)
results = Table(
    "results",
    meta,
    Column("id", Integer, primary_key=True),
    Column("run_id", String, index=True),
    Column("data", JSON),
)


def save(data: Dataset) -> str:
    payload = data.model_dump(exclude_none=True)
    revision = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    with db.begin() as conn:
        conn.execute(
            insert(datasets)
            .prefix_with("OR IGNORE")
            .values(revision=revision, data=payload)
        )
    return revision


def rows(statement) -> list[dict]:
    with db.connect() as conn:
        return [dict(r) for r in conn.execute(statement).mappings()]


def write(statement) -> None:
    with db.begin() as conn:
        conn.execute(statement)


def dataset(revision: str) -> Dataset | None:
    found = rows(select(datasets).where(datasets.c.revision == revision))
    return Dataset(**found[0]["data"]) if found else None


def finish(key: str, status: str) -> None:
    write(update(runs).where(runs.c.id == key).values(status=status))
