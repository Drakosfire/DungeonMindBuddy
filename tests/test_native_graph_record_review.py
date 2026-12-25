"""Record review replay and rejection at the Buddy/WorldKeeper boundary."""

import json
from dataclasses import replace

import pytest
from worldkeeper.application import contracts as wk
from worldkeeper.integrations.dungeonmind import compute_prepared_plan_digest

from apps.live_control_server.integrations.worldkeeper import (
    record_graph_review as review,
    registry_standing_consumer as snapshot,
)
from apps.live_control_server.services import native_graph_explorer as graph
from tests import test_governed_native_source_publication_adoption as fixture


def _review(audience):
    case = fixture.setup()
    intent = graph._intent(
        dict(
            kind="create_object",
            name="Iris",
            object_kind="person",
            expected_revision_id=case.root.published_revision_id,
        ),
        case.root.bindings[0].evidence_ref_id,
        case.space,
        case.profile,
        audience_schema=audience,
        principal_subject="editor",
    )
    runtime = snapshot.runtime(
        case.repo, case.domain, case.profile, now=fixture.NOW, operation_id="change:one"
    )
    return case, intent, runtime.prepare_change(intent)


def test_snapshot_review_stays_separate_on_either_dependency():
    case, intent, prepared = _review(False)
    packet = snapshot.encode_prepared(prepared)
    assert snapshot.decode_prepared(packet) == prepared
    with pytest.raises(ValueError):
        review.encode_record_review(prepared)
    for bad in (packet, {"schema": review.CODEC}):
        with pytest.raises(ValueError):
            review.decode_record_review(
                bad,
                publication_id="change:one",
                intent=intent,
                source_receipt=None,
                domain_contract=case.domain,
                semantic_profile=case.profile,
            )


@pytest.fixture(params=[False, True], ids=["standing", "audience"])
def record(request):
    if not hasattr(wk, "RecordParentProof"):
        pytest.skip("record proof tests run with the WorldKeeper record candidate")
    from dungeonmind.application.vnext.record_revision import record_revision_id
    from dungeonmind.contracts.vnext.native_source import NativeSourceAdmissionReceiptV2
    from dungeonmind.contracts.vnext.publication import KnowledgePublicationReceiptV2

    case, intent, original = _review(request.param)
    root = case.root
    header = "d" * 64
    publication = KnowledgePublicationReceiptV2(
        schema_version="dm_knowledge_publication_receipt_v2",
        space_id=root.space_id,
        publication_id=root.admission_id,
        command_sha256="b" * 64,
        expected_parent_revision_id=root.publication_receipt.expected_parent_revision_id,
        published_revision_id=record_revision_id(header),
        header_sha256=header,
        change_sha256="a" * 64,
        status="published",
    )
    source = NativeSourceAdmissionReceiptV2(
        schema_version="dm_native_source_admission_receipt_v2",
        publication_receipt=publication,
        source_authority_epoch=root.source_authority_epoch,
        source_artifact_id=root.source_artifact_id,
        source_revision_id=root.source_revision_id,
        origin=root.origin,
        bindings=root.bindings,
    )
    # Synthetic proof over a real WK preparation. The PostgreSQL probe creates
    # the actual source, parent and typed plan through the record adapters.
    prepared = replace(
        original,
        parent_graph_payload_sha256=None,
        expected_parent_revision_id=publication.published_revision_id,
        record_parent=wk.RecordParentProof(
            header, root.admission_id, publication.command_sha256, header
        ),
    )
    prepared = replace(
        prepared, compiled_plan_digest=compute_prepared_plan_digest(prepared)
    )
    packet = json.loads(snapshot.canonical(review.encode_record_review(prepared)))
    return (
        prepared,
        packet,
        dict(
            publication_id="change:one",
            intent=intent,
            source_receipt=source,
            domain_contract=case.domain,
            semantic_profile=case.profile,
        ),
    )


def test_exact_record_round_trip_and_snapshot_rejection(record):
    prepared, packet, context = record
    assert "parent_graph_payload_sha256" not in packet["fields"]
    assert review.decode_record_review(packet, **context) == prepared
    with pytest.raises(ValueError):
        snapshot.decode_prepared(packet)
    with pytest.raises(ValueError):
        snapshot.encode_prepared(prepared)
    with pytest.raises(ValueError):
        review.encode_record_review(
            replace(prepared, parent_graph_payload_sha256="a" * 64)
        )


