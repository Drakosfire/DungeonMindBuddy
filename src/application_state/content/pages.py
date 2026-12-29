"""Typed authored-page operations over the shared Content storage owner.

Page authoring and committed-source reads share this owner. No file fallback,
automatic adoption or native source/publication authority is provided here.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field

from application_state.cli import assert_connection_at_head
from application_state.content import repository as repo
from application_state.content import service as content
from application_state.content import page_presentation as presentation
from application_state.content.page_presentation import PagePresentation
from application_state.content.types import (
    AuthoredPageObject,
    CommittedPlayableRevision,
    ContentSnapshot,
    WorkObject,
    WorkRevision,
    normalize_markdown,
    sha256_utf8,
)
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateIntegrityError,
    ApplicationStateNotFoundError,
    ApplicationStateValidationError,
)
from application_state.unit_of_work import checked_unit_of_work
from application_state.world_catalog.service import get_world, world_read_transaction


class PageMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    document_class: str | None = None
    authority_state: Literal["draft", "reviewed", "canonical"] = "draft"
    visibility_state: Literal["internal", "player_safe"] = "internal"
    connected_page_operation_id: UUID | None = None
    recap_campaign_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    recap_session: int | None = Field(default=None, ge=1, le=2147483647, strict=True)


PAGE_LAYOUT_WRITER_PROFILE = "dmb_page_layout_writer_v1"
PageLayoutWriterProfile = Literal["dmb_page_layout_writer_v1"]


class PageInventoryEntry(BaseModel):
    require_processing_intent: bool = False
    page: AuthoredPageObject
    metadata: PageMetadata


class PageState(PageInventoryEntry):
    layout_writer_profile: PageLayoutWriterProfile | None = None


class SavedPageContent(PageState):
    presentation: PagePresentation | None = None
    revision: WorkRevision | None


class CommittedPageSnapshot(SavedPageContent):
    working_copy_revision: int | None


class PageSnapshot(PageState):
    presentation: PagePresentation | None = None
    committed_revision: WorkRevision | None
    markdown: str
    content_sha256: str
    from_working_copy: bool
    working_copy_revision: int | None


@contextmanager
def page_read_snapshot() -> Iterator[psycopg.Connection]:
    """Read Page metadata, body and revisions from one checked snapshot."""
    with world_read_transaction() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        assert_connection_at_head(conn)
        yield conn


def _state(conn, document_id: str, world_id: str, *, lock: bool = False) -> PageState:
    if not world_id or world_id != world_id.strip():
        raise ApplicationStateValidationError("an exact World owner is required")
    ident = content._require_uuid(document_id)
    page = (repo.lock_work_object if lock else repo.get_work_object)(conn, ident)
    if not isinstance(page, AuthoredPageObject) or page.world_id != world_id:
        raise ApplicationStateNotFoundError("authored page not found in selected World")
    return _page_state(conn, page)


def _page_state(conn, page: AuthoredPageObject) -> PageState:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "SELECT m.document_class,m.authority_state,m.visibility_state,m.connected_page_operation_id,m.recap_campaign_id,m.recap_session,"
            # Migration qualification reads the same legacy Page at 0250.
            "COALESCE((to_jsonb(m)->>'require_processing_intent')::boolean,false) AS require_processing_intent,p.profile "
            "FROM content.page_metadata m LEFT JOIN content.page_layout_writer_profile p USING (work_object_id) "
            "WHERE m.work_object_id=%s",
            (page.work_object_id,),
        )
        row = cur.fetchone()
    if row is None:
        raise ApplicationStateIntegrityError("authored page metadata is missing")
    profile = row.pop("profile")
    enrolled = row.pop("require_processing_intent")
    return PageState(
        page=page, require_processing_intent=enrolled,
        metadata=PageMetadata.model_validate(row), layout_writer_profile=profile,
    )


def get_page(document_id: str, *, world_id: str) -> PageState:
    with page_read_snapshot() as conn:
        return _state(conn, document_id, world_id)


def create_page(
    *,
    world_id: str,
    title: str,
    campaign_id: str | None = None,
    metadata: PageMetadata | None = None,
    document_id: str | None = None,
    authorize_allocation=None,
    first_save: bool = False,
    require_processing_intent: bool = False,
) -> PageState:
    """Allocate one page. Connected intent approval belongs to its operation owner."""
    if not world_id or world_id != world_id.strip() or get_world(world_id) is None:
        raise ApplicationStateNotFoundError(
            "registered World is required for an authored page"
        )
    metadata = PageMetadata.model_validate((metadata or PageMetadata()).model_dump())
    if type(require_processing_intent) is not bool or (
        require_processing_intent and metadata.connected_page_operation_id is not None
    ):
        raise ApplicationStateValidationError("Invalid authored page processing policy")
    if first_save and (not document_id or metadata.connected_page_operation_id is not None):
        raise ApplicationStateValidationError("A first save needs its own page allocation")
    ident = content._require_uuid(document_id) if document_id else uuid4()
    if metadata.connected_page_operation_id is not None and document_id is None:
        raise ApplicationStateValidationError(
            "connected-page reservation requires its allocated document ID"
        )
    try:
        with checked_unit_of_work() as conn:
            if authorize_allocation is not None:
                authorize_allocation(conn, world_id)
            if first_save and repo.first_save_allocation(
                conn, ident, kind="worldbuilding_source", world_id=world_id, title=title, campaign_id=campaign_id,
            ) is not None:
                existing = _state(conn, str(ident), world_id)
                enrolled, = conn.execute(
                    "SELECT require_processing_intent FROM content.page_metadata WHERE work_object_id = %s",
                    (ident,),
                ).fetchone()
                if enrolled != require_processing_intent or existing.metadata != metadata:
                    raise ApplicationStateConflictError("Changed page metadata on first-save retry")
                return existing
            _insert_page(conn, ident, world_id, title, campaign_id, metadata, require_processing_intent)
            return _state(conn, str(ident), world_id)
    except psycopg.IntegrityError:
        # Only return the original active allocation. Never rewrite a retried
        # page's current title, body or metadata, or allocate another ID.
        if metadata.connected_page_operation_id is not None:
            try:
                existing = get_page(str(ident), world_id=world_id)
            except ApplicationStateNotFoundError:
                existing = None
            if (
                existing is not None
                and existing.page.status == "active"
                and existing.page.campaign_id == campaign_id
                and existing.metadata.connected_page_operation_id
                == metadata.connected_page_operation_id
            ):
                return existing
        raise ApplicationStateConflictError(
            "authored page identity or reservation is already allocated"
        ) from None



def _insert_page(conn, ident, world_id, title, campaign_id, metadata, require_processing_intent=False):
    now = repo.now_utc()
    page = AuthoredPageObject(
        work_object_id=ident,
        world_id=world_id,
        campaign_id=campaign_id,
        title=content._require_title(title),
        object_revision=1,
        created_at=now,
        updated_at=now,
    )
    repo.insert_work_object(conn, page)
    conn.execute(
        """INSERT INTO content.page_metadata
        (work_object_id,document_class,authority_state,visibility_state,connected_page_operation_id,
         recap_campaign_id,recap_session,require_processing_intent)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            ident,
            metadata.document_class,
            metadata.authority_state,
            metadata.visibility_state,
            metadata.connected_page_operation_id,
            metadata.recap_campaign_id,
            metadata.recap_session,
            require_processing_intent,
        ),
    )


