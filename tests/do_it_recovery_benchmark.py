"""Explicit DO-IT fault benchmark. Run with pytest tests/do_it_recovery_benchmark.py.

Uses the ordinary Build endpoint, a disposable App database and controlled
provider transports. This isolates execution from live action selection.
"""
import json
from uuid import uuid4

import httpx
import pytest

from application_state.agent_conversation import revision_commit
from application_state.agent_conversation.service import AgentConversationService
from application_state.content import pages
from tests.page_fixtures import create_page_fixture, save_page
from tests.test_native_plan_assertions import lane as lane
from tests.test_surface_native_build_ordinary import _fresh_case


@pytest.mark.parametrize("outcome", ["already_present", "absent_account", "needs_detail", "multiple_passages"])
def test_confirmed_no_change_contract(outcome):
    from types import SimpleNamespace
    from application_state.agent_conversation.revision_output import no_change_text, wording

    first = SimpleNamespace(prior_empty_wording=None)
    second = SimpleNamespace(prior_empty_wording='{"replacement":null}')
    reason = dict(replacement=None, outcome=outcome)
    assert wording(reason, second).outcome == outcome
    assert no_change_text(outcome).endswith("Nothing was saved.")
    for invalid in (dict(replacement=None), dict(replacement=None, outcome="revised"),
                    dict(reason, replacement="Unrelated edit."), dict(reason, outcome="guess")):
        with pytest.raises(ValueError):
            wording(invalid, second)
    with pytest.raises(ValueError):
        wording(reason, first)


