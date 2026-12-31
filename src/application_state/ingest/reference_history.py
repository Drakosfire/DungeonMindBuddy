"""Select earlier eligible Worldbuilding inputs in a repeatable saved-page snapshot."""

from contextlib import nullcontext
from application_state.content.pages import page_read_snapshot
from .reference_catalog import selections
from graph_memory.extraction.worldbuilding_extraction_profile import (
    WORLDBUILDING_PROFILE,
)


def earlier_pages(work, operation, pinned, *, snapshot=None):
    if work.is_recap:
        raise ValueError("Reference history requires a Worldbuilding page")
    with (nullcontext(snapshot) if snapshot is not None else page_read_snapshot()) as conn:
        catalog = selections(conn, work.world_id, operation["subject"],
                             operation["binding"], operation["profile"])
        entry = catalog.get(str(work.source_id)) if catalog else None
        ordered = entry[1] if entry else None
        return conn.execute(
            """
            SELECT w.work_object_id::text, w.campaign_id, w.object_revision,
                   r.content_sha256, r.markdown
            FROM content.work_object active
            JOIN content.work_object w ON w.world_id=active.world_id
              AND CASE WHEN %s::uuid[] IS NULL
                       THEN (w.created_at,w.work_object_id)<(active.created_at,active.work_object_id)
                       ELSE w.work_object_id=ANY(%s::uuid[]) END
            JOIN content.page_metadata m ON m.work_object_id=w.work_object_id
            JOIN ingest.current_document_ingest_input i ON i.source_id=w.work_object_id
              AND i.world_id=w.world_id AND i.revision_id=w.current_revision_id
            JOIN content.work_revision r ON r.work_revision_id=i.revision_id
              AND r.work_object_id=i.source_id AND r.world_id=i.world_id
              AND r.content_sha256=i.content_sha256
            WHERE active.world_id=%s AND active.work_object_id=%s
              AND active.current_revision_id=%s AND active.status='active'
              AND w.kind='worldbuilding_source' AND w.status='active'
              AND (w.campaign_id IS NULL OR w.campaign_id IN (w.world_id,%s))
              AND m.document_class=ANY(%s) AND m.recap_session IS NULL
              AND m.recap_campaign_id IS NULL
              AND m.visibility_state IN ('internal','player_safe')
              AND (%s::uuid[] IS NULL OR w.work_object_id=ANY(%s::uuid[]))
              AND ((%s AND NOT m.require_processing_intent) OR EXISTS (
                SELECT FROM ingest.document_revision_work j
                JOIN ingest.processing_operation o USING(work_id)
                WHERE (j.world_id,j.source_id,j.revision_id,j.context_sha256,j.reader_version)
                    = (i.world_id,i.source_id,i.revision_id,i.context_sha256,i.reader_version)
                  AND o.page_revision=w.object_revision AND o.session_number IS NULL
                  AND o.subject IS NOT DISTINCT FROM %s AND o.binding=%s
                  AND (%s OR o.profile=%s)))
            ORDER BY array_position(%s::uuid[],w.work_object_id),w.created_at,w.work_object_id
        """,
            (
                ordered, ordered,
                work.world_id,
                work.source_id,
                work.revision_id,
                work.campaign_id,
                sorted(WORLDBUILDING_PROFILE.admitted_document_classes),
                pinned,
                pinned,
                catalog is None,
                operation["subject"],
                operation["binding"],
                catalog is None, operation["profile"], ordered,
            ),
        ).fetchall()
