"""Real draft and job journals. No generation or provider calls."""

from uuid import uuid4

import pytest

from apps.live_control_server.services import (
    statblock_acceptance_reconciliation as acceptance,
    statblock_candidate_generation as generation,
    statblock_generation_reconciliation as journal,
    statblock_revise_reconciliation as revision,
)
from apps.live_control_server.services.world_statblock_inventory import review_world_statblocks
from tests.test_statblock_acceptance_reconciliation import _body
from tests.test_statblock_candidate_revision import _create_draft, _body_and_digests, _service_request


def test_world_statblock_inventory_tracks_jobs_until_settled(tmp_path):
    draft = _create_draft(tmp_path)
    keys = dict(draft_id=draft.draft_id, expected_draft_version=draft.version)

    def review():
        batch = review_world_statblocks(tmp_path, {draft.world_id, "other"})
        assert not batch["other"].jobs and not batch["other"].blockers
        return batch[draft.world_id]

    empty = review()
    assert empty.jobs == () and not empty.blockers
    operation = str(uuid4())
    body = _body(operation)
    digest = acceptance.create_request_digest_for_body(body)
    acceptance.claim_acceptance_operation(
        tmp_path, **keys, operation_id=operation, request_body=body, create_request_digest=digest,
        validation_receipt_digest="sha256:" + "c" * 64, source_candidate_id=None,
    )
    assert review().blockers
    failure = dict(terminal_code="invalid_request", failure_category="downstream_invalid_request", http_status=422)
    acceptance.record_terminal_failure(
        tmp_path, draft_id=draft.draft_id, operation_id=operation, create_request_digest=digest, **failure,
    )
    assert not review().blockers

    req = _service_request(draft)
    body, digest, source, instructions = _body_and_digests(req)
    revision.claim_revise_operation(
        tmp_path, **keys, request_id=req.request_id, request_digest=digest, request_body=body,
        editor_state_revision=req.editor_state_revision, source_definition_digest=source,
        instruction_options_digest=instructions,
    )
    assert review().blockers
    revision.record_terminal_failure(
        tmp_path, draft_id=draft.draft_id, request_id=req.request_id, request_digest=digest, **failure,
    )
    assert not review().blockers

    _, _, digest, _, _ = generation._admit_and_claim_new_generation(tmp_path, **keys, request_id="req-new")
    assert review().blockers
    entry = journal.record_terminal(
        tmp_path, draft_id=draft.draft_id, draft_version=draft.version, request_id="req-new",
        request_digest=digest, outcome="terminal_expired", terminal_code="candidate_expired",
        terminal_message="Expired", failure_category="expired", http_status=410,
    )
    assert isinstance(entry, journal.GenerationTombstoneV1)
    settled = review()
    assert not settled.blockers
    assert [job.journal for job in settled.jobs] == ["acceptance", "revision", "generation"]
    assert review() == settled
    path = acceptance.acceptance_root(tmp_path) / draft.draft_id / (operation + ".json")
    path.write_bytes(path.read_bytes() + b" ")
    assert review().jobs != settled.jobs


@pytest.mark.parametrize("store", [acceptance.acceptance_root, revision.revise_root, journal.reconciliation_root])
@pytest.mark.parametrize("damage", ["linked", "malformed", "temporary"])
def test_world_statblock_inventory_scopes_unsafe_history(tmp_path, store, damage):
    draft = _create_draft(tmp_path)
    directory = store(tmp_path) / draft.draft_id
    directory.parent.mkdir(parents=True, exist_ok=True)
    if damage == "linked":
        external = tmp_path / "external"
        external.mkdir()
        directory.symlink_to(external, target_is_directory=True)
    else:
        directory.mkdir()
        name = "v1__bad.json" if damage == "malformed" else ".pending.tmp"
        (directory / name).write_text("{}")
    batch = review_world_statblocks(tmp_path, {draft.world_id, "other"})
    assert batch[draft.world_id].blockers
    assert not batch["other"].blockers
    if damage == "linked":
        assert not list(external.iterdir())


def test_world_statblock_inventory_rejects_malformed_materialization(tmp_path):
    from live_store import write_json

    draft = _create_draft(tmp_path)
    path = revision.revise_root(tmp_path) / draft.draft_id / "req-invalid.json"
    path.parent.mkdir(parents=True)
    write_json(path, {"schema": revision.REVISE_OPERATION_SCHEMA, "materialization": ["invalid"]})
    assert review_world_statblocks(tmp_path, {draft.world_id})[draft.world_id].blockers


