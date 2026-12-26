import pytest

from application_state.agent_conversation.document_destination import _check_discussion
from application_state.errors import ApplicationStateConflictError


@pytest.mark.parametrize("other, question, reply, conflict", [
    ("Session 32", "How about Session 32 Prep?", "Try a chase.", False),
    ("Prep", "What next?", "Session 32 Prep could open with a chase.", False),
    ("Session 32", "Compare Session 32 Prep with Session 32.", "Sure.", True),
    ("Session 32", "What next?", "See Session 32.", True),
    ("Session 32 Prep", "What about Session 32 Prep?", "Sure.", True),
    ("Session 32 Prep Outline", "See Session 32 Prep Outline.", "Sure.", True),
])
def test_previous_document_discussion(other, question, reply, conflict):
    titles = {1: "Session 32 Prep", 2: other}
    exchanges = [("Earlier question", "Earlier answer"), (question, reply)]
    if conflict:
        with pytest.raises(ApplicationStateConflictError, match="Competing document"):
            _check_discussion(exchanges, titles, 1)
    else:
        _check_discussion(exchanges, titles, 1)
