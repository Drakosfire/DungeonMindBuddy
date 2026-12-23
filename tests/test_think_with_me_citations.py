"""Check the actual route selector and exact saved revision without providers."""

from hashlib import sha256
import json
from uuid import uuid4

import httpx
import pytest

from evals.think_with_me.citations import ledger_coverage, retain_related_pages
from evals.think_with_me.score import messages
from evals.think_with_me.scorecard import audit_saved_pages
from evals.think_with_me.fixture import SOURCES


@pytest.mark.parametrize(
    "fault",
    [
        None,
        "revision",
        "document",
        "digest",
        "range",
        "read_path",
        "blank",
        "wrong_turn",
        "wrong_read",
        "wrong_world",
        "wrong_segment",
        "wrong_title",
        "extra_body",
        "extra_passage",
        "extra_claim_passage",
        "wrong_text",
        "wrong_passage",
        "timeout",
        "missing",
        "malformed",
    ],
)
def test_related_readback(tmp_path, fault):
    title = "Pump keeper’s ledger"
    text = SOURCES[title]
    turn_id, read_id = str(uuid4()), str(uuid4())
    pin = dict(
        document_id=str(uuid4()), revision=2, sha256=sha256(text.encode()).hexdigest()
    )
    record = dict(world="w", sources={title: pin})
    page = dict(
        title=title,
        world_id="w",
        document_id=pin["document_id"],
        registry_revision=2,
        content_sha256=pin["sha256"],
    )
    excerpts = text.split(". ")
    excerpts[0] += "."
    passages = []
    for excerpt in excerpts:
        start = text.index(excerpt)
        passages.append(
            dict(
                start_byte=start,
                end_byte=start + len(excerpt),
                content_sha256=sha256(excerpt.encode()).hexdigest(),
            )
        )
    claim = dict(
        kind="related_page_claim", page=page, read_id=read_id, passages=passages
    )
    turn = dict(
        turn_id=turn_id,
        plan_context=dict(
            completion=dict(answer_segments=[dict(kind="discussion"), claim])
        ),
    )
    invalid = {
        "revision": (page, "registry_revision", 3),
        "document": (page, "document_id", str(uuid4())),
        "digest": (passages[1], "content_sha256", "0" * 64),
        "range": (passages[1], "end_byte", len(text) + 1),
        "read_path": (claim, "read_id", "../../elsewhere"),
        "extra_claim_passage": (passages[0], "extra", "unexpected"),
        "blank": (claim, "passages", []),
    }
    if fault in invalid:
        obj, key, value = invalid[fault]
        obj[key] = value
    calls = []

    def respond(request):
        calls.append(request)
        assert request.method == "GET"
        assert (
            request.url.path == f"/conversation/turns/{turn_id}/related-pages/{read_id}"
        )
        assert request.url.query == b"segment_index=1"
        if fault == "timeout":
            raise httpx.ReadTimeout("timeout")
        if fault == "missing":
            return httpx.Response(404)
        if fault == "malformed":
            return httpx.Response(200, content=b"invalid")
        body = dict(
            schema="dmb_agent_related_page_passage_read_v1",
            world_id="w",
            title=f"{title} · saved revision 2",
            turn_id=turn_id,
            read_id=read_id,
            segment_index=1,
            excerpts=excerpts,
            passages=passages,
        )
        body.update(
            {
                "wrong_turn": dict(turn_id=str(uuid4())),
                "wrong_read": dict(read_id=str(uuid4())),
                "wrong_world": dict(world_id="other"),
                "wrong_segment": dict(segment_index=True),
                "wrong_title": dict(title=title),
                "extra_body": dict(markdown=text),
                "extra_passage": dict(
                    passages=[dict(passages[0], extra=True), passages[1]]
                ),
                "wrong_text": dict(excerpts=excerpts[:1]),
                "wrong_passage": dict(passages=passages[::-1]),
            }.get(fault, {})
        )
        return httpx.Response(200, json=body)

    with httpx.Client(
        transport=httpx.MockTransport(respond), base_url="http://test"
    ) as client:
        retain_related_pages(client, tmp_path, "/conversation", record, turn)
    saved = json.loads((tmp_path / "related-citation-reopen.json").read_bytes())
    assert saved["turn_id"] == turn_id
    (citation,) = saved["citations"]
    assert len(calls) == int(fault not in invalid)
    if fault in invalid:
        assert citation["status"] == "invalid_binding"
    elif fault in ("timeout", "missing"):
        assert citation["status"] == "unavailable"
    else:
        assert citation["status"] == ("invalid_response" if fault else "verified")

    if fault is None:
        assert ledger_coverage(record, turn, saved) == {"wheel": True, "gate": True}
    else:
        with pytest.raises((ValueError, KeyError)):
            ledger_coverage(record, turn, saved)


