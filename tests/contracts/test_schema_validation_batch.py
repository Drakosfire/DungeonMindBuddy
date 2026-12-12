import json

import pytest
from jsonschema.exceptions import ValidationError

from contracts import schema_validation as validation


@pytest.mark.parametrize("check", [validation.validate_many, validation.list_validation_failures])
def test_one_registry_per_nonempty_batch_and_fresh_references_on_next_call(tmp_path, monkeypatch, check):
    monkeypatch.setattr(validation, "SCHEMA_DIR", tmp_path)
    filename = "row.schema.json"
    base = {"$schema": "https://json-schema.org/draft/2020-12/schema"}
    (tmp_path / filename).write_text(json.dumps({**base, "$ref": "value.schema.json"}))
    referenced = tmp_path / "value.schema.json"
    referenced.write_text(json.dumps({**base, "required": ["first"]}))
    builds = []
    registry = validation._schema_registry

    def build():
        builds.append(None)
        return registry()

    monkeypatch.setattr(validation, "_schema_registry", build)
    assert not check([], "absent.schema.json")
    assert not builds
    rows = [{"first": 1}, {"first": 2}, {"second": 3, "first": 3}]
    assert not check(rows, filename)
    assert len(builds) == 1
    referenced.write_text(json.dumps({**base, "required": ["second"]}))
    if check is validation.validate_many:
        with pytest.raises(ValidationError) as error:
            check(rows, filename)
        assert error.value.instance is rows[0]
    else:
        failures = check(rows, filename)
        assert [(index, row) for index, row, _ in failures] == list(enumerate(rows[:2]))
        assert all("'second' is a required property" in reason for _, _, reason in failures)
    assert len(builds) == 2
