"""Review and confirm one statement over an existing record admission."""

from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from functools import partial

from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
from dungeonmind.application.vnext.converted_passage import ConvertedPassageIntent
from dungeonmind.application.vnext.record_add import AddLookup, RecordLinkAdmissionDenied
from dungeonmind.application.vnext.record_extension_receipt import RecordExtensionReceipt
from dungeonmind.application.vnext.record_publication import RecordPublicationIntent
from dungeonmind.application.vnext.record_revision import RecordRevision
from dungeonmind.application.vnext.records import ParsedEvidenceRef
from dungeonmind.contracts.vnext.knowledge import KnowledgeRevision
from dungeonmind.contracts.vnext.native_source import (
    NativeSourceAdmissionReceiptV1, NativeSourceAdmissionReceiptV2, NativeSourceEvidenceExtensionReceiptV1,
)
from dungeonmind.contracts.vnext.publication import KnowledgePublicationReceiptV2
from dungeonmind.domain.errors import DungeonMindError, PersistenceIntegrityError, PersistenceUnavailableError
from dungeonmind.infrastructure.postgres.record_add import read_record_preparation
from dungeonmind.infrastructure.postgres.record_admission import RecordAdmissionSelection, RecordAdmissionUse
from dungeonmind.infrastructure.postgres.record_allocation import (
    RecordAllocationSelection, read_record_allocation_if_active,
)
from dungeonmind.infrastructure.postgres.record_assertion import RecordAssertionProjection
from dungeonmind.infrastructure.postgres.record_converted_passage import ConvertedExtensionSelection, ConvertedPassage
from dungeonmind.infrastructure.postgres.record_entity import open_record_object_if_active
from dungeonmind.infrastructure.postgres.record_extension_passage import (
    RecordExtensionLookup, RecordExtensionPassage, RecordExtensionUse,
)
from dungeonmind.infrastructure.postgres.record_neighborhood import RecordTargetAdmission
from dungeonmind.infrastructure.postgres.record_passage import open_record_passage_if_active
from worldkeeper.application.authority import AuthorityIntegrityFailure, AuthorityUnavailable
from worldkeeper.application.commit import (
    CommittedChangeVerificationIntegrityFailure, PreparedChangeConflict, PreparedChangeStale,
    WorldChangeCommitter,
)
from worldkeeper.application.preparation import WorldChangePreparer
from worldkeeper.integrations.dungeonmind import compile_prepared_change_to_dungeonmind
from worldkeeper.integrations.dungeonmind.record_commit import (
    DungeonMindRecordCommitAuthority, RecordLinkRefused,
)
from worldkeeper.integrations.dungeonmind.record_prepare import DungeonMindRecordPreparationAuthority

from ..integrations.dungeonmind import native_registry_source as native
from ..integrations.dungeonmind.native_document_support import document_support_restrictions
from ..integrations.worldkeeper import source_statements as mapping
from ..integrations.worldkeeper.record_graph_review import encode_record_review
from ..integrations.worldkeeper.record_statement_review import decode_statement_review
from . import source_statements as service
from .agent_graph_auth import NativeGraphPrincipal
from .hosted_native_graph_access import require_explorer_access
from .native_graph_record_assertion import _project


@dataclass(frozen=True)
class _Scope:
    bound: dict
    principal: NativeGraphPrincipal
    campaign_id: str
    revision_id: str
    scope_mode: str = "campaign"

    @property
    def native_world_id(self):
        return self.bound["native_world_id"]

    def allowed(self):
        service.require_native_graph_gm(self.principal)
        managed = self.bound["managed_world_id"]
        require_explorer_access(self.principal, managed)
        if native.binding(managed) != self.bound:
            service._refuse("statement_binding_changed", "Reviewed World binding changed")
        return True

    def options(self, key):
        return dict(
            space_id=self.native_world_id,
            revision_id=self.revision_id,
            authorize=lambda _, space, revision, selected: self.allowed()
            and (space, revision, selected) == (self.native_world_id, self.revision_id, key),
            project=partial(_project, self, self.principal),
            source_projection=native.project_current_document_sources,
        )


