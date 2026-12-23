"""Populate a Build Page in its original conversation transaction."""
from typing import Literal
from uuid import UUID, uuid5

from pydantic import Field, model_validator

from application_state.content import pages, repository
from application_state.content.types import sha256_utf8
from application_state.errors import ApplicationStateConflictError as Conflict

from .collaboration import Closed
from .document_receipt import Version


class NewPage(Closed):
    world_id: str
    title: str = Field(min_length=1, max_length=240)
    document_class: Literal["lore", "recap"] | None
    recap_campaign_id: str | None = None
    recap_session: int | None = Field(default=None, strict=True)
    binding_token: str | None = Field(default=None, pattern="^[0-9a-f]{64}$")
    # Only an explicit decision to create another may bind existing conflicts.
    acknowledged: frozenset[UUID] = frozenset()

    @model_validator(mode="after")
    def check(self):
        if self.title != self.title.strip() or any(ord(c) < 32 for c in self.title):
            raise ValueError("Expected a single line title")
        for field in (self.recap_campaign_id, self.recap_session, self.binding_token):
            if (field is not None) != (self.document_class == "recap"):
                raise ValueError("Recap requires an exact campaign, session and binding")
        self.metadata()
        return self

    def metadata(self):
        return pages.PageMetadata(document_class=self.document_class, recap_campaign_id=self.recap_campaign_id,
                                  recap_session=self.recap_session)


def document_id(turn):
    return uuid5(turn, "create:build-page")


def conflicts(conn, target):
    rows = conn.execute("""SELECT w.work_object_id FROM content.work_object w
        JOIN content.page_metadata m USING (work_object_id)
        WHERE w.world_id=%s AND w.kind='worldbuilding_source' AND w.status='active'
          AND (lower(btrim(w.title))=lower(%s)
            OR (m.document_class='recap' AND m.recap_campaign_id=%s AND m.recap_session=%s))""",
        (target.world_id, target.title, target.recap_campaign_id, target.recap_session))
    return frozenset(row[0] for row in rows)


def _campaign(conn, target):
    from apps.live_control_server.services.recap_ingest_context import (
        recap_binding_token, resolve_verified_recap_campaign,
    )

    binding = resolve_verified_recap_campaign(managed_world_id=target.world_id,
                                              campaign_id=target.recap_campaign_id)
    current = conn.execute("""SELECT native_world_id, binding_version FROM workspace.world_native_binding
        WHERE world_id=%s AND status='active' FOR SHARE""", (target.world_id,)).fetchone()
    if (not current or current != (binding.native_world_id, binding.binding_version)
            or binding.managed_world_id != target.world_id or target.binding_token != recap_binding_token(binding)):
        raise Conflict("Recap campaign binding changed")


def create(conn, target, turn, markdown):
    """Caller holds the World pointer, turn and current instruction."""
    target = NewPage.model_validate(target.model_dump())
    if pages.presentation.leading_yaml(markdown):
        raise Conflict("New document cannot introduce front matter")
    if target.document_class == "recap":
        _campaign(conn, target)
    if conflicts(conn, target) != target.acknowledged:
        raise Conflict("Existing document choices changed")
    ident = document_id(turn)
    if repository.first_save_allocation(conn, ident, kind="worldbuilding_source", world_id=target.world_id,
                                        title=target.title, campaign_id=target.world_id) is not None:
        raise Conflict("A conversation cannot adopt a prior allocation")
    pages._insert_page(conn, ident, target.world_id, target.title, target.world_id, target.metadata(),
                       require_processing_intent=True)
    pages.commit_page_in_transaction(conn, str(ident), markdown, world_id=target.world_id,
                                     expected_revision=1, expected_working_copy_revision=None)
    saved = Version.locked(conn, target.world_id, ident)
    if (saved.content_sha256 != sha256_utf8(markdown) or saved.title != target.title
            or saved.metadata != target.metadata() or conflicts(conn, target) != target.acknowledged | {ident}):
        raise Conflict("New document differs from the intended save")
    return saved


class Archive(Closed):
    turn_id: UUID
    before: Version
    discarded_revision: int = Field(strict=True, gt=0)
    inverse: Literal[True] = True


def archive(conn, turn, current):
    """Recoverable removal only. Never undo processing or external publication."""
    doc = current.document_id
    if (doc != document_id(turn) or not current.require_processing_intent
            or current.metadata.connected_page_operation_id is not None
            or current.metadata.authority_state != "draft" or current.metadata.visibility_state != "internal"
            or conn.execute("SELECT 1 FROM ingest.document_revision_work WHERE source_id=%s LIMIT 1",
                            (doc,)).fetchone()):
        raise Conflict("Document is no longer an independent, unprocessed draft")
    state = pages.lock_saved_page(conn, doc, world_id=current.world_id)
    next_revision = current.object_revision + 1
    archived = repository.update_work_object(
        conn, state.page.model_copy(update={"status": "discarded", "object_revision": next_revision,
                                           "updated_at": repository.now_utc()}),
        expected_object_revision=current.object_revision,
    )
    if archived is None or archived.status != "discarded" or archived.current_revision_id != current.work_revision_id:
        raise Conflict("Could not verify archived document")
    return Archive(turn_id=turn, before=current, discarded_revision=next_revision)
