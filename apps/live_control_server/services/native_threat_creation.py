"""Native creature proposals via existing draft, Core admission and WK owners.

Core's deterministic publication receipt is the creation journal. No file-backed
publication ledger, alternative Graph store or new mechanics authority is added.
"""
from contextlib import contextmanager
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from hashlib import sha256

from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
from dungeonmind.contracts.vnext.common import LabelsAllVisibility
from dungeonmind.contracts.vnext.native_source import (
    NativeTextEvidenceSpanRequestV1, NativeTextSourceAdmissionV1, NativeTextSourceOriginV1,
)
from dungeonmind.contracts.vnext.prospective import KnowledgeProspectivePublication
from dungeonmind.contracts.vnext.publication import KnowledgePublicationReceipt
from dungeonmind.infrastructure.postgres.record_allocation import (
    RecordAllocationSelection, read_record_allocation_if_active,
)
from dungeonmind.infrastructure.postgres.record_admission import RecordAdmissionSelection
from worldkeeper.application import contracts as wk

from application_state.unit_of_work import unit_of_work
from application_state.world_catalog.purge import lock_world_publication
from apps.live_control_server.integrations.dungeonmind import record_document_source as records
from apps.live_control_server.integrations.worldkeeper.record_graph_review import restore_document_review
from . import automatic_record_document as document
from . import record_creature_pdf as creature_pdf
from . import record_pdf_evidence as pdf

from application_state.mechanics_revisions import service as revision_operations
from .native_pdf_evidence import reviewed_pdf_regions
from application_state.mechanics_revisions.types import PDF_REVIEW_PROVENANCE
from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError
from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from apps.live_control_server.integrations.worldkeeper import registry_standing_consumer as transport
from apps.live_control_server.models.native_threat_creation import NativeThreatReview
from apps.live_control_server.services.agent_graph_auth import require_native_graph_gm
from apps.live_control_server.services.graph_object_authoring_prepare import (
    decode_publication_intent, sign_publication_intent,
)
from apps.live_control_server.services.statblock_acceptance_reconciliation import get_acceptance_operation
from apps.live_control_server.services.statblock_saved_revision import resolve_saved_source
from apps.live_control_server.services.threat_draft_store import get_threat_draft, locked_threat_draft
from graph_memory.vnext.domain_runtime import GM_LABEL, resolve_dungeonbuddy_descriptors

PRODUCER = "dungeonbuddy:native-threat-draft-v1"
ORIGIN = "dungeonbuddy.threat-draft"


def require(condition, message):
    if not condition:
        raise ApplicationStateConflictError(message)


def publication_id(draft_id):
    return "dmb-native-threat:v1:" + str(draft_id)


def body(draft):
    return f"# {draft.name}\n\nProposed creature; not an established played event.\n\n{draft.description}"


def owned_draft(root, draft_id, world_id):
    draft = get_threat_draft(root, str(draft_id))
    require(draft.schema_name == "dmb_threat_draft_v2" and draft.world_id == world_id,
            "Select a saved creature draft from this World")
    require(draft.workflow_state == "mechanics_saved" and draft.threat_kind == "creature",
            "Save creature mechanics before creating its native identity")
    return draft


def existing(repo, bound, draft_id):
    head = document.current(repo, bound)
    if head is not None:
        pin = RecordAllocationSelection(head.space_id, head.revision_id, publication_id(draft_id), "creature")
        result = read_record_allocation_if_active(
            repo.record_database, selection=pin,
            authorize=lambda _, selected: selected == pin and document._allowed(bound),
        )
        require(result is not None, "Creature storage changed")
        return result.publication
    return None


def published(bound, draft_id, aggregate, *, replayed):
    # Core verifies receipt/result bindings. This consumer selects its one output;
    # it does not re-admit records or infer an identity from names.
    result = aggregate.prospective_result
    objects = [row for row in result.results if row.result_kind == "entity"]
    if len(objects) != 1 or objects[0].client_op_id != "creature":
        raise ApplicationStateIntegrityError("Native creature publication has an unexpected result")
    return dict(state="published", world_id=bound["managed_world_id"], draft_id=str(draft_id),
                native_world_id=bound["native_world_id"], binding_version=bound["binding_version"],
                node_id=objects[0].durable_id, publication_id=publication_id(draft_id),
                published_revision_id=result.published_revision_id, replayed=replayed)


