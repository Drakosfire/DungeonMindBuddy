from dataclasses import replace
import hashlib
import json
import pytest

from graph_memory.extraction.corpus_reader import admission, reader


def page(n, markdown="The ship sailed.", recap=True):
    return reader.Source(
        "world-secret",
        "campaign-secret",
        f"page-secret-{n}",
        f"rev-secret-{n}",
        hashlib.sha256(markdown.encode()).hexdigest(),
        n,
        recap,
        markdown,
    )


def response(value):
    return {
        "status": "completed",
        "model": reader.MODEL,
        "store": False,
        "output": [
            {
                "type": "message",
                "status": "completed",
                "content": [{"type": "output_text", "text": json.dumps(value)}],
            }
        ],
    }


def claim(**fields):
    return (
        dict(
            kind="link",
            actor="Reed",
            predicate="plans to board",
            target="ship",
            text="They might be too late.",
            now=["2.3"],
            past=["1.1"],
            change="unresolved",
            standing="reported",
            audience="team",
            reporter="Sol",
            scene="wharf",
            order="1",
            modality="intent",
            uncertainty="Unconfirmed",
            answers=["0"],
        )
        | fields
    )


def statement(key, **fields):
    return (
        dict(
            id=key,
            category="myth",
            entities=["Fin"],
            evidence=["W2.1"],
            proposition="Fin may be a ghost.",
            links=[],
        )
        | fields
    )


def test_recap_wire_and_qualified_evidence():
    earlier = page(1)
    current = page(2, "At sea.\r\n\r\nØ [Sol](dmb-node:hidden) spoke.")
    requests = []
    need = dict(
        line="2.3",
        actor="Reed",
        target="ship",
        action="board",
        terms=["ship"],
        question="Has it sailed?",
        beneficiary="?",
    )
    records = [claim(), claim(past=[]), claim(now=["1.1"]), claim(past=["3.1"])]
    replies = iter(
        [
            {"needs": [need, need | {"line": "2.2"}]},
            {
                "records": records,
                "decisions": [{"decision": "linked", "id": "0", "reason": "supported"}],
            },
        ]
    )

    def respond(req):
        requests.append(req)
        return response(next(replies))

    result = reader.read(current, [earlier], respond=respond)
    assert len(requests) == 2
    for request in requests:
        wire = json.dumps(request)
        assert all(
            s not in wire for s in ("secret", "hidden", earlier.digest, current.digest)
        )
        assert request["store"] is False and request["text"]["format"]["strict"]
    assert set(json.loads(requests[0]["input"])) == {"current"}
    writer = json.loads(requests[1]["input"])
    assert writer["questions"] == {"0": need} and writer["history"] == {
        "1.1": earlier.markdown
    }
    assert [f.record for f in result.admission.findings] == [claim()]
    assert [h.reason for h in result.admission.holds] == [
        "link mismatch",
        "current evidence",
        "past evidence",
    ]
    p = result.passages["2.3"]
    assert (
        p.source.markdown.encode()[p.start : p.end].decode()
        == "Ø [Sol](dmb-node:hidden) spoke."
    )
    assert result.passages["1.1"].source == earlier


def test_one_reference_call_preserves_siblings_and_filters_bad_links():
    requests = []
    items = [
        statement("A1", links=["A2", "A3", "A1"]),
        statement("A2", evidence=["W1.1"]),
        statement("A3", evidence=["W1.1", "W2.1"]),
        statement("A4"),
        statement("A4"),
        {},
    ]

    def respond(req):
        requests.append(req)
        return response({"brief": "B", "assertions": items})

    r = reader.read(page(2, recap=False), [page(1, recap=False)], respond=respond)
    assert requests[0]["input"].startswith("Return one JSON object.\n")
    assert len(requests) == 1 and all(
        v not in json.dumps(requests)
        for v in ("page-secret", "rev-secret", "world-secret", "campaign-secret")
    )
    assert [(x.local_id, x.related) for x in r.admission.findings] == [
        ("A1", ("A3",)),
        ("A3", ()),
    ]
    assert r.admission.findings[1].earlier == ("W1.1",)
    assert len(r.admission.holds) == 6 and r.responses[0] == response(
        {"brief": "B", "assertions": items}
    )


def test_history_only_includes_whole_sections_within_utf8_limit():
    prior = [
        page(1, "Retained", False),
        page(2, "Ø" * 17000, False),
        page(3, "Newest", False),
    ]
    assert list(reader._history(page(4, recap=False), prior)) == ["W1.1", "W3.1"]


@pytest.mark.parametrize(
    "earlier",
    [
        [page(2)],
        [page(3)],
        [page(1), page(1)],
        [page(1, recap=False)],
        [replace(page(1), world="other")],
        [replace(page(1), campaign="other")],
        [replace(page(1), markdown="tamper")],
        [replace(page(1), document=page(2).document)],
    ],
)
def test_invalid_inputs_fail_before_either_request(earlier):
    with pytest.raises(ValueError):
        reader.read(
            page(2), earlier, respond=lambda _: pytest.fail("sent invalid history")
        )