@pytest.mark.parametrize("case", ["A04", "B04"])
def test_saved_page_credit_requires_turn_and_correct_passages(
    tmp_path, case, monkeypatch
):
    directory = tmp_path / "group-00" / case
    directory.mkdir(parents=True)
    title = "Pump keeper’s ledger"
    text = SOURCES[title]
    pin = dict(
        document_id=str(uuid4()), revision=2, sha256=sha256(text.encode()).hexdigest()
    )
    record = dict(world="w", sources={title: pin})
    (tmp_path / "recipe.json").write_text(json.dumps(dict(record=record)))
    turn_id, read_id = str(uuid4()), str(uuid4())
    page = dict(
        title=title,
        world_id="w",
        document_id=pin["document_id"],
        registry_revision=2,
        content_sha256=pin["sha256"],
    )
    excerpt = text.split(". ")[0] + "."
    passages = [
        dict(
            start_byte=0,
            end_byte=len(excerpt),
            content_sha256=sha256(excerpt.encode()).hexdigest(),
        )
    ]
    claim = dict(
        kind="related_page_claim", page=page, read_id=read_id, passages=passages
    )
    message = messages()[case]
    turn = dict(
        turn_id=turn_id,
        user_text=message,
        assistant_text=excerpt,
        lifecycle_status="completed",
        plan_context=dict(completion=dict(answer_segments=[claim])),
    )
    history = dict(world_id="w", active_conversation_id="original", turns=[turn])
    (directory / "history-after.json").write_text(json.dumps(history))
    body = dict(
        schema="dmb_agent_related_page_passage_read_v1",
        world_id="w",
        turn_id=turn_id,
        read_id=read_id,
        segment_index=0,
        title=title + " · saved revision 2",
        passages=passages,
        excerpts=[excerpt],
    )
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=body)),
        base_url="http://test",
    ) as client:
        retain_related_pages(client, directory, "/conversation", record, turn)
    capture = dict(
        ledger_verified=True,
        answer=excerpt,
        message=message,
        turn_id=turn_id,
        conversation_id="original",
    )
    if case == "A04":
        with pytest.raises(ValueError, match="insufficient"):
            audit_saved_pages(tmp_path, {case: capture})
    else:
        assert audit_saved_pages(tmp_path, {case: capture})[case]["coverage"] == {
            "wheel": True,
            "gate": False,
        }
        annotated = dict(
            capture, answer=f"{excerpt}1\nOpened citation: {title} — {excerpt}"
        )
        assert audit_saved_pages(tmp_path, {case: annotated})[case]["coverage"]["wheel"]
        with pytest.raises(ValueError, match="answer mismatch"):
            audit_saved_pages(
                tmp_path, {case: dict(annotated, answer=annotated["answer"] + " extra")}
            )
    with pytest.raises(ValueError, match="answer mismatch"):
        audit_saved_pages(tmp_path, {case: dict(capture, answer="A different reply")})
    with pytest.raises(ValueError, match="conversation mismatch"):
        audit_saved_pages(tmp_path, {case: dict(capture, conversation_id="other")})
    if case == "B04":
        # Bind a World-only preview to both history reads and the terminal packet.
        from evals.think_with_me import admission, reload_evidence, scorecard
        from tests.test_think_with_me_score import fixture, adopt
        from evals.think_with_me.score import binding

        preview = dict(
            status="ready",
            surface_id="plan",
            answer_segments=[dict(claim, text=excerpt)],
        )
        request = dict(turn_id="client", message=message)
        saved_turn = dict(
            turn_id=turn_id,
            world_id="w",
            client_turn_id="client",
            conversation_id="original",
            sequence=1,
            assistant_text=excerpt,
            user_text=message,
            status="completed",
            provenance=dict(surface_id="plan"),
            citation_preview=preview,
        )
        terminal = dict(
            turn_id="client", saved_turn=saved_turn, answer=dict(text=excerpt)
        )
        active = dict(
            world_id="w",
            active_conversation_id="original",
            conversation_id="original",
            messages=[saved_turn],
        )
        packet = dict(
            history=active, request=request, terminal=terminal, saved=saved_turn
        )

        def write(name, row):
            (directory / (name + ".json")).write_text(json.dumps(row))

        turn.pop("plan_context")
        turn["sequence"] = 1
        write("history-after", history)
        (tmp_path / "recipe.json").write_text(
            json.dumps(dict(record=record, pair={"arm": "candidate"}))
        )

        def verified(family):
            (tmp_path / "verified.json").write_text(
                json.dumps(dict(status="verified", family=family))
            )

        verified("buddy-think-with-me")
        turn["plan_context"] = dict(completion=dict(answer_segments=[claim]))
        write("history-after", history)
        assert audit_saved_pages(tmp_path, {case: annotated})[case]["coverage"]["wheel"]
        verified("unknown")
        with pytest.raises(ValueError, match="Unknown candidate"):
            audit_saved_pages(tmp_path, {case: capture})
        def world_result(arm, actual):
            (tmp_path / "recipe.json").write_text(
                json.dumps(dict(record=record, pair={"arm": arm}))
            )
            receipt = dict(
                family="buddy-think-world-page-result",
                status="verified",
                actual=dict(apps=actual),
                frozen=dict(products=dict(control=dict(apps="off"), candidate=dict(apps="on"))),
            )
            (tmp_path / "verified.json").write_text(json.dumps(receipt))

        pairs = (("control", "off", "on"), ("candidate", "on", "off"))
        for arm, expected, swapped in pairs:
            world_result(arm, expected)
            with pytest.raises(FileNotFoundError):
                audit_saved_pages(tmp_path, {case: annotated})
            world_result(arm, swapped)
            with pytest.raises(ValueError, match="Mismatched World arm"):
                audit_saved_pages(tmp_path, {case: annotated})

        verified("buddy-think-reload-evidence")
        with pytest.raises(FileNotFoundError):
            audit_saved_pages(tmp_path, {case: capture})
        turn.pop("plan_context")
        write("history-after", history)
        write("request", request)
        write("answer-http", dict(status=200, body=terminal))
        write("original-outcome", dict(status="found", saved_turn=saved_turn))
        write("world-capture", packet)
        write("reloaded-world", packet)
        from evals.twm_veto import FAMILY, PRODUCTS

        for arm, other in (("control", "candidate"), ("candidate", "control")):
            world_result(arm, PRODUCTS[arm]["apps"])
            path = tmp_path / "verified.json"
            receipt = json.loads(path.read_text())
            receipt["family"] = FAMILY
            receipt["actual"]["src"] = "b500e422a9ff619871d6239c76e02c68b8ed7575"
            receipt["frozen"]["products"] = PRODUCTS
            receipt["plan"] = dict(freeze=receipt["frozen"])
            path.write_text(json.dumps(receipt))
            assert audit_saved_pages(tmp_path, {case: capture})[case]["coverage"]["wheel"]
            for section, key, wrong in (
                ("actual", "apps", PRODUCTS[other]["apps"]),
                ("actual", "src", "different"),
                ("plan", "freeze", {}),
                ("frozen", "products", dict(PRODUCTS, **{arm: PRODUCTS[other]})),
            ):
                bad = json.loads(json.dumps(receipt))
                bad[section][key] = wrong
                if section == "frozen":
                    bad["plan"]["freeze"] = bad["frozen"]
                    bad["actual"]["apps"] = PRODUCTS[other]["apps"]
                path.write_text(json.dumps(bad))
                with pytest.raises(ValueError, match="Mismatched screen action product"):
                    audit_saved_pages(tmp_path, {case: capture})
            path.write_text(json.dumps(dict(receipt, family="unknown")))
            with pytest.raises(ValueError, match=f"Unknown {arm} family"):
                audit_saved_pages(tmp_path, {case: capture})

        from evals.think_with_me import pi_pair

        for arm, other in (("control", "candidate"), ("candidate", "control")):
            world_result(arm, pi_pair.PRODUCTS[arm]["apps"])
            path = tmp_path / "verified.json"
            receipt = json.loads(path.read_text())
            receipt["family"] = pi_pair.FAMILY
            receipt["actual"]["src"] = pi_pair.SRC
            receipt["frozen"]["products"] = pi_pair.PRODUCTS
            receipt["plan"] = dict(freeze=receipt["frozen"])
            path.write_text(json.dumps(receipt))
            assert audit_saved_pages(tmp_path, {case: capture})[case]["coverage"]["wheel"]
            for section, key, wrong in (
                ("actual", "apps", pi_pair.PRODUCTS[other]["apps"]),
                ("actual", "src", "different"),
                ("plan", "freeze", {}),
                ("frozen", "products", dict(pi_pair.PRODUCTS, **{arm: pi_pair.PRODUCTS[other]})),
            ):
                bad = json.loads(json.dumps(receipt))
                bad[section][key] = wrong
                if section == "frozen":
                    bad["plan"]["freeze"] = bad["frozen"]
                    bad["actual"]["apps"] = pi_pair.PRODUCTS[other]["apps"]
                path.write_text(json.dumps(bad))
                with pytest.raises(ValueError, match="Mismatched Pi product"):
                    audit_saved_pages(tmp_path, {case: capture})
            path.write_text(json.dumps(dict(receipt, family="unknown")))
            with pytest.raises(ValueError, match=f"Unknown {arm} family"):
                audit_saved_pages(tmp_path, {case: capture})

        for arm, expected, _ in pairs:
            world_result(arm, expected)
            assert audit_saved_pages(tmp_path, {case: capture})[case]["coverage"]["wheel"]
        verified("buddy-think-reload-evidence")
        assert audit_saved_pages(tmp_path, {case: capture})[case]["coverage"]["wheel"]

        with pytest.raises(ValueError, match="answer mismatch"):
            audit_saved_pages(tmp_path, {case: annotated})

        # Exercise the real delivery veto with just the ledger audit under test.
        with monkeypatch.context() as patch:
            patch.setattr(admission, "schedule", lambda: (((case, message),),))
            patch.setattr(
                scorecard, "audit_browser", lambda *_: dict(unassisted_visible=True)
            )
            event = dict(turn_id=turn_id, hard=["reload_mismatch"])
            write("reload-evidence", event)
            (directory.parent / "delivery.json").write_text(
                json.dumps(
                    [
                        dict(
                            case=case,
                            turn_id=turn_id,
                            hard=event["hard"],
                            evidence=binding(event),
                        )
                    ]
                )
            )
            data = fixture()
            data[case].update(capture)
            data["A04"]["ledger_verified"] = False
            result = reload_evidence.delivery_report(tmp_path, data, adopt(data))
            assert result["delivery_hard"] == {"B04": ["reload_mismatch"]}

        turn["plan_context"] = dict(completion=dict(answer_segments=[]))
        write("history-after", history)
        with pytest.raises(ValueError, match="Conflicting"):
            audit_saved_pages(tmp_path, {case: capture})
        turn.pop("plan_context")
        write("history-after", history)
        for name in ["world-capture", "reloaded-world"]:
            write(
                name,
                dict(
                    packet,
                    history=dict(
                        active, messages=[dict(saved_turn, assistant_text="different")]
                    ),
                ),
            )
            with pytest.raises(ValueError, match="history"):
                audit_saved_pages(tmp_path, {case: capture})
            write(name, packet)
        write(
            "original-outcome",
            dict(status="found", saved_turn=dict(saved_turn, turn_id="other")),
        )
        with pytest.raises(ValueError, match="Unbound"):
            audit_saved_pages(tmp_path, {case: capture})
        write("original-outcome", dict(status="found", saved_turn=saved_turn))
    path = directory / "related-citation-reopen.json"
    saved = json.loads(path.read_bytes())
    saved["citations"][0]["body"]["excerpts"] = [text]
    path.write_text(json.dumps(saved))
    with pytest.raises(ValueError, match="Unverified"):
        audit_saved_pages(tmp_path, {case: capture})