def _mark_authored_markdown(conn, world_id, document_id, revision_id):
    conn.execute(
        """UPDATE ingest.document_revision_work SET authored_markdown = true
           WHERE world_id = %s AND source_id = %s AND revision_id = %s""",
        (world_id, document_id, revision_id),
    )


def create_committed_lore_page(conn, *, world_id: str, title: str, markdown: str):
    """Create a reviewed page and its first revision inside the caller transaction."""
    ident = uuid4()
    metadata = PageMetadata(document_class="lore", authority_state="reviewed")
    _insert_page(conn, ident, world_id, title, None, metadata)
    _page, revision = content._commit_in_connection(
        conn, str(ident), markdown, kind="worldbuilding_source", expected_revision=1,
    )
    _mark_authored_markdown(conn, world_id, ident, revision.work_revision_id)
    return _state(conn, str(ident), world_id), revision


def list_pages(
    *, world_id: str, status: Literal["active", "discarded"] | None = "active"
) -> list[PageState]:
    if (
        not world_id
        or world_id != world_id.strip()
        or status not in {None, "active", "discarded"}
    ):
        raise ApplicationStateValidationError(
            "exact World and valid page status are required"
        )
    query = _PAGE_SELECT + " AND w.world_id = %s"
    params = [world_id]
    if status is not None:
        query += " AND w.status = %s"
        params.append(status)
    with page_read_snapshot() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(query + " ORDER BY w.updated_at DESC, w.work_object_id DESC", params)
        return [_page_from_row(row) for row in cur]


def _editor_snapshot(conn, state: PageState) -> PageSnapshot:
    markdown, digest, working, copy, committed = content._snapshot_body(
        conn, state.page
    )
    return PageSnapshot(
        **state.model_dump(),
        markdown=markdown,
        content_sha256=digest,
        from_working_copy=working,
        working_copy_revision=copy.working_copy_revision if copy else None,
        committed_revision=committed,
        presentation=presentation.read(conn, committed),
    )


def snapshot_page(document_id: str, *, world_id: str) -> PageSnapshot:
    with page_read_snapshot() as conn:
        return _editor_snapshot(conn, _state(conn, document_id, world_id))


def _basis_values(
    expected_revision: int, expected_working_copy_revision: int | None
) -> None:
    if type(expected_revision) is not int or expected_revision < 1:
        raise ApplicationStateValidationError("positive page revision is required")
    if expected_working_copy_revision is not None and (
        type(expected_working_copy_revision) is not int
        or expected_working_copy_revision < 1
    ):
        raise ApplicationStateValidationError(
            "positive working-copy revision or null is required"
        )