def status(root, draft_id, world_id, principal, *, authorize_write=None):
    require_native_graph_gm(principal)
    owned_draft(root, draft_id, world_id)
    bound = native.binding(world_id)
    prior = existing(native.read_repository(), bound, draft_id)
    require(native.binding(world_id) == bound, "The World binding changed")
    result = published(bound, draft_id, prior, replayed=True) if prior else None
    if authorize_write is not None:
        authorize_write()
    return result


def intent(review, *, audience_schema):
    if audience_schema:
        model = wk.AudienceAssertionMetadata
        state = {"lifecycle": "active"}
    else:
        model = wk.AssertionMetadata
        state = {"standing": "provisional"}
    metadata = model(
        scope=(), visibility=wk.Visibility("labels_any", (GM_LABEL,)),
        epistemic_basis="asserted", claim_mode="dungeonbuddy.claim:plan",
        temporal_scope=wk.TemporalScope(kind="unknown"), evidence_ref_ids=(
            review.source_evidence_id, *review.pdf_evidence_ids, *review.stored_region_evidence_ids,
        ), **state)
    return wk.WorldChangeIntent(review.binding["native_world_id"], PRODUCER, (
        wk.CreateObject("creature", (
            wk.CreateFact("creature.name", "dnd5e:name", wk.LiteralFactValue(review.label), metadata),
            wk.CreateFact("creature.kind", "dnd5e:classification",
                          wk.TermRefFactValue("dnd5e:creature"), metadata),)),))


def review_payload(review):
    # Text-only reviews retain their original signed representation.
    excluded = {field for field in ("pdf_evidence_ids", "pdf_regions", "stored_region_evidence_ids", "mechanics_locator") if not getattr(review, field)}
    return review.model_dump(mode="json", by_alias=True, exclude=excluded)


def _draft_source(bound, draft, admission_id, origin, digest, text, parent):
    return NativeTextSourceAdmissionV1(
        space_id=bound["native_world_id"], admission_id=admission_id,
        expected_parent_revision_id=parent,
        created_at=datetime.fromisoformat(draft.updated_at), body_text=text,
        expected_body_sha256=digest, source_classification="dungeonbuddy.source:worldbuilding",
        authority="primary", visibility=LabelsAllVisibility(labels=[GM_LABEL]), origin=origin,
        spans=[NativeTextEvidenceSpanRequestV1(client_ref="whole-draft", evidence_role="support",
            start_byte=0, end_byte=len(text.encode()), expected_slice_sha256=digest)])


@contextmanager
def _world_guard(bound, check):
    with unit_of_work() as conn:
        lock_world_publication(conn, bound["managed_world_id"], bound["native_world_id"])
        check()
        yield


def _prepare_record(repo, bound, source, review, now, check):
    head = document.current(repo, bound)
    require(head is not None, "The creature source storage changed")
    pin = RecordAdmissionSelection(
        head.space_id, head.revision_id, head.source_epoch, source.admission_id, review.source_evidence_id,
        review.source_artifact_id, review.source_revision_id, review.body_sha256,
    )
    used, missing = document._resolve(
        repo, pin, source.spans, allowed=lambda: document._allowed(bound),
    )
    require(not missing and used == {"whole-draft": review.source_evidence_id}, "Creature source changed")
    context = {"space_id": pin.space_id, "revision_id": pin.revision_id,
               "source_epoch": pin.source_epoch, "document_selection": asdict(pin)}
    audience = head.graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA
    if review.pdf_regions:
        passages = (pin, *creature_pdf.selected_text(repo, head, review, check))
        packet = pdf.prepare(
            repo, head, review.pdf_regions, intent(review, audience_schema=audience),
            review.publication_id, now, check, passages=passages,
        )
        return packet | {"passages": [asdict(passage) for passage in passages]}
    packet = document.prepare(repo, bound, context, review.publication_id,
                              intent(review, audience_schema=audience), frozenset(used.values()))
    return {"document": context, "review": packet, "audience": audience}


