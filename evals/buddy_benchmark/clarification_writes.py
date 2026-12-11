"""Observe the Build write owners relevant to a clarification turn."""

from contextlib import contextmanager, ExitStack
from functools import wraps
from unittest.mock import patch


_EFFECTS = {
    "build_proposal_reserve": "proposal_reservation_attempted",
    "conversation_draft_create": "draft_write_attempted",
    "page_create": "page_write_attempted",
    "page_commit": "page_write_attempted",
}


@contextmanager
def observe_clarification_writes(*, should_record):
    from application_state.agent_conversation import conversation_drafts
    from application_state.build_proposal.service import BuildProposalService
    from application_state.content import pages

    records = []

    def watch(owner, function):
        @wraps(function)
        def observed(*args, **kwargs):
            if not should_record():
                return function(*args, **kwargs)
            row = {"owner": owner, "state": "entered"}
            records.append(row)
            try:
                result = function(*args, **kwargs)
            except BaseException:
                row["state"] = "raised"
                raise
            row["state"] = "returned"
            return result

        return observed

    with ExitStack() as stack:
        for module, method, owner in (
            (BuildProposalService, "reserve", "build_proposal_reserve"),
            (conversation_drafts, "create_draft", "conversation_draft_create"),
            (pages, "create_committed_lore_page", "page_create"),
            (pages, "commit_page", "page_commit"),
        ):
            stack.enter_context(patch.object(module, method, watch(owner, getattr(module, method))))
        yield records


def observed_write_effects(records):
    """Project observed owner attempts without claiming every write path is covered."""
    if not isinstance(records, list) or any(
        not isinstance(row, dict) or row.get("owner") not in _EFFECTS
        or row.get("state") not in {"entered", "returned", "raised"}
        for row in records
    ):
        raise ValueError("Malformed clarification write owner evidence")
    return sorted({_EFFECTS[row["owner"]] for row in records})