def test_graph_rejects_a_later_parent_even_with_one_source_span(record):
    from dungeonmind.application.vnext.record_revision import record_revision_id

    prepared, _, context = record
    assert len(context["source_receipt"].bindings) == 1
    header = "e" * 64
    later = replace(
        prepared,
        expected_parent_revision_id=record_revision_id(header),
        record_parent=replace(prepared.record_parent, header_sha256=header),
    )
    later = replace(later, compiled_plan_digest=compute_prepared_plan_digest(later))
    with pytest.raises(ValueError, match="requested operation or source"):
        review.decode_record_review(review.encode_record_review(later), **context)


def test_graph_rejects_multiple_spans_even_at_the_immediate_parent(record):
    prepared, packet, context = record
    source = context["source_receipt"]
    assert prepared.expected_parent_revision_id == source.publication_receipt.published_revision_id
    selected, = source.bindings
    sibling = selected.model_copy(
        update={"client_ref": "other", "span_id": "other", "evidence_ref_id": "ev:other"}
    )
    source.bindings.append(sibling)
    with pytest.raises(ValueError, match="requested operation or source"):
        review.decode_record_review(packet, **context)


def test_recompiled_or_unrelated_review_cannot_replace_requested_change(record):
    prepared, packet, context = record
    source = context["source_receipt"]
    intent = context["intent"]
    other = replace(
        prepared, prepared_change_id="other", dungeonmind_publication_id="other"
    )
    other = replace(other, compiled_plan_digest=compute_prepared_plan_digest(other))
    with pytest.raises(ValueError, match="requested operation"):
        review.decode_record_review(review.encode_record_review(other), **context)
    for changes in [
        {
            "domain_contract": context["domain_contract"].model_copy(
                update={"domain_id": "foreign"}
            )
        },
        {"intent": replace(intent, space_id="foreign")},
        {"intent": replace(intent, producer="other")},
        {"intent": replace(intent, operations=())},
        {"source_receipt": source.model_copy(update={"source_revision_id": "other"})},
        {"source_receipt": source.model_copy(update={"bindings": []})},
        {
            "source_receipt": source.model_copy(
                update={
                    "publication_receipt": source.publication_receipt.model_copy(
                        update={"header_sha256": "f" * 64}
                    )
                }
            )
        },
    ]:
        with pytest.raises(ValueError):
            review.decode_record_review(packet, **(context | changes))


def test_closed_record_packet_and_compiled_digest(record):
    _, packet, context = record
    for key, bad in [
        ("schema", snapshot.CODEC),
        ("parent", dict(packet["parent"], source_command_sha256="e" * 64)),
        ("parent", dict(packet["parent"], extra=True)),
        ("parent", None),
        ("fields", dict(packet["fields"], parent_graph_payload_sha256=None)),
        (
            "fields",
            dict(packet["fields"], prepared_operations={"type": "unrecognized"}),
        ),
        ("fields", dict(packet["fields"], compiled_plan_digest="0" * 64)),
        (
            "fields",
            dict(packet["fields"], prospective_handles={"type": "tuple", "items": []}),
        ),
        (
            "fields",
            dict(packet["fields"], warnings={"type": "tuple", "items": ["changed"]}),
        ),
    ]:
        with pytest.raises(ValueError):
            review.decode_record_review(packet | {key: bad}, **context)


@pytest.mark.parametrize("field", ["uri", "locator", "source_locator", "line_ref"])
def test_resealed_review_cannot_add_a_location_to_authored_graph_text(record, field):
    prepared, _, context = record
    (witness,) = prepared.evidence_witnesses
    changed = replace(
        prepared, evidence_witnesses=(replace(witness, **{field: "elsewhere"}),)
    )
    changed = replace(
        changed, compiled_plan_digest=compute_prepared_plan_digest(changed)
    )
    with pytest.raises(ValueError, match="source evidence"):
        review.decode_record_review(review.encode_record_review(changed), **context)


def test_create_and_connect_requires_matching_evidence_on_each_claim(record):
    prepared, _, context = record
    receipt = context["source_receipt"]
    intent = graph._intent(
        dict(
            kind="create_and_connect",
            name="Iris",
            object_kind="person",
            expected_revision_id=receipt.publication_receipt.expected_parent_revision_id,
            existing_id="entity:place",
            new_object_end="target",
            predicate="visited",
        ),
        receipt.bindings[0].evidence_ref_id,
        prepared.space_id,
        context["semantic_profile"],
        audience_schema=isinstance(
            prepared.prepared_operations[0].facts[0].metadata,
            wk.AudienceAssertionMetadata,
        ),
        principal_subject="editor",
    )

    def packet(change):
        plan = replace(prepared, prepared_operations=change.operations)
        return review.encode_record_review(
            replace(plan, compiled_plan_digest=compute_prepared_plan_digest(plan))
        )

    recovered = review.decode_record_review(
        packet(intent), **(context | {"intent": intent})
    )
    assert recovered.prepared_operations == intent.operations
    obj, edge = intent.operations
    assert edge.target == wk.ResultOf(obj.client_op_id)
    wrong = replace(
        edge, metadata=replace(edge.metadata, evidence_ref_ids=("different",))
    )
    changed = replace(intent, operations=(obj, wrong))
    with pytest.raises(ValueError, match="source evidence"):
        review.decode_record_review(packet(changed), **(context | {"intent": changed}))


