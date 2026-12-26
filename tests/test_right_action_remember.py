import pytest

from application_state.agent_conversation.jev_retrieval_contract import (
    ChoiceDecisionQuestion, DecisionRequest,
)
from evals.right_action_intent.remember import remember


def test_catalog_changes_only_remember_work():
    work = ChoiceDecisionQuestion(name="requested_work", question="Requested help: Remember. Choose.",
                                  options=("discuss", "read_source"),
                                  option_descriptions={"discuss": "Talk", "read_source": "Read"})
    scope = work.model_copy(update={"name": "source_scope"})
    action = DecisionRequest(state={"surface": "world"}, questions=(work, scope),
                             model="jev-1.14.0", provider="typesafe", max_transport_retries=0, deadline_ms=30000)
    assert remember(action, "make") is action
    expanded = remember(action, "remember")
    assert expanded.questions[0].options == (*work.options, "find", "list")
    assert expanded.questions[1] == scope
    assert action.questions[0].options == ("discuss", "read_source")
    with pytest.raises(ValueError):
        remember(expanded, "remember")