@dataclass(frozen=True)
class _Review:
    scope: _Scope
    payload: dict
    receipt: NativeSourceAdmissionReceiptV1 | NativeSourceAdmissionReceiptV2
    evidence: ParsedEvidenceRef
    parent: KnowledgeRevision | RecordRevision
    projection: RecordAssertionProjection
    epoch: int
    converted: ConvertedPassageIntent | None = None
    extension: NativeSourceEvidenceExtensionReceiptV1 | RecordExtensionReceipt | None = None

    @property
    def operation(self):
        return mapping.publication_id(self.payload["clause"])

    @property
    def context(self):
        context = dict(space_id=self.scope.native_world_id, revision_id=self.scope.revision_id,
                       source_epoch=self.epoch)
        if self.converted is not None:
            context["converted_parent_sha256"] = self.converted.parent_envelope_sha256
        else:
            context["record_header_sha256"] = self.parent.header_sha256
        return context

    def decode(self, packet, *, reviewed_epoch=None):
        intent = self.converted
        if reviewed_epoch is not None:
            # A prior commit can be recovered after an unrelated epoch advance.
            # Dispatch below still requires equality with today's entire context.
            introduced = (self.extension or self.receipt).source_authority_epoch
            if type(reviewed_epoch) is not int or not introduced <= reviewed_epoch <= self.epoch:
                service._refuse("statement_review_invalid", "Invalid review epoch")
            if intent is not None:
                intent = replace(intent, source_epoch=reviewed_epoch)
        return decode_statement_review(
            packet, payload=self.payload, parent_revision_id=self.scope.revision_id,
            parent_header_sha256=self.context.get("record_header_sha256"), evidence=self.evidence,
            converted_intent=intent, extension=self.extension,
            source_receipt=self.receipt, domain_contract=self.projection.domain_contract,
            semantic_profile=self.projection.semantic_profile,
            audience_schema=self.parent.graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA,
        )

    def source(self):
        fields = dict(
            space_id=self.scope.native_world_id, revision_id=self.scope.revision_id, source_epoch=self.epoch,
            evidence_ref_id=self.evidence.evidence_ref_id, source_artifact_id=self.receipt.source_artifact_id,
            source_revision_id=self.receipt.source_revision_id, body_sha256=self.payload["clause"]["source_sha256"],
        )
        if isinstance(self.extension, RecordExtensionReceipt):
            pin = RecordExtensionLookup(**fields, extension_id=self.extension.extension_id)
        else:
            fields["admission_id"] = self.receipt.publication_receipt.publication_id
            if self.extension is not None:
                pin = ConvertedExtensionSelection(**fields, extension_id=self.extension.extension_id)
            else:
                pin = RecordAdmissionSelection(**fields)

        def allow(conn, selected):
            if not self.scope.allowed() or selected != pin:
                return False
            restriction, = document_support_restrictions(
                pin.space_id, [(self.receipt.origin, pin.body_sha256)]
            )
            return restriction is not False

        if isinstance(pin, RecordExtensionLookup):
            return RecordExtensionUse(pin, allow)
        return RecordAdmissionUse(pin, allow)

    def targets(self):
        pairs = {(mapping.ABOUT, key) for key in self.payload["referents"]}
        if self.payload["reporter"]:
            pairs.add((mapping.REPORTED_BY, self.payload["reporter"]))
        return RecordTargetAdmission(
            targets=frozenset(pairs), required_predicate="dnd5e:name",
            request=self.projection.request, domain_policy=self.projection.domain_policy,
            source_projection=native.project_current_document_sources,
            authorize=lambda _, targets, predicate, scope: self.scope.allowed()
            and targets == pairs and predicate == "dnd5e:name" and scope == self.projection.request,
        )


