import json

from jsonschema import Draft202012Validator

from .domain import Case


def evaluate(case: Case, text: str) -> bool:
    if case.metric == "exact":
        return text == case.expected
    if case.metric == "contains":
        return case.expected.casefold() in text.casefold()
    try:
        return Draft202012Validator(json.loads(case.expected)).is_valid(
            json.loads(text, parse_constant=reject)
        )
    except ValueError:
        return False


def reject(value: str) -> None:
    raise ValueError(value)
