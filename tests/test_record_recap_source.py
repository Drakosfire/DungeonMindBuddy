"""Record-backed recap publication using the same saved run and recovery API."""

import pytest
from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand

from apps.live_control_server.routes.recap_ingest import _RECORD_ACCEPT
from apps.live_control_server.services import native_recap_source_admission as service
from tests.test_native_recap_source_admission import (
    HistoricalRecapAuthority, KEY, Record, historical_lane as historical_lane, ingest,
    inspection, native, native_core_dsn as native_core_dsn, post, resume,
)
from tests.test_record_statement_write import convert_lane


def convert(lane, monkeypatch):
    space = lane.context.native_world_id
    parent = lane.repo.get_head(space).head_revision_id
    convert_lane(lane.repo._database, space, parent)

    def forbidden(*args, **kwargs):
        pytest.fail("Recap publication loaded a full graph")

    monkeypatch.setattr(type(lane.repo), "get_revision", forbidden)
    monkeypatch.setattr(type(lane.repo), "_read_record_graph", forbidden)
    return parent


@pytest.mark.parametrize("lost", [False, True])
def test_admit_and_recover_original_recap(historical_lane, monkeypatch, lost):
    lane = historical_lane
    parent = convert(lane, monkeypatch)
    with monkeypatch.context() as legacy:
        from apps.live_control_server.services import native_recap_source_admission as service

        legacy.setattr(service, "create_extraction_run", lambda *_a, **_k: pytest.fail("unexpected reservation"))
        assert post(lane).status_code == 406
    lane.headers["Accept"] = _RECORD_ACCEPT
    dispatch = RecordSourceCommand.dispatch
    calls = []

    def publish(self, db, intent):
        import psycopg

        # Compete for the same exclusive locks as World removal while Core is writing.
        with psycopg.connect(lane.dsn) as conn:
            for key in ("buddy-world:" + lane.context.managed_world_id,
                        "buddy-native:" + lane.context.native_world_id):
                assert conn.execute(
                    "SELECT pg_try_advisory_xact_lock(hashtextextended(%s, 0))", (key,),
                ).fetchone() == (False,)
        calls.append(intent)
        dispatch(self, db, intent)
        if lost:
            raise ConnectionError("lost after Core commit")

    monkeypatch.setattr(RecordSourceCommand, "dispatch", publish)
    value = native(post(lane))
    assert value["state"] == "admitted", value
    assert value["opening"]["state"] == "verified"
    receipt = value["native_receipt"]
    assert receipt["schema_version"] == "dm_native_source_admission_receipt_v2"
    assert receipt["publication_receipt"]["expected_parent_revision_id"] == parent
    assert native(inspection(lane, value)) == value
    record = Record.model_validate(ingest.get_extraction_run(value["run_id"]).lineage[KEY])
    assert (record.receipt is None) == lost
    if lost:
        value = native(post(lane, native_recap_resume=resume(value)))
        record = Record.model_validate(ingest.get_extraction_run(value["run_id"]).lineage[KEY])
    assert record.receipt.model_dump(mode="json") == receipt
    assert native(post(lane)) == value
    lane.headers.pop("Accept")
    assert inspection(lane, value).status_code == 406
    lane.headers["Accept"] = _RECORD_ACCEPT
    lane.repo.withdraw_native_source(
        space_id=value["native_world_id"], source_artifact_id=value["source_artifact_id"],
        source_revision_id=value["source_revision_id"],
    )
    status = native(inspection(lane, value))
    assert status["admission_committed"] and status["state"] == "unavailable"
    assert status["opening"]["state"] == "unavailable"
    assert len(calls) == 1


def test_original_receipt_stays_readable_after_conversion(historical_lane, monkeypatch):
    lane = historical_lane
    with monkeypatch.context() as seed:
        seed.setattr(service, "NativeRecapAuthority", HistoricalRecapAuthority)
        value = native(post(lane))
    assert value["state"] == "admitted"
    convert(lane, monkeypatch)
    assert native(inspection(lane, value)) == value
    assert native(post(lane)) == value
    lane.headers["Accept"] = _RECORD_ACCEPT
    assert native(post(lane)) == value


def test_legacy_resume_after_conversion_settles_the_original_snapshot_reply(historical_lane, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import (
        NativeRecapAuthority,
    )

    lane = historical_lane
    dispatch = HistoricalRecapAuthority.dispatch

    def interrupted(self, record, markdown):
        dispatch(self, record, markdown)
        raise ConnectionError("lost snapshot reply")

    with monkeypatch.context() as seed:
        seed.setattr(service, "NativeRecapAuthority", HistoricalRecapAuthority)
        seed.setattr(HistoricalRecapAuthority, "dispatch", interrupted)
        prior = native(post(lane))
    assert prior["admission_committed"]
    assert Record.model_validate(ingest.get_extraction_run(prior["run_id"]).lineage[KEY]).receipt is None
    convert(lane, monkeypatch)
    monkeypatch.setattr(NativeRecapAuthority, "dispatch", lambda *_: pytest.fail("repeated write"))
    status = native(post(lane, native_recap_resume=resume(prior)))
    assert status["state"] == "admitted"
    assert status["native_receipt"] == prior["native_receipt"]
    saved = Record.model_validate(ingest.get_extraction_run(status["run_id"]).lineage[KEY])
    assert saved.receipt.model_dump(mode="json") == prior["native_receipt"]


def test_recap_declines_unconverted_graph_without_loading_the_snapshot(historical_lane, monkeypatch):
    lane = historical_lane
    parent = lane.repo.get_head(lane.context.native_world_id)
    lane.headers["Accept"] = _RECORD_ACCEPT

    def forbidden(*args, **kwargs):
        pytest.fail("Recap opened or tried to publish a snapshot")

    monkeypatch.setattr(type(lane.repo), "get_revision", forbidden)
    monkeypatch.setattr(type(lane.repo), "publish_native_text_source_evidence", forbidden)
    status = native(post(lane))
    assert status["failure_code"] == "native_recap_revision_unavailable"
    assert not status["admission_committed"]
    assert lane.repo.get_head(lane.context.native_world_id) == parent