def _review(repo, bound, request, principal):
    scope = _Scope(bound, principal, request.campaign_id, request.expected_parent_revision_id)
    key = request.evidence_ref_id
    with open_record_passage_if_active(
        repo.record_database, evidence_ref_id=key, **scope.options(key)
    ) as selected:
        if selected is None:
            return None
        access = selected.access
        if request.source_evidence_extension_id is not None:
            proof = dict(source_evidence_extension_id=request.source_evidence_extension_id, evidence_ref_id=key)
        else:
            proof = dict(source_admission_id=request.source_admission_id, evidence_ref_id=key)
        receipt = native.statement_admission(
            repo, scope.native_world_id, access, proof, request.source_sha256, converted_access=scope.allowed,
        )
        parent = access.parsed.identity
        converted = receipt if isinstance(receipt, ConvertedPassage) else None
        passage = receipt if isinstance(receipt, (ConvertedPassage, RecordExtensionPassage)) else None
        if converted is None and (receipt is None or not isinstance(parent, RecordRevision)):
            service._refuse("statement_parent_stale", "Record parent required")
        payload = service._payload(
            request, repo, scope.native_world_id, access,
            record_receipt=None if converted and converted.extension is None else receipt,
        )
        service._validate_payload(payload)
        return _Review(
            scope, payload, passage.receipt if passage else receipt, access.parsed.get_evidence(key), parent,
            _project(scope, principal, selected.head), selected.head.source_epoch,
            converted.intent if converted else None,
            passage.extension if passage else None,
        )


def _recover(repo, review, saved=None):
    scope = review.scope
    scope.allowed()
    space = scope.native_world_id
    head = repo.get_head(space)
    if head is None:
        service._refuse("statement_receipt_invalid", "Statement World unavailable")

    def lookup(current):
        pin = RecordAllocationSelection(space, current.head_revision_id, review.operation, "statement")
        return read_record_allocation_if_active(
            repo.record_database, selection=pin,
            authorize=lambda _, selected: scope.allowed() and selected == pin,
        )

    try:
        found = lookup(head)
    except PersistenceIntegrityError:
        # A concurrent save can be newer than the event selected just above.
        # Retry only at a changed head and still require a verified allocation.
        current = repo.get_head(space)
        if current is None or current.head_revision_id == head.head_revision_id:
            raise
        found = lookup(current)
        if found is None or found.publication is None:
            raise
    if found is None:
        service._refuse("statement_receipt_invalid", "Statement storage changed")
    aggregate = found.publication
    if aggregate is None:
        return None
    receipt = aggregate.publication_receipt
    if not isinstance(receipt, KnowledgePublicationReceiptV2) and (saved is not None or review.converted is None):
        service._refuse("statement_receipt_invalid", "Statement receipt format differs")
    if saved is not None and (
        saved.record_child is None
        or saved.child_revision_id != receipt.published_revision_id
        or saved.record_child.header_sha256 != receipt.header_sha256
        or saved.record_child.command_sha256 != receipt.command_sha256
    ):
        service._refuse("statement_receipt_invalid", "Statement publication differs from commit")

    support_epoch = None

    def bundle(revision, key):
        nonlocal support_epoch
        child = _Scope(scope.bound, scope.principal, scope.campaign_id, revision)
        with open_record_object_if_active(
            repo.record_database, entity_id=key, expand_related=False, **child.options(key)
        ) as selected:
            if selected is None:
                service._refuse("statement_receipt_invalid", "Missing statement publication")
            support_epoch = selected.support.source_view.epoch
            opened = service._checked_bundle(
                repo, space, revision, scope.campaign_id, key, selected.complete, selected.support
            )

            # Match each client operation to its admitted assertion, including
            # when a single entity plays both reporter and referent.
            bindings = {item.client_op_id: item.durable_id for item in aggregate.prospective_result.results}
            claims = {a.assertion_id: a for a in selected.complete.assertions if a.subject_entity_id == key}
            payload = opened["payload"]
            expected = {"qualified-payload": ("dnd5e:summary", None)}
            for index, target in enumerate(payload["referents"]):
                expected["about:" + str(index)] = (mapping.ABOUT, target)
            if payload["reporter"]:
                expected["reporter"] = (mapping.REPORTED_BY, payload["reporter"])
            for name, pair in expected.items():
                claim = claims.get(bindings.get(name))
                if claim is None or (claim.predicate, getattr(claim.value, "entity_id", None)) != pair:
                    service._refuse("statement_receipt_invalid", "Statement role binding differs")
            return opened

    result = service._verified_result(space, review.payload, aggregate, None, bundle)
    if result["bundle"]["payload"]["proof"] != review.payload["proof"]:
        service._refuse("statement_receipt_invalid", "Saved evidence differs from review")
    scope.allowed()
    restriction, = document_support_restrictions(
        space, [(review.receipt.origin, review.payload["clause"]["source_sha256"])]
    )
    # The child's repeatable-read transaction can outlive a concurrent
    # withdrawal. Recheck outside that transaction for both receipt formats.
    if restriction is False or repo.open_native_source_view(space).epoch != support_epoch:
        service._refuse("statement_source_invalid", "Statement authority changed during readback")
    return {"status": "committed", "recovered": saved is None, "result": result}


