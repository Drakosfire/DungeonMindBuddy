"""Check the actual route selector and exact saved revision without providers."""

from hashlib import sha256
import json
from uuid import uuid4

import httpx
import pytest

from evals.think_with_me.citations import retain_related_pages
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
