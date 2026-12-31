"""Recover one authorized repair from immutable packets, without re-extracting."""

from dataclasses import asdict

from fastapi.encoders import jsonable_encoder

from application_state.ingest import document_publication as journal
from ..integrations.worldkeeper.registry_standing_consumer import digest
from . import automatic_record_document as document
from . import corpus_claim_writer
from .automatic_markdown_commit import PRODUCER
from .corpus_worker import batch_fence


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


def publish_batches(
    root, repo, binding, work_id, plan, refreshed, owners, authorize, retired
):
    """Caller verifies the scoped plan and holds exclusive repair ownership.

    Save every packet before dispatch. A retry replays native receipts even
    if the original client lost its response. No partial App snapshot.
    """
    space = binding["native_world_id"]
    authorize(refreshed.active.world, space)
    identity = digest(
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
                    root, binding, refreshed, batch.aliases, owners, admissions, authorize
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
