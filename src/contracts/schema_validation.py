from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError
from referencing import Registry, Resource


SCHEMA_DIR = Path(os.environ.get("DMB_SCHEMA_DIR") or Path(__file__).resolve().parents[2] / "schemas" / "v0.1")


def _schema_store() -> dict[str, dict[str, Any]]:
    store: dict[str, dict[str, Any]] = {}
    for schema_path in SCHEMA_DIR.glob("*.schema.json"):
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        store[schema_path.name] = schema
        schema_id = schema.get("$id")
        if isinstance(schema_id, str):
            store[schema_id] = schema
    return store


def _schema_registry() -> Registry:
    registry = Registry()
    for uri, schema in _schema_store().items():
        registry = registry.with_resource(uri=uri, resource=Resource.from_contents(schema))
    return registry


def load_schema(schema_filename: str) -> dict[str, Any]:
    schema_path = SCHEMA_DIR / schema_filename
    return json.loads(schema_path.read_text(encoding="utf-8"))


def _validator(schema_filename: str) -> Draft202012Validator:
    return Draft202012Validator(schema=load_schema(schema_filename), registry=_schema_registry())


def validate_instance(instance: dict[str, Any], schema_filename: str) -> None:
    _validator(schema_filename).validate(instance)


def validate_many(instances: list[dict[str, Any]], schema_filename: str) -> None:
    if not instances:
        return
    validator = _validator(schema_filename)
    for instance in instances:
        validator.validate(instance)


def format_validation_error(exc: ValidationError) -> str:
    lines: list[str] = [exc.message]
    if exc.absolute_path:
        lines.append(f"JSON path: /{'/'.join(str(p) for p in exc.absolute_path)}")
    if exc.validator:
        lines.append(f"validator: {exc.validator}")
    if exc.validator_value is not None:
        lines.append(f"constraint: {exc.validator_value!r}")
    lines.append(f"invalid value: {exc.instance!r}")
    return "\n".join(lines)


def list_validation_failures(
    instances: list[dict[str, Any]],
    schema_filename: str,
) -> list[tuple[int, dict[str, Any], str]]:
    """Return (index, instance, formatted_error) for each instance that fails validation."""
    if not instances:
        return []
    validator = _validator(schema_filename)
    bad: list[tuple[int, dict[str, Any], str]] = []
    for i, instance in enumerate(instances):
        try:
            validator.validate(instance)
        except ValidationError as e:
            bad.append((i, instance, format_validation_error(e)))
    return bad

