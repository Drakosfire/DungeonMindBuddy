"""C3 roster arguments. Synthetic conclusions exercise binding, not live selection."""
import asyncio
from hashlib import sha256
from uuid import uuid4

import pytest

from apps.live_control_server.services import roster_selection as selection


@pytest.fixture(autouse=True)
def grounding(monkeypatch):
    from types import SimpleNamespace

    observed = []

    async def decide(action, request, project):
        observed.append(request.state)
        supported = request.state["proposed_roster"] == [
            {"creatures": ["creature_0"], "quote": "Two Wardens", "count": 2},
            {"creatures": ["creature_1"], "quote": "A Shade", "count": 1}]
        answers = {"grounding": "supported" if supported else "unresolved"}
        answers.update({question.name: "unique" for question in request.questions[1:]})
        project(answers, SimpleNamespace(answers={
            key: SimpleNamespace(probabilities={value: 0.99}) for key, value in answers.items()}))
        return answers

    monkeypatch.setattr(selection, "decide_arguments", decide)
    return observed


@pytest.mark.parametrize("swapped", [False, True])
def test_unresolved_quantities_or_swapped_passages_cannot_become_commands(monkeypatch, grounding, swapped):
    inputs = offer()
    rows = [dict(creatures=["creature_0"], quote="Two Wardens", count=99),
            dict(creatures=["creature_1"], quote="A Shade", count=1)]
    if swapped:
        rows[0].update(count=1, quote="A Shade")
        rows[1].update(count=2, quote="Two Wardens")
    review = exercise(monkeypatch, inputs, rows)
    assert isinstance(review, selection.RosterReview) and not review.composition_supported
    with pytest.raises(ValueError):
        review.with_answers({})
    assert grounding == [{"card": inputs["body"], "creatures": {"creature_0": "Warden", "creature_1": "Shade"},
                          "proposed_roster": rows}]


def offer():
    return dict(operation_id=uuid4(), title="Cellar", expected=None,
                pin=dict(document_id=uuid4(), scene_id="scene:cellar", revision_n=1,
                         work_revision_id=uuid4(), content_sha256="a" * 64),
                body="🐉 Two Wardens guard the gate. A Shade waits below. More might come.\n",
                mechanics=[(name, uuid4(), dict(provider="dungeonmind", statblock_id=f"sb_{i}",
                    revision_id=f"rev_{i}", contract="dungeonmind.dungeonbuddy-statblocks",
                    contract_version="1.0.0", definition_digest="sha256:" + "a" * 64))
                    for i, name in enumerate(("Warden", "Shade"))])


def exercise(monkeypatch, inputs, rows, *, visible=None, labels=None):
    async def capture(action, state, *, instructions, schema, name, effort, validate):
        assert "".join(state["card_words"].values()) == (visible if visible is not None else inputs["body"])
        assert state["creatures"] == (labels or {
            f"creature_{i}": entry[0] for i, entry in enumerate(inputs["mechanics"])})
        assert name == "scene_roster"
        assert schema["properties"]["rows"]["items"]["properties"]["creatures"]["items"].get("enum", []) == list(state["creatures"])
        words = list(state["card_words"].values())
        choices = []
        for source in rows:
            item = source.copy()
            quote = item.pop("quote")
            first, last = next(((i + 1, j) for i in range(len(words)) for j in range(i + 1, len(words) + 1)
                                if "".join(words[i:j]).strip() == quote), (0, 0))
            choices.append(dict(item, first_word=first, last_word=last))
        return validate({"rows": choices})[0]

    monkeypatch.setattr(selection, "resolve_arguments", capture)
    return asyncio.run(selection.select_roster(None, **inputs))


