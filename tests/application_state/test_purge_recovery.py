"""Real APP journal, native guard and WorldKeeper with a receipt-only transport."""

from contextlib import nullcontext
from dataclasses import asdict
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4

import psycopg
import pytest
from dungeonmind.domain.canonical import canonical_sha256
from psycopg.types.json import Jsonb
from worldkeeper import (
    GraphObjectPurgeTarget, NativePdfSourceRevisionPurgeTarget, OwnerScopedPurgeCoordinator,
    PurgeAuthorityIntegrityFailure, PurgeOutcomeUnknown, PurgePreviewRequest, WorldPurgeTarget,
)
from worldkeeper.integrations.dungeonmind import DungeonMindPurgeAuthority

from application_state.errors import ApplicationStateIntegrityError, ApplicationStateNotFoundError
from apps.live_control_server.integrations.dungeonmind.purge_recovery import recover_purge


def _fixture(dsn, kind="entity", *, wrong_consent=False):
    operation = uuid4()
    target = {"world": "space", "pdf_revision": "pdf", "entity": "ent:a", "assertion": "edge:b"}[kind]
    request = dict(operation_id=str(operation), owner_subject="owner", managed_world_id="world",
                   space_id="space", binding_version=1, catalog_revision=3, inventory_sha256="a"*64,
                   expected_revision_id="parent", target_kind=kind, target_id=target)
    zeros = dict(entities=0, assertions=0, aliases=0, evidence=0, revisions=0, native_sources=0,
                 pdf_sources=0, pdf_bytes=0, affected_rows=0, receipts=0, publications=0)
    counts = dict(zeros, affected_rows=1)
    if kind == "pdf_revision":
        request["content_sha256"] = "b"*64
        counts.update(pdf_sources=1, pdf_bytes=12)
        selected = NativePdfSourceRevisionPurgeTarget("space", target)
    else:
        counts.update(revisions=1, entities=int(kind != "assertion"), assertions=int(kind == "assertion"))
        selected = WorldPurgeTarget("space") if kind == "world" else GraphObjectPurgeTarget("space", target)
    native = dict(schema_version="dm_deletion_preview_v1", request=request, counts=counts,
                  protected_shared=zeros, state_sha256="c"*64)
    native["preview_sha256"] = canonical_sha256(native)
    adapter = DungeonMindPurgeAuthority(
        authority=SimpleNamespace(preview=lambda **kw: native), actor_subject="owner", request=request,
    )
    preview = OwnerScopedPurgeCoordinator(adapter).preview_purge(PurgePreviewRequest("owner", selected))
    consent = dict(confirmed_by="owner", confirmation="wrong" if wrong_consent else preview.confirmation)
    digest = canonical_sha256(request)
    with psycopg.connect(dsn) as conn:
        conn.execute("""INSERT INTO workspace.purge_operation
            (operation_id,owner_subject,world_id,space_id,request,native_preview,owner_preview,
             confirmation,request_sha256,preview_sha256,purge_id)
            VALUES (%s,'owner','world','space',%s,%s,%s,%s,%s,%s,%s)""",
            (operation, Jsonb(request), Jsonb(native), Jsonb(asdict(preview)), Jsonb(consent),
             digest, preview.authority_version, preview.purge_id))
    receipt = dict(schema_version="dm_deletion_receipt_v1", request_sha256=digest,
                   preview_sha256=preview.authority_version, counts=counts, protected_shared=zeros,
                   purge_id=preview.purge_id,
                   result_revision_id={"world": None, "pdf_revision": "parent"}.get(kind, "child"))
    return operation, request, receipt


class Native:
    def __init__(self, request, receipt):
        self.request = request
        self.receipt = receipt

    def transaction(self):
        return nullcontext(self)

    def execute(self, sql, args):
        assert sql.strip().startswith("SELECT") and "knowledge_deletion_receipts" in sql
        assert args[0] == self.request["operation_id"]
        return self

    def fetchone(self):
        if self.receipt is None:
            return None
        keys = dict(space_key=sha256(b"space").hexdigest(), target_kind=self.request["target_kind"],
                    target_key=sha256(self.request["target_id"].encode()).hexdigest(),
                    allocation_key=None, artifact_key=None)
        record = dict(keys, receipt=self.receipt)
        return dict(keys, operation_id=self.request["operation_id"], purge_id=self.receipt["purge_id"],
                    receipt=record, fingerprint=canonical_sha256(record))


@pytest.mark.parametrize("kind", ["world", "entity", "assertion", "pdf_revision"])
def test_recover_after_disconnect_without_catalog_or_redispatch(application_state_dsn, kind):
    operation, request, receipt = _fixture(application_state_dsn, kind)
    with pytest.raises(ApplicationStateNotFoundError):
        recover_purge(None, actor_subject="other", operation_id=operation)
    with pytest.raises(PurgeOutcomeUnknown):
        recover_purge(Native(request, None), actor_subject="owner", operation_id=operation)
    for _ in range(2):
        result = recover_purge(Native(request, receipt), actor_subject="owner", operation_id=operation)
        assert result.recovered and result.purge_id == receipt["purge_id"]
    if kind == "entity":
        with pytest.raises(PurgeAuthorityIntegrityFailure):
            recover_purge(Native(request, dict(receipt, result_revision_id="different")),
                          actor_subject="owner", operation_id=operation)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT receipt, cleaned_at FROM workspace.purge_operation").fetchone() == (receipt, None)


def test_wrong_consent_never_reads_native(application_state_dsn):
    operation, _, _ = _fixture(application_state_dsn, wrong_consent=True)
    with pytest.raises(ApplicationStateIntegrityError):
        recover_purge(None, actor_subject="owner", operation_id=operation)


def test_corrupt_stored_count_cannot_compare_equal_to_integer(application_state_dsn):
    operation, request, receipt = _fixture(application_state_dsn)
    corrupt = dict(receipt, counts=dict(receipt["counts"], entities=True))
    assert corrupt == receipt  # Python equality alone equates True and 1.
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=%s",
                     (canonical_sha256(receipt),))
        conn.execute("UPDATE workspace.purge_operation SET receipt=%s", (Jsonb(corrupt),))
    with pytest.raises(ApplicationStateIntegrityError):
        recover_purge(Native(request, receipt), actor_subject="owner", operation_id=operation)


def test_acknowledgement_only_rejects_different_child_then_recovers(application_state_dsn):
    from application_state.world_catalog.purge_journal import pin_receipt_sha256

    operation, request, receipt = _fixture(application_state_dsn)
    pin_receipt_sha256(receipt["purge_id"], canonical_sha256(receipt),
                       actor_subject="owner", operation_id=operation)
    with pytest.raises(PurgeAuthorityIntegrityFailure):
        recover_purge(Native(request, dict(receipt, result_revision_id="different")),
                      actor_subject="owner", operation_id=operation)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT receipt, cleaned_at FROM workspace.purge_operation").fetchone() == (None, None)
    result = recover_purge(Native(request, receipt), actor_subject="owner", operation_id=operation)
    assert result.recovered and result.authority_version_after == "child"