def _basis(
    conn,
    page: AuthoredPageObject,
    expected_revision: int,
    expected_working_copy_revision: int | None,
) -> None:
    _basis_values(expected_revision, expected_working_copy_revision)
    copy = repo.get_working_copy(conn, page.work_object_id)
    if (
        page.object_revision != expected_revision
        or (copy.working_copy_revision if copy else None)
        != expected_working_copy_revision
    ):
        raise ApplicationStateConflictError("authored page or working copy changed")


def save_draft(
    document_id: str,
    markdown: str,
    *,
    world_id: str,
    expected_revision: int,
    expected_working_copy_revision: int | None,
) -> PageState:
    with checked_unit_of_work() as conn:
        state = _state(conn, document_id, world_id, lock=True)
        if (
            presentation.read(
                conn,
                repo.get_work_revision(conn, state.page.current_revision_id)
                if state.page.current_revision_id
                else None,
            )
            is not None
        ):
            raise ApplicationStateValidationError(
                "composed Page cannot use Markdown-only working-copy save"
            )
        _basis(conn, state.page, expected_revision, expected_working_copy_revision)
        content._autosave_in_connection(
            conn,
            document_id,
            markdown,
            kind="worldbuilding_source",
            expected_revision=expected_revision,
        )
        return _state(conn, document_id, world_id)


def commit_page(
    document_id: str,
    markdown: str,
    *,
    world_id: str,
    expected_revision: int,
    expected_working_copy_revision: int | None,
    page_presentation=presentation.UNSET,
    layout_writer_profile: PageLayoutWriterProfile | None = None,
    authorize_world=None,
    authorize_commit=None,
    markdown_import: bool = False,
) -> tuple[PageState, WorkRevision]:
    with checked_unit_of_work() as conn:
        return commit_page_in_transaction(
            conn, document_id, markdown, world_id=world_id, expected_revision=expected_revision,
            expected_working_copy_revision=expected_working_copy_revision, page_presentation=page_presentation,
            layout_writer_profile=layout_writer_profile, authorize_world=authorize_world,
            authorize_commit=authorize_commit, markdown_import=markdown_import,
        )


def lock_saved_page(conn, document_id: UUID, *, world_id: str) -> SavedPageContent:
    """Lock before deriving the complete replacement and retained presentation."""
    state = _state(conn, str(document_id), world_id, lock=True)
    if state.page.status != "active":
        raise ApplicationStateConflictError("Page is no longer active")
    return _committed_snapshot(conn, state)


def commit_page_in_transaction(
    conn,
    document_id: str,
    markdown: str,
    *,
    world_id: str,
    expected_revision: int,
    expected_working_copy_revision: int | None,
    page_presentation=presentation.UNSET,
    layout_writer_profile: PageLayoutWriterProfile | None = None,
    authorize_world=None,
    authorize_commit=None,
    markdown_import: bool = False,
) -> tuple[PageState, WorkRevision]:
    """Use the owning transaction, including any receipt and ingestion work."""
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
        raise ApplicationStateValidationError("Page commit requires an active transaction")
    _basis_values(expected_revision, expected_working_copy_revision)
    state = _state(conn, document_id, world_id, lock=True)
    current_revision = (
        repo.get_work_revision(conn, state.page.current_revision_id)
        if state.page.current_revision_id
        else None
    )
    current_presentation = presentation.read(conn, current_revision)
    if state.layout_writer_profile is not None or layout_writer_profile is not None:
        if layout_writer_profile != PAGE_LAYOUT_WRITER_PROFILE:
            raise ApplicationStateConflictError("protected Page requires its layout-aware writer")
        if page_presentation is None or page_presentation is presentation.UNSET:
            raise ApplicationStateValidationError("protected Page requires an explicit retained presentation")
    proposed = presentation.candidate(
        page_presentation, normalize_markdown(markdown), current_presentation
    )
    if proposed is not None and proposed.schema_version == "dmb_page_presentation_v2" and layout_writer_profile != PAGE_LAYOUT_WRITER_PROFILE:
        raise ApplicationStateValidationError("presentation v2 requires its layout-aware writer")
    changed = current_presentation != proposed
    enrolling = layout_writer_profile is not None and state.layout_writer_profile is None
    if enrolling and (not changed or (current_presentation is None and
            (proposed is None or proposed.schema_version != "dmb_page_presentation_v2"))):
        raise ApplicationStateValidationError("protect an existing Page layout through an explicit layout change")
    copy = repo.get_working_copy(conn, state.page.work_object_id)
    # An identical immediate retry may recover the shared committed result;
    # any intervening draft/metadata change invalidates this basis.
    replay = (
        not changed
        and type(expected_revision) is int
        and state.page.object_revision == expected_revision + 1
        and copy is not None
        and copy.working_copy_revision == (expected_working_copy_revision or 0) + 1
        and copy.base_revision_id == state.page.current_revision_id
        and copy.content_sha256 == sha256_utf8(normalize_markdown(markdown))
    )
    if not replay:
        _basis(conn, state.page, expected_revision, expected_working_copy_revision)
    if authorize_world is not None:
        authorize_world(state.page.world_id)
    if authorize_commit is not None:
        authorize_commit(conn, state.page.world_id, len(normalize_markdown(markdown).encode("utf-8")), replay)
    if layout_writer_profile is not None:
        page_id = state.page.work_object_id
        conn.execute("SELECT set_config('dmb.page_layout_writer', %s, true)", (str(page_id),))
        if enrolling:
            conn.execute(
                "INSERT INTO content.page_layout_writer_profile (work_object_id,profile) VALUES (%s,%s)",
                (page_id, layout_writer_profile),
            )
    _page, revision = content._commit_in_connection(
        conn,
        document_id,
        markdown,
        kind="worldbuilding_source",
        expected_revision=expected_revision,
        page_presentation_changed=changed,
    )
    if markdown_import and state.metadata.connected_page_operation_id is None:
        queue_key = (world_id, state.page.work_object_id, revision.work_revision_id)
        if replay:
            rows = conn.execute(
                """SELECT markdown_import FROM ingest.document_revision_work
                   WHERE world_id = %s AND source_id = %s AND revision_id = %s""",
                queue_key,
            ).fetchall()
            if rows and not any(row[0] for row in rows):
                raise ApplicationStateConflictError(
                    "the current revision was saved by an authoring write, not a Markdown import"
                )
        else:
            # The revision advance schedules the queue row in this transaction.
            conn.execute(
                """UPDATE ingest.document_revision_work SET markdown_import = true
                   WHERE world_id = %s AND source_id = %s AND revision_id = %s""",
                queue_key,
            )
    if (
        current_revision is None
        or current_revision.work_revision_id != revision.work_revision_id
    ):
        if not markdown_import and state.metadata.connected_page_operation_id is None and layout_writer_profile is None:
            _mark_authored_markdown(conn, world_id, state.page.work_object_id, revision.work_revision_id)
        presentation.insert(conn, revision, proposed)
    copy = repo.get_working_copy(conn, state.page.work_object_id)
    if copy is not None and copy.content_sha256 != revision.content_sha256:
        # Saving the already committed text explicitly discards a divergent
        # draft. Reuse the shared draft transaction, retaining body history.
        content._autosave_in_connection(
            conn,
            document_id,
            revision.markdown,
            kind="worldbuilding_source",
            expected_revision=_page.object_revision,
        )
    return _state(conn, document_id, world_id), revision