def _prepare(repo, review):
    scope = review.scope
    service._head_matches(repo, scope.native_world_id, scope.revision_id)
    gate = review.targets()
    key = review.evidence.evidence_ref_id
    lookup = AddLookup(scope.native_world_id, scope.revision_id,
                       frozenset(target for _, target in gate.targets), frozenset(), frozenset({key}))
    projection = review.projection

    def allow(conn, selected):
        if not scope.allowed() or selected != lookup:
            return False
        gate.check_selection(conn, selected, projection.domain_contract, projection.semantic_profile)
        return True

    pub = (review.extension or review.receipt).publication_receipt
    source = review.converted or RecordPublicationIntent(
        pub.space_id, pub.publication_id, pub.command_sha256, pub.header_sha256
    )
    reader = partial(read_record_preparation, repo.record_database, source=review.source(), authorize=allow)
    now = datetime.now(UTC)
    preparer = WorldChangePreparer(
        authority=DungeonMindRecordPreparationAuthority(reader, scope.revision_id, source),
        domain_contract=projection.domain_contract, semantic_profile=projection.semantic_profile,
        clock=lambda: now, prepared_id_factory=lambda: review.operation,
    )
    intent = mapping.intent(
        scope.native_world_id, review.payload, key,
        audience_schema=review.parent.graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA,
    )
    encoded = encode_record_review(preparer.prepare_change(intent), converted=review.converted is not None)
    review.decode(encoded)
    envelope = dict(
        schema=service.PURPOSE, purpose=service.PURPOSE, principal=scope.principal.subject,
        binding=scope.bound, payload=review.payload, parent_context=review.context,
        prepared_digest=service.transport.digest(encoded), expires_at=(now + timedelta(hours=1)).isoformat(),
    )
    scope.allowed()
    return dict(status="prepared", envelope=envelope, prepared=encoded,
                token=service.sign_publication_intent(envelope))


def prepare_if_active(repo, bound, request, principal, *, extension_root=None):
    try:
        review = _review(repo, bound, request, principal)
        if review is None:
            return None
        if extension_root is not None and (
            review.extension is None or review.extension.original_admission_id != extension_root
            or review.receipt.publication_receipt.publication_id != extension_root
        ):
            service._refuse("statement_source_invalid", "Review extension belongs to another original source")
        return _recover(repo, review) or _prepare(repo, review)
    except AuthorityIntegrityFailure as exc:
        if isinstance(exc.__cause__, RecordLinkAdmissionDenied):
            service._refuse("statement_endpoint_unreviewable", "Reviewed endpoint unavailable")
        raise service.StatementError("statement_review_invalid", "Review unavailable") from exc
    except service.StatementError:
        raise
    except (PermissionError, AuthorityUnavailable, DungeonMindError, ValueError) as exc:
        raise service.StatementError("statement_source_invalid", "Selected passage unavailable") from exc


