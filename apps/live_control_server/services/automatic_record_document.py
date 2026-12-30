"""Record-backed support and durable publication for saved document workers."""

from dataclasses import asdict, replace
from datetime import UTC, datetime
from functools import partial
from hashlib import sha256

from dungeonmind.application.vnext.admission import AlwaysAdmitPolicy
from dungeonmind.contracts.vnext.native_source import NativeSourceEvidenceExtensionV1
from dungeonmind.infrastructure.postgres.record_add import read_record_preparation
from dungeonmind.infrastructure.postgres.record_admission import RecordAdmissionSelection
from dungeonmind.infrastructure.postgres.record_assertion import RecordAssertionProjection
from dungeonmind.infrastructure.postgres.record_document import RecordDocumentUse
from dungeonmind.infrastructure.postgres.record_extension import RecordExtensionCommand
from dungeonmind.infrastructure.postgres.record_extension_routing import resolve_record_extension_if_active
from dungeonmind.infrastructure.postgres.record_head import read_record_head_if_active
from dungeonmind.infrastructure.postgres.record_intervals import read_record_intervals_if_active
from worldkeeper.application.commit import CommitAuthorityIntegrityFailure, WorldChangeCommitter
from worldkeeper.application.preparation import WorldChangePreparer
from worldkeeper.integrations.dungeonmind import compile_prepared_change_to_dungeonmind
from worldkeeper.integrations.dungeonmind.record_commit import DungeonMindRecordCommitAuthority
from worldkeeper.integrations.dungeonmind.record_prepare import DungeonMindRecordPreparationAuthority

from graph_memory.vnext.domain_runtime import (
    DUNGEONBUDDY_POLICY_ID, DungeonBuddyVNextProjectionInput, build_dungeonbuddy_projection_request,
    resolve_dungeonbuddy_descriptors,
)

from ..integrations.dungeonmind import native_registry_source as native
from ..integrations.dungeonmind import record_document_source as records
from ..integrations.worldkeeper import record_graph_review as codec
from ..integrations.worldkeeper import registry_standing_consumer as transport


def _allowed(binding):
    if native.binding(binding["managed_world_id"]) != binding:
        from .automatic_markdown_commit import AutomaticPublicationBindingChanged
        raise AutomaticPublicationBindingChanged("Document World binding changed")
    return True


def current(repo, binding):
    if type(repo) not in (native._GraphRepository, native.GraphReadRepository):
        return None
    space = binding["native_world_id"]
    return read_record_head_if_active(
        repo.record_database, space_id=space, expected_revision_id=None,
        authorize=lambda _, world, revision: world == space and revision is None and _allowed(binding),
    )


def projection(head, campaign=None):
    domain, profile = resolve_dungeonbuddy_descriptors(
        domain_ref=head.domain_contract_ref, profile_ref=head.semantic_profile_ref,
    )
    request = build_dungeonbuddy_projection_request(
        DungeonBuddyVNextProjectionInput(
            world_id=head.space_id, revision_id=head.revision_id, role="gm",
            scope_mode="campaign" if campaign else "world", campaign_id=campaign,
        ), graph_schema=head.graph_schema,
    )
    return RecordAssertionProjection(
        request, domain, profile, AlwaysAdmitPolicy(policy_id=DUNGEONBUDDY_POLICY_ID)
    )


def _selection(admission, head):
    if admission.space_id != head.space_id or admission.state != "admitted":
        raise ValueError("Expected an admitted document in this World")
    return RecordAdmissionSelection(
        head.space_id, head.revision_id, head.source_epoch, admission.admission_id,
        admission.evidence_ref_id, admission.source_artifact_id, admission.source_revision_id,
        admission.body_sha256,
    )