@pytest.mark.parametrize("route", [
    "build", "adventure", "session-records/2/{}", "saved-sections/0/{}", "related-pages/{}",
    "native-source-clauses/0", "native-assertion-sources/0", "native-source-sections/1",
    "native-body-excerpts/0", "source-passages/2", "rules-passages/{}", "context-trace/{}/identities",
])
def test_both_calls_see_labels_while_saved_rows_keep_exact_unicode_spans(monkeypatch, grounding, route):
    inputs = offer()
    path = (f"/{route}?documentId={uuid4()}" if route in {"build", "adventure"} else
            f"/api/live/agent/worlds/hidden/conversation/turns/{uuid4()}/{route.format(uuid4())}")
    link = f"[Wardens]({path})"
    inputs["body"] = f"![Chart](dmb-media:private) 🐉 Two {link} guard the gate. A Shade waits below.\n"
    _, draft, locator = inputs["mechanics"][0]
    inputs["mechanics"][0] = (f"[Warden]({path})", draft, locator)
    visible = "[Image: Chart] 🐉 Two Wardens guard the gate. A Shade waits below.\n"
    names = {"creature_0": "Warden", "creature_1": "Shade"}
    rows = [dict(creatures=["creature_0"], quote="Two Wardens", count=2),
            dict(creatures=["creature_1"], quote="A Shade", count=1)]
    result = exercise(monkeypatch, inputs, rows, visible=visible, labels=names)
    assert grounding == [{"card": visible, "creatures": names, "proposed_roster": rows}]
    assert result.body_sha256 == sha256(inputs["body"].encode()).hexdigest()
    for row, raw in zip(result.rows, [f"Two {link}", "A Shade"], strict=True):
        assert inputs["body"][row.start:row.end] == row.quote == raw


def test_roster_citation_projection_preserves_external_links_and_old_replay():
    from application_state.agent_conversation.model_markdown import retained_quote_locator

    path = f"/api/live/agent/worlds/hidden/conversation/turns/{uuid4()}/session-records/2/{uuid4()}"
    local = f"[Wardens](https://buddy.dungeonmind.net{path})"
    other = f"[Another](https://example.org{path})"
    assert retained_quote_locator(local)[0] == local
    visible, locate = retained_quote_locator(f"{local} and {other}", saved_citations=True)
    assert visible == f"Wardens and {other}"
    assert locate("Wardens") == (0, len(local))


@pytest.mark.parametrize("case", ["hidden", "repeated", "shared_link"])
def test_hidden_repeated_or_overlapping_card_sources_stop_before_check(monkeypatch, grounding, case):
    inputs = offer()
    path = "/build?documentId=" + str(uuid4())
    rows = [dict(creatures=["creature_0"], quote="Two Wardens", count=2)]
    visible = "Two Wardens"
    inputs["body"] = f"[{visible}]({path})"
    if case == "hidden":
        rows[0]["quote"] = path
    elif case == "repeated":
        inputs["body"] += " Two Wardens"
        visible += " Two Wardens"
    else:
        visible += " and A Shade"
        inputs["body"] = f"[{visible}]({path})"
        rows.append(dict(creatures=["creature_1"], quote="A Shade", count=1))
    with pytest.raises(ValueError):
        exercise(monkeypatch, inputs, rows, visible=visible)
    assert not grounding


@pytest.mark.parametrize("support", [0.5, 0.95])
def test_jev_grounding_wire_requires_a_majority(monkeypatch, support):
    import json
    import httpx2
    from types import SimpleNamespace
    from apps.live_control_server.services.action_arguments import decide_arguments

    names = {"creature_0": "Warden", "creature_1": "Wardens"}
    proposal = [dict(creatures=["creature_0"], quote="Two Wardens", count=2)]
    body = "Two Wardens guard the gate. Scouts may arrive later."
    monkeypatch.setattr(selection, "decide_arguments", decide_arguments)
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")

    class Wire(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request):
            payload = json.loads(request.content)
            assert payload["state"] == {"card": body, "creatures": names, "proposed_roster": proposal}
            assert set(payload["questions"]) == {"grounding", "group_0"}
            check = payload["questions"]["grounding"]
            assert "later or conditional arrivals" in check["instructions"]
            assert "Leaving them out is correct" in check["instructions"]
            assert "nonstarter" in check["criteria"]["unresolved"]
            answer = dict(type="choice", choice="supported", confidence=support,
                          probabilities={"supported": support, "unresolved": 1 - support})
            return httpx2.Response(200, request=request, json={"model": payload["model"],
                "usage": {"input_tokens": 45, "output_tokens": 5}, "answers": {"grounding": answer,
                    "group_0": dict(type="choice", choice="ambiguous", confidence=0.95, probabilities={
                        "unique": 0.03, "ambiguous": 0.95, "missing": 0.01, "unresolved": 0.01})}})

    action = SimpleNamespace(renew=lambda: None, transport=Wire(), calls=[], trace=None, observe=None)
    verdict = asyncio.run(selection._check(action, body, names, proposal))
    assert verdict == {"grounding": "supported" if support > 0.5 else "unresolved", "group_0": "ambiguous"}
    assert len(action.calls) == 1 and action.calls[0]["usage"]["input_tokens"] == 45


