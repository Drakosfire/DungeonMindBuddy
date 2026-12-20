"""One native host for exact author-selected reads, including World discussion.

APP admits the human selection; DungeonMind owns membership, versions and bytes.
This adopts the former native Build branches, not the classic recovery executor.
"""
from uuid import uuid4
from application_state.agent_conversation.authored_graph_references import (
    AuthoredSourceReferenceV1, matches_binding, native_references, world_preparation,
)
from .native_graph_reads import read_authored_reference
from ..integrations.dungeonmind.native_corpus_source import read_authored_source


def capture_input(adapter):
    refs = native_references(adapter.fence.turn.graph_context_execution)
    if refs is not None and refs.references:
        adapter.turn, _ = adapter.fence.append('capture_native_authored_references', 'event_id', uuid4())


def acquire(adapter):
    from application_state.errors import ApplicationStateValidationError
    from .agent_turn_service import AgentTurnServiceError
    execution = adapter.fence.turn.graph_context_execution
    prepared = world_preparation(execution)
    refs = native_references(execution)
    selections = enumerate(() if refs is None else refs.references)

    def materialize(reader, *args):
        try:
            return reader(*args, reserve_transfer=adapter.reserve_recap_transfer)
        except ValueError:
            if prepared is None:
                raise
            # Do not forward private source diagnostics or substitute a new revision.
            import logging
            logging.getLogger(__name__).warning("World attachment could not be opened at its selected revision")
            return None

    # A specific attached passage takes precedence over support for an object.
    # Keep the original indices so each source read still binds its own input.
    for index, reference in sorted(selections, key=lambda entry: not isinstance(entry[1], AuthoredSourceReferenceV1)):
        if isinstance(reference, AuthoredSourceReferenceV1):
            try:
                adapter.turn, _ = adapter.fence.append('observe_native_authored_source', 'event_id', uuid4(),
                    reference_index=index, materialize=lambda selected: materialize(
                        read_authored_source, adapter.native_corpus_context, selected))
            except (ValueError, ApplicationStateValidationError) as exc:
                raise AgentTurnServiceError('The exact selected source or passage could not be read. Your request is retained; choose it again. No newer source was substituted.',
                    code='authored_source_unavailable', status_code=409, provider_dispatched=None) from exc
            continue
        if prepared is not None and (adapter.native_query_context is None or not matches_binding(reference, prepared.authority)):
            continue
        adapter.turn, _ = adapter.fence.append('authorize_native_authored_reference', 'event_id', uuid4(), node_id=reference.node_id)
        grant = adapter.fence.turn.graph_context_execution.events[-1]
        adapter.turn, _ = adapter.fence.append('observe_native_authored_reference', 'event_id', uuid4(),
            authorization_event_id=grant.event_id, materialize=lambda admitted: materialize(
                read_authored_reference, adapter.native_query_context, admitted, adapter.native_query_context.principal))
