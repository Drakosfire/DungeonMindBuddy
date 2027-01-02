"""Request-local proof for a completed World discussion grounded in lore.

Use only replay-validated executions. Reopen the actual Core reads under
the caller's current authority, then check App identity at use. Neither
a citation label nor a retained passage grants access.
"""
from dataclasses import dataclass
from uuid import UUID

from .creative_decisions import Scope
from .revision_destination import NativePageBasis, RevisionReaders


@dataclass(frozen=True)
class Grounding:
    scope: Scope
    turn: UUID
    pages: tuple[tuple[str, NativePageBasis], ...]


def _catalogs(execution, world):
    from .native_corpus import NativeDirectSourceObservedV1, NativePublishedPageCatalogV1
    from .native_execution import NativeWorldActionV1, NativeWriterAuthorizedV1
    from .native_retrieval import NativeRetrievalSelectedV1

    if type(execution.policy.action) is not NativeWorldActionV1:
        return ()
    reads = []
    writers = []
    for event in execution.events:
        if isinstance(event, NativeRetrievalSelectedV1):
            if (event.selected_read not in (None, "read_source")
                    or any((event.world_action, event.preview_capability, event.revision_response,
                            event.revision_destination, event.saved_origin, event.draft_origin,
                            event.graph_guidance, event.inventory, event.inventory_query))):
                return ()
        elif type(event) is NativeDirectSourceObservedV1:
            if (type(event.catalog) is not NativePublishedPageCatalogV1
                    or event.catalog.authority.managed_world_id != world or not event.excerpt):
                return ()
            reads.append(event)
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
            "native_read_batch_concluded_v1", "completion_binding",
        }:
            return ()
    # Check all observations, including passages the model did not cite.
    if (not reads or not writers or any(w.native_read_event_ids for w in writers[:-1])
            or tuple(sorted((r.event_id for r in reads), key=str)) != writers[-1].native_read_event_ids):
        return ()
    return tuple(r.catalog for r in reads)


def resolve(scope: Scope, turn: UUID, execution, readers: RevisionReaders) -> Grounding | None:
    """Resolve outside the App write transaction. Do not search by content."""
    catalogs = _catalogs(execution, scope.world)
    if not catalogs or not readers.may_search_pages(scope.world):
        return None
    pages = []
    for catalog in catalogs:
        try:
            page = readers.native_origin(scope.world, catalog)
            if (not isinstance(page, NativePageBasis)
                    or page.content_sha256 != catalog.source.revision.content_sha256
                    or str(UUID(page.document_id)) != page.document_id):
                return None
        except ValueError:
            return None
        pages.append((catalog.catalog_sha256, page))
    return Grounding(scope, turn, tuple(pages))


def current(conn, scope, turn, execution, proof: Grounding | None):
    if proof is None or proof.scope != scope or proof.turn != turn or not proof.pages:
        return False
    catalogs = _catalogs(execution, scope.world)
    if tuple(c.catalog_sha256 for c in catalogs) != tuple(key for key, _ in proof.pages):
        return False
    pages = [page for _, page in proof.pages]
    if any(page.content_sha256 != catalog.source.revision.content_sha256
           for page, catalog in zip(pages, catalogs, strict=True)):
        return False
    return conn.execute(
        """
        SELECT 1
        FROM unnest(%s::uuid[], %s::bigint[], %s::text[]) AS pin(work_object_id, rev, digest)
        JOIN content.work_object w USING (work_object_id)
        JOIN content.page_metadata p USING (work_object_id)
        JOIN content.work_revision r ON r.work_revision_id=w.current_revision_id
            AND r.work_object_id=w.work_object_id AND r.world_id=w.world_id
        WHERE w.world_id=%s AND w.kind='worldbuilding_source'
          AND w.status='active' AND (w.campaign_id IS NULL OR w.campaign_id=w.world_id)
          AND p.document_class='lore' AND p.visibility_state='internal'
          AND p.recap_campaign_id IS NULL AND p.recap_session IS NULL
          AND w.object_revision=pin.rev AND r.content_sha256=pin.digest
        HAVING count(*)=%s
        """,
        ([UUID(p.document_id) for p in pages], [p.registry_revision for p in pages],
         [p.content_sha256 for p in pages], scope.world, len(pages)),
    ).fetchone() is not None
