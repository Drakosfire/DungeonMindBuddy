"""Blank Build capture through authenticated HTTP, with scripted model outputs."""

from hashlib import sha256
import inspect

import pytest

from application_state.build_proposal.service import BuildProposalService
from tests.test_native_plan_assertions import lane as lane
import tests.test_surface_native_build_ordinary as ordinary


class ProposalObserved(Exception):
    """Stop the shared fixture after checking its actual HTTP result."""


@pytest.mark.parametrize("blank", [True, False], ids=["blank-draft", "populated-control"])
def test_captured_draft_reaches_persisted_proposal(lane, tmp_path, monkeypatch, blank):
    # The shared fixture has active owners. Adapt only its synthetic input and
    # a substring-count assertion that is ambiguous for a newline; its exact
    # current_draft.markdown assertion and real authorization remain intact.
    source = inspect.getsource(ordinary._fresh_case)
    draft = "text = image_markdown + 'An unsaved orchid possibility. Never a played fact. 🌸'"
    assert source.count(draft) == 1
    if blank:
        source = source.replace(draft, "text = '\\n'")
        count = ("if mode:\n                    assert body['input'].count("
                 "json.dumps(expected_draft, ensure_ascii=False)[1:-1]) == 1")
        assert source.count(count) == 1
        source = source.replace(count, "if mode:\n                    if expected_draft.strip():\n"
                                "                        assert body['input'].count("
                                "json.dumps(expected_draft, ensure_ascii=False)[1:-1]) == 1")
    namespace = {}
    exec(compile(source, "<blank-build-http-fixture>", "exec"), ordinary.__dict__, namespace)

    def send(client, world, body):
        if blank:
            digest = sha256(b"\n").hexdigest()
            assert body["build_draft_context"]["snapshot"]["draft_markdown"] == "\n"
            assert body["build_write_capability"]["draft_markdown"] == "\n"
            assert body["build_write_capability"]["basis"]["draft_sha256"] == digest
        response = client.post("/api/live/agent/turn", json=body)
        assert response.status_code == 200, response.text
        action = BuildProposalService().get(world, response.json()["knowledge_context"]["completion"]["action_id"])
        assert action.state == "proposed" and not action.inserted_in_draft
        if blank:
            assert action.reservation.basis.draft_sha256 == digest
        raise ProposalObserved()

    with pytest.raises(ProposalObserved):
        namespace["_fresh_case"](
            lane, tmp_path, monkeypatch, None, True, False, True,
            requested_work="write_current_page", message="Write a short timeline on this page.", dispatch=send,
        )
