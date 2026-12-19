"""Read-only proof for citations to saved pages in a completed Adventure turn."""

import json
from hashlib import sha256
from uuid import UUID

import httpx

from evals.buddy_benchmark.artifacts import immutable_save
from .fixture import SOURCES


def _excerpts(record, claim):
    page = claim["page"]
    title = page["title"]
    source = SOURCES[title].encode("utf-8")
    pin = record["sources"][title]
    if not (
        page["world_id"] == record["world"]
        and page["document_id"] == pin["document_id"]
        and type(page["registry_revision"]) is int
        and page["registry_revision"] == pin["revision"]
        and page["content_sha256"] == pin["sha256"] == sha256(source).hexdigest()
    ):
        raise ValueError("Different source revision")
    excerpts = []
    for passage in claim["passages"]:
        if set(passage) != {"start_byte", "end_byte", "content_sha256"}:
            raise ValueError("Unexpected passage fields")
        start, end = passage["start_byte"], passage["end_byte"]
        if not (type(start) is type(end) is int and 0 <= start < end <= len(source)):
            raise ValueError("Invalid passage range")
        data = source[start:end]
        if sha256(data).hexdigest() != passage["content_sha256"]:
            raise ValueError("Different passage")
        excerpts.append(data.decode("utf-8"))
    if not excerpts:
        raise ValueError("No cited passage")
    return excerpts


def _read(client, route, record, turn_id, index, claim):
    result = dict(segment_index=index, status="invalid_binding")
    try:
        read_id = str(UUID(str(claim["read_id"])))
        if read_id != claim["read_id"] or str(UUID(str(turn_id))) != turn_id:
            return result
        expected = _excerpts(record, claim)
    except (KeyError, ValueError, TypeError):
        return result
    page = claim["page"]
    result.update(read_id=read_id, page=page)
    try:
        response = client.get(
            f"{route}/turns/{turn_id}/related-pages/{read_id}",
            params={"segment_index": index},
        )
    except httpx.RequestError as error:
        return dict(result, status="unavailable", error=type(error).__name__)
    result["http_status"] = response.status_code
    if response.status_code != 200:
        return dict(result, status="unavailable")
    try:
        body = response.json()
    except ValueError:
        return dict(result, status="invalid_response")
    result["body"] = body
    if not isinstance(body, dict) or not (
        set(body)
        == {
            "schema",
            "world_id",
            "turn_id",
            "read_id",
            "segment_index",
            "title",
            "passages",
            "excerpts",
        }
        and body.get("schema") == "dmb_agent_related_page_passage_read_v1"
        and body.get("world_id") == record["world"]
        and body.get("turn_id") == turn_id
        and body.get("read_id") == read_id
        and type(body.get("segment_index")) is int
        and body["segment_index"] == index
        and body.get("title")
        == f"{page['title']} · saved revision {page['registry_revision']}"
        and json.dumps(body.get("passages"), sort_keys=True)
        == json.dumps(claim["passages"], sort_keys=True)
        and body.get("excerpts") == expected
    ):
        return dict(result, status="invalid_response")
    return dict(result, status="verified")


def retain_related_pages(client, directory, route, record, turn):
    completion = (turn.get("plan_context") or {}).get("completion") or {}
    claims = [
        _read(client, route, record, turn["turn_id"], index, segment)
        for index, segment in enumerate(completion.get("answer_segments") or [])
        if segment.get("kind") == "related_page_claim"
    ]
    if claims:
        immutable_save(
            directory,
            "related-citation-reopen",
            dict(turn_id=turn["turn_id"], citations=claims),
        )