def _resolve(repo, pin, spans, *, allowed, role="support"):
    """Standard document consumers require support. Recap extensions explicitly request context."""
    from .automatic_markdown_evidence import AutomaticSupportRoleConflict

    pairs = tuple((s.start_byte, s.end_byte) for s in spans)
    existing = read_record_intervals_if_active(
        repo.record_database, selection=pin, intervals=pairs,
        authorize=lambda _, chosen, ranges: chosen == pin and ranges == pairs and allowed(),
        project=projection, source_projection=native.project_current_document_sources,
    )
    if existing is None:
        raise ValueError("Document storage changed")
    indexed = {(ref.start_byte, ref.end_byte): ref for ref in existing}
    used = {}
    missing = []
    for span, pair in zip(spans, pairs, strict=True):
        ref = indexed.get(pair)
        if span.evidence_role != role or (ref and ref.evidence_role != role):
            raise AutomaticSupportRoleConflict("Exact passage has another evidence role")
        if ref is None:
            missing.append(span)
        elif ref.slice_sha256 != span.expected_slice_sha256:
            raise ValueError("Document passage digest differs")
        else:
            used[span.client_ref] = ref.evidence_ref_id
    return used, missing


def register(repo, admission, spans, binding, head):
    """Called under the exact saved page fence. A lost reply reopens the same intervals."""
    return register_intervals(repo, admission, spans, head,
                              allowed=lambda: _allowed(binding), refresh=lambda: current(repo, binding))


def register_intervals(repo, admission, spans, head, *, allowed, refresh):
    """Reuse authorized intervals without requiring an active Graph for source-only saves."""
    pin, used = _register_intervals(repo, _selection(admission, head), spans, allowed=allowed,
                                    refresh=refresh, role="support")
    return {
        "space_id": pin.space_id, "revision_id": pin.revision_id, "source_epoch": pin.source_epoch,
        "document_selection": asdict(pin),
    }, frozenset(used.values())


def _register_intervals(repo, pin, spans, *, allowed, refresh, role):
    from .automatic_markdown_commit import AutomaticPublicationPinChanged

    used, missing = _resolve(repo, pin, spans, allowed=allowed, role=role)
    if missing:
        packet = [pin.admission_id, [span.model_dump(mode="json") for span in missing]]
        prefix = "automatic-markdown-support:" if role == "support" else "recap-context:"
        operation = prefix + sha256(transport.canonical(packet)).hexdigest()
        request = NativeSourceEvidenceExtensionV1(
            space_id=pin.space_id, extension_id=operation, original_admission_id=pin.admission_id,
            source_artifact_id=pin.source_artifact_id, source_revision_id=pin.source_revision_id,
            expected_body_sha256=pin.body_sha256, expected_parent_revision_id=pin.revision_id,
            expected_source_authority_epoch=pin.source_epoch, created_at=datetime.now(UTC), spans=missing,
        )
        db = repo.record_database
        command = resolve_record_extension_if_active(
            db, request=request, authorize=lambda _, req: req == request and allowed(),
            project=projection, source_projection=native.project_current_document_sources,
        )
        if not isinstance(command, RecordExtensionCommand) or command.request != request:
            raise ValueError("Unexpected saved document extension")
        intent = command.prepare(db)
        command.dispatch(db, intent)
        receipt = command.read(db, intent)
        head = refresh()
        if (receipt is None or head is None or receipt.extension_id != operation
                or head.revision_id != receipt.publication_receipt.published_revision_id
                or head.source_epoch != receipt.source_authority_epoch):
            raise AutomaticPublicationPinChanged("Document changed during passage registration")
        if head.space_id != pin.space_id:
            raise AutomaticPublicationPinChanged("World changed during passage registration")
        pin = replace(pin, revision_id=head.revision_id, source_epoch=head.source_epoch)
        expected = used | {item.client_ref: item.evidence_ref_id for item in receipt.bindings}
        used, missing = _resolve(repo, pin, spans, allowed=allowed, role=role)
        if missing or used != expected:
            raise ValueError("Document support readback differs")
    if len(used) != len(spans) or len(set(used.values())) != len(spans):
        raise ValueError("Ambiguous document support")
    return pin, used