@pytest.mark.parametrize("fault", [
    None, "empty", "after", "before", "wrong-turn", "wrong-sequence", "missing-marker",
    "different-api", "different-pin", "duplicate", "effect", "unknown", "binding", "malformed-view", "legacy", "heading",
])
def test_transfer_passages(tmp_path, fault):
    from evals.think_with_me.recap_readback import verify

    def write(name, value):
        (tmp_path / (name + ".json")).write_text(json.dumps(value))

    title, text = "Ferry", "Névé rang the bell."
    if fault == "heading":
        text = "# Winch"
    data = text.encode()
    tid, rid = str(uuid4()), str(uuid4())
    pin = dict(document_id=str(uuid4()), revision=3, sha256=sha256(data).hexdigest())
    record = dict(world="river", sources={title: pin}, source_text={title: text})
    page = dict(title=title, world_id="river", document_id=pin["document_id"], registry_revision=3,
                content_sha256=pin["sha256"], recap=dict(document_class="recap", campaign_id="west", session=31))
    if fault == "legacy":
        del page["recap"]
    record["expected_recap_by_title"] = {title: page.get("recap")}
    if fault == "binding":
        record["expected_recap_by_title"][title] = dict(page["recap"], session=32)
    span = dict(start_byte=0, end_byte=len(data), content_sha256=pin["sha256"])
    claim = dict(kind="related_page_claim", read_id=rid, page=page, passages=[span])
    saved = dict(turn_id=tid, world_id="river", sequence=1, citation_preview=dict(
        answer_segments=[] if fault == "empty" else [dict(kind="discussion"), claim]))
    label = "Ferry · saved revision 3"
    if fault != "empty":
        body = dict(schema="dmb_agent_related_page_passage_read_v1", world_id="river", turn_id=tid,
                    read_id=rid, segment_index=1, title=label, passages=[span],
                    excerpts=["Other"] if fault == "different-api" else [text])
        proof = dict(segment_index=1, status="verified", read_id=rid, page=page, http_status=200, body=body)
        write("related-citation-reopen", dict(turn_id=tid, citations=[proof] * (2 if fault == "duplicate" else 1)))
    for phase in ("before", "after"):
        opened = {} if fault in ("empty", "missing-marker") else {
            "1": dict(title=label, text="Other" if fault == phase else text.removeprefix("# "))
        }
        if fault == "malformed-view":
            opened["1"] = {}
        write("passages-" + phase, dict(turn_id="other" if fault == "wrong-turn" else tid,
              sequence=True if fault == "wrong-sequence" else 1, opened=opened))
        write("passages-effects-" + phase, dict(complete=fault != "unknown", events=[{}] if fault == "effect" else []))
    if fault == "different-pin":
        pin["revision"] = 4
    if fault in (None, "before", "after", "empty", "legacy", "heading"):
        assert verify(tmp_path, record, saved) == dict(
            page_claims=int(fault != "empty"),
            display_failures=[(fault, 1)] if fault in ("before", "after") else [],
        )
    else:
        with pytest.raises(ValueError):
            verify(tmp_path, record, saved)


