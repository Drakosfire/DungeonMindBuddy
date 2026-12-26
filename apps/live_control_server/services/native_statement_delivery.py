"""Current disclosure checks for previously authenticated statement answers."""

from dungeonmind.application.vnext.native_source_access import _contract_visibility_visible
from dungeonmind.domain.errors import DungeonMindError

from application_state.errors import ApplicationStateError
from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL
from ..integrations.dungeonmind import native_registry_source as native
from .hosted_native_graph_access import require_explorer_access

_LABELS = frozenset((GM_LABEL, PLAYER_LABEL))


def _available(snapshot, support):
    artifact_id, revision_id = support.source_artifact_id, support.source_revision_id
    artifact = snapshot.provenance.get_artifact(artifact_id)
    revision = snapshot.provenance.get_revision(revision_id)
    origin = snapshot.get_origin(artifact_id, revision_id)
    return (
        artifact is not None and revision is not None and origin is not None
        and artifact.source_artifact_id == artifact_id
        and artifact.status == "active" and artifact.current_revision_id == revision_id
        and revision.source_artifact_id == artifact_id and revision.source_revision_id == revision_id
        and revision.body_storage == "dm_native_utf8_body_v1"
        and revision.content_sha256 == support.source_body_sha256
        and support.payload["clause"]["logical_source"] == {
            "namespace": origin.namespace, "object_id": origin.object_id,
        }
        and _contract_visibility_visible(artifact, audience=_LABELS, declared_labels=_LABELS)
    )


def visible_receipts(world, principal, receipts):
    """Check the entire frozen writer input, including sources absent from citations.

    The stored turn validates immutable selection and content commitments.
    Only current authority is reopened. Never replace those commitments with
    a query against today's World head.
    """
    if not receipts or principal is None or principal.role != "gm":
        return set()
    require_explorer_access(principal, world)
    try:
        bound = native.binding(world)
        if bound["managed_world_id"] != world:
            return set()
        space = bound["native_world_id"]
        candidates = [
            receipt for receipt in receipts
            if (receipt.frame.managed_world_id, receipt.frame.native_world_id,
                receipt.frame.binding_version, receipt.frame.role)
            == (world, space, bound["binding_version"], principal.role)
        ]
        if not candidates:
            return set()
        repo = native.repository()
        view = repo.open_native_source_view(space)
        sources = {(s.source_artifact_id, s.source_revision_id)
                   for receipt in candidates for s in receipt.frame.supports}
        # The repository's source projection applies current Buddy document
        # access. Core also applies withdrawals at the selected authority epoch.
        snapshot = view.get_native_metadata_snapshot(
            artifact_ids=sorted({key for key, _ in sources}),
            revision_ids=sorted({key for _, key in sources}),
        )
        allowed = {
            receipt.context_receipt_sha256 for receipt in candidates
            if all(_available(snapshot, support) for support in receipt.frame.supports)
        }
        if native.binding(world) != bound or repo.open_native_source_view(space).epoch != view.epoch:
            return set()
    except (ApplicationStateError, DungeonMindError, PermissionError, ValueError, KeyError, TypeError, AttributeError):
        return set()
    require_explorer_access(principal, world)
    return allowed


def can_deliver(turn, principal):
    receipt = turn.graph_context_receipt
    return receipt.context_receipt_sha256 in visible_receipts(turn.world_id, principal, [receipt])
