"""Provider-free PDF Event publication on disposable application and Core stores."""
from base64 import b64decode
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
from secrets import token_urlsafe
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pypdf import PdfWriter
import pytest

from application_state.world_catalog import service as catalog_owner
from application_state.world_catalog.types import NativeGraphBindingRecord
from apps.live_control_server.config import WORLD_GRAPH_AUTHORITY_DATABASE_URL_ENV
from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from apps.live_control_server.routes import agent, native_graph_inspection, pdf_adventure_events
from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
from apps.live_control_server.services.world_container_registry import create_world_container
from apps.live_control_server.models.native_graph_inspection import InspectionPin
from apps.live_control_server.services.native_graph_inspection import catalog
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_source_statements import (
    NOW,
    dungeonbuddy_dnd5e_custom_predicate_profile,
    dungeonbuddy_world_domain_contract,
    initialize_empty_knowledge_space,
)


@pytest.mark.parametrize("lane", ["snapshot", "reserved", "records", "audience-records", "reserved-records", "direct-records"])
def test_pdf_event_preserves_review_and_reopens_citation(
    native_core_dsn, application_state_dsn, tmp_path, monkeypatch, lane,
):
    from dungeonmind.application.vnext.materialization import NATIVE_AUDIENCE_GRAPH_SCHEMA, NATIVE_VNEXT_GRAPH_SCHEMA

    reserved = lane in {"reserved", "reserved-records", "direct-records"}
    record = lane in {"records", "audience-records", "reserved-records", "direct-records"}
    if lane in {"reserved", "reserved-records"}:
        from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as source
        monkeypatch.setattr(source, "_genesis_repository", lambda repo: repo)
    token = token_urlsafe(32)
    for key, value in {
        WORLD_GRAPH_AUTHORITY_DATABASE_URL_ENV: native_core_dsn,
        "DMB_MANAGED_WORLD_DATA_ROOT": str(tmp_path),
        "DMB_DEPLOYMENT_ENVIRONMENT": "local",
        "DMB_AUTH_MODE": "local_operator",
        "DMB_AGENT_GRAPH_AUTH_ENVIRONMENT": "local",
        "DMB_AGENT_GRAPH_AUTH_MODE": "local_operator",
        "DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN": token,
        "DMB_GRAPH_REVIEW_PREPARE_BINDING_KEY": token_urlsafe(32),
    }.items():
        monkeypatch.setenv(key, value)
    world = create_world_container(name="PDF Event fixture")
    space = world.native_graph_binding.native_world_id
    repo = native.repository()
    if not reserved:
        initialize_empty_knowledge_space(
            repository=repo, space_id=space, initialization_id="pdf-event-fixture",
            created_at=NOW, domain_contract=dungeonbuddy_world_domain_contract(),
            semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(),
            graph_schema=NATIVE_AUDIENCE_GRAPH_SCHEMA if lane == "audience-records" else NATIVE_VNEXT_GRAPH_SCHEMA,
        )
        binding = NativeGraphBindingRecord(
            native_world_id=space, status="active", binding_version=1,
            validated_at=datetime.now(UTC).isoformat(),
            validated_head_revision_id=repo.get_head(space).head_revision_id,
        )
        stored = catalog_owner.get_world(world.world_id)
        catalog_owner.save_world(
            world.model_copy(update={"native_graph_binding": binding}),
            expected_revision=stored.revision,
        )
    pdf = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=300)
    writer.write(pdf)
    auth = {"Authorization": f"Bearer {token}"}
    app = FastAPI()
    app.include_router(agent.router)
    app.include_router(pdf_adventure_events.router)
    app.include_router(native_graph_inspection.router)
    source = f"/agent/worlds/{world.world_id}/build-pdf-sources"
    events = f"/api/live/worlds/{world.world_id}/pdf-adventure-events"
    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        upload = client.post(source, params={"admission_id": str(uuid4())},
            content=pdf.getvalue(), headers=auth | {
                "Content-Type": "application/pdf", "X-Pdf-Created-At": NOW.isoformat(),
            })
        assert upload.status_code == 200, upload.text
        assert upload.json()["content_sha256"] == sha256(pdf.getvalue()).hexdigest()
        region = upload.json() | {"page": 1, "left": 0, "top": 0, "right": 1, "bottom": 1}
        draft = {"operation_id": str(uuid4()), "region": region,
                 "name": "Alarm", "description": "The bell calls the villagers."}
        assert client.post(events + "/prepare", json=draft).status_code == 401
        if lane == "reserved":
            from apps.live_control_server.services import pdf_adventure_event_review as review_service
            from tests.test_record_statement_write import convert_lane

            genesis = repo.get_head(space)
            refused = client.post(events + "/prepare", json=draft, headers=auth)
            assert refused.status_code == 409, refused.text
            assert repo.get_head(space) == genesis
            with monkeypatch.context() as legacy:
                legacy.setattr(review_service, "_check_reserved_parent", lambda *_: None)
                old_review = client.post(events + "/prepare", json=draft, headers=auth)
            assert old_review.status_code == 200, old_review.text
            prepared = old_review.json()
            parent = repo.get_head(space)
            refused = client.post(events + "/confirm", json=prepared, headers=auth)
            assert refused.status_code == 409, refused.text
            assert repo.get_head(space) == parent
            with monkeypatch.context() as legacy:
                legacy.setattr(review_service, "_check_reserved_parent", lambda *_: None)
                # Simulate an older release committing before activation was acknowledged.
                interrupted = client.post(events + "/confirm", json=prepared, headers=auth)
            assert interrupted.status_code == 503, interrupted.text
            committed = repo.get_head(space)
            assert committed != parent
            assert catalog_owner.get_world(world.world_id).record.native_graph_binding.status == "provisioning"
            convert_lane(repo.record_database, space, committed.head_revision_id)
            replayed = client.post(events + "/confirm", json=prepared, headers=auth)
            assert replayed.status_code == 200, replayed.text
            assert replayed.json()["replayed"] is True
            assert replayed.json()["published_revision_id"] == committed.head_revision_id
            assert repo.get_head(space) == committed
            assert catalog_owner.get_world(world.world_id).record.native_graph_binding.status == "active"
            return
        if record:
            from tests.test_record_statement_write import convert_lane
            if lane != "direct-records":
                convert_lane(repo.record_database, space, repo.get_head(space).head_revision_id)
            monkeypatch.setattr(native, "access_context", lambda *_: pytest.fail("whole graph access"))
            monkeypatch.setattr(native._GraphRepository, "get_revision", lambda *_: pytest.fail("snapshot load"))
        before = repo.get_head(space)
        with monkeypatch.context() as without_signing:
            without_signing.delenv("DMB_GRAPH_REVIEW_PREPARE_BINDING_KEY")
            unavailable = client.post(events + "/prepare", json=draft, headers=auth)
        assert unavailable.status_code == 503, unavailable.text
        assert unavailable.json()["detail"]["code"] == "authority_unavailable"
        assert repo.get_head(space) == before
        if reserved and record:
            from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as owner
            with monkeypatch.context() as mismatch:
                original_id = owner._stable_id
                mismatch.setattr(owner, "_stable_id", lambda kind, *args: (
                    "different" if kind == "dmb-world-genesis" else original_id(kind, *args)
                ))
                rejected = client.post(events + "/prepare", json=draft, headers=auth)
                assert rejected.status_code == 409, rejected.text
                assert repo.get_head(space) == before
        wrong = draft | {"region": region | {"content_sha256": "0" * 64}}
        assert client.post(events + "/prepare", json=wrong, headers=auth).status_code == 409
        if record:
            from dungeonmind.infrastructure.postgres import record_pdf_region
            with monkeypatch.context() as change:
                original_bind = record_pdf_region._bind
                original_authorize = pdf_adventure_events.require_build_pdf_access
                revoked = False

                def revoke_after_bind(*args):
                    nonlocal revoked
                    result = original_bind(*args)
                    revoked = True
                    return result

                def authorize_record(request, world_id):
                    if revoked:
                        raise pdf_adventure_events.HTTPException(403)
                    return original_authorize(request, world_id)

                change.setattr(record_pdf_region, "_bind", revoke_after_bind)
                change.setattr(pdf_adventure_events, "require_build_pdf_access", authorize_record)
                denied = client.post(events + "/prepare", json=draft, headers=auth)
                assert denied.status_code == 403, denied.text
                assert repo.get_head(space) == before
        for boundary in (() if record else ("source", "parent")):
            with monkeypatch.context() as change:
                source_reads = 0
                revoked = False
                original_revision = repo.get_revision
                original_load = repo.get_native_pdf_source
                original_authorize = pdf_adventure_events.require_build_pdf_access

                def load_source(*args):
                    nonlocal source_reads, revoked
                    source = original_load(*args)
                    source_reads += 1
                    if boundary == "source" and source_reads == 2:
                        revoked = True
                    return source

                def read_revision(*args):
                    nonlocal revoked
                    result = original_revision(*args)
                    if boundary == "parent" and source_reads == 2:
                        revoked = True
                    return result

                def authorize(request, world_id):
                    if revoked:
                        raise pdf_adventure_events.HTTPException(403)
                    return original_authorize(request, world_id)

                change.setattr(native, "repository", lambda: repo)
                change.setattr(repo, "get_native_pdf_source", load_source)
                change.setattr(repo, "get_revision", read_revision)
                change.setattr(pdf_adventure_events, "require_build_pdf_access", authorize)
                denied = client.post(events + "/prepare", json=draft, headers=auth)
                assert denied.status_code == 403, denied.text
                assert source_reads == 2
                assert repo.get_head(space) == before
        review = client.post(events + "/prepare", json=draft, headers=auth)
        assert review.status_code == 200, review.text
        packet = review.json()
        if record:
            from apps.live_control_server.services import record_pdf_evidence as records
            from dungeonmind.domain.errors import PersistenceUnavailableError

            for fault, status in ((PermissionError(), 409), (PersistenceUnavailableError("offline"), 503)):
                with monkeypatch.context() as change:
                    def fail_read(*args, **kwargs):
                        raise fault
                    change.setattr(records, "read_record_preparation", fail_read)
                    failed = client.post(events + "/prepare", json=draft, headers=auth)
                    assert failed.status_code == status, failed.text
            if reserved:
                # An interrupted attempt and another region on the same upload
                # move the parent without changing the source epoch.
                with monkeypatch.context() as offline:
                    def unavailable(*args, **kwargs):
                        raise PersistenceUnavailableError("offline")
                    offline.setattr(records.WorldChangeCommitter, "commit_prepared_change", unavailable)
                    failed = client.post(events + "/confirm", json=packet, headers=auth)
                    assert failed.status_code == 503, failed.text
                other_region = draft | {"operation_id": str(uuid4()), "region": region | {"right": 0.5}}
                other = client.post(events + "/prepare", json=other_region, headers=auth)
                assert other.status_code == 200, other.text
                current = repo.get_head(space)
                stale = client.post(events + "/confirm", json=packet, headers=auth)
                assert stale.status_code == 409, stale.text
                assert stale.json()["detail"]["code"] == "pdf_review_unpublished"
                assert repo.get_head(space) == current
                refreshed = client.post(events + "/prepare", json=draft, headers=auth)
                assert refreshed.status_code == 200, refreshed.text
                packet = refreshed.json()
            # Another upload changes the authority epoch without changing the graph.
            stale_head = repo.get_head(space)
            another = client.post(source, params={"admission_id": str(uuid4())},
                content=pdf.getvalue(), headers=auth | {
                    "Content-Type": "application/pdf", "X-Pdf-Created-At": NOW.isoformat(),
                })
            assert another.status_code == 200, another.text
            stale = client.post(events + "/confirm", json=packet, headers=auth)
            assert stale.status_code == 409, stale.text
            assert stale.json()["detail"]["code"] == "pdf_review_unpublished"
            assert repo.get_head(space) == stale_head
            refreshed = client.post(events + "/prepare", json=draft, headers=auth)
            assert refreshed.status_code == 200, refreshed.text
            packet = refreshed.json()
            from dungeonmind.infrastructure.postgres.record_add import RecordAddCommand

            dispatch = RecordAddCommand.dispatch

            def upload_during_dispatch(*args):
                from dungeonmind.contracts.vnext.pdf_region import NativePdfSourceAdmissionV1
                repo.retain_native_pdf_source(NativePdfSourceAdmissionV1(
                    space_id=space, admission_id=str(uuid4()), created_at=NOW,
                    content_sha256=sha256(pdf.getvalue()).hexdigest(),
                    source_classification="dungeonbuddy.source:worldbuilding",
                    authority="primary", visibility={"kind": "public"},
                ), pdf.getvalue())
                return dispatch(*args)

            with monkeypatch.context() as race:
                race.setattr(RecordAddCommand, "dispatch", upload_during_dispatch)
                stale = client.post(events + "/confirm", json=packet, headers=auth)
                assert stale.status_code == 409, stale.text
                assert stale.json()["detail"]["code"] == "pdf_review_unpublished"
                assert repo.get_head(space) == stale_head
            refreshed = client.post(events + "/prepare", json=draft, headers=auth)
            assert refreshed.status_code == 200, refreshed.text
            packet = refreshed.json()
        foreign_world = create_world_container(name="Unrelated PDF Event fixture")
        foreign_events = f"/api/live/worlds/{foreign_world.world_id}/pdf-adventure-events"
        foreign = client.post(foreign_events + "/confirm", json=packet, headers=auth)
        assert foreign.status_code == 409, foreign.text
        foreign_space = foreign_world.native_graph_binding.native_world_id
        assert repo.get_head(foreign_space) is None
        before = repo.get_head(space).head_revision_id
        if reserved and record:
            from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as owner
            with monkeypatch.context() as mismatch:
                original_id = owner._stable_id
                mismatch.setattr(owner, "_stable_id", lambda kind, *args: (
                    "different" if kind == "dmb-world-genesis" else original_id(kind, *args)
                ))
                rejected = client.post(events + "/confirm", json=packet, headers=auth)
                assert rejected.status_code == 409, rejected.text
                assert repo.get_head(space).head_revision_id == before
        tampered = packet | {"draft": draft | {"name": "Changed"}}
        assert client.post(events + "/confirm", json=tampered, headers=auth).status_code == 409
        assert repo.get_head(space).head_revision_id == before
        with monkeypatch.context() as change:
            revoked = False
            original_descriptors = native.descriptors
            original_authorize = pdf_adventure_events.require_build_pdf_access

            def descriptors(*args):
                nonlocal revoked
                result = original_descriptors(*args)
                revoked = True
                return result

            def authorize(request, world_id):
                if revoked:
                    raise pdf_adventure_events.HTTPException(403)
                return original_authorize(request, world_id)

            if record:
                from dungeonmind.infrastructure.postgres.record_add import RecordAddCommand
                dispatch = RecordAddCommand.dispatch

                def revoke_at_dispatch(*args):
                    nonlocal revoked
                    revoked = True
                    return dispatch(*args)

                change.setattr(RecordAddCommand, "dispatch", revoke_at_dispatch)
            else:
                change.setattr(native, "descriptors", descriptors)
            change.setattr(pdf_adventure_events, "require_build_pdf_access", authorize)
            denied = client.post(events + "/confirm", json=packet, headers=auth)
            assert denied.status_code == 403, denied.text
            assert repo.get_head(space).head_revision_id == before
        if reserved:
            from apps.live_control_server.services import world_graph_binding
            assert catalog_owner.get_world(world.world_id).record.native_graph_binding.status == "provisioning"

            def interrupt_catalog(*args, **kwargs):
                raise world_graph_binding.WorldGraphBindingError("Simulated catalog conflict")

            with monkeypatch.context() as failure:
                failure.setattr(world_graph_binding, "_save_binding_record", interrupt_catalog)
                interrupted = client.post(events + "/confirm", json=packet, headers=auth)
                assert interrupted.status_code == 503, interrupted.text
                assert interrupted.json()["detail"]["code"] == "event_publication_outcome_unknown"
            saved_head = repo.get_head(space).head_revision_id
            assert saved_head != before
            assert catalog_owner.get_world(world.world_id).record.native_graph_binding.status == "provisioning"
            from apps.live_control_server.services.managed_world_graph_projection import resolve_managed_source_identity

            identity = resolve_managed_source_identity(world.world_id)
            if record:
                second = draft | {"operation_id": str(uuid4()), "name": "Different event"}
                denied = client.post(events + "/prepare", json=second, headers=auth)
                assert denied.status_code == 409, denied.text
                assert repo.get_head(space).head_revision_id == saved_head
            for supplied_identity, revision, message in (
                (replace(identity, provisioning_id="provision:" + "0" * 32), saved_head, "reservation changed"),
                (identity, "rev:unrelated", "does not descend"),
            ):
                with pytest.raises(world_graph_binding.WorldGraphBindingError, match=message):
                    world_graph_binding.activate_native_source_graph(
                        world.world_id, identity=supplied_identity,
                        repository=repo, published_revision_id=revision,
                    )
                assert catalog_owner.get_world(world.world_id).record.native_graph_binding.status == "provisioning"
                assert repo.get_head(space).head_revision_id == saved_head
        if record and not reserved:
            from dungeonmind.domain.errors import PersistenceUnavailableError
            with monkeypatch.context() as failure:
                read = RecordAddCommand.read

                def lost(*args):
                    value = read(*args)
                    if value is not None:
                        raise PersistenceUnavailableError("reply lost")
                    return value

                failure.setattr(RecordAddCommand, "read", lost)
                interrupted = client.post(events + "/confirm", json=packet, headers=auth)
                assert interrupted.status_code == 503, interrupted.text
                saved_head = repo.get_head(space).head_revision_id
                assert saved_head != before
        committed = client.post(events + "/confirm", json=packet, headers=auth)
        assert committed.status_code == 200, committed.text
        receipt = committed.json()
        if reserved or record:
            assert receipt["replayed"]
            assert receipt["published_revision_id"] == saved_head
            assert catalog_owner.get_world(world.world_id).record.native_graph_binding.status == "active"
        retry = client.post(events + "/confirm", json=packet, headers=auth)
        assert retry.status_code == 200, retry.text
        assert retry.json() == receipt | {"replayed": True}
        assert repo.get_head(space).head_revision_id == receipt["published_revision_id"]
        if record:
            duplicate = client.post(events + "/prepare", json=draft, headers=auth)
            assert duplicate.status_code == 409, duplicate.text
        pin = InspectionPin(managed_world_id=world.world_id, native_world_id=space,
            binding_version=1, revision_id=receipt["published_revision_id"])
        principal = NativeGraphPrincipal(subject="local_operator", role="gm", auth_method="local_operator")
        if record:
            from apps.live_control_server.services.native_graph_inspection import read_assertion
            from apps.live_control_server.services import record_pdf_evidence as records

            head = records.current(repo, space, lambda: None)
            publication = records.existing(repo, head, receipt["publication_id"], "event", lambda: None)
            assertion_id = next(item.durable_id for item in publication.prospective_result.results
                                if item.client_op_id == "event.description")
            assertion = read_assertion(pin, principal, assertion_id)["assertion"]
            assert assertion["subject_entity_id"] == receipt["node_id"]
            assert assertion["predicate"] == "dnd5e:summary"
        else:
            assertion = next(row for row in catalog(pin, principal)["assertions"]
                if row["subject_entity_id"] == receipt["node_id"] and row["predicate"] == "dnd5e:summary")
        assert assertion["metadata"]["claim_mode"] == "dungeonbuddy.claim:plan"
        verified = client.post("/api/live/native-graph-inspection/read", headers=auth, json={
            "scope": pin.model_dump(mode="json"),
            "selection": {"kind": "source", "assertion_id": assertion["assertion_id"],
                          "evidence_ref_id": receipt["evidence_ref_id"]},
        })
        assert verified.status_code == 200, verified.text
        assert verified.json()["region"] == packet["draft"]["region"]
        if not record:
            from tests.test_record_statement_write import convert_lane
            convert_lane(repo.record_database, space, receipt["published_revision_id"])
            recovered = client.post(events + "/confirm", json=packet, headers=auth)
            assert recovered.status_code == 200, recovered.text
            assert recovered.json() == receipt | {"replayed": True}
        if record:
            from apps.live_control_server.integrations.worldkeeper.record_graph_review import restore_pdf_review
            witness = restore_pdf_review(packet["prepared"]["review"]).evidence_witnesses[0]
        else:
            from apps.live_control_server.integrations.worldkeeper.registry_standing_consumer import decode_prepared
            witness = decode_prepared(packet["prepared"]).evidence_witnesses[0]
        def withdraw():
            repo.withdraw_native_source(
                space_id=space, source_artifact_id=witness.source_artifact_id,
                source_revision_id=witness.source_revision_id,
            )

        if record:
            with monkeypatch.context() as change:
                original_binding = native.binding

                def withdraw_during_readback(target):
                    value = original_binding(target)
                    withdraw()
                    return value

                change.setattr(native, "binding", withdraw_during_readback)
                refused = client.post(events + "/confirm", json=packet, headers=auth)
                assert refused.status_code in (409, 503), refused.text
                assert receipt["node_id"] not in refused.text
            refused = client.post(events + "/confirm", json=packet, headers=auth)
        else:
            service = pdf_adventure_events.service
            original_read = service.get_prospective_publication
            for boundary, status in (("owner", 403), ("source", 409)):
                with monkeypatch.context() as change:
                    revoked = False

                    def after_read(*args, **kwargs):
                        nonlocal revoked
                        saved = original_read(*args, **kwargs)
                        if boundary == "owner":
                            revoked = True
                        else:
                            withdraw()
                        return saved

                    def authorize_reply(request, world_id):
                        if revoked:
                            raise pdf_adventure_events.HTTPException(403)
                        return original_authorize(request, world_id)

                    change.setattr(service, "get_prospective_publication", after_read)
                    change.setattr(pdf_adventure_events, "require_build_pdf_access", authorize_reply)
                    refused = client.post(events + "/confirm", json=packet, headers=auth)
                    assert refused.status_code == status, refused.text
                    assert receipt["node_id"] not in refused.text
        assert refused.status_code in (409, 503), refused.text
        assert receipt["node_id"] not in refused.text
        assert repo.get_head(space).head_revision_id == receipt["published_revision_id"]
        assert b64decode(verified.json()["png_base64"]).startswith(b"\x89PNG\r\n\x1a\n")


