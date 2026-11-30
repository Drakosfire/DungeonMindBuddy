"""Build source adapters used by the shared retrieval driver."""
from __future__ import annotations

import re
from uuid import UUID

from .native_object_navigation import authorize_graph_read, object_read_state, observe_graph_read


def _read_selected_objects(adapter, query, selection):
    from application_state.agent_conversation.native_plan_assertions import NativeGraphQueryV4, object_record_ids
    if type(query) is not NativeGraphQueryV4:
        return
    for family in ('statement', 'assertion'):
        execution = adapter._broker_execution()
        grants, observed, attempted, _ = object_read_state(execution)[family]
        pending = [g for g in grants if g.event_id not in observed]
        if any(g.provider_attempt_id != selection.controller_attempt_id for g in pending):
            raise ValueError('Pending native read belongs to another controller')
        ids = object_record_ids(query, selection.selected_handles, assertion=family == 'assertion', attempted=attempted)
        if ids:
            pending.append(authorize_graph_read(adapter, family, ids))
        for grant in pending:
            observe_graph_read(adapter, query, family, grant)


def _followup_statblock(adapter, authority):
    from application_state.agent_conversation.build_saved_statblock import BuildSavedStatblockReadV1
    from .statblock_saved_revision import published_statblock_reference

    turn = adapter.fence.turn
    if turn.sequence <= 1:
        return ()
    previous = adapter.service.list_turns(
        turn.world_id, turn.conversation_id, limit=1, before_sequence=turn.sequence,
    )
    if len(previous) != 1 or previous[0].status != "completed":
        return ()
    prior = previous[0]
    work = getattr(prior.graph_context_receipt, "work_context", None)
    if (getattr(work, "surface_id", None) != "build"
            or work.source_basis != turn.graph_context_receipt.work_context.source_basis
            or prior.graph_context_execution is None):
        return ()
    reads = [event for event in prior.graph_context_execution.events if type(event) is BuildSavedStatblockReadV1]
    if len(reads) != 1 or reads[0].world_id != turn.world_id:
        return ()
    read = reads[0]
    reference = published_statblock_reference(turn.world_id, authority, read.draft_id, read.locator)
    if reference is None:
        return ()
    return ((reference.label, read.draft_id, read.locator),)


def _statblock_catalog(adapter, authority):
    from apps.live_control_server.routes.statblock_storage import statblock_data_root
    from .statblock_saved_revision import iter_saved_mechanics

    principal = getattr(adapter, "native_principal", None)
    if getattr(principal, "role", None) != "gm":
        return {}
    if re.search(r"\b(?:stat[ -]?blocks?|saved mechanics)\b", adapter.request.message, re.IGNORECASE):
        root = statblock_data_root(adapter.root)
        entries = iter_saved_mechanics(root, world_id=adapter.fence.turn.world_id)
    else:
        entries = _followup_statblock(adapter, authority)
    return {
        f"saved-statblock:{index}": (label, UUID(str(draft_id)), locator)
        for index, (label, draft_id, locator) in enumerate(entries)
    }


def _read_statblock(adapter, world_id, draft_id, locator, authority):
    from apps.live_control_server.routes.statblock_storage import statblock_data_root
    from .native_graph_inspection import InspectionUnavailable, statblock_pdf_support
    from .native_pdf_evidence import reviewed_pdf_regions
    from .statblock_saved_revision import open_version, published_statblock_reference

    principal = adapter.native_principal
    if principal.role != "gm" or authority.managed_world_id != world_id:
        raise ValueError("Saved statblock is outside the current World authority")
    opened = open_version(
        statblock_data_root(adapter.root), world_id=world_id,
        draft_id=str(draft_id), revision_id=locator.revision_id,
    )
    if (opened["world_id"] != world_id or UUID(str(opened["draft_id"])) != draft_id
            or opened["locator"] != locator.model_dump(mode="json")):
        raise ValueError("Opened statblock differs from its selected saved revision")
    resource = opened["resource"]
    regions = reviewed_pdf_regions(resource, world_id=world_id)
    support = None
    if regions:
        reference = published_statblock_reference(world_id, authority, draft_id, locator)
        if reference is not None:
            try:
                support = statblock_pdf_support(
                    reference, regions, principal, expected_source_epoch=authority.acquisition_epoch,
                )
            except InspectionUnavailable as exc:
                if exc.code != "statblock_pdf_review_incomplete":
                    raise
    return resource["definition"], support