@pytest.mark.parametrize("mismatch", [None, "world", "statblock"])
def test_world_statblock_inventory_checks_settled_acceptance(tmp_path, mismatch):
    from apps.live_control_server.models.statblock_mechanics_acceptance import AcceptedMechanicsRefV1
    from apps.live_control_server.services import threat_draft_store as store
    from tests.test_statblock_acceptance_reconciliation import _locator, _operation_kwargs
    from tests.test_threat_draft_store import _world_create_request

    draft = store.create_threat_draft(tmp_path, _world_create_request())
    locator = _locator()
    store.attach_accepted_mechanics_ref(
        tmp_path, draft_id=draft.draft_id, expected_version=draft.version,
        locator=AcceptedMechanicsRefV1.from_locator(
            locator, accepted_from_draft_version=draft.version, accepted_at="2026-01-01T00:00:00Z",
            accepted_from_candidate_id=None,
        ),
    )
    review = dict(world_id="other" if mismatch == "world" else draft.world_id,
                  review_id=str(uuid4()), revision=1, regions=[dict(source_revision_id="one", page=1)])
    fields = _operation_kwargs(
        draft_id=draft.draft_id, authority_state="reconciled",
        locator=locator.model_copy(update={"statblock_id": "sb_other"}) if mismatch == "statblock" else locator,
        materialization=acceptance.AcceptanceMaterializationV1(draft_ref="attached"),
    )
    fields["request_body"]["accepted_through"] = {acceptance.PDF_REVIEW_PROVENANCE: review}
    fields["create_request_digest"] = acceptance.create_request_digest_for_body(fields["request_body"])
    with acceptance._draft_acceptance_lock(tmp_path, draft.draft_id):
        acceptance._write_operation_unlocked(tmp_path, acceptance.AcceptanceOperationV1(**fields))

    batch = review_world_statblocks(tmp_path, {draft.world_id, "other"})
    assert not batch["other"].blockers
    assert bool(batch[draft.world_id].blockers) == (mismatch is not None)
    if mismatch is None:
        assert batch[draft.world_id].jobs[0].state == "reconciled"


def _generated(root, world):
    from apps.live_control_server.services import threat_draft_store as store
    from tests.test_statblock_candidate_generation import FakeClient, _candidate_payload
    from tests.test_threat_draft_store import _world_create_request

    draft = store.create_threat_draft(root, _world_create_request(world_id=world))
    result = generation.generate_candidate_from_draft(
        root, draft_id=draft.draft_id,
        request=generation.GenerateThreatDraftCandidateRequestV1(expected_draft_version=1, client_request_id="req-fixed"),
        client=FakeClient(payload=_candidate_payload()),
    )
    assert result.cache_status == "stored"
    return draft


def test_world_statblock_inventory_checks_shared_and_detached_candidates(tmp_path):
    from apps.live_control_server.services import threat_draft_store as store
    from apps.live_control_server.services import statblock_candidate_cache as cache

    selected = _generated(tmp_path, "selected")
    path = cache._candidate_path(tmp_path, "cand_fixture1")
    first = review_world_statblocks(tmp_path, {"selected"})["selected"]
    assert not first.blockers
    assert [file.candidate_id for file in first.candidates] == ["cand_fixture1"]
    path.write_bytes(path.read_bytes() + b" ")
    assert review_world_statblocks(tmp_path, {"selected"})["selected"].candidates != first.candidates

    other = _generated(tmp_path, "other")
    batch = review_world_statblocks(tmp_path, {"selected", "other", "empty"})
    for world in ("selected", "other"):
        assert batch[world].blockers and not batch[world].candidates
    assert not batch["empty"].blockers
    assert review_world_statblocks(tmp_path, {"selected"})["selected"].blockers

    with store._store_lock(tmp_path):
        index = store._load_index(tmp_path)
        index.draft_ids.remove(other.draft_id)
        store._save_index(tmp_path, index)
        store._remove_draft_file(tmp_path, other.draft_id)
    detached = review_world_statblocks(tmp_path, {"selected"})["selected"]
    assert detached.blockers and not detached.candidates
    assert journal.read_reconciliation(
        tmp_path, draft_id=other.draft_id, draft_version=1, request_id="req-fixed",
    ).candidate_id == "cand_fixture1"
    assert path.is_file() and store.get_threat_draft(tmp_path, selected.draft_id)