def test_roster_provider_envelope(monkeypatch):
    import json
    from types import SimpleNamespace
    import httpx
    from apps.live_control_server.services import action_arguments, plan_jev_writer

    provider = plan_jev_writer.PlanWriterProvider
    inputs = offer()
    calls, renewed = [], []
    action = SimpleNamespace(renew=lambda: renewed.append(True), calls=calls, trace=None, observe=None)

    def respond(request):
        wire = json.loads(request.content)
        assert not wire["tools"] and wire["text"]["format"]["name"] == "scene_roster"
        state = json.loads(wire["input"][0]["content"])
        assert state["creatures"] == {"creature_0": "Warden", "creature_1": "Shade"}
        assert state["card_words"]["2"] == "Two "
        assert state["card_words"]["9"] == "Shade "
        fields = wire["text"]["format"]["schema"]["properties"]["rows"]["items"]["properties"]
        assert set(fields) == {"count", "creatures", "first_word", "last_word"}
        for value in (inputs["operation_id"], inputs["pin"]["document_id"],
                      inputs["mechanics"][0][1], inputs["mechanics"][0][2]["definition_digest"]):
            assert str(value) not in request.content.decode()
        answer = {"rows": [dict(creatures=["creature_0"], first_word=2, last_word=3, count=2),
                           dict(creatures=["creature_1"], first_word=8, last_word=9, count=1)]}
        return httpx.Response(200, json=dict(
            id="resp_test", object="response", created_at=1, status="completed", model=action_arguments.MODEL,
            output=[dict(type="message", id="msg_test", role="assistant", status="completed",
                         content=[dict(type="output_text", text=json.dumps(answer), annotations=[])])],
            usage=dict(input_tokens=60, output_tokens=30, total_tokens=90,
                       input_tokens_details=dict(cached_tokens=0), output_tokens_details=dict(reasoning_tokens=0))))

    monkeypatch.setattr(plan_jev_writer, "PlanWriterProvider",
                        lambda **kw: provider(api_key="test", transport=httpx.MockTransport(respond), **kw))
    result = asyncio.run(selection.select_roster(action, **inputs))
    assert sum(row.count for row in result.rows) == 3
    assert renewed == [True] and len(calls) == 1 and calls[0]["usage"]["input_tokens"] == 60


def test_exact_host_binding_and_unicode_offsets(monkeypatch):
    inputs = offer()
    result = exercise(monkeypatch, inputs, [
        dict(creatures=["creature_0"], quote="Two Wardens", count=2),
        dict(creatures=["creature_1"], quote="A Shade", count=1)])
    assert result.operation_id == inputs["operation_id"] and result.expected is None
    assert result.body_sha256 == sha256(inputs["body"].encode()).hexdigest()
    assert result.rows[0].start == 2
    for row, (_, draft, locator) in zip(result.rows, inputs["mechanics"], strict=True):
        assert row.draft_id == draft and row.locator.revision_id == locator["revision_id"]
        assert inputs["body"][row.start:row.end] == row.quote


@pytest.mark.parametrize("failure", ["unknown", "invented", "repeated", "overlap",
                                     "duplicate", "boolean", "excess", "missing", "injected", "overflow"])
def test_decline_unbound_roster(monkeypatch, failure):
    inputs = offer()
    row = dict(creatures=["creature_0"], quote="Two Wardens", count=2)
    rows = [row]
    if failure == "unknown":
        row["creatures"] = ["creature_2"]
    elif failure == "invented":
        row["quote"] = "Seven Wardens"
    elif failure == "repeated":
        inputs["body"] += row["quote"]
    elif failure == "overlap":
        rows.append(dict(creatures=["creature_1"], quote="Wardens guard the gate. A Shade", count=1))
    elif failure == "duplicate":
        rows.append(dict(row, quote="A Shade"))
    elif failure == "boolean":
        row["count"] = True
    elif failure == "excess":
        row["count"] = 101
    elif failure == "missing":
        rows.clear()
    elif failure == "injected":
        row["locator"] = {}
    elif failure == "overflow":
        inputs["mechanics"] *= 130
    with pytest.raises(ValueError):
        exercise(monkeypatch, inputs, rows)