def recover_snapshot_review_if_converted(repo, bound, envelope, principal, selection):
    """Old packets can recover the reviewed operation, never authorize a new writer."""
    context = envelope["parent_context"]
    selection = selection.model_copy(update={"expected_parent_revision_id": context["revision_id"]})
    try:
        review = _review(repo, bound, selection, principal)
        if review is None:
            return None
        if (
            review.converted is None
            or not isinstance(review.parent, KnowledgeRevision)
            or review.parent.graph_payload_sha256 != context["graph_sha256"]
            or review.payload != envelope["payload"]
        ):
            service._refuse("statement_review_invalid", "Reviewed statement changed")
        result = _recover(repo, review)
        if result is None:
            service._refuse("statement_parent_stale", "Refresh the statement review after conversion")
        return result
    except PersistenceUnavailableError as exc:
        raise _unknown() from exc
    except service.StatementError:
        raise
    except (PermissionError, DungeonMindError, ValueError) as exc:
        raise service.StatementError("statement_source_invalid", "Selected passage unavailable") from exc


def confirm_record(repo, bound, request, principal, selection):
    """The caller already authenticated the principal, binding, packet and payload."""
    if type(repo) is not native._GraphRepository:
        service._refuse("statement_review_invalid", "Record authority required")
    envelope = request.envelope
    context = envelope["parent_context"]
    selection = selection.model_copy(update={"expected_parent_revision_id": context["revision_id"]})
    try:
        review = _review(repo, bound, selection, principal)
        if review is None or review.payload != envelope["payload"]:
            service._refuse("statement_review_invalid", "Reviewed passage changed")
        if {**context, "source_epoch": review.epoch} != review.context:
            service._refuse("statement_review_invalid", "Reviewed record parent changed")
        prepared = review.decode(request.prepared, reviewed_epoch=context["source_epoch"])
        recovered = _recover(repo, review)
        if recovered is not None:
            return recovered
        if context != review.context:
            service._refuse("statement_review_invalid", "Source authority changed")
        if datetime.fromisoformat(envelope["expires_at"]) < datetime.now(UTC):
            service._refuse("statement_review_expired", "Refresh expired uncommitted review")
        try:
            service._head_matches(repo, review.scope.native_world_id, review.scope.revision_id)
        except service.StatementError as exc:
            if exc.code == "statement_parent_stale":
                recovered = _recover(repo, review)
                if recovered is not None:
                    return recovered
            raise
        plan = compile_prepared_change_to_dungeonmind(prepared)
        expected = plan.prospective_contribution.model_dump_json()
        authority = DungeonMindRecordCommitAuthority(
            repo.record_database, review.source(),
            lambda _, contribution: review.scope.allowed() and contribution.model_dump_json() == expected,
            link_admission=review.targets(),
        )
        try:
            saved = WorldChangeCommitter(authority).commit_prepared_change(prepared, principal.subject)
        except (PreparedChangeConflict, PreparedChangeStale) as exc:
            # Another confirmation can win between the lookup and the locked write.
            recovered = _recover(repo, review)
            if recovered is not None:
                return recovered
            raise service.StatementError("statement_parent_stale", "Refresh the statement review") from exc
        try:
            result = _recover(repo, review, saved)
        except (PermissionError, DungeonMindError, ValueError) as exc:
            # The write returned but its displayable result is unverified.
            raise _unknown() from exc
        if result is not None:
            return result
        raise _unknown()
    except RecordLinkRefused as exc:
        raise service.StatementError("statement_endpoint_unreviewable", "Reviewed endpoint unavailable") from exc
    except (PersistenceUnavailableError, CommittedChangeVerificationIntegrityFailure) as exc:
        raise _unknown() from exc
    except service.StatementError:
        raise
    except (PermissionError, DungeonMindError, ValueError) as exc:
        raise service.StatementError("statement_source_invalid", "Selected passage unavailable") from exc


def _unknown():
    return service.StatementError("statement_outcome_unknown", "Keep and retry the original prepared packet",
                                  retry_original_packet=True)