@pytest.mark.parametrize("damage", ["missing", "linked", "wrong_request", "corrupt"])
def test_world_statblock_inventory_candidate_verification(tmp_path, damage):
    from apps.live_control_server.services import statblock_candidate_cache as cache
    from tests.test_statblock_candidate_generation import _candidate_payload

    draft = _generated(tmp_path, "selected")
    path = cache._candidate_path(tmp_path, "cand_fixture1")
    path.unlink()
    if damage == "linked":
        path.symlink_to(tmp_path / "elsewhere")
    elif damage == "wrong_request":
        cache.store_candidate_payload(tmp_path, _candidate_payload(request_id="other"), draft_id=draft.draft_id)
    elif damage == "corrupt":
        path.write_text("{}")
    batch = review_world_statblocks(tmp_path, {"selected", "empty"})
    assert not batch["selected"].candidates
    assert bool(batch["selected"].blockers) == (damage != "missing")
    assert not batch["empty"].blockers


def test_world_statblock_inventory_protects_unindexed_candidate_reference(tmp_path):
    from apps.live_control_server.services import threat_draft_store as store
    from tests.test_threat_draft_store import _world_create_request

    selected = _generated(tmp_path, "first")
    other = store.create_threat_draft(tmp_path, _world_create_request(world_id="second"))
    ref, = store.get_threat_draft(tmp_path, selected.draft_id).candidate_refs
    store.append_candidate_ref(tmp_path, draft_id=other.draft_id, expected_version=1, candidate_ref=ref)
    with store._store_lock(tmp_path):
        index = store._load_index(tmp_path)
        index.draft_ids.remove(other.draft_id)
        store._save_index(tmp_path, index)
    review = review_world_statblocks(tmp_path, {"first"})["first"]
    assert review.blockers == ("Verify shared candidate references before deletion.",)
    assert not review.candidates


@pytest.mark.parametrize("source", ["lineage", "accepted", "journal"])
def test_world_statblock_inventory_reference_only_protects_candidate(tmp_path, source):
    from apps.live_control_server.models.statblock_mechanics_acceptance import AcceptedMechanicsRefV1
    from apps.live_control_server.models.threat_draft import ThreatDraftCandidateRefV1
    from apps.live_control_server.services import threat_draft_store as store
    from tests.test_statblock_acceptance_reconciliation import _locator
    from tests.test_threat_draft_store import _world_create_request

    origin = _generated(tmp_path, "owner")
    other = store.create_threat_draft(tmp_path, _world_create_request(world_id="other"))
    key = "cand_fixture1"
    if source == "lineage":
        ref = ThreatDraftCandidateRefV1(
            candidate_id="cand_derived", request_id="derived", generated_from_draft_version=1,
            created_at=other.created_at, lineage=dict(
                revise_request_id="derived", source_origin_kind="candidate", created_at=other.created_at,
                instruction_options_digest="sha256:" + "a" * 64,
                candidate=dict(source_candidate_id=key, source_candidate_request_id="req-fixed",
                               draft_id=origin.draft_id, source_generated_from_draft_version=1,
                               source_definition_digest="sha256:" + "b" * 64),
            ),
        )
        with store._store_lock(tmp_path):
            store._save_draft_unlocked(
                tmp_path, other.model_copy(update={"candidate_refs": [ref]}), as_draft_id=other.draft_id,
            )
    elif source == "accepted":
        store.attach_accepted_mechanics_ref(
            tmp_path, draft_id=other.draft_id, expected_version=1,
            locator=AcceptedMechanicsRefV1.from_locator(
                _locator(), accepted_from_draft_version=1, accepted_at=other.created_at,
                accepted_from_candidate_id=key,
            ),
        )
    else:
        operation = str(uuid4())
        body = _body(operation) | {"candidate_id": key}
        digest = acceptance.create_request_digest_for_body(body)
        acceptance.claim_acceptance_operation(
            tmp_path, draft_id=other.draft_id, expected_draft_version=1, operation_id=operation,
            request_body=body, create_request_digest=digest, validation_receipt_digest="sha256:" + "c" * 64,
            source_candidate_id=key,
        )
        acceptance.record_terminal_failure(
            tmp_path, draft_id=other.draft_id, operation_id=operation, create_request_digest=digest,
            terminal_code="invalid_request", failure_category="downstream_invalid_request", http_status=422,
        )
    batch = review_world_statblocks(tmp_path, {"owner", "other"})
    assert batch["owner"].blockers == ("Verify shared candidate references before deletion.",)
    assert not batch["owner"].candidates
    assert not batch["other"].candidates and not batch["other"].blockers
    assert review_world_statblocks(tmp_path, {"owner"})["owner"].blockers == batch["owner"].blockers