@pytest.mark.parametrize("reference", [False, True])
def test_choice_uses_the_full_card_link_projection(monkeypatch, reference):
    from application_state.agent_conversation.roster_question import PendingRoster
    from application_state.agent_conversation.model_markdown import retained_quote_locator

    inputs = offer()
    path = f"/build?documentId={uuid4()}"
    raw = "Two [Wardens][sheet]" if reference else f"Two [Wardens]({path})"
    inputs["body"] = raw + " guard the gate. A Shade waits below.\n" + (f"\n[sheet]: {path}\n" if reference else "")
    visible, _ = retained_quote_locator(inputs["body"], saved_citations=True)
    inputs["mechanics"].append(("Wardens", uuid4(), dict(inputs["mechanics"][0][2], statblock_id="sb_2")))

    async def check(*args):
        return dict(grounding="supported", group_0="ambiguous", group_1="unique")

    monkeypatch.setattr(selection, "decide_arguments", check)
    review = exercise(monkeypatch, inputs, [
        dict(creatures=["creature_0", "creature_2"], quote="Two Wardens", count=2),
        dict(creatures=["creature_1"], quote="A Shade", count=1)], visible=visible)
    first = review.operation_id
    pending = PendingRoster(review=review, origin_turn=first, question_turn=first, revision_id=review.body_sha256)
    restored = PendingRoster.model_validate_json(pending.model_dump_json())
    assert restored.card()["preview"] == "Two Wardens"
    assert path not in str(restored.card())
    assert restored.current.choices[0].row.quote == raw


def test_each_sheet_pick_retains_previous_matches_and_rotates_the_answer_key(monkeypatch):
    from application_state.agent_conversation.roster_question import PendingRoster, SheetReply

    inputs = offer()
    inputs["body"] += "One Rat scurries below."
    for index, name in enumerate(("Wardens", "Shades", "Rat"), 2):
        inputs["mechanics"].append((name, uuid4(), dict(inputs["mechanics"][0][2], statblock_id=f"sb_{index}")))

    async def check(*args):
        return dict(grounding="supported", group_0="ambiguous", group_1="ambiguous", group_2="unique")

    monkeypatch.setattr(selection, "decide_arguments", check)
    review = exercise(monkeypatch, inputs, [
        dict(creatures=["creature_0", "creature_2"], quote="Two Wardens", count=2),
        dict(creatures=["creature_1", "creature_3"], quote="A Shade", count=1),
        dict(creatures=["creature_4"], quote="One Rat", count=1)])
    first = review.operation_id
    pending = PendingRoster(review=review, origin_turn=first, question_turn=first, revision_id=review.body_sha256)
    from dataclasses import replace
    with pytest.raises(ValueError, match="initial question"):
        PendingRoster(review=review, origin_turn=first, question_turn=first, revision_id=review.body_sha256, picks=(0,))
    group, second_group = review.gaps
    a, b = group.choices
    for changed in ({"count": 7}, {"start": b.row.start+1, "end": b.row.end+1},
                    {"quote": "Two Invaders"}, {"quote": second_group.quote, "start": second_group.choices[0].row.start,
                                                "end": second_group.choices[0].row.end}):
        swapped = replace(b, row=b.row.model_copy(update=changed))
        altered = replace(review, gaps=(replace(group, choices=(a, swapped)), second_group))
        with pytest.raises(ValueError, match="displayed card passage"):
            PendingRoster(review=altered, origin_turn=first, question_turn=first, revision_id=review.body_sha256)
    card = pending.card()
    assert card["preview"] == "Two Wardens"
    assert "sb_" not in str(card) and str(review.pin.document_id) not in str(card)
    with pytest.raises(ValueError, match="displayed card passage"):
        altered = replace(review, gaps=(replace(group, quote="Something else"), second_group))
        PendingRoster(review=altered, origin_turn=first, question_turn=first, revision_id=review.body_sha256)
    chosen = card["choices"][1]["key"]
    second = uuid4()
    reply = pending.selection(question_turn=first, turn_id=second, key=chosen)
    next_offer = pending.advance(second, reply)
    restored = PendingRoster.model_validate_json(next_offer.model_dump_json())
    assert restored.review == review and restored.card()["preview"] == "A Shade"
    third = uuid4()
    with pytest.raises(ValueError, match="Stale"):
        restored.advance(third, reply)
    with pytest.raises(ValueError, match="not offered"):
        restored.selection(question_turn=second, turn_id=third, key=chosen)
    with pytest.raises(ValueError, match="No roster selection"):
        restored.advance(third, SheetReply(question_turn=second, turn_id=third, change="cancel"))
    repeated = restored.advance(third, SheetReply(question_turn=second, turn_id=third, change="unresolved"))
    assert repeated.picks == (1,) and repeated.review == review
    last = uuid4()
    complete = repeated.advance(last, repeated.selection(question_turn=third, turn_id=last,
                                                        key=repeated.card()["choices"][0]["key"]))
    assert complete.operation_id == last and complete.pin == review.pin
    assert [row.draft_id for row in complete.rows] == [inputs["mechanics"][i][1] for i in (2, 1, 4)]