def prepare(root, draft_id, request, principal, *, authorize_write=None):
    require_native_graph_gm(principal)
    draft = owned_draft(root, draft_id, request.world_id)
    bound = native.binding(request.world_id)
    repo = native.repository()
    prior = existing(repo, bound, draft_id)
    if prior:
        require(native.binding(request.world_id) == bound, "The World binding changed")
        result = published(bound, draft_id, prior, replayed=True)
        if authorize_write is not None:
            authorize_write()
        return result
    require(draft.version == request.expected_draft_version, "The creature draft changed; reopen it")
    regions = request.pdf_regions
    if request.mechanics_locator is not None:
        require(not regions, "Use the PDF regions recorded on the saved mechanics")
        verified_draft, _, acceptance_id, revision_id, exact = resolve_saved_source(
            root, world_id=request.world_id, draft_id=str(draft_id), locator=request.mechanics_locator,
        )
        require(verified_draft == draft, "The creature draft changed during review")
        through = (exact.provenance or {}).get("accepted_through") or {}
        operation = (
            revision_operations.read(world_id=request.world_id, draft_id=draft_id, operation_id=revision_id)
            if revision_id is not None else
            get_acceptance_operation(root, draft_id=str(draft_id), operation_id=acceptance_id)
        )
        require(operation is not None, "The exact saved mechanics operation is unavailable")
        recorded = operation.request_body.get("accepted_through") or {}
        pdf_review = recorded.get(PDF_REVIEW_PROVENANCE)
        require(through.get(PDF_REVIEW_PROVENANCE) == pdf_review,
                "The saved mechanics PDF provenance differs from its operation")
        regions = reviewed_pdf_regions({"provenance": exact.provenance}, world_id=request.world_id)
    text = body(draft)
    digest = sha256(text.encode()).hexdigest()
    admission_id = f"dmb-threat-source:{draft_id}:{draft.version}:{digest}"
    origin = NativeTextSourceOriginV1(namespace=ORIGIN, object_id=str(draft_id),
                                    revision_id=f"draft-version:{draft.version}")
    with locked_threat_draft(root, str(draft_id)) as current:
        require(current == draft, "The creature draft changed during review")
        def check():
            require(native.binding(request.world_id) == bound, "The World binding changed")
            if authorize_write is not None:
                authorize_write()

        head = document.current(repo, bound)
        require(head is not None, "Convert the World to records before preparing a creature")
        pdf_evidence_ids, pdf_regions, stored_region_evidence_ids = (), (), ()
        if regions:
            head, pdf_evidence_ids, pdf_regions, stored_region_evidence_ids = creature_pdf.register(
                repo, bound, head, regions, draft, check,
            )
        parent = head.revision_id
        source = _draft_source(bound, draft, admission_id, origin, digest, text, parent)

        admitted = records.receipt(repo, source.space_id, admission_id, check)
        if admitted is None:
            check()
            domain, profile = resolve_dungeonbuddy_descriptors(
                domain_ref=head.domain_contract_ref, profile_ref=head.semantic_profile_ref,
            )
            admitted = records.publish(
                repo, source, domain, profile, check, lambda: _world_guard(bound, check),
            )
        require(admitted.origin == origin and admitted.publication_receipt.space_id == bound["native_world_id"]
                and admitted.publication_receipt.publication_id == admission_id and len(admitted.bindings) == 1
                and admitted.bindings[0].client_ref == "whole-draft", "The retained source receipt changed")
        now = datetime.now(UTC)
        review = NativeThreatReview(world_id=draft.world_id, draft_id=draft_id, draft_version=draft.version,
            label=draft.name, body_sha256=digest, binding=bound, publication_id=publication_id(draft_id),
            source_evidence_id=admitted.bindings[0].evidence_ref_id,
            source_artifact_id=admitted.source_artifact_id, source_revision_id=admitted.source_revision_id,
            pdf_evidence_ids=pdf_evidence_ids, pdf_regions=pdf_regions,
            stored_region_evidence_ids=stored_region_evidence_ids,
            mechanics_locator=request.mechanics_locator,
            prepared_digest="0" * 64, principal=principal.subject, expires_at=now + timedelta(hours=1))
        encoded = _prepare_record(repo, bound, source, review, now, check)
        require(native.binding(request.world_id) == bound, "The World binding changed during review")
        review = review.model_copy(update={"prepared_digest": transport.digest(encoded)})
        envelope = review_payload(review)
        if authorize_write is not None:
            authorize_write()
        return dict(state="prepared", source_text=text, review=envelope, prepared=encoded, token=sign_publication_intent(envelope))


