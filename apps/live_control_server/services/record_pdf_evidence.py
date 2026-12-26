"""Prepare and reconcile reviewed PDF regions on a record-backed World."""

from contextlib import contextmanager
from functools import partial

from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
from dungeonmind.infrastructure.postgres.record_add import read_record_preparation
from dungeonmind.infrastructure.postgres.record_allocation import (
    RecordAllocationSelection, read_record_allocation_if_active,
)
from dungeonmind.infrastructure.postgres.record_head import read_record_head_if_active
from dungeonmind.infrastructure.postgres.record_pdf_region import register_record_pdf_region
from dungeonmind.infrastructure.postgres.record_pdf_support import PdfSupportSelection, RecordPdfUse
from worldkeeper.application.authority import AuthorityIntegrityFailure, AuthorityUnavailable
from worldkeeper.application.commit import CommitAuthorityIntegrityFailure, PreparedChangeStale, WorldChangeCommitter
from worldkeeper.application.preparation import WorldChangePreparer
from worldkeeper.integrations.dungeonmind import compile_prepared_change_to_dungeonmind
from worldkeeper.integrations.dungeonmind.record_commit import DungeonMindRecordCommitAuthority
from worldkeeper.integrations.dungeonmind.record_prepare import DungeonMindRecordPreparationAuthority

from application_state.errors import ApplicationStateConflictError, ApplicationStateUnavailableError
from application_state.unit_of_work import unit_of_work
from application_state.world_catalog.purge import lock_world_publication
from ..integrations.dungeonmind import native_registry_source as native
from ..integrations.worldkeeper import record_graph_review as codec


class UnpublishedPdfReview(ApplicationStateConflictError):
    """The reviewed parent or epoch expired and this operation is verifiably absent."""

    code = "pdf_review_unpublished"


def current(repo, space, check):
    if type(repo) is not native._GraphRepository:
        return None

    def allowed(_, selected, revision):
        check()
        return selected == space and revision is None

    return read_record_head_if_active(
        repo.record_database, space_id=space, expected_revision_id=None, authorize=allowed,
    )


def existing(repo, head, operation, client_id, check):
    pin = RecordAllocationSelection(head.space_id, head.revision_id, operation, client_id)

    def allowed(_, selected):
        check()
        return selected == pin

    result = read_record_allocation_if_active(repo.record_database, selection=pin, authorize=allowed)
    if result is None:
        raise ApplicationStateConflictError("World storage changed during review")
    return result.publication


@contextmanager
def guard(bound, check):
    with unit_of_work() as conn:
        lock_world_publication(conn, bound["managed_world_id"], bound["native_world_id"])
        check()
        yield


def register(repo, bound, head, regions, now, check):
    def allowed(_, selected, region):
        check()
        return selected == head and region == reviewed

    by_id = {}
    with guard(bound, check):
        for reviewed in regions:
            saved = register_record_pdf_region(
                repo.record_database, head=head, region=reviewed, created_at=now, authorize=allowed,
            )
            by_id[saved.evidence.evidence_ref_id] = reviewed
            head = current(repo, bound["native_world_id"], check)
            if head is None or head.revision_id != saved.revision_id:
                raise ApplicationStateConflictError("World changed during PDF registration")
    return head, tuple(by_id), tuple(by_id.values())


def _source(pin, check):
    def allowed(_, selected):
        check()
        return selected == pin

    return RecordPdfUse(pin, allowed)


def prepare(repo, head, regions, change, operation, now, check, *, passages=()):
    pin = PdfSupportSelection(
        head.space_id, head.revision_id, head.source_epoch,
        tuple(region.model_dump_json() for region in regions), passages,
    )
    source = _source(pin, check)
    db = repo.record_database
    intent = source.prepare(db)

    def allowed(_, lookup):
        check()
        return lookup.space_id == pin.space_id and lookup.revision_id == pin.revision_id

    reader = partial(read_record_preparation, db, source=source, authorize=allowed)
    domain, profile = native.descriptors(repo, pin.space_id, pin.revision_id)
    preparer = WorldChangePreparer(
        authority=DungeonMindRecordPreparationAuthority(reader, pin.revision_id, intent),
        domain_contract=domain, semantic_profile=profile, clock=lambda: now,
        prepared_id_factory=lambda: operation,
    )
    try:
        prepared = preparer.prepare_change(change)
    except AuthorityUnavailable as exc:
        raise ApplicationStateUnavailableError("PDF review is temporarily unavailable") from exc
    except AuthorityIntegrityFailure as exc:
        raise ApplicationStateConflictError("PDF support changed during review") from exc
    if prepared.prepared_operations != change.operations:
        raise ApplicationStateConflictError("Prepared PDF operations differ")
    check()
    return {
        "review": codec.encode_record_review(prepared, pdf=True),
        "audience": head.graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA,
    }


def commit(repo, prepared, regions, check, fence, principal, *, client_id, passages=(), before_dispatch=None):
    proof = prepared.record_parent
    pin = PdfSupportSelection(
        proof.space_id, proof.parent_revision_id, proof.source_epoch,
        tuple(region.model_dump_json() for region in regions), passages,
    )
    expected = compile_prepared_change_to_dungeonmind(prepared).prospective_contribution.model_dump_json()

    def allowed(_, contribution):
        check()
        return contribution.model_dump_json() == expected

    authority = DungeonMindRecordCommitAuthority(repo.record_database, _source(pin, check), allowed)

    def lookup():
        try:
            return authority.read_prepared_change(prepared)
        except CommitAuthorityIntegrityFailure:
            # Only a verified miss after an epoch advance makes this packet
            # unusable. Keep any uncertain or saved outcome recoverable.
            head = current(repo, pin.space_id, check)
            if (head is not None and head.source_epoch > pin.source_epoch
                    and existing(repo, head, prepared.dungeonmind_publication_id, client_id, check) is None):
                raise UnpublishedPdfReview("PDF support changed. Edit the draft and review it again.") from None
            raise

    prior = lookup()
    if prior is not None:
        check()
        return prior, True
    with fence():
        head = current(repo, pin.space_id, check)
        if head is None or (head.revision_id, head.source_epoch) != (pin.revision_id, pin.source_epoch):
            prior = lookup()
            if prior is not None:
                check()
                return prior, True
            raise UnpublishedPdfReview("The World changed. Edit the draft and review it again.")
        # A stale review must reconcile before checking a first-write reservation.
        if before_dispatch is not None:
            before_dispatch(head.revision_id)
        try:
            result = WorldChangeCommitter(authority).commit_prepared_change(prepared, principal)
        except (CommitAuthorityIntegrityFailure, PreparedChangeStale):
            prior = lookup()
            if prior is not None:
                check()
                return prior, True
            latest = current(repo, pin.space_id, check)
            if latest is not None and latest.revision_id != pin.revision_id and lookup() is None:
                raise UnpublishedPdfReview("The World changed. Edit the draft and review it again.") from None
            raise
        check()
        return result, False
