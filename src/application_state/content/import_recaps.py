"""Import a reviewed set of historical Recaps without requesting processing."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from application_state.content import pages
from application_state.content.types import normalize_markdown, sha256_utf8
from application_state.unit_of_work import checked_unit_of_work


class RecapPage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    document_id: UUID
    title: str
    campaign: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
    session: int = Field(strict=True, ge=1, le=2147483647)
    markdown: str
    digest: str = Field(pattern=r"^[a-f0-9]{64}$")


def import_recaps(world_id: str, rows: list[RecapPage], *, campaigns: set[str]) -> int:
    """Operator-only. Supply the verified campaign membership for this World.

    Reserve IDs in the release manifest. A retry can only reuse an identical
    first revision. Never replace edits, move existing content or publish.
    """
    if not rows or len({r.document_id for r in rows}) != len(rows):
        raise ValueError("Expected unique Page IDs")
    if len({r.digest for r in rows}) != len(rows):
        raise ValueError("Resolve repeated bodies before import")
    for row in rows:
        if row.campaign not in campaigns or not row.markdown.strip():
            raise ValueError("Invalid campaign or empty content")
        if normalize_markdown(row.markdown) != row.markdown or sha256_utf8(row.markdown) != row.digest:
            raise ValueError("Page bytes differ from reviewed source")

    created = 0
    with checked_unit_of_work() as conn:
        if not conn.execute(
            "SELECT 1 FROM workspace.managed_world WHERE world_id = %s FOR UPDATE",
            (world_id,),
        ).fetchone():
            raise ValueError("Unknown World")
        for row in rows:
            existing = conn.execute(
                """SELECT w.work_object_id, r.revision_n, r.markdown, m.document_class,
                          m.require_processing_intent, w.status, w.campaign_id,
                          m.recap_campaign_id, m.recap_session
                   FROM content.work_object w
                   JOIN content.page_metadata m USING (work_object_id)
                   JOIN content.work_revision r USING (work_object_id)
                   WHERE w.world_id = %s AND r.content_sha256 = %s
                     AND (w.work_object_id <> %s OR r.revision_n = 1)""",
                (world_id, row.digest, row.document_id),
            ).fetchall()
            if existing:
                if (len(existing) != 1 or existing[0][:7] != (
                    row.document_id, 1, row.markdown, "recap", True, "active", world_id
                ) or existing[0][7] not in campaigns or not existing[0][8]):
                    raise ValueError("Existing Page requires reconciliation")
                continue
            metadata = pages.PageMetadata(
                document_class="recap", recap_campaign_id=row.campaign, recap_session=row.session
            )
            # The World owns the Page. A campaign pin on the work object
            # would prevent moving the Recap between verified campaigns.
            pages._insert_page(
                conn, row.document_id, world_id, row.title, world_id, metadata,
                require_processing_intent=True,
            )
            _, revision = pages.content._commit_in_connection(
                conn, str(row.document_id), row.markdown,
                kind="worldbuilding_source", expected_revision=1,
            )
            if revision.content_sha256 != row.digest or revision.revision_n != 1:
                raise ValueError("Unexpected Page revision")
            created += 1
        if conn.execute(
            "SELECT 1 FROM ingest.document_revision_work WHERE source_id = ANY(%s) LIMIT 1",
            ([r.document_id for r in rows],),
        ).fetchone():
            raise ValueError("Processing work exists for imported Pages")
    return created