@pytest.mark.parametrize("fault", ["control", "no_wording", "unknown", "still_empty", "first_echo", "second_echo", "second_unknown", "late_change"])
def test_accepted_revision_recovery(lane, tmp_path, monkeypatch, fault):
    case, send, snapshot, before, offer_id, source, old, new, correction = prepare(lane, tmp_path, monkeypatch)
    attempts = []
    inputs = []
    turn_ids = []
    original = case.writer.output_response

    def respond(req, body, candidate):
        if "replacement" in candidate:
            turn_ids.append(case.writer.adapter.turn.turn_id)
            attempts.append(case.writer.revision_input)
            inputs.append((body.get("instructions"), body["input"]))
            if (fault, len(attempts)) in {("unknown", 1), ("second_unknown", 2)}:
                raise httpx.ReadTimeout("lost writer reply", request=req)
            empty = fault in {"still_empty", "late_change"} or (fault in {"no_wording", "second_unknown", "second_echo"} and len(attempts) == 1)
            assert ("outcome" in candidate) == (len(attempts) == 2)
            candidate = dict(replacement=None if empty else new)
            if fault in ("first_echo", "second_echo") and not empty:
                candidate["replacement"] = old + " " + case.writer.discussion_segment["text"]
            if len(attempts) == 2:
                candidate["outcome"] = "needs_detail" if empty else "revised"
                if fault == "late_change":
                    save_page(tmp_path, str(before.page.work_object_id), "The author's intervening revision.")
                    candidate["outcome"] = "already_present"
        return original(req, body, candidate)

    monkeypatch.setattr(case.writer, "output_response", respond)
    if fault == "no_wording":
        from application_state.agent_conversation import revision_output
        from application_state.agent_conversation.rules_authority_events import RulesNativeProviderOutcomeV1
        verify = revision_output.verified_reassessment
        checks = []

        def check_ledgers(execution, rules):
            if not verify(execution, rules):
                return False
            prior = next(e for e in rules.events if type(e) is RulesNativeProviderOutcomeV1)
            for field, wrong in (("api_request_id", "other"), ("output_sha256", "0" * 64),
                                 ("output_utf8_bytes", 1), ("request_envelope_sha256", "1" * 64)):
                events = list(rules.events)
                events[prior.sequence] = prior.model_copy(update={field: wrong})
                assert not verify(execution, rules.model_copy(update={"events": events}))
            checks.append(True)
            return True

        monkeypatch.setattr(revision_output, "verified_reassessment", check_ledgers)
    request = case.request | dict(turn_id=str(uuid4()), message="Do it.")
    initial_calls = len(case.writer.calls)
    response = send(case.client, case.world, request, case.decisions)
    dispatched = len(case.writer.calls), len(case.decisions.calls)
    assert attempts and len(case.writer.calls) - initial_calls == len(attempts)
    assert len(set(turn_ids)) == 1
    after = snapshot()
    service = AgentConversationService()
    turn = service.inspect_turn(world_id=case.world, turn_id=turn_ids[0])
    receipt = revision_commit.receipt(turn)
    retry = send(case.client, case.world, request, case.decisions)
    assert (len(case.writer.calls), len(case.decisions.calls)) == dispatched
    assert snapshot() == after
    replayed = service.inspect_turn(world_id=case.world, turn_id=turn_ids[0])
    assert replayed.status == turn.status and revision_commit.receipt(replayed) == receipt
    from application_state.agent_conversation.revision_output import INSTRUCTIONS
    assert all(instructions.startswith(INSTRUCTIONS) for instructions, _ in inputs)
    assert all(item["accepted_offer"] == case.writer.discussion_segment["text"]
               and item["original_paragraph"] == old and item["author_correction"] == correction
               and item["latest_author_reply"] == request["message"]
               for item in attempts)
    print(f"{fault}: attempts={len(attempts)} status={turn.status} receipt={bool(receipt)} "
          f"revision_delta={after.page.object_revision-before.page.object_revision}")
    if fault == "late_change":
        assert len(attempts) == 2 and turn.status == "interrupted" and receipt is None
        assert after.page.object_revision == before.page.object_revision + 1
        assert after.revision.markdown == "The author's intervening revision."
        assert not any(getattr(e, "revision_no_change", None) for e in turn.graph_context_execution.events)
        return
    if fault in ("first_echo", "second_echo"):
        assert len(attempts) == (1 if fault == "first_echo" else 2)
        assert receipt is None and before == after
        assert turn.graph_context_execution.events[-1].revision_no_change == "echoed_offer"
        assert replayed.assistant_text == "Which wording should I change in that passage? Nothing was saved."
        _, focus = service.list_build_dialogue(case.world, turn.conversation_id, with_objective=True)
        assert focus.detail_replies == ("Do it.",) and focus.target.document_id == before.page.work_object_id
        return
    if fault == "still_empty":
        assert len(attempts) == 2 and inputs[0] != inputs[1]
        assert receipt is None and before == after
        assert turn.graph_context_execution.events[-1].revision_no_change == "needs_detail"
        assert replayed.graph_context_execution.events[-1].revision_no_change == "needs_detail"
        assert "more detail" in turn.assistant_text and "Nothing was saved" in turn.assistant_text
        events = list(turn.graph_context_execution.events)
        events[-1] = events[-1].model_copy(update={"revision_no_change": "already_present"})
        changed = turn.graph_context_execution.model_copy(update={"events": events})
        with pytest.raises(ValueError, match="No-change outcome"):
            revision_commit.receipt(turn.model_copy(update={"graph_context_execution": changed}))
        return
    if fault in {"unknown", "second_unknown"}:
        assert len(attempts) == (1 if fault == "unknown" else 2)
        assert receipt is None and before == after and turn.status == "interrupted"
        return
    assert response.status_code == retry.status_code == 200
    assert receipt is not None, "Accepted objective ended without a verified save"
    assert len(attempts) == (2 if fault == "no_wording" else 1)
    if fault == "no_wording":
        assert checks
        assert inputs[0] != inputs[1], "A second identical request is not recovery"
        from application_state.agent_conversation.revision_output import producing_writer
        execution = turn.graph_context_execution
        writer = producing_writer(execution)
        assert writer.provider_attempt_id == turn.completion.producing_provider_attempt_id
        from application_state.agent_conversation.native_writer import recoverable_writer_handoff

        def resumable(end):
            prefix = execution.model_copy(update={"events": execution.events[:end]})
            return recoverable_writer_handoff(turn.model_copy(update={"status": "running",
                "graph_context_execution": prefix}))

        assert resumable(writer.sequence + 1)
        assert not resumable(writer.sequence + 2)
        for change in (dict(prior_empty_wording=None), dict(prior_empty_wording='{"replacement":"unsafe"}'),
                       dict(prior_empty_wording=writer.prior_empty_wording + " "),
                       dict(frame_sha256="0" * 64), dict(work_frame_sha256="1" * 64)):
            events = list(execution.events)
            events[writer.sequence] = writer.model_copy(update=change)
            with pytest.raises(ValueError):
                producing_writer(execution.model_copy(update={"events": events}))
    assert receipt.offer_turn_id == offer_id
    assert receipt.accepting_turn_id == turn.turn_id
    assert receipt.after.work_revision_id == after.revision.work_revision_id
    assert after.page.object_revision == before.page.object_revision + 1
    assert after.revision.markdown == source.replace(old, new)
    with pages.page_read_snapshot() as conn:
        assert conn.execute("SELECT count(*) FROM ingest.document_revision_work WHERE source_id=%s AND revision_id=%s",
            (receipt.after.document_id, receipt.after.work_revision_id)).fetchone() == (1,)