def update_page(
    document_id: str,
    *,
    world_id: str,
    expected_revision: int,
    title: str | None = None,
    metadata: PageMetadata | None = None,
    status: Literal["active", "discarded"] | None = None,
    authorize_world: Callable[[str | None], None] | None = None,
    recap_session: int | None = None,
    recap_campaign_id: str | None = None,
) -> PageState:
    with checked_unit_of_work() as conn:
        is_recap_update = recap_session is not None or recap_campaign_id is not None
        if is_recap_update:
            # Match the native source writer's World-before-page lock order.
            if conn.execute(
                "SELECT 1 FROM workspace.managed_world WHERE world_id = %s FOR SHARE",
                (world_id,),
            ).fetchone() is None:
                raise ApplicationStateNotFoundError("Recap World no longer exists")
        state = _state(conn, document_id, world_id, lock=True)
        if (
            type(expected_revision) is not int
            or state.page.object_revision != expected_revision
        ):
            raise ApplicationStateConflictError("authored page changed")
        if authorize_world is not None:
            authorize_world(state.page.world_id)
        updated_meta = (
            state.metadata
            if metadata is None
            else PageMetadata.model_validate(metadata.model_dump())
        )
        if is_recap_update:
            if recap_session is None or not recap_campaign_id:
                raise ApplicationStateValidationError("Recap requires both a campaign and session")
            if state.page.status != "active":
                raise ApplicationStateValidationError("Recap requires an active Build page")
            if state.page.campaign_id not in {None, state.page.world_id, recap_campaign_id}:
                raise ApplicationStateValidationError("Recap campaign differs from the page campaign")
            updated_meta = PageMetadata.model_validate(
                updated_meta.model_dump() | {"recap_campaign_id": recap_campaign_id, "recap_session": recap_session}
            )
            # An explicit recap selection supplies the class required by the
            # native source write fence. Never classify ordinary prose on save.
            if state.require_processing_intent:
                updated_meta = updated_meta.model_copy(update={"document_class": "recap"})
        if (
            updated_meta.connected_page_operation_id
            != state.metadata.connected_page_operation_id
        ):
            raise ApplicationStateValidationError(
                "connected-page reservation is immutable"
            )
        if status not in {None, "active", "discarded"}:
            raise ApplicationStateValidationError("invalid authored page status")
        updates = {
            "title": content._require_title(title)
            if title is not None
            else state.page.title,
            "status": status or state.page.status,
        }
        if (
            all(getattr(state.page, key) == value for key, value in updates.items())
            and updated_meta == state.metadata
        ):
            return state
        updates.update(object_revision=expected_revision + 1, updated_at=repo.now_utc())
        persisted = repo.update_work_object(
            conn,
            state.page.model_copy(update=updates),
            expected_object_revision=expected_revision,
        )
        if persisted is None:
            raise ApplicationStateConflictError("authored page changed")
        conn.execute(
            "UPDATE content.page_metadata SET document_class=%s,authority_state=%s,visibility_state=%s,recap_campaign_id=%s,recap_session=%s "
            "WHERE work_object_id=%s",
            (
                updated_meta.document_class,
                updated_meta.authority_state,
                updated_meta.visibility_state,
                updated_meta.recap_campaign_id,
                updated_meta.recap_session,
                state.page.work_object_id,
            ),
        )
        return _state(conn, document_id, world_id)