def confirm(root, draft_id, request, principal, *, authorize_write=None):
    require_native_graph_gm(principal)
    review = request.review
    signed = decode_publication_intent(request.token, allow_expired_recovery=True)
    require(signed == review_payload(review)
            and review.principal == principal.subject and str(review.draft_id) == str(draft_id)
            and review.publication_id == publication_id(draft_id)
            and review.prepared_digest == transport.digest(request.prepared),
            "The creature confirmation differs from its exact review")
    bound = native.binding(review.world_id)
    require(bound == review.binding, "The reviewed World binding changed")
    repo = native.repository()
    mixed = "passages" in request.prepared
    record = mixed or "document" in request.prepared
    if mixed:
        prepared = pdf.codec.restore_pdf_review(request.prepared["review"])
        audience = request.prepared["audience"]
    elif record:
        prepared = restore_document_review(request.prepared["review"])
        audience = request.prepared["audience"]
    else:
        prepared = transport.decode_prepared(request.prepared)
        audience = request.prepared["schema"] == transport.AUDIENCE_CODEC
    reviewed_intent = intent(review, audience_schema=audience)
    require(prepared.space_id == bound["native_world_id"] and prepared.producer == PRODUCER
            and prepared.prepared_change_id == prepared.dungeonmind_publication_id == publication_id(draft_id),
            "The prepared creature differs from the reviewed intent")
    def check():
        require(native.binding(review.world_id) == bound, "The World binding changed")
        if authorize_write is not None:
            authorize_write()

    check()
    require(document.current(repo, bound) is not None, "Convert the World to records before confirming a creature")
    prior = None if mixed else existing(repo, bound, draft_id)
    if record:

        @contextmanager
        def first_commit():
            # A signed older packet may prove a saved change but cannot create a new one.
            require(prepared.prepared_operations == reviewed_intent.operations,
                    "The prepared creature differs from the reviewed intent")
            decode_publication_intent(request.token)
            draft = owned_draft(root, draft_id, review.world_id)
            require(draft.version == review.draft_version and sha256(body(draft).encode()).hexdigest() == review.body_sha256,
                    "The creature draft changed; prepare a new review")
            with locked_threat_draft(root, str(draft_id)) as current:
                require(current == draft, "The creature draft changed during confirmation")
                with _world_guard(bound, check):
                    yield

        check()
        if mixed:
            passages = tuple(RecordAdmissionSelection(**item) for item in request.prepared["passages"])
            require(tuple(p.evidence_ref_id for p in passages) == (
                review.source_evidence_id, *review.stored_region_evidence_ids,
            ), "Reviewed creature support changed")
            verified, recovered = pdf.commit(
                repo, prepared, review.pdf_regions, check, first_commit, principal.subject,
                client_id="creature", passages=passages,
            )
            require(len(verified.object_results) == 1 and verified.object_results[0].client_op_id == "creature",
                    "The saved creature differs from its review")
            creature_pdf.verify_reply(repo, bound, review, check, verified_epoch=prepared.record_parent.source_epoch)
            return dict(
                state="published", world_id=review.world_id, draft_id=str(draft_id),
                native_world_id=bound["native_world_id"], binding_version=bound["binding_version"],
                node_id=verified.object_results[0].durable_object_id, publication_id=publication_id(draft_id),
                published_revision_id=verified.child_revision_id, replayed=recovered,
            )
        else:
            verified = document.commit(
                repo, bound, request.prepared["document"], request.prepared["review"], first_commit,
                PRODUCER, publication_id(draft_id), confirmed_by=principal.subject,
            )
    else:
        require(prior is not None, "Refresh the creature review after storage conversion")
        receipt = prior.publication_receipt
        require(isinstance(receipt, KnowledgePublicationReceipt), "The old review does not match this publication")
        reader = native.read_repository()
        publication = KnowledgeProspectivePublication(
            publication_receipt=receipt, prospective_result=prior.prospective_result,
        )
        domain, profile = native.descriptors(reader, bound["native_world_id"], prepared.expected_parent_revision_id)
        verified = transport.verify_saved_publication(
            reader, publication, prepared, domain, profile, check=check, confirmed_by=principal.subject,
        )
    result = existing(repo, bound, draft_id)
    require(result is not None and native.binding(review.world_id) == bound,
            "Creature publication outcome needs recovery; keep the same review")
    publication = published(bound, draft_id, result, replayed=prior is not None)
    require(publication["published_revision_id"] == verified.child_revision_id
            and len(verified.object_results) == 1
            and verified.object_results[0].durable_object_id == publication["node_id"],
            "The saved creature differs from the verified publication")
    if review.pdf_regions:
        creature_pdf.verify_reply(repo, bound, review, check)
    check()
    return publication
