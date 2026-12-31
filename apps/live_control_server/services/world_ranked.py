"""Resolve a settled World source request through the admitted Core passage index."""
from uuid import uuid4

from application_state.agent_conversation.native_corpus import lexical_session_cutoff
from application_state.agent_conversation.ranked_world import request


def search(adapter):
    from ..integrations.dungeonmind.native_corpus_source import capture_native_sources
    turn = adapter.fence.turn
    execution = turn.graph_context_execution
    if request(execution, len(execution.events)) is None:
        return False
    context = adapter.native_corpus_context
    cutoff = lexical_session_cutoff(execution, turn.user_text)

    def materialize(query, authority):
        if context.authority != authority or adapter.authorize_saved_context(turn.world_id) is not None:
            raise PermissionError("Ranked search access changed")
        capture = capture_native_sources(managed_world_id=turn.world_id, principal=context.principal,
            prepared=context, user_text=query, source_scope_text=turn.user_text,
            recap_session_cutoff=cutoff, reserve_transfer=adapter.reserve_recap_transfer)
        seen = set()
        rows = []
        for catalog, excerpt in capture.published_recaps:
            ref = catalog.source.evidence_ref_id
            if ref not in seen:
                seen.add(ref)
                rows.append((catalog, excerpt))
        return tuple(rows), bool(capture.published_recaps_incomplete or capture.unavailable_source_count)

    adapter.turn, _ = adapter.fence.append("observe_ranked_world", "event_id", uuid4(), materialize=materialize)
    return True