def read_revision(
    document_id: str, *, world_id: str, revision_n: int, expected_sha256: str
) -> WorkRevision:
    if type(revision_n) is not int or revision_n < 1:
        raise ApplicationStateValidationError(
            "positive saved page revision is required"
        )
    with page_read_snapshot() as conn:
        state = _state(conn, document_id, world_id)
        revision = repo.get_work_revision_by_n(
            conn, state.page.work_object_id, revision_n
        )
        if revision is None:
            raise ApplicationStateNotFoundError("saved page revision not found")
        content._require_revision_owner(state.page, revision)
        if revision.content_sha256 != expected_sha256:
            raise ApplicationStateConflictError("saved page revision digest differs")
        return revision


_PAGE_FIELDS = """
    SELECT w.*, m.document_class, m.authority_state, m.visibility_state,
           m.connected_page_operation_id, m.recap_campaign_id, m.recap_session, m.require_processing_intent
"""
_PAGE_TABLES = """
    FROM content.work_object w
    LEFT JOIN content.page_metadata m USING (work_object_id)
"""
_WORKSPACE_SELECT = _PAGE_FIELDS + ", p.profile" + _PAGE_TABLES + """
    LEFT JOIN content.page_layout_writer_profile p USING (work_object_id)
"""
_PAGE_KIND = " WHERE w.kind = 'worldbuilding_source'"
_PAGE_SELECT = _WORKSPACE_SELECT + _PAGE_KIND
_INVENTORY_SELECT = _PAGE_FIELDS + _PAGE_TABLES + _PAGE_KIND


def _page_metadata(row: dict) -> PageMetadata:
    meta = {key: row[key] for key in PageMetadata.model_fields}
    if meta["authority_state"] is None:
        raise ApplicationStateIntegrityError("authored page metadata is missing")
    return PageMetadata.model_validate(meta)


def _page_from_row(row: dict) -> PageState:
    return PageState(
        page=AuthoredPageObject.model_validate(row),
        metadata=_page_metadata(row),
        require_processing_intent=row["require_processing_intent"],
        layout_writer_profile=row["profile"],
    )


def _find_page(conn, document_id: str) -> PageState | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            _PAGE_SELECT + " AND w.work_object_id = %s",
            (content._require_uuid(document_id),),
        )
        row = cur.fetchone()
    return _page_from_row(row) if row is not None else None


def find_page(document_id: str) -> PageState | None:
    """Exact opaque-ID dispatch for the workspace API, never Playable admission."""
    with page_read_snapshot() as conn:
        return _find_page(conn, document_id)


def page_inventory(
    *,
    world_id: str | None = None,
    page_ids: set[UUID] | None = None,
    campaign_id: str | None = None,
    status: str | None = "active",
    limit: int | None = None,
    before: tuple[datetime, UUID] | None = None,
    title_query: str | None = None,
) -> list[PageInventoryEntry]:
    """Listing metadata only. Read full Page state before authoring."""
    if status not in {None, "active", "discarded"}:
        raise ApplicationStateValidationError("invalid page status")
    if page_ids is not None and not page_ids:
        return []
    with page_read_snapshot() as conn:
        clauses, params = [], []
        if page_ids is not None:
            clauses.append("w.work_object_id = ANY(%s)")
            params.append(list(page_ids))
        if world_id is not None:
            clauses.append("w.world_id=%s")
            params.append(world_id)
        if campaign_id is not None:
            clauses.append("w.campaign_id=%s")
            params.append(campaign_id)
        if status is not None:
            clauses.append("w.status=%s")
            params.append(status)
        if title_query:
            clauses.extend(["strpos(lower(w.title), lower(%s)) > 0", "w.current_revision_id IS NOT NULL"])
            params.append(title_query)
        if before is not None:
            clauses.append("(w.updated_at, w.work_object_id) < (%s, %s)")
            params.extend(before)
        order = " ORDER BY w.updated_at DESC"
        if limit is not None or before is not None:
            order += ", w.work_object_id DESC"
        if limit is not None:
            order += " LIMIT %s"
            params.append(limit)
        filters = " AND " + " AND ".join(clauses) if clauses else ""
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(_INVENTORY_SELECT + filters + order, params)
            return [
                PageInventoryEntry(page=AuthoredPageObject.model_validate(row), metadata=_page_metadata(row),
                                   require_processing_intent=row["require_processing_intent"])
                for row in cur
            ]


