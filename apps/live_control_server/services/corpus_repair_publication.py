"""Recover one authorized repair from immutable packets, without re-extracting."""

from dataclasses import asdict
import re

from fastapi.encoders import jsonable_encoder

from application_state.ingest import document_publication as journal, role_publication
from worldkeeper.application.contracts import CommittedObjectResult
from ..integrations.worldkeeper.corpus_repair import from_comparisons
from ..integrations.worldkeeper.registry_standing_consumer import digest
from . import automatic_record_document as document
from . import corpus_claim_writer
from .automatic_markdown_commit import PRODUCER
from .corpus_worker import batch_fence, MAX_NATIVE_TEXT_SPANS, PROFILE


def _require_complete(cur, work_id, version, space):
    cur.execute(
        """
        SELECT operation_id::text FROM ingest.processing_operation
        WHERE work_id=%s AND state='finished' AND profile=%s
    """,
        (work_id, PROFILE),
    )
    row = cur.fetchone()
    if not row:
        raise ValueError("Missing completed corpus operation")
    run = row[0]
    cur.execute(
        """
        SELECT receipt FROM ingest.document_publication_assessment
        WHERE work_id=%s AND request_sha256=%s
    """,
        (work_id, digest([PROFILE, run, version, "expected"])),
    )
    row = cur.fetchone()
    if not row or row[0].get("layout") not in ("topology-v1", "topology-v2"):
        raise ValueError("Missing topology publication plan")
    layout = row[0]["layout"]
    expected = row[0]["keys"]
    cur.execute(
        """
        SELECT candidate_id FROM ingest.document_publication_candidate
        WHERE work_id=%s AND binding_version=%s AND kind='source_observation'
          AND run_id=%s AND state='published'
          AND payload->'binding'->>'native_world_id'=%s
          AND payload->'assessment' ? 'corpus_roles_v1'
    """,
        (work_id, version, run, space),
    )
    if not expected or sorted(expected) != sorted(key for (key,) in cur):
        raise ValueError("Incomplete prior publication")
    if layout == "topology-v2":
        return {}
    cur.execute(
        """
        SELECT receipt FROM ingest.document_publication_assessment
        WHERE work_id=%s AND request_sha256=%s
    """,
        (work_id, legacy_key(work_id, run, version, space)),
    )
    saved = cur.fetchone()
    if not saved or saved[0].get("scope") != [work_id, run, version, space]:
        raise ValueError("Missing verified legacy comparisons")
    return saved[0]["legacy_comparisons_v1"]


def legacy_key(work_id, run, version, space):
    return digest(["legacy-comparisons-v1", PROFILE, work_id, run, version, space])


def _supplement(claim, locator, durable, legacy, retired):
    if "comparison_v1" in claim:
        return claim
    saved = legacy.get(locator)
    if (
        not saved
        or saved["object"] != durable
        or saved["fingerprint"] != claim["fingerprint"]
    ):
        raise ValueError("Mismatched legacy comparison")
    # Legacy edges cited only the source. A live source can retain an
    # obsolete edge when its target is withdrawn independently.
    if durable not in retired and set(saved["targets"]).intersection(retired):
        raise ValueError("Legacy proposal requires target withdrawal")
    return dict(claim, comparison_v1=saved["comparison"])


def _comparison_receipt(claim, document):
    value = claim.get("comparison_v1")
    if (
        not isinstance(value, dict)
        or set(value) != {"active", "digest", "earlier"}
        or not isinstance(value["digest"], str)
        or not re.fullmatch("[0-9a-f]{64}", value["digest"])
    ):
        raise ValueError("Invalid comparison digest")
    active, earlier = value["active"], value["earlier"]
    expected = sorted([d, *pin] for d, pin in claim["pins"].items() if d != document)
    if (
        not isinstance(active, list)
        or len(active) != 7
        or active[2:5] != [document, *claim["pins"][document]]
        or not isinstance(earlier, list)
        or any(
            not isinstance(p, list)
            or len(p) != 3
            or not all(isinstance(x, str) for x in p)
            for p in earlier
        )
        or sorted(set(map(tuple, earlier))) != list(map(tuple, expected))
    ):
        raise ValueError("Inconsistent comparison pins")
    return value


def plan_from_snapshot(conn, binding, work_id, refreshed, owners, retired):
    """Caller owns the work and verifies native retirement before publication."""
    from .corpus_scope import scoped_batches

    a = refreshed.active
    space = binding["native_world_id"]
    jobs, holds = scoped_batches(refreshed, owners, MAX_NATIVE_TEXT_SPANS)
    if holds or any(result.active != a for _, result in jobs):
        raise ValueError("Repair requires one complete scope")
    prior, receipts = prior_snapshot(
        conn,
        binding,
        work_id,
        a,
        {p.source for p in refreshed.passages.values()},
        owners,
        retired,
    )
    return from_comparisons(
        prior,
        refreshed,
        space=space,
        receipts=tuple(receipts),
        retired=retired,
        limit=MAX_NATIVE_TEXT_SPANS,
    )


