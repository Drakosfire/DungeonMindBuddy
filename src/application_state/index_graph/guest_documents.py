"""Seed released source pages into one isolated guest World."""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from uuid import uuid4

from application_state.content import pages
from application_state.content import repository as content_repo
from application_state.content import service as content
from application_state.content.types import WorkObject
from application_state.index_graph.sizzek_guest_plan import (
    SIZZEK_PLAN_MARKDOWN,
    SIZZEK_SOURCE_SHA256,
    SIZZEK_SOURCE_TITLE,
)
from application_state.errors import ApplicationStateUnavailableError

_MARKER = 'guest_document_seed'
_MAX_BUNDLE_BYTES = 16 * 1024 * 1024
_MAX_PAGES = 32
_MAX_REVISIONS = 256


def _read_bundle(path: str, digest: str) -> dict:
    if not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise ValueError('invalid bundle digest')
    with Path(path).open('rb') as bundle_file:
        raw = bundle_file.read(_MAX_BUNDLE_BYTES + 1)
    if not raw or len(raw) > _MAX_BUNDLE_BYTES:
        raise ValueError('invalid bundle size')
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('bundle digest mismatch')
    bundle = json.loads(raw)
    if not isinstance(bundle, dict) or bundle.get('version') != 1:
        raise ValueError('invalid bundle')
    return bundle


def _matches_snapshot(bundle: dict, snapshot: dict) -> bool:
    return (
        bundle.get('graph_space') == snapshot['space_id']
        and bundle.get('graph_revision') == snapshot['revision_id']
    )


def _seed_released_plan(conn, *, world_id: str, documents: list[dict]) -> str | None:
    if os.environ.get("DMB_HOSTED_GUEST_PLAN_ENABLED") != "1":
        return None
    if not any(
        doc["title"] == SIZZEK_SOURCE_TITLE
        and hashlib.sha256(doc["markdown"].encode("utf-8")).hexdigest() == SIZZEK_SOURCE_SHA256
        for doc in documents
    ):
        return None

    plan_id = uuid4()
    now = content_repo.now_utc()
    content_repo.insert_work_object(conn, WorkObject(
        work_object_id=plan_id,
        kind="plan",
        title=SIZZEK_SOURCE_TITLE,
        world_id=world_id,
        campaign_id=None,
        target_session=None,
        target_relpath=f"out/workspace/plan/{plan_id}.md",
        status="active",
        current_revision_id=None,
        object_revision=1,
        created_at=now,
        updated_at=now,
    ))
    content._commit_in_connection(
        conn, str(plan_id), SIZZEK_PLAN_MARKDOWN,
        kind="plan", expected_world_id=world_id, expected_revision=1,
    )
    return str(plan_id)


def seed_guest_documents(conn, *, session_id: str, world_id: str) -> None:
    """Seed once, atomically with the caller's locked guest World binding.

    The bundle is an operator-selected immutable release artifact. Its source
    graph binding must equal the session's persisted snapshot, not the current
    process environment, because a session can outlive a release change.
    """
    path = os.environ.get('DMB_GUEST_DOCUMENT_BUNDLE', '').strip()
    if not path:
        return
    seeded = conn.execute(
        'SELECT value FROM application_state.index_graph_bindings WHERE session_id = %s::uuid AND key = %s',
        (session_id, _MARKER),
    ).fetchone()
    if seeded is not None:
        return
    snapshot = conn.execute(
        "SELECT value FROM application_state.index_graph_bindings WHERE session_id = %s::uuid AND key = 'source_snapshot'",
        (session_id,),
    ).fetchone()
    try:
        saved = json.loads(snapshot[0]) if snapshot else None
        if (not isinstance(saved, dict)
                or not isinstance(saved.get('space_id'), str) or not saved['space_id']
                or not isinstance(saved.get('revision_id'), str) or not saved['revision_id']):
            raise ValueError('invalid guest graph snapshot')
        expected_digest = os.environ.get('DMB_GUEST_DOCUMENT_BUNDLE_SHA256', '').strip()
        bundle = _read_bundle(path, expected_digest)
        if not _matches_snapshot(bundle, saved):
            prior_path = os.environ.get('DMB_GUEST_PRIOR_DOCUMENT_BUNDLE', '').strip()
            expected_digest = os.environ.get('DMB_GUEST_PRIOR_DOCUMENT_BUNDLE_SHA256', '').strip()
            if not prior_path:
                raise ValueError('bundle does not match guest graph')
            bundle = _read_bundle(prior_path, expected_digest)
            if not _matches_snapshot(bundle, saved):
                raise ValueError('bundle does not match guest graph')
        documents = bundle.get('documents')
        if not isinstance(documents, list) or not 1 <= len(documents) <= _MAX_PAGES:
            raise ValueError('invalid document count')
        for doc in documents:
            if (not isinstance(doc, dict) or set(doc) != {'title', 'markdown'}
                    or not isinstance(doc['title'], str) or not doc['title'].strip()
                    or not isinstance(doc['markdown'], str)):
                raise ValueError('invalid document')
    except (OSError, UnicodeError, ValueError, TypeError, json.JSONDecodeError) as exc:
        raise ApplicationStateUnavailableError('Guest source documents are unavailable') from exc

    existing_count = conn.execute(
        "SELECT count(*) FROM content.work_object WHERE world_id = %s AND kind = 'worldbuilding_source'",
        (world_id,),
    ).fetchone()[0]
    if existing_count + len(documents) > _MAX_PAGES:
        raise ApplicationStateUnavailableError('Guest source documents exceed the World capacity')
    revisions, saved_bytes = conn.execute(
        "SELECT count(*), coalesce(sum(octet_length(r.markdown)), 0) "
        "FROM content.work_revision r JOIN content.work_object o ON o.work_object_id = r.work_object_id "
        "WHERE o.world_id = %s AND o.kind = 'worldbuilding_source'", (world_id,),
    ).fetchone()
    added_bytes = sum(len(doc['markdown'].encode('utf-8')) for doc in documents)
    if revisions + len(documents) > _MAX_REVISIONS or saved_bytes + added_bytes > _MAX_BUNDLE_BYTES:
        raise ApplicationStateUnavailableError('Guest source documents exceed the World capacity')
    entries = []
    for ordinal, doc in enumerate(documents):
        ident = uuid4()
        pages._insert_page(conn, ident, world_id, doc['title'], world_id, pages.PageMetadata())
        content._commit_in_connection(conn, str(ident), doc['markdown'],
                                      kind='worldbuilding_source', expected_revision=1)
        entries.append({'ordinal': ordinal, 'document_id': str(ident)})
    receipt_fields = {'version': 1, 'bundle_sha256': expected_digest, 'entries': entries}
    prepared_plan_id = _seed_released_plan(conn, world_id=world_id, documents=documents)
    if prepared_plan_id is not None:
        receipt_fields['prepared_plan_id'] = prepared_plan_id
    receipt = json.dumps(receipt_fields, sort_keys=True, separators=(',', ':'))
    conn.execute(
        'INSERT INTO application_state.index_graph_bindings(session_id, key, value) VALUES (%s::uuid, %s, %s)',
        (session_id, _MARKER, receipt),
    )