def page_inventory_campaign_tags(
    *, world_id: str | None, campaign_id: str | None, status: str | None
) -> list[str]:
    """Return campaign tags visible under the same authored-page filters."""
    if status not in {None, "active", "discarded"}:
        raise ApplicationStateValidationError("invalid page status")
    clauses = ["kind = 'worldbuilding_source'", "campaign_id IS NOT NULL"]
    params = []
    for column, value in (
        ("world_id", world_id),
        ("campaign_id", campaign_id),
        ("status", status),
    ):
        if value is not None:
            clauses.append(f"{column} = %s")
            params.append(value)
    with checked_unit_of_work() as conn:
        rows = conn.execute(
            "SELECT DISTINCT campaign_id FROM content.work_object WHERE "
            + " AND ".join(clauses),
            params,
        ).fetchall()
    return sorted(row[0] for row in rows)


def _committed_snapshot(conn, state: PageState) -> SavedPageContent:
    revision = None
    if state.page.current_revision_id is not None:
        revision = repo.get_work_revision(conn, state.page.current_revision_id)
        if revision is None:
            raise ApplicationStateIntegrityError("saved Page revision is missing")
        content._require_revision_owner(state.page, revision)
    return SavedPageContent(
        **dict(state),
        revision=revision,
        presentation=presentation.read(conn, revision),
    )


def saved_page_in_transaction(conn, document_id: UUID, *, world_id: str) -> SavedPageContent | None:
    """Read verified saved content inside the caller's repeatable read."""
    state = _find_page(conn, str(document_id))
    if state is None or state.page.world_id != world_id or state.page.status != "active":
        return None
    return _committed_snapshot(conn, state)


def committed_page(document_id: str, *, world_id: str) -> CommittedPageSnapshot:
    """Read saved bytes and current CAS basis coherently, ignoring draft content."""
    with page_read_snapshot() as conn:
        saved = _committed_snapshot(conn, _state(conn, document_id, world_id))
        return CommittedPageSnapshot(
            **dict(saved),
            working_copy_revision=repo.get_working_copy_revision(conn, saved.page.work_object_id),
        )


class SavedProseSnapshot(BaseModel):
    recap_session: int | None
    title: str
    visibility_state: Literal["internal", "player_safe"]
    object_revision: int
    work_revision_id: UUID
    working_copy_revision: int | None
    dirty: bool
    markdown: str
    content_sha256: str


_PROSE_FIELDS = """
    SELECT page.work_object_id, page.title, metadata.visibility_state, metadata.recap_session, page.object_revision,
           revision.work_revision_id, draft.working_copy_revision,
           (draft.work_object_id IS NOT NULL AND draft.markdown IS DISTINCT FROM revision.markdown) AS dirty,
           revision.markdown, revision.content_sha256
"""
# Enrolled Build pages can be saved before the GM selects a processing type.
_SAVED_READ_CLASS = """
    AND (metadata.document_class <> ''
         OR (metadata.document_class IS NULL AND metadata.require_processing_intent))
"""

_COMMITTED_PROSE_SCOPE = """
    FROM content.work_object AS page
    JOIN content.page_metadata AS metadata USING (work_object_id)
    JOIN content.work_revision AS revision
      ON revision.work_revision_id = page.current_revision_id
     AND revision.work_object_id = page.work_object_id
     AND revision.world_id = page.world_id
    LEFT JOIN content.working_copy AS draft ON draft.work_object_id = page.work_object_id
    WHERE page.world_id = %s
      AND page.kind = 'worldbuilding_source' AND page.status = 'active'
      AND metadata.authority_state IN ('draft', 'reviewed', 'canonical')
"""


_PROSE_SCOPE = _COMMITTED_PROSE_SCOPE + " AND metadata.document_class <> '' "


def _passage_scope(*, direct):
    # Owner-directed corrections can use the same committed plain pages as
    # World reads. Historical citation/offer flows retain their typed scope.
    scope = _COMMITTED_PROSE_SCOPE + _SAVED_READ_CLASS if direct else _PROSE_SCOPE
    return scope + """
        AND metadata.recap_session IS NULL
        AND metadata.visibility_state IN ('internal', 'player_safe')
    """


def saved_prose_titles(conn, world_id, *, direct=False):
    """Read titles only, within the same scope as original page discovery."""
    return dict(conn.execute("SELECT page.work_object_id, page.title " + _passage_scope(direct=direct), (world_id,)))


def prose_catalog_digest(conn, world_id, *, direct=False):
    """A new, changed or withdrawn page can change which originals compete."""
    rows = conn.execute("SELECT page.work_object_id, page.current_revision_id, page.object_revision "
                        + _passage_scope(direct=direct) + " ORDER BY page.work_object_id", (world_id,))
    return sha256_utf8("\n".join(f"{page}:{revision}:{number}" for page, revision, number in rows))


def _checked_prose(row):
    if sha256_utf8(row["markdown"]) != row["content_sha256"]:
        raise ApplicationStateIntegrityError("committed revision content SHA does not match its Markdown")
    return SavedProseSnapshot.model_validate(row)