def test_missing_signing_authority_is_reported_unavailable(monkeypatch):
    from fastapi import HTTPException
    import pytest
    from apps.live_control_server.services.graph_object_authoring_prepare import sign_publication_intent

    monkeypatch.delenv("DMB_GRAPH_REVIEW_PREPARE_BINDING_KEY", raising=False)
    principal = NativeGraphPrincipal(subject="local_operator", role="gm", auth_method="local_operator")
    monkeypatch.setattr(pdf_adventure_events, "require_build_pdf_access", lambda *_: principal)

    def sign(*_args, authorize_write):
        authorize_write()
        return sign_publication_intent({})

    with pytest.raises(HTTPException) as caught:
        pdf_adventure_events._invoke(sign, "fixture-world", None, None)
    assert caught.value.status_code == 503
    assert caught.value.detail["code"] == "authority_unavailable"


@pytest.mark.parametrize("migrated", [False, True])
def test_pdf_event_intent_commits_and_replays_on_pinned_graph_schema(migrated):
    from types import SimpleNamespace

    from dungeonmind.application.vnext.audience_migration import publish_audience_graph_migration
    from dungeonmind.application.vnext.native_source_access import NativeParsedRevisionCache
    from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL

    from apps.live_control_server.integrations.worldkeeper import registry_standing_consumer as transport
    from apps.live_control_server.services.pdf_adventure_event_review import _intent
    from tests import test_governed_native_source_publication_adoption as fixture

    case = fixture.setup()
    if migrated:
        publish_audience_graph_migration(
            case.repo, space_id=case.space,
            expected_parent_revision_id=case.repo.get_head(case.space).head_revision_id,
            domain_contract=case.domain, publication_id="pdf-event-migration",
            created_at=fixture.NOW, gm_label=GM_LABEL, player_label=PLAYER_LABEL,
        )
    evidence_id = case.root.bindings[0].evidence_ref_id
    draft = SimpleNamespace(name="Alarm", description="The bell calls the villagers.")
    runtime = transport.runtime(
        case.repo, case.domain, case.profile, now=fixture.NOW, operation_id="pdf-event-schema",
    )
    intent = _intent(case.space, draft, evidence_id, audience_schema=migrated)
    encoded = transport.encode_prepared(runtime.prepare_change(intent))
    assert encoded["schema"] == (transport.AUDIENCE_CODEC if migrated else transport.CODEC)
    prepared = transport.decode_prepared(encoded)
    assert prepared.prepared_operations == intent.operations
    published = runtime.commit_prepared_change(prepared, "event-owner")
    assert runtime.commit_prepared_change(prepared, "event-owner") == published
    stored = case.repo.get_revision(case.space, published.child_revision_id)
    parsed = NativeParsedRevisionCache().parse(stored)
    assertions = [native.assertion_contract(value) for value in parsed.assertions_by_id.values()]
    assert len(assertions) == 3
    for assertion in assertions:
        metadata = assertion.metadata.model_dump(mode="json")
        assert metadata["claim_mode"] == "dungeonbuddy.claim:plan"
        assert metadata["evidence_ref_ids"] == [evidence_id]
        assert metadata["visibility"]["labels"] == [GM_LABEL]
        if migrated:
            assert metadata["lifecycle"] == "active" and "standing" not in metadata
        else:
            assert metadata["standing"] == "provisional" and "lifecycle" not in metadata