def prior_snapshot(conn, binding, work_id, a, earlier, owners, retired):
    space = binding["native_world_id"]
    version = binding["binding_version"]
    prior = {}
    receipts = []
    from psycopg.rows import tuple_row

    with conn.cursor(row_factory=tuple_row) as cur:
        legacy = _require_complete(cur, work_id, version, space)
        pins, scopes, batches = role_publication._snapshot(
            cur, a.world, space, version, a.document, work_id
        )
        sources = set(earlier) | {a}
        for s in sources:
            pin = pins.get(s.document)
            if (
                not pin
                or pin[:2] != [s.revision, s.digest]
                or s.document not in owners
                or scopes[s.document] != owners[s.document]
            ):
                raise ValueError("Stale refreshed source")
        gaps = role_publication._gaps(a.world, pins, scopes, batches)
        if not retired or {g.claim for g in gaps} != set(retired):
            raise ValueError("Stale repair gaps")
        for _, _, manifest, objects in batches:
            durable = {r["client_op_id"]: r["durable_object_id"] for r in objects}
            for locator, original in manifest["claims"].items():
                claim = _supplement(
                    original, locator, durable[locator], legacy, retired
                )
                local = claim["local"]
                if local in prior or "comparison_v1" not in claim:
                    raise ValueError("Missing or ambiguous comparison receipt")
                prior[local] = _comparison_receipt(claim, a.document)
            receipts.extend(
                CommittedObjectResult(**r)
                for r in objects
                if r["client_op_id"] in manifest["claims"]
            )
    active = [a.world, a.campaign, a.document, a.revision, a.digest, a.ordinal, a.recap]
    if not prior or any(c["active"] != active for c in prior.values()):
        raise ValueError("Repair requires the original scope and ordinal")
    return prior, tuple(receipts)


def _passage_pins(passages):
    # Source digests bind the complete text. Never serialize it per line.
    sources = {}
    lines = {}
    for alias, passage in passages.items():
        s = passage.source
        pin = (s.world, s.campaign, s.revision, s.digest, s.ordinal, s.recap)
        if sources.setdefault(s.document, pin) != pin:
            raise ValueError("Conflicting repair sources")
        lines[alias] = (s.document, passage.start, passage.end, passage.text)
    return sources, lines


def publication_identity(binding, work_id, plan, refreshed, owners, retired):
    return digest(
        [
            "repair-v1",
            sorted(retired),
            work_id,
            binding,
            [jsonable_encoder(plan.retained), [b.key for b in plan.batches]],
            owners,
            asdict(refreshed.active),
            asdict(refreshed.admission),
            _passage_pins(refreshed.passages),
        ]
    )


def publish_batches(
    root, repo, binding, work_id, plan, refreshed, owners, authorize, retired
):
    """Caller verifies the scoped plan and holds exclusive repair ownership.

    Save every packet before dispatch. A retry replays native receipts even
    if the original client lost its response. No partial App snapshot.
    """
    space = binding["native_world_id"]
    authorize(refreshed.active.world, space)
    identity = publication_identity(binding, work_id, plan, refreshed, owners, retired)
    receipts = list(plan.retained)
    additions = []
    admissions = {}
    for index, batch in enumerate(plan.batches):
        authorize(refreshed.active.world, space)
        key = digest([identity, index, batch.key])
        op = "corpus-repair:" + key
        stored = journal.read_publication_assessment(work_id, key)
        fence = None
        if stored is None:
            fence = batch_fence(
                root, binding, refreshed, batch.aliases, owners, admissions, authorize
            )
            parent, packet, manifest = corpus_claim_writer.prepare_with_roles(
                repo,
                fence,
                refreshed,
                batch.key,
                op,
                batch=batch,
                receipts=tuple(receipts),
            )
            stored = dict(
                parent=parent, prepared=packet, manifest=manifest, operation=op
            )
            journal.save_publication_assessment(work_id, key, stored)
        if stored["operation"] != op:
            raise ValueError("Repair operation mismatch")
        args = (repo, binding, stored["parent"], stored["prepared"])
        result = document.commit(*args, None, PRODUCER, op, recover_only=True)
        if result is None:
            if fence is None:
                fence = batch_fence(
                    root,
                    binding,
                    refreshed,
                    batch.aliases,
                    owners,
                    admissions,
                    authorize,
                )
            result = document.commit(*args, fence, PRODUCER, op)
        receipts.extend(result.object_results)
        additions.append((stored["manifest"], jsonable_encoder(result.object_results)))
    authorize(refreshed.active.world, space)
    seal = jsonable_encoder(
        dict(
            identity=identity,
            scope=[
                refreshed.active.world,
                space,
                binding["binding_version"],
                refreshed.active.document,
            ],
            retired=sorted(retired),
            retained={r.client_op_id: r.durable_object_id for r in plan.retained},
            additions=additions,
        )
    )
    key = digest(["repair-complete", identity])
    previous = journal.read_publication_assessment(work_id, key)
    if previous is None:
        journal.save_publication_assessment(work_id, key, {"repair_complete": seal})
    elif previous != {"repair_complete": seal}:
        raise ValueError("Repair receipt mismatch")
    return identity, key, additions
