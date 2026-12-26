"""Server-side proof for reversing a saved document change.

The caller supplies receipts from locked storage, never action arguments from
the browser. Authorization, dependent references and idempotent replay belong
to the transaction owner. This module proves the document lineage under its lock.
"""
from collections.abc import Iterable
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from application_state.content import pages, repository
from application_state.content.types import sha256_utf8
from application_state.errors import ApplicationStateConflictError

from .collaboration import Closed

Positive = Annotated[int, Field(strict=True, gt=0)]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class _Revision(Closed):
    world_id: str
    document_id: UUID
    object_revision: Positive
    work_revision_id: UUID
    revision_n: Positive
    content_sha256: Digest
    title: str

    def check_revision(self, revision, presentation):
        if (revision is None or revision.world_id != self.world_id
                or revision.work_object_id != self.document_id
                or revision.work_revision_id != self.work_revision_id
                or revision.revision_n != self.revision_n
                or revision.content_sha256 != self.content_sha256
                or sha256_utf8(revision.markdown) != self.content_sha256
                or _presentation_hash(presentation) != self.presentation_sha256):
            raise ApplicationStateConflictError("Document receipt does not match saved history")

    def history(self, conn):
        revision = repository.get_work_revision(conn, self.work_revision_id)
        presentation = pages.presentation.read(conn, revision) if revision else None
        self.check_revision(revision, presentation)
        return revision, presentation

    def equivalent(self, other):
        counters = {"object_revision", "work_revision_id", "revision_n"}
        return self.model_dump(exclude=counters) == other.model_dump(exclude=counters)


class Version(_Revision):
    campaign_id: str | None
    metadata: pages.PageMetadata
    layout_writer_profile: pages.PageLayoutWriterProfile | None
    require_processing_intent: bool
    presentation_sha256: Digest | None

    @classmethod
    def locked(cls, conn, world_id: str, document_id: UUID):
        saved = pages.lock_saved_page(conn, document_id, world_id=world_id)
        page, revision = saved.page, saved.revision
        if (revision is None or page.current_revision_id != revision.work_revision_id
                or page.world_id != world_id or page.work_object_id != document_id
                or repository.working_copy_differs(conn, revision)):
            raise ApplicationStateConflictError("Document is missing or has unsaved changes")
        version = cls(
            world_id=world_id, document_id=document_id, object_revision=page.object_revision,
            work_revision_id=revision.work_revision_id, revision_n=revision.revision_n,
            content_sha256=revision.content_sha256, title=page.title, campaign_id=page.campaign_id,
            metadata=saved.metadata, layout_writer_profile=saved.layout_writer_profile,
            require_processing_intent=saved.require_processing_intent,
            presentation_sha256=_presentation_hash(saved.presentation),
        )
        version.check_revision(revision, saved.presentation)
        return version


class PlanVersion(_Revision):
    """World Adventure only. Never reinterpret a Build receipt as a Plan."""
    kind: Literal["plan"]
    presentation_sha256: Digest | None

    @classmethod
    def locked(cls, conn, world_id: str, document_id: UUID):
        obj = repository.lock_work_object(conn, document_id)
        if (not obj or obj.kind != "plan" or obj.world_id != world_id
                or obj.status != "active" or not obj.current_revision_id):
            raise ApplicationStateConflictError("No active saved Adventure in this World")
        rev = repository.get_work_revision(conn, obj.current_revision_id)
        if not rev or repository.working_copy_differs(conn, rev):
            raise ApplicationStateConflictError("Adventure is missing or has unsaved changes")
        layout = pages.presentation.read(conn, rev)
        value = cls(
            kind="plan", world_id=world_id, document_id=document_id, title=obj.title,
            object_revision=obj.object_revision, work_revision_id=obj.current_revision_id,
            revision_n=rev.revision_n, content_sha256=rev.content_sha256,
            presentation_sha256=_presentation_hash(layout),
        )
        value.check_revision(rev, layout)
        return value


def _presentation_hash(value):
    return None if value is None else value.fingerprint()


class Change(Closed):
    turn_id: UUID
    conversation_id: UUID
    actor_key: str = Field(min_length=1)
    before: Version | None  # None only for creation.
    after: Version
    inverse: bool


class PlanChange(Closed):
    turn_id: UUID
    conversation_id: UUID
    actor_key: str = Field(min_length=1)
    before: PlanVersion
    after: PlanVersion
    inverse: bool


def prove_restored(original: Change | PlanChange, current: Version | PlanVersion,
                   later: Iterable[Change | PlanChange]) -> None:
    """Require every intervening edit to have its own exact, nested inverse."""
    conflict = "Document changed after this operation"
    if original.inverse or (original.before is None and (original.after.revision_n, original.after.object_revision) != (1, 2)):
        raise ApplicationStateConflictError(conflict)
    prove_edit_chain(original, current, later, successor=_successor)


def prove_edit_chain(original, current, later, *, successor):
    """Each owner proves adjacency. Every subsequent edit must be reversed in order."""
    conflict = "Document changed after this operation"
    if original.inverse:
        raise ApplicationStateConflictError(conflict)
    if original.before is not None:
        successor(original.before, original.after)
    cursor = original.after
    seen = {original.turn_id}
    stack = []
    for change in later:
        if (change.actor_key != original.actor_key or change.conversation_id != original.conversation_id
                or change.before != cursor):
            raise ApplicationStateConflictError(conflict)
        successor(cursor, change.after)
        if change.inverse:
            if not stack or stack[-1].turn_id != change.turn_id:
                raise ApplicationStateConflictError(conflict)
            if not stack.pop().before.equivalent(change.after):
                raise ApplicationStateConflictError(conflict)
        else:
            if change.turn_id in seen:
                raise ApplicationStateConflictError(conflict)
            seen.add(change.turn_id)
            stack.append(change)
        cursor = change.after
    if stack or cursor != current:
        raise ApplicationStateConflictError(conflict)


def _successor(before, after):
    if (type(before) is not type(after) or before.world_id != after.world_id or before.document_id != after.document_id
            or before.object_revision + 1 != after.object_revision
            or before.revision_n + 1 != after.revision_n
            or before.work_revision_id == after.work_revision_id):
        raise ApplicationStateConflictError("Document revisions are not consecutive")


def verify_undo(conn, original: Change | PlanChange, later: Iterable[Change | PlanChange]):
    """Return exact prior content and layout, or None for a creation to archive."""
    target = original.after
    current = type(target).locked(conn, target.world_id, target.document_id)
    chain = tuple(later)
    prove_restored(original, current, chain)
    target.history(conn)
    for change in chain:
        change.after.history(conn)
    return original.before.history(conn) if original.before else None
