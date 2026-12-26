"""Names for recorded hop endpoints under their original Graph authority."""
from contextlib import nullcontext

from dungeonmind.application.vnext.entity_reads import EntityReadService
from dungeonmind.application.vnext.read_context import KnowledgeReadContext
from dungeonmind.application.vnext.records import ParsedLiteralValue, ParsedTermRefValue


def admitted_hop_names(rows, node_ids, *, world_id, revision_id):
    names = {}
    kinds = {}
    for node_id, row in zip(node_ids, rows, strict=True):
        identity = row.identity
        if (identity.entity_id, identity.space_id, identity.revision_id) != (node_id, world_id, revision_id):
            raise ValueError("Retrieval name read changed its pinned identity")
        if not row.found or row.completeness.status != "complete":
            continue
        values = sorted({
            claim.value.value.strip()
            for claim in row.assertions
            if claim.subject_entity_id == node_id and claim.predicate == "dnd5e:name"
            and isinstance(claim.value, ParsedLiteralValue)
            and isinstance(claim.value.value, str) and claim.value.value.strip()
        })
        if values:
            names[node_id] = " / ".join(values)[:128]
        classifications = {
            claim.value.term for claim in row.assertions
            if claim.subject_entity_id == node_id and claim.predicate == "dnd5e:classification"
            and isinstance(claim.value, ParsedTermRefValue)
        }
        if len(classifications) == 1:
            kinds[node_id] = classifications.pop()[:64]
    return {'labels': names, 'kinds': kinds} if names or kinds else {}


def read_retrieval_hop_names(context, node_ids):
    from .hosted_native_graph_access import require_guest_read_access
    from .plan_source_turn import prepare_selective_query

    authority = context.query.authority
    world_id, revision = authority.native_world_id, authority.revision_id
    world = authority.managed_world_id
    require_guest_read_access(context.principal, world)
    if context.resolve_binding(world) != context.binding:
        return {}
    from dungeonmind.infrastructure.postgres.record_head import RecordHead

    record = isinstance(context.pinned, RecordHead)
    read = None if record else context.pinned[0]
    if record:
        from .record_graph_discovery import hop_rows

        rows = hop_rows(context, node_ids)
    elif isinstance(read, KnowledgeReadContext):
        # Keep provenance memo state independent of the answer worker.
        pinned = KnowledgeReadContext(
            parsed=read.parsed, request=read.request, domain_contract=read.domain_contract,
            semantic_profile=read.semantic_profile, domain_policy=read.domain_policy,
            source_reader=read.source_reader,
        )
        rows = EntityReadService().get_entities(pinned, node_ids)
    else:
        if authority.scope_mode != "world":
            return {}

        def read_names(source):
            if (source.authority.native_world_id, source.authority.revision_id,
                    source.authority.binding_version, source.access.source_view.epoch,
                    source.authority.domain_ref, source.authority.profile_ref) != (
                    world_id, revision, authority.binding_version, authority.acquisition_epoch,
                    authority.domain_ref, authority.profile_ref):
                return None, ()
            return None, source.selective_query.get_entity_claims(node_ids)

        result = prepare_selective_query(
            world, context.principal, read_names, revision_id=revision,
            phase=nullcontext, repository=context.repository, selective_only=True,
        )
        rows = result[3] if result else ()
    require_guest_read_access(context.principal, world)
    if not rows or context.resolve_binding(world) != context.binding:
        return {}
    return admitted_hop_names(rows, node_ids, world_id=world_id, revision_id=revision)