def test_visible_excerpts_keep_paragraphs_and_only_strip_heading_syntax():
    from evals.think_with_me.recap_readback import _rendered

    assert _rendered(["Iria entered.", "Penn followed."]) == "Iria entered.\n\nPenn followed."
    assert _rendered(["# The lockhouse"]) == "The lockhouse"
    assert _rendered(["Winch # 31"]) == "Winch # 31"


@pytest.mark.parametrize("arm", ["candidate", "control"])
@pytest.mark.parametrize("index", [1, 2, 6])
def test_recap_replay_stages(arm, index):
    from evals.think_with_me import recap_lab, recap_replay as replay, recap_transfer

    case = recap_transfer.CASES[index]

    def pin(doc):
        return dict(document_id=str(uuid4()), revision=3, sha256=sha256(doc.text.encode()).hexdigest())

    neutral = recap_lab.NEUTRAL
    build = pin(neutral)
    record = recap_lab.sources(case, dict(
        variant=case.key, world="w", build=build, sources={neutral.title: build},
        source_text={neutral.title: neutral.text},
        documents=[dict(world="w", pin=pin(d)) for d in case.documents],
    ), arm)
    replay.inventory(case, arm, record)
    with pytest.raises(ValueError, match="fixture evidence"):
        replay.inventory(case, arm, dict(record, source_text={}))
    catalog, offers, reads, pages, claims = [], [], [], [], []
    typed = arm == "candidate" and index != 2
    for i, doc in enumerate(case.documents):
        identity = record["documents"][i]["pin"]
        pointer = dict(world_id="w", title=doc.title, registry_revision=3,
                       document_id=identity["document_id"], visibility="internal")
        page = dict(read_id=f"page{i}", title=doc.title, markdown=doc.text)
        if typed:
            pointer["recap"] = dict(document_class="recap", session=31, campaign_id=doc.campaign)
            page.update(role=replay.RECAP, campaign_group=i+1, scope=replay.SCOPE, session=31)
        catalog.append(pointer)
        offers.append(dict(label=doc.title, kind="Saved recap page for session 31." if typed
                           else "Saved authored Worldbuilding page"))
        ref = dict(pointer, content_sha256=identity["sha256"])
        key = str(uuid4())
        reads.append(dict(kind="build_related_page_read_v1", page=ref, read_id=key,
                          markdown=doc.text, role=replay.RECAP if typed else replay.ORDINARY))
        pages.append(page)
        claims.append(dict(kind="related_page_claim", page=ref, read_id=key))

    events = [dict(kind="native_play_source_settled_v1", world_pages=catalog), *reads]
    frame = dict(related_authored_pages=dict(role="see_each_page" if typed else replay.ORDINARY, pages=pages))

    def observed(body, citations):
        prompts = [("decision", dict(state=dict(candidates=offers))),
                   ("writer", dict(input=[dict(content=json.dumps(body))]))]
        saved = dict(world_id="w", citation_preview=dict(answer_segments=citations))
        return replay.stages(record, events, prompts, ["writer"], saved)

    pending = events[1:]
    del events[1:]
    assert observed({}, [])["offered"] == [d.title for d in case.documents]
    del events[0]["world_pages"]
    with pytest.raises(ValueError, match="outside settled World"):
        observed({}, [])
    choices = offers.copy()
    offers.clear()
    assert observed({}, [])["catalog"] == []
    offers.extend(choices)
    events[0]["world_pages"] = catalog
    events.extend(pending)
    assert observed(frame, claims)["cited"] == [d.title for d in case.documents]
    gap = observed({}, [])
    assert gap["approved"] and not gap["forwarded"]
    with pytest.raises(ValueError, match="Unbound cited"):
        observed({}, claims)
    with pytest.raises(ValueError, match="Unbound cited"):
        observed(frame, [dict(claims[0], page={})])
    if typed:
        pages[-1]["campaign_group"] = True
        with pytest.raises(ValueError, match="writer evidence"):
            observed(frame, [])
        pages[-1]["campaign_group"] = len(pages)
    offers.clear()
    with pytest.raises(ValueError, match="without provider offer"):
        observed(frame, [])
    catalog[0]["registry_revision"] += 1
    with pytest.raises(ValueError, match="catalog pointer"):
        observed(frame, [])
