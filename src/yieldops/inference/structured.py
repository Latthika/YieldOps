"""Strict structured response validation with value free diagnostics."""

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError


class BenchmarkStatus(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    status: Literal["ready"]


def validate_status(text: str, stop_reason: str | None, block_types: list[str]) -> dict:
    """Validate the synthetic benchmark schema without returning response values."""
    base = {"stop_reason": stop_reason, "content_block_types": block_types}
    if stop_reason == "max_tokens":
        return base | {"category": "truncated"}
    if stop_reason != "end_turn":
        return base | {"category": "unsupported_stop"}

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate_key")
            result[key] = value
        return result

    def reject_constant(_value):
        raise ValueError("non_json_constant")

    try:
        value = json.loads(
            text, object_pairs_hook=unique_object, parse_constant=reject_constant
        )
    except (ValueError, RecursionError):
        return base | {"category": "malformed_json"}
    try:
        BenchmarkStatus.model_validate(value)
    except ValidationError as exc:
        issues = []
        for error in exc.errors(
            include_input=False, include_url=False, include_context=False
        ):
            loc = error["loc"]
            field = (
                "status" if loc == ("status",) else "$" if not loc else "unknown_field"
            )
            actual = (
                type(value.get("status")).__name__
                if field == "status" and isinstance(value, dict) and "status" in value
                else type(value).__name__
            )
            if error["type"] == "missing":
                actual = "missing"
            issues.append(
                {
                    "field": field,
                    "expected_type": "literal string ready"
                    if field == "status"
                    else "object with status only",
                    "actual_type": actual,
                    "code": error["type"],
                }
            )
        return base | {"category": "schema_mismatch", "issues": issues}
    return base | {"category": "valid"}