@pytest.mark.parametrize("case", ["plural", "checker_only", "normalized", "missing", "empty", "missing_vote"])
def test_preserve_matches_until_the_gm_resolves_every_gap(monkeypatch, case):
    inputs = offer()
    alternatives = ["creature_0"]
    if case in ("plural", "normalized", "checker_only", "missing_vote"):
        name = "  wArDen " if case == "normalized" else "Wardens"
        inputs["mechanics"].append((name, uuid4(), dict(inputs["mechanics"][0][2], statblock_id="sb_2")))
        if case in ("plural", "missing_vote"):
            alternatives.append("creature_2")
    else:
        inputs["mechanics"] = inputs["mechanics"][1:] if case == "missing" else []
        alternatives = []
    shade = {"missing": ["creature_0"], "empty": []}.get(case, ["creature_1"])
    rows = [dict(creatures=alternatives, quote="Two Wardens", count=2),
            dict(creatures=shade, quote="A Shade", count=1)]

    async def check(action, request, project):
        assert list(request.state["creatures"].values()) == [e[0] for e in inputs["mechanics"]]
        identity = {"normalized": "unique", "plural": "unresolved", "checker_only": "ambiguous"}
        return dict(grounding="supported", group_1="unique" if shade else "missing",
                    group_0=identity.get(case, "missing"))

    monkeypatch.setattr(selection, "decide_arguments", check)
    review = exercise(monkeypatch, inputs, rows)
    assert isinstance(review, selection.RosterReview)
    assert [m.name for m in review.matches] == (["Shade"] if shade else [])
    gap = review.gaps[0]
    assert gap.quote == "Two Wardens" and gap.count == 2
    if case != "plural":
        from application_state.agent_conversation.roster_question import PendingRoster
        with pytest.raises(ValueError):
            PendingRoster(review=review, origin_turn=review.operation_id, question_turn=review.operation_id,
                          revision_id=review.body_sha256)
    if case == "missing_vote":
        assert gap.reason == "missing" and not gap.choices
        for index in (0, 1):
            with pytest.raises(ValueError):
                review.with_answers({gap.quote: index})
        return
    assert gap.reason == ("ambiguous" if alternatives else "missing")
    for choices in ({}, {gap.quote: -1}, {gap.quote: True}, {gap.quote: 2}, {"another": 0}):
        with pytest.raises(ValueError):
            review.with_answers(choices)
    if case in ("plural", "normalized"):
        chosen = review.with_answers({gap.quote: 1})
        assert chosen.operation_id == inputs["operation_id"]
        assert chosen.body_sha256 == sha256(inputs["body"].encode()).hexdigest()
        assert chosen.rows[0].draft_id == inputs["mechanics"][2][1]
        assert chosen.rows[1] == review.matches[0].row
    else:
        with pytest.raises(ValueError):
            review.with_answers({item.quote: 0 for item in review.gaps})


