"""Lightweight display of saved author input, never read or retry authority."""
from pydantic import TypeAdapter
from application_state.errors import ApplicationStateIntegrityError
from .authored_graph_references import AuthoredReferenceInput, AuthoredReferencesV2

# Mirror reference_input(). The World intent survives even if acquisition never
# starts. Earlier owners record the selection in a capture event instead.
SELECT = """CASE WHEN t.graph_context_execution #>> '{policy,action,surface_id}' = 'world'
    THEN jsonb_path_query_array(t.graph_context_execution,
        '$.policy.action.intent ? (@.schema == "dmb_world_question_intent_v1").authored_references')
    ELSE jsonb_path_query_array(t.graph_context_execution,
        '$.events[*] ? (@.kind == "build_authored_references_captured_v1").references')
    END AS authored_reference_inputs"""

_INPUT = TypeAdapter(AuthoredReferenceInput)

def transferred_input(inputs, world):
    """An invalid display attachment cannot prevent an operation from settling."""
    try:
        return AuthoredReferencesV2.model_validate(project(inputs, world))
    except (ApplicationStateIntegrityError, ValueError):
        import logging
        logging.getLogger(__name__).warning("Invalid transferred reference preview omitted")
        return None


def project(inputs, world):
    """Validate only display shape/scope through the existing selection owner."""
    if inputs is None or inputs == []:
        return None
    try:
        if not isinstance(inputs, list) or len(inputs) != 1:
            raise ValueError('Ambiguous saved reference input')
        selected = _INPUT.validate_python(inputs[0])
        selected.require_world(world)
        return selected.model_dump(mode='json', by_alias=True)
    except (ValueError, TypeError) as exc:
        raise ApplicationStateIntegrityError('Saved reference input cannot be displayed safely.') from exc