def _source(context, binding, ids):
    pin = RecordAdmissionSelection(**context["document_selection"])
    if (pin.space_id, pin.revision_id, pin.source_epoch) != (
        context["space_id"], context["revision_id"], context["source_epoch"]
    ) or pin.space_id != binding["native_world_id"]:
        raise ValueError("Document selection differs from publication context")

    primary = ids
    companions = []
    for entry in context.get("companion_documents", ()):
        other = RecordAdmissionSelection(**entry["selection"])
        keys = frozenset(entry["evidence_ref_ids"])
        if (not keys or not keys < primary or len(keys) != len(entry["evidence_ref_ids"])
                or (other.space_id, other.revision_id, other.source_epoch)
                != (pin.space_id, pin.revision_id, pin.source_epoch)):
            raise ValueError("Invalid companion document selection")
        primary = primary - keys
        companions.append((other, keys))

    def allowed(_, selected, keys):
        return (selected, keys) in ((pin, primary), *companions) and _allowed(binding)

    return RecordDocumentUse(pin, ids, allowed, allowed, companions=tuple(companions))


def prepare(repo, binding, context, operation_id, change, ids):
    source = _source(context, binding, ids)
    pin = source.selection
    db = repo.record_database
    intent = source.prepare(db)
    reader = partial(
        read_record_preparation, db, source=source,
        authorize=lambda _, lookup: lookup.evidence_ids == ids and _allowed(binding),
    )
    domain, profile = native.descriptors(repo, pin.space_id, pin.revision_id)
    prepared = WorldChangePreparer(
        authority=DungeonMindRecordPreparationAuthority(reader, pin.revision_id, intent),
        domain_contract=domain, semantic_profile=profile, clock=lambda: datetime.now(UTC),
        prepared_id_factory=lambda: operation_id,
    ).prepare_change(change)
    if prepared.prepared_operations != change.operations:
        raise ValueError("Prepared document operations differ")
    return codec.encode_record_review(prepared, document=True)


def commit(repo, binding, context, packet, source_fence, producer, operation_id, *, confirmed_by=None, recover_only=False):
    from .automatic_markdown_commit import AutomaticPublicationPinChanged

    prepared = codec.restore_document_review(packet)
    if (prepared.producer != producer or prepared.prepared_change_id != operation_id
            or prepared.dungeonmind_publication_id != operation_id):
        raise ValueError("Document operation identity differs")
    source = _source(context, binding, frozenset(e.evidence_ref_id for e in prepared.evidence_witnesses))
    pin = source.selection
    plan = compile_prepared_change_to_dungeonmind(prepared)
    expected = plan.prospective_contribution.model_dump_json()
    authority = DungeonMindRecordCommitAuthority(
        repo.record_database, source,
        lambda _, contribution: contribution.model_dump_json() == expected and _allowed(binding),
    )
    try:
        prior = authority.read_prepared_change(prepared)
    except CommitAuthorityIntegrityFailure:
        receipt = records.receipt(repo, pin.space_id, pin.admission_id, lambda: _allowed(binding))
        if receipt is None:
            raise
        try:
            past = authority.read_withdrawn_change(prepared, source_receipt=receipt)
        except CommitAuthorityIntegrityFailure:
            # A different document can advance the epoch before this packet
            # is dispatched. A stale pin prevents any later first dispatch.
            # Only a confirmed miss can discard the operation. An unreadable
            # or conflicting receipt leaves the original packet recoverable.
            head = current(repo, binding)
            if (head is not None and head.source_epoch > pin.source_epoch
                    and repo.get_publication_receipt(pin.space_id, operation_id) is None):
                raise AutomaticPublicationPinChanged("Document source authority changed") from None
            raise
        if past is None:
            raise AutomaticPublicationPinChanged("Document support was withdrawn")
        return past.committed
    if prior is not None or recover_only:
        return prior
    if source.companions:
        from .corpus_support import SavedPages
        if not isinstance(source_fence, SavedPages) or not source_fence.covers(source):
            raise ValueError("First publication requires the reviewed saved revisions")
    with source_fence():
        head = current(repo, binding)
        if head is None or (head.revision_id, head.source_epoch) != (pin.revision_id, pin.source_epoch):
            prior = authority.read_prepared_change(prepared)
            if prior is not None:
                return prior
            raise AutomaticPublicationPinChanged("Document or Graph changed before publication")
        return WorldChangeCommitter(authority).commit_prepared_change(prepared, confirmed_by if confirmed_by is not None else producer)