@pytest.mark.parametrize("first,last", [(True, 2), (1, False), (0, 2), (1, 3), (2, 1), ("1", 2)])
def test_unoffered_word_range_cannot_ground_roster(first, last):
    body = "Two Wardens"
    visible, locate = selection.retained_quote_locator(body)
    row = dict(first_word=first, last_word=last, count=2, creatures=[])
    with pytest.raises(ValueError, match="Invalid card word selection"):
        selection._validate({"rows": [row]}, visible, {}, locate, selection._words(visible))


def test_card_ids_distinguish_context_and_preserve_spacing():
    body = "  Two Wardens flee.\nTwo\tWardens   defend.  "
    visible, locate = selection.retained_quote_locator(body)
    row = dict(first_word=5, last_word=8, count=2, creatures=[])
    (rows, spans), _ = selection._validate({"rows": [row]}, visible, {}, locate, selection._words(visible))
    assert rows[0]["quote"] == body[slice(*spans[0])] == "Two\tWardens   defend."
    with pytest.raises(ValueError, match="Invalid roster row"):
        selection._validate({"rows": rows}, visible, {}, locate, selection._words(visible))


def test_empty_catalog_retains_card_evidence_without_sheet_vote(monkeypatch, grounding):
    from apps.live_control_server.services.conversation_roster_action import _review

    inputs = offer()
    inputs.update(mechanics=[], body="2 Ironhide Brutes,3 goblins attack immediately. A dragon might arrive later.")
    review = exercise(monkeypatch, inputs, [
        dict(creatures=[], count=2, quote="2 Ironhide Brutes"),
        dict(creatures=[], count=3, quote="3 goblins attack immediately")])
    assert grounding == [] and not review.composition_supported and not review.matches
    assert [gap.reason for gap in review.gaps] == ["missing", "missing"]
    text, question = _review(review, None)
    assert question is None and "how many" not in text and "dragon" not in text
    assert "2 Ironhide Brutes" in text and "3 goblins attack immediately" in text
    assert "unchanged" in text and "design" in text
    with pytest.raises(ValueError):
        review.with_answers({})


def test_unverified_mixed_roster_still_clarifies_composition(monkeypatch):
    from apps.live_control_server.services.conversation_roster_action import _review

    inputs = offer()
    inputs["mechanics"] = inputs["mechanics"][:1]

    async def check(action, request, project):
        assert request.state["creatures"] == {"creature_0": "Warden"}
        return dict(grounding="unresolved", group_0="unique", group_1="missing")

    monkeypatch.setattr(selection, "decide_arguments", check)
    review = exercise(monkeypatch, inputs, [
        dict(creatures=["creature_0"], count=2, quote="Two Wardens"),
        dict(creatures=[], count=1, quote="A Shade")])
    assert len(review.matches) == 1 and not review.composition_supported
    text, question = _review(review, None)
    assert question is None and "how many" in text and "A Shade" in text
    assert "unchanged" in text and "I matched" not in text


@pytest.mark.parametrize("case", ["starting_only", "future_included", "wrong_count", "starter_omitted"])
def test_starting_composition_gate_preserves_card_and_proposed_groups(monkeypatch, case):
    inputs = offer()
    inputs["body"] = "Three Wardens attack immediately. A Shade " + (
        "attacks too." if case == "starter_omitted" else "might arrive later.")
    rows = [dict(creatures=["creature_0"], count=2 if case == "wrong_count" else 3, quote="Three Wardens")]
    if case == "future_included":
        rows.append(dict(creatures=["creature_1"], count=1, quote="A Shade"))

    async def decide(action, request, project):
        assert request.state["card"] == inputs["body"]
        assert request.state["proposed_roster"] == rows
        return dict(grounding="supported" if case == "starting_only" else "unresolved",
                    **{f"group_{i}": "unique" for i in range(len(rows))})

    monkeypatch.setattr(selection, "decide_arguments", decide)
    result = exercise(monkeypatch, inputs, rows)
    if case == "starting_only":
        assert isinstance(result, selection.PrepareSceneRosterRequest)
        assert [row.count for row in result.rows] == [3]
    else:
        assert isinstance(result, selection.RosterReview) and not result.composition_supported
        with pytest.raises(ValueError):
            result.with_answers({})