def test_refuse_partial_or_ambiguous_results():
    good = response({})
    for raw in [
        good | {"status": "incomplete"},
        good | {"model": "other"},
        good | {"store": True},
        good | {"output": good["output"] * 2},
    ]:
        with pytest.raises(ValueError):
            admission.decode(raw, reader.MODEL)
    good["output"][0]["content"][0]["text"] = '{"records":[],"records":[]}'
    with pytest.raises(ValueError):
        admission.decode(good, reader.MODEL)
    with pytest.raises(ValueError):
        admission.recap({"records": []}, {}, {})


@pytest.mark.parametrize("recap", [True, False])
def test_host_destinations_do_not_escape_multiline_source_or_history(recap):
    md = "Ø [Name](\r\ndmb-node:sentinel)\r\n![Pic]( dmb-media:sentinel )\n![Card](<dmb-media:sentinel>)\nEnd"
    requests = []

    def send(req):
        requests.append(json.dumps(req))
        if not recap:
            return response({"brief": "Review", "assertions": []})
        return response(
            {"needs": []} if len(requests) == 1 else {"records": [], "decisions": []}
        )

    result = reader.read(page(2, md, recap), [page(1, md, recap)], respond=send)
    for text in requests:
        assert "sentinel" not in text
        assert "[Name]" in text and "[Pic]" in text
    for prefix in ("1", "2") if recap else ("W1", "W2"):
        assert prefix + ".2" not in result.passages
        p = result.passages[prefix + ".5"]
        assert md.encode()[p.start : p.end] == b"End"


@pytest.mark.parametrize("recap", [False, True])
def test_reader_hides_import_metadata_and_page_routes_without_shifting_source(recap):
    md = (
        "---\r\nsource_class: private-sentinel\rcampaign_id: host-sentinel\n---\n"
        "<!-- file-sentinel.pdf\npage-sentinel -->\n"
        "Ø [Inn](/build?world=secret&documentId=id-sentinel) and "
        "[Earlier visit](https://buddy.dungeonmind.net/api/live/turns/uuid-sentinel)\n"
        "![Castle](images/file-sentinel.jpg)\n\n"
        "[id-sentinel]:\n  /api/private-sentinel\n[id-sentinel]: /build?documentId=duplicate-sentinel\n"
        "He left [home][id-sentinel].\n\n"
        "> [Harbor](\n> dmb-node:quote-sentinel)\n"
        "> ![Ship][id-sentinel]\n\n"
        "At ![the [Inn](dmb-node:nested-sentinel)](dmb-media:sentinel) "
        "<dmb-node:automatic-sentinel> <https://buddy.dungeonmind.net/api/private-sentinel>\n"
    )
    requests = []

    def send(req):
        requests.append(json.dumps(req))
        if not recap:
            return response({"brief": "Review", "assertions": []})
        return response({"needs": []} if len(requests) == 1 else {"records": [], "decisions": []})

    result = reader.read(page(2, md, recap), [page(1, md, recap)], respond=send)
    for request in requests:
        assert "sentinel" not in request
        assert all(label in request for label in ("[Inn]", "[Earlier visit]", "[Castle]", "[home]", "[Harbor]", "[Ship]"))
    for prefix in ("1", "2") if recap else ("W1", "W2"):
        assert {k.split(".")[1] for k in result.passages if k.startswith(prefix + ".")} == {"7", "8", "13", "15", "16", "17", "19"}
        passage = result.passages[prefix + ".7"]
        assert md.encode()[passage.start:passage.end] == md.splitlines()[6].encode()


def test_thematic_break_is_not_an_import_header_and_unclosed_metadata_stops_dispatch():
    assert reader._lines(page(1, "---\nAda: The old bridge.\n---"))["1.2"].text == "Ada: The old bridge."
    with pytest.raises(ValueError, match="Unclosed source metadata"):
        reader.read(page(1, "---\nsource_class: hidden"), [], respond=lambda _: pytest.fail("sent"))


def test_reference_window_compacts_aliases_and_replays_only_selected_pages():
    inputs = [
        page(1, "Retained", False),
        page(2, "Ø" * 17000, False),
        page(3, "Newest", False),
    ]
    target = page(4, recap=False)
    active, selected = reader.reference_window(target, inputs)
    assert [p.document for p in selected] == [inputs[0].document, inputs[2].document]
    assert active.ordinal == 3
    assert reader.reference_window(target, selected) == (active, selected)
    history = reader._history(active, selected)
    assert list(history) == ["W1.1", "W2.1"]
    assert len(reader._section(history).encode()) <= reader.REFERENCE_HISTORY_BYTES
    with pytest.raises(ValueError, match="Foreign"):
        reader.reference_window(target, [replace(inputs[0], campaign="other")])
