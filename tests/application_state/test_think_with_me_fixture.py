import copy
import json

import psycopg
import pytest

from evals.think_with_me import fixture


def test_think_with_me_app_seed(
    application_state_dsn, application_state_database, monkeypatch
):
    clone = application_state_database.assignment.locator
    with pytest.raises(ValueError, match="disposable"):
        fixture.seed(dict(clone, database="app"))
    with pytest.raises(ValueError, match="identity"):
        fixture.seed(dict(clone, oid="0"))
    with monkeypatch.context() as patch:
        patch.setenv("PGHOSTADDR", "127.0.0.1")
        with pytest.raises(ValueError, match="loopback"):
            fixture.seed(clone)
    record = fixture.seed(clone)
    fixture.verify(clone, json.loads(json.dumps(record)))
    with pytest.raises(ValueError, match="empty"):
        fixture.seed(clone)
    original = copy.deepcopy(record)
    first, second = record["sources"].values()
    first["revision_id"] = second["revision_id"]
    with pytest.raises(ValueError, match="revision differs"):
        fixture.verify(clone, record)
    first["document_id"] = second["document_id"]
    with pytest.raises(ValueError, match="discovery"):
        fixture.verify(clone, record)
    with psycopg.connect(application_state_dsn) as conn:
        fixture.pages.create_committed_lore_page(
            conn,
            world_id=record["world"],
            title="Another",
            markdown="Another brass wheel.",
        )
    with pytest.raises(ValueError, match="discovery"):
        fixture.verify(clone, original)