def saved_prose_snapshot(conn, document_id: UUID, *, world_id: str, direct=False) -> SavedProseSnapshot | None:
    """One statement keeps the saved text and both revision counters coherent at READ COMMITTED."""
    with conn.cursor(row_factory=dict_row) as cur:
        scope = _passage_scope(direct=True) if direct else _PROSE_SCOPE
        cur.execute(_PROSE_FIELDS + scope + " AND page.work_object_id = %s", (world_id, document_id))
        row = cur.fetchone()
    return None if row is None else _checked_prose(row)


def saved_paragraph_matches(world_id, revisions, words, *, recaps=None):
    """Only request words can leave storage. A match is never a passage grant."""
    if not revisions or not words:
        return {}
    recaps = recaps or {}
    with page_read_snapshot() as conn:
        conn.execute("SET LOCAL statement_timeout = '250ms'")
        rows = conn.execute(r"""
            WITH offered AS (
                SELECT page.work_object_id AS id, page.object_revision AS rev, revision.markdown
        """ + _COMMITTED_PROSE_SCOPE + _SAVED_READ_CLASS + r"""
                  AND metadata.visibility_state IN ('internal', 'player_safe')
                  AND ((metadata.recap_session IS NULL AND NOT page.work_object_id = ANY(%s::uuid[]))
                       OR (metadata.document_class = 'recap'
                           AND (page.campaign_id IS NULL OR page.campaign_id IN (page.world_id, metadata.recap_campaign_id))
                           AND (page.work_object_id, metadata.recap_campaign_id, metadata.recap_session)
                               IN (SELECT * FROM unnest(%s::uuid[], %s::text[], %s::integer[]))))
                  AND page.work_object_id = ANY(%s)
                  AND octet_length(revision.markdown) <= 262144
                  AND encode(sha256(convert_to(revision.markdown, 'UTF8')), 'hex') = revision.content_sha256
            )
            SELECT id, rev, best.hits[1:8]
            FROM offered CROSS JOIN LATERAL (
                SELECT hits FROM (
                    SELECT n, ARRAY(
                        SELECT lower(unnest(%s::text[]))
                        INTERSECT SELECT unnest(regexp_split_to_array(lower(paragraph), '\W+'))
                        ORDER BY 1
                    ) AS hits
                    FROM unnest(string_to_array(markdown, E'\n\n')) WITH ORDINALITY AS p(paragraph, n)
                ) AS matched ORDER BY cardinality(hits) DESC, n LIMIT 1
            ) AS best
        """, (world_id, list(recaps), list(recaps), [c for c, _ in recaps.values()],
              [n for _, n in recaps.values()], list(revisions), sorted(words)))
        return {key: hits for key, revision, hits in rows if hits and revisions[key] == revision}


def search_saved_prose(conn, world_id, words, *, tokenize, limit, direct=False):
    """Stream potential matches. Only Buddy's tokenizer determines eligibility."""
    if not words:
        return []
    # PostgreSQL case-insensitive matching cannot expand ß to ss. Use SQL
    # only to skip ASCII bodies that cannot possibly contain a query word.
    patterns = ["%" + term + "%" for term in words if term.isascii()]
    matches = []
    with conn.cursor(name="revision_" + uuid4().hex, row_factory=dict_row) as cur:
        cur.itersize = 4
        cur.execute(_PROSE_FIELDS + _passage_scope(direct=direct) + """
            AND (octet_length(revision.markdown) <> char_length(revision.markdown)
                 OR revision.markdown COLLATE "C" ILIKE ANY (%s::text[]))
            ORDER BY page.work_object_id
        """, (world_id, patterns))
        for row in cur:
            if words.isdisjoint(tokenize(row["markdown"])):
                continue
            if len(matches) == limit:
                return None
            matches.append((row["work_object_id"], _checked_prose(row)))
    return matches


def read_selected_page_body_in_transaction(
    conn,
    document_id: UUID,
    *,
    world_id: str,
    object_revision: int,
    title: str,
    visibility: Literal["internal", "player_safe"],
    expected_recap: tuple[str, int] | None = None,
) -> tuple[str, str] | None:
    """Read an exact saved-page body inside its admitted App transaction."""
    row = conn.execute(
        """
        SELECT revision.markdown, revision.content_sha256, metadata.document_class,
               metadata.recap_campaign_id, metadata.recap_session, page.campaign_id
        FROM content.work_object AS page
        JOIN content.page_metadata AS metadata USING (work_object_id)
        JOIN content.work_revision AS revision
          ON revision.work_revision_id = page.current_revision_id
         AND revision.work_object_id = page.work_object_id
         AND revision.world_id = page.world_id
        WHERE page.work_object_id = %s AND page.world_id = %s
          AND page.kind = 'worldbuilding_source' AND page.status = 'active'
          AND page.object_revision = %s AND page.title = %s
          AND metadata.visibility_state = %s
        """ + _SAVED_READ_CLASS + """
          AND metadata.authority_state IN ('draft', 'reviewed', 'canonical')
        """,
        (document_id, world_id, object_revision, title, visibility),
    ).fetchone()
    if row is None:
        return None
    markdown, content_sha256, document_class, campaign, session, owner = row
    if expected_recap is not None and (
        document_class != "recap" or (campaign, session) != expected_recap
        or owner not in (None, world_id, campaign)
    ):
        return None
    if sha256_utf8(markdown) != content_sha256:
        raise ApplicationStateIntegrityError("committed revision content SHA does not match its Markdown")
    return markdown, content_sha256