@pytest.fixture
def statement(record):
    from dataclasses import asdict

    from dungeonmind.application.vnext.record_revision import record_revision_id
    from dungeonmind.application.vnext.records import ParsedEvidenceRef
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceOriginV1
    from apps.live_control_server.integrations.worldkeeper import source_statements as mapping

    prepared, _, context = record
    source = context["source_receipt"]
    source.origin = NativeTextSourceOriginV1(namespace="test.document", object_id="source", revision_id="1")
    selected, = source.bindings
    source.bindings.insert(0, selected.model_copy(update={
        "client_ref": "other", "span_id": "other", "evidence_ref_id": "ev:other",
    }))
    audience = isinstance(prepared.prepared_operations[0].facts[0].metadata, wk.AudienceAssertionMetadata)
    clause = {
        "world": prepared.space_id, "campaign": "campaign",
        "logical_source": {"namespace": "test.document", "object_id": "source"},
    }
    payload = {
        "clause": clause, "referents": ["ent:target"], "reporter": "ent:reporter",
        "proof": {"source_admission_id": source.publication_receipt.publication_id,
                  "evidence_ref_id": selected.evidence_ref_id},
        "meaning": "Reported departure",
    }
    intent = mapping.intent(prepared.space_id, payload, selected.evidence_ref_id,
                            audience_schema=audience)
    operation = mapping.publication_id(clause)
    header = "e" * 64
    parent = record_revision_id(header)
    evidence = ParsedEvidenceRef(
        **asdict(prepared.evidence_witnesses[0]),
        can_open_source=True, can_highlight_span=True, domain_metadata=(),
    )
    plan = replace(
        prepared, prepared_change_id=operation, dungeonmind_publication_id=operation,
        prepared_operations=intent.operations, producer=intent.producer,
        expected_parent_revision_id=parent,
        record_parent=replace(prepared.record_parent, header_sha256=header),
        prospective_handles=(wk.ProspectiveHandle("statement"),),
    )
    plan = replace(plan, compiled_plan_digest=compute_prepared_plan_digest(plan))
    packet = json.loads(snapshot.canonical(review.encode_record_review(plan)))
    options = dict(
        payload=payload, parent_revision_id=parent, parent_header_sha256=header,
        evidence=evidence, audience_schema=audience, source_receipt=source,
        domain_contract=context["domain_contract"], semantic_profile=context["semantic_profile"],
    )
    return plan, packet, options, intent


def test_statement_review_reopens_the_selected_span_after_another_edit(statement):
    from apps.live_control_server.integrations.worldkeeper.record_statement_review import (
        decode_statement_review,
    )

    plan, packet, options, intent = statement
    assert decode_statement_review(packet, **options) == plan
    with pytest.raises(ValueError):
        review.decode_record_review(
            packet, publication_id=plan.prepared_change_id, intent=intent,
            source_receipt=options["source_receipt"], domain_contract=options["domain_contract"],
            semantic_profile=options["semantic_profile"],
        )


@pytest.mark.parametrize("field", [
    "parent_revision_id", "parent_header_sha256", "evidence_ref_id", "source_revision_id",
    "source_artifact_id", "source_span_ref_id", "evidence_role", "can_open_source",
    "can_highlight_span", "locator", "meaning", "reporter", "referents", "origin",
    "bindings", "command_sha256", "audience_schema",
])
def test_statement_review_refuses_changed_authority_or_intent(statement, field):
    from apps.live_control_server.integrations.worldkeeper.record_statement_review import (
        decode_statement_review,
    )

    _, packet, options, _ = statement
    receipt = options["source_receipt"]
    if field in {"parent_revision_id", "parent_header_sha256"}:
        options[field] = "f" * 64
    elif field == "audience_schema":
        options[field] = not options[field]
    elif field in {"meaning", "reporter", "referents"}:
        options["payload"][field] = ["ent:other"] if field == "referents" else "changed"
    elif field == "bindings":
        receipt.bindings.pop()
    elif field == "origin":
        receipt.origin.object_id = "other"
    elif field == "command_sha256":
        receipt.publication_receipt.command_sha256 = "1" * 64
    else:
        value = False if field.startswith("can_") else "other"
        options["evidence"] = replace(options["evidence"], **{field: value})
    with pytest.raises(ValueError):
        decode_statement_review(packet, **options)
