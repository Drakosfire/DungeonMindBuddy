"""Scan withdrawn support for an explicitly enabled World. Never retry unknown inference."""

import logging
import os
from uuid import UUID

from application_state.content import pages
from application_state.ingest import (
    document_work,
    processing_operation,
    role_publication,
)
from application_state.unit_of_work import checked_unit_of_work

from . import automatic_record_identity, corpus_worker as worker
from . import corpus_repair_publication as repair
from . import hosted_native_graph_access as access, recap_ingest_context as recap
from .managed_world_graph_projection import resolve_managed_world_binding

_LOG = logging.getLogger(__name__)


def _window(work, binding):
    world = work.world_id
    worker.document._allowed(binding)
    with pages.page_read_snapshot() as conn:
        current = document_work._reader_work(conn, world, work.source_id)
        op = processing_operation.get_operation(work.work_id, conn)
        if (
            current != work
            or not work.completed
            or not op
            or not op["subject"]
            or op["state"] != "finished"
            or op["profile"] != worker.PROFILE
            or str(op["operation_id"]) != op["run_id"]
        ):
            raise ValueError("Not an original completed corpus publication")
        access._owned_world(op["subject"], world)
        run = str(op["operation_id"])
        version = binding["binding_version"]
        key = worker.digest([worker.PROFILE, run, version, "expected"])
        expected = conn.execute(
            """
            SELECT receipt FROM ingest.document_publication_assessment
            WHERE work_id=%s AND request_sha256=%s
        """,
            (work.work_id, key),
        ).fetchone()
        if not expected or expected[0].get("reviews") != worker.editorial.digest({}):
            raise ValueError("Editorial review requires manual reconciliation")
        target = (
            recap.resolve_verified_recap_campaign(
                managed_world_id=world, campaign_id=work.campaign_id
            )
            if work.is_recap
            else resolve_managed_world_binding(world)
        )
        if (
            op["binding"] != recap.recap_binding_token(target)
            or target.binding_version != binding["binding_version"]
            or target.native_world_id != binding["native_world_id"]
        ):
            raise ValueError("Repair binding changed")
        saved = pages.saved_page_in_transaction(conn, work.source_id, world_id=world)
        if (
            not saved
            or saved.page.object_revision != op["page_revision"]
            or saved.revision.content_sha256 != work.content_sha256
        ):
            raise ValueError("Repair target changed")
        active, earlier, owners = worker._inputs(work, saved, op, snapshot=conn)
        return active, earlier, owners, op["subject"]


def _refresh(work, window, retired, authorize):
    active, earlier, owners, subject = window
    manifest = worker.source_manifest(active, earlier, owners)
    sequence = 0

    def ask(request):
        nonlocal sequence
        sequence += 1
        authorize(active.world)
        start = worker.digest(
            [
                "corpus-repair-read-v1",
                worker.PROFILE,
                subject,
                work.work_id,
                manifest,
                sorted(retired),
                sequence,
            ]
        )
        reply = worker.digest([start, "reply"])
        journal = worker.journal
        stored = journal.read_publication_assessment(work.work_id, reply)
        if stored is not None:
            if stored["request"] != request:
                raise ValueError("Changed repair request")
            return stored["response"]
        if journal.read_publication_assessment(work.work_id, start) is not None:
            raise ValueError("Unresolved repair dispatch")
        journal.save_publication_assessment(
            work.work_id, start, {"repair_request": worker.digest(request)}
        )
        answer = worker.respond(request)
        journal.save_publication_assessment(
            work.work_id, reply, {"request": request, "response": answer}
        )
        return answer

    return worker.reader.read(active, earlier, respond=ask)


def _process(root, work, binding, retired):
    window = _window(work, binding)
    active, earlier, owners, _ = window
    space = binding["native_world_id"]

    def authorize(world, space_id=None):
        if (
            world != active.world
            or space_id not in (None, space)
            or _window(work, binding) != window
        ):
            raise ValueError("Repair inputs changed")

    with pages.page_read_snapshot() as conn:
        prior, receipts = repair.prior_snapshot(
            conn, binding, work.work_id, active, earlier, owners, retired
        )
    repo = worker.native.repository()

    def check_native():
        view = automatic_record_identity.select(repo, binding, active.campaign)
        for row in receipts:
            _, facts, _ = view._subject(row.durable_object_id)
            live = any(f.predicate == "dnd5e:summary" for f in facts)
            if live and any(
                f.predicate == "dnd5e:associated_with"
                and getattr(f.value, "entity_id", None) in retired
                for f in facts
            ):
                raise ValueError("Native relationship still points at a retired claim")
            if live == (row.durable_object_id in retired):
                raise ValueError("Native state differs from repair receipts")
        view.check()

    check_native()
    # One publication can acquire additional gaps during a lost response.
    # Anchor to all prior IDs so a larger retirement set cannot bypass recovery.
    key = worker.digest(
        [
            "repair-generation-v1",
            space,
            binding["binding_version"],
            sorted(r.durable_object_id for r in receipts),
        ]
    )
    inputs = worker.digest(
        [worker.source_manifest(active, earlier, owners), sorted(retired)]
    )
    pending = worker.journal.read_publication_assessment(work.work_id, key)
    if pending is not None and pending.get("repair_inputs") != inputs:
        raise ValueError("Earlier repair requires reconciliation")
    refreshed = _refresh(work, window, retired, authorize)
    authorize(active.world)
    with pages.page_read_snapshot() as conn:
        plan = repair.plan_from_snapshot(
            conn, binding, work.work_id, refreshed, owners, retired
        )
    check_native()
    identity = repair.publication_identity(
        binding, work.work_id, plan, refreshed, owners, retired
    )
    marker = {"repair_inputs": inputs, "publication_identity": identity}
    if pending is None:
        worker.journal.save_publication_assessment(work.work_id, key, marker)
    elif pending != marker:
        raise ValueError("Repair publication identity changed")
    identity, key, _ = repair.publish_batches(
        root, repo, binding, work.work_id, plan, refreshed, owners, authorize, retired
    )
    authorize(active.world)
    with checked_unit_of_work() as conn:
        role_publication.finish_repair(
            conn,
            world=active.world,
            native_world=space,
            version=binding["binding_version"],
            document=active.document,
            work_id=work.work_id,
            identity=identity,
            seal_key=key,
        )


def scan(root):
    world = os.environ.get("DMB_CORPUS_REPAIR_WORLD")
    if not world or os.environ.get("DMB_CORPUS_READER") != "v1.1":
        return 0
    binding = worker.native.binding(world)
    with pages.page_read_snapshot() as conn:
        with conn.cursor() as cur:
            snapshot = role_publication._snapshot(
                cur, world, binding["native_world_id"], binding["binding_version"]
            )
            gaps = role_publication._gaps(world, *snapshot)
    pending = {}
    for gap in gaps:
        pending.setdefault(gap.document, set()).add(gap.claim)
    completed = 0
    for doc, retired in sorted(pending.items()):
        try:
            work = document_work.current_markdown_reader_work(world, UUID(doc))
            if not work or not work.completed:
                continue
            with document_work.claim_markdown_import_work(work) as claimed:
                if claimed:
                    _process(root, work, binding, retired)
                    completed += 1
        except Exception as exc:
            _LOG.warning("Corpus repair deferred (%s)", type(exc).__name__)
    return completed
