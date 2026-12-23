from typing import Literal, Self

from jsonschema import Draft202012Validator, SchemaError
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Record(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, str_strip_whitespace=True
    )


class Case(Record):
    category: str | None = Field(default=None, min_length=1, max_length=60)
    language: Literal["th", "en"] | None = None
    prompt: str = Field(min_length=1, max_length=4000)
    metric: Literal["exact", "contains", "schema"] = "exact"
    expected: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def check(self) -> Self:
        if self.metric == "schema":
            import json

            schema = json.loads(self.expected)
            if (
                not isinstance(schema, dict)
                or "$ref" in json.dumps(schema)
                or "$dynamicRef" in json.dumps(schema)
            ):
                raise ValueError("Use inline schemas")
            try:
                Draft202012Validator.check_schema(schema)
            except SchemaError as e:
                raise ValueError(e.message) from e
        return self


class Dataset(Record):
    name: str = Field(min_length=1, max_length=80)
    cases: list[Case] = Field(min_length=1, max_length=500)


class Model(Record):
    provider: Literal["mock", "ollama", "openai"]
    model: str = Field(min_length=1, max_length=120)
    temperature: float = Field(default=0, ge=0, le=2)
    stream: bool = False
    input_usd_per_million: float | None = Field(default=None, ge=0, le=1e12)
    output_usd_per_million: float | None = Field(default=None, ge=0, le=1e12)


class Job(Record):
    revision: str
    models: list[Model] = Field(min_length=1, max_length=8)
    concurrency: int = Field(default=4, ge=1, le=16)
    timeout: float = Field(default=30, ge=0.1, le=300)
    retries: int = Field(default=1, ge=0, le=3)


class Answer(BaseModel):
    text: str
    raw: list[dict]
    input_tokens: int | None = Field(
        default=None, ge=0, strict=True, le=9007199254740991
    )
    output_tokens: int | None = Field(
        default=None, ge=0, strict=True, le=9007199254740991
    )
    ttft_ms: float | None = None