def _workspace_state(conn, ident: UUID) -> PageState | ContentSnapshot:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(_WORKSPACE_SELECT + " WHERE w.work_object_id = %s", (ident,))
        row = cur.fetchone()
    if row is None:
        raise ApplicationStateNotFoundError(f"workspace document not found: {ident}")
    if row["kind"] == "worldbuilding_source":
        return _page_from_row(row)
    # Playable record status depends on the verified working copy and current revision.
    return content._content_snapshot(conn, WorkObject.model_validate(row))


def workspace_document_header(document_id: str) -> AuthoredPageObject | WorkObject:
    """Read the stored document identity for access checks without editor content."""
    ident = content._require_uuid(document_id)
    with page_read_snapshot() as conn:
        record = repo.get_work_object(conn, ident)
    if record is None:
        raise ApplicationStateNotFoundError(f"workspace document not found: {ident}")
    return record


def workspace_record_state(document_id: str) -> PageState | ContentSnapshot:
    ident = content._require_uuid(document_id)
    with page_read_snapshot() as conn:
        return _workspace_state(conn, ident)


def workspace_editor_snapshot(document_id: str) -> PageSnapshot | ContentSnapshot:
    """Resolve the opaque ID and read its editor body in the same snapshot."""
    ident = content._require_uuid(document_id)
    with page_read_snapshot() as conn:
        state = _workspace_state(conn, ident)
        return _editor_snapshot(conn, state) if isinstance(state, PageState) else state


def _world_runbook(conn, ident: UUID, world_id: str) -> WorkObject:
    obj = repo.get_work_object(conn, ident)
    if not world_id or not isinstance(obj, WorkObject) or obj.kind != "runbook" or obj.world_id != world_id:
        raise ApplicationStateNotFoundError("Runbook is not owned by the selected World")
    if obj.campaign_id is not None or obj.target_session is not None:
        raise ApplicationStateIntegrityError("World-owned Runbooks require an explicit World-only owner")
    return obj


def workspace_runbook_snapshot(document_id: str, *, world_id: str) -> ContentSnapshot:
    ident = content._require_uuid(document_id)
    with page_read_snapshot() as conn:
        return content._content_snapshot(conn, _world_runbook(conn, ident, world_id))


def workspace_runbook_revision(
    document_id: str, *, world_id: str, revision_n: int | None, expected_sha256: str | None,
) -> CommittedPlayableRevision:
    ident = content._require_uuid(document_id)
    with page_read_snapshot() as conn:
        obj = _world_runbook(conn, ident, world_id)
        # Preserve editor integrity checks, including SHA verification of a divergent draft.
        _, _, from_working, _, current = content._snapshot_body(conn, obj)
        if revision_n is None:
            if current is None:
                raise ApplicationStateConflictError("runbook workspace document is not committed")
            revision = current
        else:
            content._require_revision_n(revision_n)
            if expected_sha256 is None:
                raise ApplicationStateValidationError(
                    "expected_sha256 is required for an exact World Runbook revision"
                )
            revision = content._read_revision_pin(conn, obj, revision_n, expected_sha256, current)
        return CommittedPlayableRevision(
            work_object=obj, work_revision=revision,
            has_divergent_working_copy=current is not None and from_working,
        )


def workspace_committed_page(document_id: str) -> SavedPageContent | None:
    """Committed and passage views admit authored Pages only."""
    with page_read_snapshot() as conn:
        state = _find_page(conn, document_id)
        return _committed_snapshot(conn, state) if state is not None else None


def imported_recap_id(world_id: str, source_revision: str) -> UUID:
    """Stable identity in the private import manifest for Graph-backed Pages."""
    from uuid import NAMESPACE_URL, uuid5

    return uuid5(NAMESPACE_URL, f"buddy/recap/{world_id}/{source_revision}")


def cited_recap(world_id: str, source_revision: str, digest: str) -> dict | None:
    """Resolve an unambiguous original body, never a later working copy."""
    with page_read_snapshot() as conn:
        rows = conn.execute(
            """SELECT w.work_object_id, w.title, original.markdown, current.revision_n
               FROM content.work_object w
               JOIN content.page_metadata m USING (work_object_id)
               JOIN content.work_revision original USING (work_object_id)
               JOIN content.work_revision current ON current.work_revision_id = w.current_revision_id
               WHERE w.world_id = %s AND w.work_object_id = %s AND w.status = 'active'
                 AND w.kind = 'worldbuilding_source' AND m.document_class = 'recap'
                 AND m.require_processing_intent AND m.recap_session IS NOT NULL
                 AND original.revision_n = 1 AND original.content_sha256 = %s
               LIMIT 2""",
            (world_id, imported_recap_id(world_id, source_revision), digest),
        ).fetchall()
    if len(rows) != 1 or sha256_utf8(rows[0][2]) != digest:
        return None
    doc, title, body, current = rows[0]
    return dict(world=world_id, page=str(doc), title=title, body=body, current=current, revision=1)
