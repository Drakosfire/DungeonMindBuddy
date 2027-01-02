"""Request-local proof for a completed World discussion grounded in authorized passages.

Use only replay-validated executions. Reopen the actual Core reads under
the caller's current authority, then check App identity at use. Neither
a citation label nor a retained passage grants access.
"""
from dataclasses import dataclass
from uuid import UUID

from psycopg import OperationalError

from .creative_decisions import Scope
from .revision_destination import NativePageBasis, RevisionReaders


@dataclass(frozen=True)
class Grounding:
    scope: Scope
    readers: RevisionReaders
    lock_pages: bool = False


def _catalogs(execution, world):
    from .native_corpus import (
        NativeBodyReadObservedV1, NativeDirectSourceObservedV1,
        NativePublishedPageCatalogV1, NativePublishedRecapCatalogV1, acquired_body_catalogs,
    )
    from .native_execution import NativeWorldActionV1, NativeWriterAuthorizedV1
    from .native_retrieval import NativeRetrievalSelectedV1

    if type(execution.policy.action) is not NativeWorldActionV1:
        return ()
    catalogs = acquired_body_catalogs(execution)
    passages = []
    reads = []
    writers = []
    for event in execution.events:
        if isinstance(event, NativeRetrievalSelectedV1):
            if (event.selected_read not in (None, "read_source")
                    or any((event.world_action, event.preview_capability, event.revision_response,
                            event.revision_destination, event.saved_origin, event.draft_origin,
                            event.graph_guidance, event.inventory, event.inventory_query))):
                return ()
        elif type(event) in (NativeDirectSourceObservedV1, NativeBodyReadObservedV1):
            reads.append(event)
            # Writer accounting includes attempts with no body. They contributed no
            # passage, but must still match the exact authorized set below.
            if event.excerpt is None and event.failure_code == "native_body_unavailable":
                continue
            if event.excerpt is None or event.failure_code is not None:
                return ()
            catalog = catalogs.get(event.excerpt.catalog_sha256)
            if (type(catalog) not in (NativePublishedPageCatalogV1, NativePublishedRecapCatalogV1)
                    or catalog.authority.managed_world_id != world):
                return ()
            passages.append(catalog)
        elif type(event) is NativeWriterAuthorizedV1:
            if any((event.included_assertion_ids, event.included_relationship_ids,
                    event.included_evidence_ref_ids, event.included_graph_event_ids,
                    event.included_source_read_event_ids, event.discussion_saved,
                    event.discussion_draft, event.adventure, event.build_suggestion)):
                return ()
            writers.append(event)
        elif event.kind not in {
            "native_retrieval_authorized_v1", "provider_outcome", "native_play_source_started_v1",
            "native_play_source_settled_v1", "native_direct_source_authorized_v1",
            "native_body_search_authorized_v1", "native_body_search_observed_v1", "native_body_read_authorized_v1",
            "native_read_batch_concluded_v1", "completion_binding",
        }:
            return ()
    # Check all observations, including passages the model did not cite.
    if (not reads or not writers or any(w.native_read_event_ids for w in writers[:-1])
            or tuple(sorted((r.event_id for r in reads), key=str)) != writers[-1].native_read_event_ids):
        return ()
    return tuple(passages)