def prepare(lane, tmp_path, monkeypatch, *, competing=False, split=False):
    def send(client, world, body, decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(lane, tmp_path, monkeypatch, "anchored_discussion", False, False, False,
        message="Brainstorm with me from this page alone.", requested_work="discuss",
        source_need="anchored", dispatch=send, capture_pending=True)
    doc = create_page_fixture(tmp_path, world_id=case.world, campaign_id=case.world,
        title="Treaty", kind="worldbuilding_source", source_domain="worldbuilding",
        document_class="lore", authority_state="draft", visibility_state="internal")
    old = "The truce was sealed by an oath at dusk." if competing or split else "The truce was sealed by an oath."
    new = "The oath was broken."
    source = f"Unrelated. 🌿\n\n{old}\n\nFin."
    if competing:
        source = "The truce was sealed by an oath at dawn.\n\n" + source
    save_page(tmp_path, doc.document_id, source)

    def snapshot():
        return pages.committed_page(doc.document_id, world_id=case.world)

    before = snapshot()
    case.writer.discussion_segment = dict(kind="revision_offer",
        text="Replace the truce with a broken oath and keep the ending?",
        author_quote="broken oath", basis_quote=case.turn.assistant_text)
    correction = "Actually use a broken oath and keep the ending."
    offer = case.request | dict(turn_id=str(uuid4()), message=correction)
    assert send(case.client, case.world, offer, case.decisions).status_code == 200
    offer_id = case.writer.adapter.turn.turn_id
    assert snapshot() == before
    case.writer.revision_relation = "accept"
    return case, send, snapshot, before, offer_id, source, old, new, correction


@pytest.mark.parametrize("answer", ["detail", "unclear", "misclassified", "other_title", "changed", "other_changed", "single", "inline", "after_unclear", "title_accept"])
def test_one_page_two_passages(lane, tmp_path, monkeypatch, answer):
    from application_state.agent_conversation.revision_objective import response_guidance

    case, send, snapshot, before, offer_id, source, old, new, correction = prepare(
        lane, tmp_path, monkeypatch, competing=True)
    service = AgentConversationService()
    other = create_page_fixture(tmp_path, world_id=case.world, campaign_id=case.world,
        title="Aside", kind="worldbuilding_source", source_domain="worldbuilding",
        document_class="lore", authority_state="draft", visibility_state="internal")
    if answer != "single":
        save_page(tmp_path, other.document_id, "A poem mentions the truce and the oath.")

    def submit(message):
        data = case.request | dict(turn_id=str(uuid4()), message=message)
        result = send(case.client, case.world, data, case.decisions)
        assert result.status_code == 200, result.text[:300]
        counts = len(case.writer.calls), len(case.decisions.calls)
        assert send(case.client, case.world, data, case.decisions).status_code == 200
        assert counts == (len(case.writer.calls), len(case.decisions.calls))
        return service.inspect_turn(world_id=case.world, turn_id=case.writer.adapter.turn.turn_id)

    # Replay the wrong unique original vote from Crossing 7186.
    case.writer.mistaken_first = True
    if answer == "title_accept":
        case.writer.replacement = new
        votes = len(case.decisions.calls)
        submit("Treaty")
        assert len(case.decisions.calls) == votes + 1  # Opening decision only, no passage ballot.
        assert snapshot() == before and not hasattr(case.writer, "revision_input")
        return
    if answer in ("inline", "after_unclear"):
        if answer == "after_unclear":
            case.writer.revision_relation = "unclear"
            submit("Do it.")
            prompt = json.loads(case.writer.calls[-1].content)["instructions"]
            assert "Return only one short question" in prompt and "Name the alternatives" in prompt
            assert "Omit capability claims" in prompt
            assert snapshot() == before
        case.writer.revision_relation = "accept"
        case.writer.replacement = new
        turn = submit("The one at dusk." if answer == "after_unclear" else "Do it, the one at dusk.")
        receipt = revision_commit.receipt(turn)
        assert receipt.offer_turn_id == offer_id and receipt.accepting_turn_id == turn.turn_id
        assert snapshot().revision.markdown == source.replace(old, new)
        assert snapshot().page.object_revision == before.page.object_revision + 1
        return
    first = submit("Do it.")
    from application_state.agent_conversation.revision_selection import RevisionSelection
    selection, = [e for e in first.graph_context_execution.events if type(e) is RevisionSelection]
    assert selection.passage_document_id == (None if answer == "single" else before.page.work_object_id)
    assert snapshot() == before
    assert "distinguishing" in response_guidance(first.graph_context_execution)
    if answer == "changed":
        save_page(tmp_path, str(before.page.work_object_id), source + "\n\nChanged.")
    if answer == "other_changed":
        save_page(tmp_path, other.document_id, "A new poem mentions the truce and the oath.")
    basis = snapshot()
    case.writer.revision_relation = "unclear" if answer == "unclear" else "passage"
    case.writer.replacement = new
    votes = len(case.decisions.calls)
    answers = {"unclear": "Treaty", "misclassified": "tREATy", "other_title": "Aside"}
    turn = submit(answers.get(answer, "The one at dusk."))
    if answer in ("misclassified", "other_title"):
        assert len(case.decisions.calls) == votes + 1
        assert "distinguishing" in response_guidance(turn.graph_context_execution)
        assert not hasattr(case.writer, "revision_input")
    after = snapshot()
    if answer not in ("detail", "single"):
        assert basis == after
        assert not getattr(turn.graph_context_execution.events[-1], "revision_receipt", None)
        return
    receipt = revision_commit.receipt(turn)
    assert receipt.offer_turn_id == offer_id and receipt.accepting_turn_id == turn.turn_id
    assert case.writer.revision_input["author_correction"] == correction
    assert after.revision.markdown == source.replace(old, new)
    assert after.page.object_revision == before.page.object_revision + 1

@pytest.mark.parametrize("detail", ["bare", "inline", "follow_up", "changed", "unclear", "misclassified"])
def test_two_pages_one_passage_each(lane, tmp_path, monkeypatch, detail):
    case, send, snapshot, before, _, source, old, new, _ = prepare(lane, tmp_path, monkeypatch, split=True)
    other = create_page_fixture(tmp_path, world_id=case.world, campaign_id=case.world,
        title="Accord", kind="worldbuilding_source", source_domain="worldbuilding",
        document_class="lore", authority_state="draft", visibility_state="internal")
    save_page(tmp_path, other.document_id, "The truce was sealed by an oath at dawn.")
    dawn = pages.committed_page(other.document_id, world_id=case.world)
    case.writer.mistaken_first = True
    case.writer.replacement = new
    data = case.request | dict(turn_id=str(uuid4()), message="Do it, the one at dusk." if detail == "inline" else "Do it.")
    assert send(case.client, case.world, data, case.decisions).status_code == 200
    counts = len(case.writer.calls), len(case.decisions.calls)
    assert send(case.client, case.world, data, case.decisions).status_code == 200
    assert counts == (len(case.writer.calls), len(case.decisions.calls))
    assert pages.committed_page(other.document_id, world_id=case.world) == dawn
    if detail != "inline":
        assert snapshot() == before
        if detail == "bare":
            return
        if detail == "changed":
            save_page(tmp_path, other.document_id, "The truce was sealed by an oath at noon.")
            dawn = pages.committed_page(other.document_id, world_id=case.world)
        case.writer.revision_relation = "unclear" if detail == "unclear" else "passage"
        reply = {"unclear": "Either one?", "misclassified": "Do it."}.get(detail, "The one at dusk.")
        answer = data | dict(turn_id=str(uuid4()), message=reply)
        result = send(case.client, case.world, answer, case.decisions)
        assert result.status_code == 200, result.text[:300]
        counts = len(case.writer.calls), len(case.decisions.calls)
        assert send(case.client, case.world, answer, case.decisions).status_code == 200
        assert counts == (len(case.writer.calls), len(case.decisions.calls))
        assert pages.committed_page(other.document_id, world_id=case.world) == dawn
    if detail == "follow_up":
        from application_state.agent_conversation.revision_selection import RevisionBallot, validate_selection_history
        execution = AgentConversationService().inspect_turn(
            world_id=case.world, turn_id=case.writer.adapter.turn.turn_id).graph_context_execution
        events = list(execution.events)
        ballot, = [e for e in events if type(e) is RevisionBallot]
        assert ballot.named_document_id is None
        events[ballot.sequence] = ballot.model_copy(update={"named_document_id": before.page.work_object_id})
        with pytest.raises(ValueError, match="Named comparison"):
            validate_selection_history(execution.model_copy(update={"events": events}))
    if detail in ("inline", "follow_up"):
        assert case.writer.revision_input["latest_author_reply"] == (data["message"] if detail == "inline" else reply)
        assert snapshot().revision.markdown == source.replace(old, new)
        assert snapshot().page.object_revision == before.page.object_revision + 1
    else:
        assert snapshot() == before

@pytest.mark.parametrize("dusk_present", [True, False])
def test_choice_in_one_candidate(lane, tmp_path, monkeypatch, dusk_present):
    case, send, snapshot, before, _, _, _, _, _ = prepare(lane, tmp_path, monkeypatch)
    dawn = "The truce was sealed by an oath at dawn."
    dusk = "The truce was sealed by an oath at dusk."
    text = dawn + (" " + dusk if dusk_present else "")
    save_page(tmp_path, str(before.page.work_object_id), text)
    original = snapshot()
    reply = "Do it, the one at dusk."
    data = case.request | dict(turn_id=str(uuid4()), message=reply)
    case.writer.replacement = dawn + " The oath was broken at dusk."
    assert send(case.client, case.world, data, case.decisions).status_code == 200
    if not dusk_present:
        assert not hasattr(case.writer, "revision_input")
        assert snapshot() == original
        return
    assert case.writer.revision_input["latest_author_reply"] == reply
    assert case.writer.revision_input["original_paragraph"] == text
    assert snapshot().revision.markdown == case.writer.replacement
    assert snapshot().page.object_revision == original.page.object_revision + 1


@pytest.mark.parametrize("answer", ["detail", "changed", "unclear", "cancel", "further", "dirty", "revoked"])
def test_detail_after_empty(lane, tmp_path, monkeypatch, answer):
    case, send, snapshot, before, offer_id, source, old, new, correction = prepare(lane, tmp_path, monkeypatch)
    service = AgentConversationService()

    def submit(text):
        data = case.request | dict(turn_id=str(uuid4()), message=text)
        result = send(case.client, case.world, data, case.decisions)
        assert result.status_code == 200, result.text[:300]
        counts = len(case.writer.calls), len(case.decisions.calls)
        assert send(case.client, case.world, data, case.decisions).status_code == 200
        assert counts == (len(case.writer.calls), len(case.decisions.calls))
        return service.inspect_turn(world_id=case.world, turn_id=case.writer.adapter.turn.turn_id)

    first = submit("Do it.")
    assert first.graph_context_execution.events[-1].revision_no_change == "needs_detail"
    assert snapshot() == before
    def focus():
        return service.list_build_dialogue(case.world, first.conversation_id, with_objective=True)[1]

    replies = ["Do it."]
    assert focus().pending_prompt() == dict(correction=correction, offer=case.writer.discussion_segment["text"],
                                            awaiting="wording_detail", prior_author_replies=replies)
    if answer == "further":
        case.writer.revision_relation = "passage"
        second = submit("The last sentence.")
        assert second.graph_context_execution.events[-1].revision_no_change == "needs_detail"
        replies.append("The last sentence.")
        assert snapshot() == before
    if answer == "changed":
        save_page(tmp_path, str(before.page.work_object_id), source + "\n\nChanged.")
    if answer == "dirty":
        doc = str(before.page.work_object_id)
        current = pages.snapshot_page(doc, world_id=case.world)
        pages.save_draft(doc, "A private draft.", world_id=case.world,
            expected_revision=current.page.object_revision,
            expected_working_copy_revision=current.working_copy_revision)
        draft = pages.snapshot_page(doc, world_id=case.world)
    if answer == "revoked":
        from dataclasses import replace
        from apps.live_control_server.services import native_statement_clause_reads as reads
        readers = reads.revision_readers
        monkeypatch.setattr(reads, "revision_readers", lambda principal: replace(
            readers(principal), may_search_pages=lambda world: False))
    basis = snapshot()
    case.writer.replacement = new
    if answer in ("unclear", "cancel"):
        case.writer.revision_relation = answer
        turn = submit("Do it." if answer == "unclear" else "Forget it.")
        assert snapshot() == before and revision_commit.receipt(turn) is None
        if answer == "cancel":
            assert focus() is None
            return
        prompt = json.loads(case.writer.calls[-1].content)["instructions"]
        assert "The passage is known" in prompt and "Omit capability claims" in prompt
    case.writer.revision_relation = "passage"
    turn = submit("The oath itself.")
    if answer in ("dirty", "revoked", "changed"):
        if answer == "dirty":
            assert pages.snapshot_page(doc, world_id=case.world) == draft
        assert snapshot() == basis and revision_commit.receipt(turn) is None
        assert case.writer.revision_input["latest_author_reply"] == "Do it."
        return
    assert case.writer.revision_input == dict(original_paragraph=old, author_correction=correction,
        accepted_offer=case.writer.discussion_segment["text"], prior_author_replies=replies,
        latest_author_reply="The oath itself.")
    receipt = revision_commit.receipt(turn)
    assert receipt.offer_turn_id == offer_id and receipt.accepting_turn_id == turn.turn_id
    assert snapshot().revision.markdown == source.replace(old, new)
    assert snapshot().page.object_revision == before.page.object_revision + 1
    assert focus().completed and focus().target is None
    with pages.page_read_snapshot() as conn:
        assert conn.execute("SELECT count(*) FROM ingest.document_revision_work WHERE source_id=%s AND revision_id=%s",
            (receipt.after.document_id, receipt.after.work_revision_id)).fetchone() == (1,)


def test_question_in_prose_is_not_necessarily_an_echo():
    from types import SimpleNamespace
    from application_state.agent_conversation.revision_output import resolve_wording

    writer = SimpleNamespace(prior_empty_wording=None)
    question = "Which gate should I paint?"
    packet = dict(accepted_offer=question, original_paragraph="The miller asked.",
                  author_correction="Update the dialogue.", latest_author_reply="Do it.")
    candidate = dict(replacement=f'“{question}” the miller asked.')
    assert resolve_wording(candidate, writer, packet) == "echoed_offer"
    for change in (dict(original_paragraph=f'The miller asked, “{question}”'),
                   dict(author_correction=f'Have the miller ask “{question}”'),
                   dict(accepted_offer="Should I make the miller ask about the gates?")):
        assert resolve_wording(candidate, writer, packet | change).replacement == candidate["replacement"]
    for change in (dict(original_paragraph=f'The miller asked, “{question}”'),
                   dict(latest_author_reply=f'You asked “{question}” The south gate.'),
                   dict(prior_author_replies=[f'You asked “{question}” The south gate.'])):
        context = packet | change
        appended = dict(replacement=context["original_paragraph"] + " " + question)
        assert resolve_wording(appended, writer, context) == "echoed_offer"


@pytest.mark.parametrize("stage", ["handoff", "dispatch", "commit"])
def test_reassessment_worker_loss(lane, tmp_path, monkeypatch, application_state_dsn, stage):
    """Kill the HTTP worker. Only the transport ledger and the database survive."""
    import os
    import signal

    import psycopg
    from application_state.agent_conversation import library
    from apps.live_control_server.services.plan_jev_writer import PlanJevWriter
    from tests.turn_worker_loss import kill_worker_at

    case, _, snapshot, before, offer_id, source, old, new, _ = prepare(lane, tmp_path, monkeypatch)
    request = case.request | dict(turn_id=str(uuid4()), message="Do it.", build_authored_references=None)
    ledger = tmp_path / "dispatches.log"
    supervisor = os.getpid()

    def record(event):
        with ledger.open("a") as log:
            print(event, file=log)
        if event == stage and os.getpid() != supervisor:
            os.kill(os.getpid(), signal.SIGKILL)

    decide = case.decisions.handle_async_request
    write = case.writer.handle_async_request

    async def decision(req):
        record("decision")
        return await decide(req)

    async def writer(req):
        packet = json.loads(req.content)
        assert packet["text"]["format"]["name"] == "revise_paragraph"
        second = "outcome" in packet["text"]["format"]["schema"]["properties"]
        record("dispatch" if second else "first")
        case.writer.replacement = new if second else None
        return await write(req)

    monkeypatch.setattr(case.decisions, "handle_async_request", decision)
    monkeypatch.setattr(case.writer, "handle_async_request", writer)

    def post(**extra):
        return case.client.post("/api/live/agent/turn", json=request | extra,
            headers={"Accept": "text/event-stream", "X-Buddy-Retrieval-Stream": "1", "X-Buddy-Reply-Stream": "1"})

    def execute():
        authorize = PlanJevWriter.authorize
        complete = AgentConversationService._complete_turn

        def authorized(owner, prepared):
            allowed = authorize(owner, prepared)
            if allowed and owner.prior_empty_wording is not None:
                record("handoff")
            return allowed

        def committed(*args, **kwargs):
            turn = complete(*args, **kwargs)
            assert revision_commit.receipt(turn)
            record("commit")
            return turn

        PlanJevWriter.authorize = authorized
        AgentConversationService._complete_turn = committed
        post()

    def jobs():
        with pages.page_read_snapshot() as conn:
            return set(conn.execute("SELECT work_id, revision_id FROM ingest.document_revision_work WHERE source_id=%s",
                                    (before.page.work_object_id,)).fetchall())

    initial_jobs = jobs()
    kill_worker_at(execute)
    assert ledger.read_text().splitlines()[-1] == stage
    status = library.read_turn_status(case.world, request["turn_id"])
    identity = status["turn_id"]
    assert status["conversation_id"] == case.turn.conversation_id
    if stage != "commit":
        assert status["status"] == "running" and snapshot() == before
        with psycopg.connect(application_state_dsn) as conn:
            assert conn.execute("UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 second' "
                                "WHERE turn_id=%s AND status='running'", (identity,)).rowcount == 1
        expired = library.read_turn_status(case.world, request["turn_id"])
        assert bool(expired.get("continuation")) == (stage == "handoff")
        response = post(continuation=dict(conversation_id=str(case.turn.conversation_id),
                        turn_id=str(identity), revision=expired["revision"]))
        frames = [json.loads(line[5:]) for line in response.text.splitlines() if line.startswith("data:")]
        assert response.status_code == 200 and frames, response.text[:400]
        if stage == "dispatch":
            assert frames[-1]["kind"] == "error" and frames[-1]["detail"]["code"] == "turn_continuation_unavailable"
        else:
            assert frames[-1]["kind"] == "result", response.text[-400:]
    from application_state.agent_conversation.revision_output import SAVED

    root = f"/api/live/agent/worlds/{case.world}"
    for endpoint, key in (("/conversations/active/messages", "messages"),
                          ("/conversation?include_turn_correlation=true", "turns")):
        history = case.client.get(root + endpoint)
        assert history.status_code == 200, history.text[:400]
        saved = case.client.get(root + "/conversations/turn-outcome",
            params={"client_turn_id": request["turn_id"], "expected_conversation_id": str(case.turn.conversation_id)})
        assert saved.status_code == 200, saved.text[:400]
        row = saved.json()["saved_turn"]
        assert row["turn_id"] == str(identity)
        assert row["status"] == ("unconfirmed" if stage == "dispatch" else "completed")
        message, = [item for item in history.json()[key] if item["turn_id"] == str(identity)]
        if stage == "dispatch":
            assert not row["assistant_text"] and not message["assistant_text"] and not message.get("saved_passage")
        else:
            assert message["assistant_text"] == row["assistant_text"] == SAVED + new
            assert message["saved_passage"] == dict(turn_id=str(identity),
                document_id=str(before.page.work_object_id), title="Treaty")
    turns = AgentConversationService().list_turns(case.world, case.turn.conversation_id)
    assert len(turns) == 3 and turns[-1].turn_id == identity and turns[-1].attempt == 1
    calls = ledger.read_text().splitlines()
    assert calls == ["decision", "decision", "first", "handoff", "dispatch"] + (["commit"] if stage == "commit" else [])
    receipt = revision_commit.receipt(turns[-1])
    final_jobs = jobs()
    if stage == "dispatch":
        assert final_jobs == initial_jobs
        assert receipt is None and snapshot() == before
        return
    assert receipt.offer_turn_id == offer_id and receipt.accepting_turn_id == identity
    assert snapshot().revision.markdown == source.replace(old, new)
    assert snapshot().page.object_revision == before.page.object_revision + 1
    assert initial_jobs < final_jobs
    (_, revision_id), = final_jobs - initial_jobs
    assert revision_id == receipt.after.work_revision_id


@pytest.mark.parametrize("answer", ["title", "cancel", "duplicate", "passage", "changed", "uncertain_title", "directive", "negated", "collision"])
def test_narrow_large_search(lane, tmp_path, monkeypatch, answer):
    from application_state.agent_conversation.revision_destination import MAX_REVISION_LEADS
    from application_state.agent_conversation.revision_objective import response_guidance
    case, send, snapshot, before, offer_id, source, old, new, _ = prepare(
        lane, tmp_path, monkeypatch, competing=answer in ("passage", "changed"))
    other = create_page_fixture(tmp_path, world_id=case.world, campaign_id=case.world,
        title={"duplicate": "Treaty", "collision": "Use Treaty."}.get(answer, "Poems"), kind="worldbuilding_source",
        source_domain="worldbuilding", document_class="lore", authority_state="draft", visibility_state="internal")
    save_page(tmp_path, other.document_id, "\n\n".join(f"Oath number {i}." for i in range(MAX_REVISION_LEADS + 1)))

    def submit(message, relation):
        case.writer.revision_relation = relation
        data = case.request | dict(turn_id=str(uuid4()), message=message)
        result = send(case.client, case.world, data, case.decisions)
        assert result.status_code == 200, result.text[:300]
        counts = len(case.writer.calls), len(case.decisions.calls)
        assert send(case.client, case.world, data, case.decisions).status_code == 200
        assert counts == (len(case.writer.calls), len(case.decisions.calls))
        return AgentConversationService().inspect_turn(world_id=case.world, turn_id=case.writer.adapter.turn.turn_id)

    first = submit("Do it.", "accept")
    assert "Too many passages" in response_guidance(first.graph_context_execution)
    assert snapshot() == before
    case.writer.replacement = new
    if answer == "cancel":
        submit("Leave it alone.", "cancel")
        assert snapshot() == before
        return
    if answer == "uncertain_title":
        submit("Treaty", "unclear")
        assert snapshot() == before
    if answer == "negated":
        submit("Do not use Treaty.", "page_title")
        assert snapshot() == before
        return
    result = submit("Use Treaty." if answer in ("directive", "collision") else "Treaty", "page_title")
    if answer in ("duplicate", "collision"):
        assert "exact title" in response_guidance(result.graph_context_execution)
        assert snapshot() == before
        return
    if answer == "changed":
        save_page(tmp_path, str(before.page.work_object_id), source + "\n\nChanged.")
        changed = snapshot()
        submit("The one at dusk.", "passage")
        assert snapshot() == changed
        return
    if answer == "passage":
        assert snapshot() == before
        result = submit("The one at dusk.", "passage")
    receipt = revision_commit.receipt(result)
    assert receipt.offer_turn_id == offer_id and receipt.accepting_turn_id == result.turn_id
    assert snapshot().revision.markdown == source.replace(old, new)
    assert snapshot().page.object_revision == before.page.object_revision + 1