def _current_recap(conn, scope, catalog, origin, lock):
    """Bind a registered recap to exactly one current internal Page, including legacy imports."""
    source = catalog.source
    if not origin or not source.registered_campaign_id or type(source.session_scope) is not int:
        return False
    artifact, revision = origin
    # Resolve imports through immutable publication history BEFORE filtering
    # current visibility. A hidden producer cannot be replaced with a copy.
    from psycopg.rows import dict_row
    from application_state.ingest.recap_producer import verified_links

    build = artifact.startswith("artifact:recap:build:")
    with conn.cursor(row_factory=dict_row) as cursor:
        producers = cursor.execute(
            """
            SELECT a.source_artifact_id AS artifact, s.lineage->>'workspace_document_id' AS document_id,
                   s.lineage->'workspace_document_revision' AS page_revision, s.content_sha256 AS sha256,
                   a.campaign_id AS campaign, a.session_id AS session
            FROM source.artifact a JOIN source.revision s USING (source_artifact_id)
            WHERE a.world_id=%s AND a.source_domain='recap' AND a.campaign_id=%s AND a.session_id=%s
              AND s.content_sha256=%s AND a.source_artifact_id LIKE 'artifact:recap:build:%%'
              AND (NOT %s OR (a.source_artifact_id=%s AND s.source_revision_id=%s))
            """, (catalog.authority.native_world_id, source.registered_campaign_id,
                  f"session-{source.session_scope}", source.revision.content_sha256, build, artifact, revision),
        ).fetchall()
    if len(producers) != 1 or not any(verified_links(scope.world, catalog.authority.native_world_id, producers)):
        return False
    producer, = producers
    rows = conn.execute(
        """
        SELECT w.work_object_id
        FROM source.artifact a JOIN source.revision s USING (source_artifact_id)
        JOIN content.page_metadata p ON p.recap_campaign_id=a.campaign_id
        JOIN content.work_object w USING (work_object_id)
        JOIN content.work_revision r ON r.work_revision_id=w.current_revision_id
            AND r.work_object_id=w.work_object_id AND r.world_id=w.world_id
        WHERE a.world_id=%s AND a.source_domain='recap' AND a.source_artifact_id=%s
          AND s.source_revision_id=%s AND s.content_sha256=%s
          AND a.campaign_id=%s AND a.session_id=%s AND p.recap_session=%s
          AND w.world_id=%s AND w.status='active' AND w.kind='worldbuilding_source'
          AND (w.campaign_id IS NULL OR w.campaign_id=w.world_id)
          AND p.document_class='recap' AND p.visibility_state='internal'
          AND r.content_sha256=s.content_sha256
          AND w.work_object_id::text=%s AND w.object_revision=%s
        ORDER BY w.work_object_id
        """ + (" FOR SHARE OF w, p" if lock else ""),
        (catalog.authority.native_world_id, artifact, revision, source.revision.content_sha256,
         source.registered_campaign_id, f"session-{source.session_scope}", source.session_scope,
         scope.world, producer["document_id"], producer["page_revision"]),
    ).fetchall()
    return len(rows) == 1


def current(conn, scope: Scope, execution, access: Grounding | None) -> bool:
    """Reopen the exact catalogs. Never accept caller-provided page matches."""
    if access is None or access.scope != scope:
        return False
    from .native_corpus import NativePublishedRecapCatalogV1

    readers = access.readers
    catalogs = _catalogs(execution, scope.world)
    if not catalogs or not readers.may_search_pages(scope.world):
        return False
    pages = []
    for catalog in catalogs:
        try:
            if type(catalog) is NativePublishedRecapCatalogV1:
                if readers.recap_origin is None or not _current_recap(
                    conn, scope, catalog, readers.recap_origin(scope.world, catalog), access.lock_pages
                ):
                    return False
                continue
            page = readers.native_origin(scope.world, catalog)
            if (not isinstance(page, NativePageBasis)
                    or page.content_sha256 != catalog.source.revision.content_sha256
                    or str(UUID(page.document_id)) != page.document_id):
                return False
        except (OperationalError, PermissionError, ValueError):
            return False
        pages.append(page)
    if not pages:
        return True
    rows = conn.execute(
        """
        SELECT 1
        FROM unnest(%s::uuid[], %s::bigint[], %s::text[]) AS pin(work_object_id, rev, digest)
        JOIN content.work_object w USING (work_object_id)
        JOIN content.page_metadata p USING (work_object_id)
        JOIN content.work_revision r ON r.work_revision_id=w.current_revision_id
            AND r.work_object_id=w.work_object_id AND r.world_id=w.world_id
        WHERE w.world_id=%s AND w.kind='worldbuilding_source'
          AND w.status='active' AND (w.campaign_id IS NULL OR w.campaign_id=w.world_id)
          AND (p.document_class='lore' OR p.document_class IS NULL) AND p.visibility_state='internal'
          AND p.recap_campaign_id IS NULL AND p.recap_session IS NULL
          AND w.object_revision=pin.rev AND r.content_sha256=pin.digest
        ORDER BY w.work_object_id
        """ + (" FOR SHARE OF w, p" if access.lock_pages else ""),
        ([UUID(p.document_id) for p in pages], [p.registry_revision for p in pages],
         [p.content_sha256 for p in pages], scope.world),
    ).fetchall()
    return len(rows) == len(pages)
