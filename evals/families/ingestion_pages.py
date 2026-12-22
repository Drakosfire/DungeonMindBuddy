"""B08 scoped page preparation. No worker start, provider client or executable entry."""

from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4

from .inventory import require

WORLD = "test-mirathorn"
ORDER = ("world_markdown", "campaign_markdown")
MANIFEST = "dd66f0db8b132c87edc1a5eea646032216bcc32a703ba9b10d404e4a34f3f0bd"


def inputs():
    root = Path.cwd()
    raw = (root / "evals/llm_ingestion_slice/slice_manifest.json").read_bytes()
    require(sha256(raw).hexdigest() == MANIFEST, "B08 manifest drift")
    meta = json.loads(raw)
    require(set(meta["sources"]) == set(ORDER), "B08 sources")
    rows = []
    for key in ORDER:
        ref = meta["sources"][key]
        path = root / ref["path"]
        raw = path.read_bytes()
        require(sha256(raw).hexdigest() == ref["sha256"], "B08 source drift")
        rows.append(
            dict(
                key=key,
                title=path.stem,
                campaign=meta["campaign_id"] if key == ORDER[1] else None,
                digest=ref["sha256"],
                text=raw.decode("utf-8"),
            )
        )
    return rows


def verify(row, document, revision, packet):
    require(
        row["key"] in ORDER
        and (row["campaign"] is None) == (row["key"] == ORDER[0])
        and packet["document"] == document
        and packet["revision"] == revision
        and packet["title"] == row["title"]
        and packet["campaign"] == row["campaign"]
        and packet["world"] == WORLD
        and packet["class"] == "lore"
        and packet["enrolled"] is True
        and packet["text"] == row["text"]
        and packet["digest"]
        == row["digest"]
        == sha256(packet["text"].encode()).hexdigest(),
        "B08 saved source mismatch",
    )


def reopen(root, document):
    from apps.live_control_server.services.workspace_document_registry import (
        get_committed_page_snapshot,
    )

    snap = get_committed_page_snapshot(root, document)
    r = snap.record
    return {
        "world": r.world_id,
        "document": r.document_id,
        "revision": snap.loaded_revision,
        "campaign": r.campaign_id,
        "class": r.document_class,
        "enrolled": r.require_processing_intent,
        "title": r.title,
        "digest": snap.committed_content_sha256,
        "text": snap.committed_markdown,
    }


def _import(root, row):
    from application_state.content import pages
    from application_state.ingest.document_work import current_markdown_reader_input
    from apps.live_control_server.services import tiptap_markdown_write as writer
    from apps.live_control_server.services.document_readiness import (
        request_processing,
        processing_profile,
    )
    from apps.live_control_server.services.managed_world_graph_projection import (
        resolve_managed_world_binding,
    )
    from apps.live_control_server.services.recap_ingest_context import (
        recap_binding_token,
    )

    page = pages.create_page(
        world_id=WORLD,
        title=row["title"],
        campaign_id=row["campaign"],
        metadata=pages.PageMetadata(document_class="lore"),
        require_processing_intent=True,
    ).page
    doc = str(page.work_object_id)
    spec = dict(
        document_id=doc,
        expected_revision=page.object_revision,
        write_mode="source_import",
        markdown=row["text"],
    )
    prep = writer.prepare_tiptap_markdown_write(
        root=root, request=writer.TiptapMarkdownWritePrepareRequest(**spec)
    )
    require(
        prep.writer_ok
        and prep.writer_confirm_token
        and prep.document_id == doc
        and prep.registry_revision == page.object_revision
        and prep.existing_size_bytes is None,
        "B08 prepare",
    )
    commit = writer.commit_tiptap_markdown_write(
        root=root,
        request=writer.TiptapMarkdownWriteCommitRequest(
            **spec, writer_confirm_token=prep.writer_confirm_token
        ),
    )
    rev = page.object_revision + 1
    require(
        commit.writer_ok
        and commit.document_id == doc
        and commit.committed_revision == rev
        and commit.normalized_content_sha256 == row["digest"]
        and commit.bytes_written == len(row["text"].encode()),
        "B08 commit",
    )
    snapshot = reopen(root, doc)
    verify(row, doc, rev, snapshot)
    binding = recap_binding_token(resolve_managed_world_binding(WORLD))
    request = uuid4()
    work = request_processing(
        world_id=WORLD,
        document_id=doc,
        expected_revision=rev,
        expected_content_sha256=row["digest"],
        kind="worldbuilding",
        campaign_id=row["campaign"],
        request_id=request,
        binding_token=binding,
    )
    current, saved, operation = current_markdown_reader_input(
        WORLD, page.work_object_id, pending=work
    )
    require(
        current == work
        and not work.completed
        and not work.is_recap
        and work.campaign_id == row["campaign"]
        and work.world_id == WORLD
        and str(work.source_id) == doc
        and work.content_sha256 == row["digest"]
        and saved.revision.work_revision_id == work.revision_id
        and saved.revision.markdown == row["text"]
        and operation["state"] == "queued"
        and operation["binding"] == binding
        and operation["page_revision"] == rev
        and operation["profile"] == processing_profile(False)
        and operation["attempt_id"] is None,
        "B08 queued identity",
    )
    return work, dict(
        source=snapshot,
        key=row["key"],
        revision_id=str(work.revision_id),
        request_id=str(request),
        operation_id=str(operation["operation_id"]),
        work_id=work.work_id,
        source_mode="source_import",
        markdown_import=work.markdown_import,
        authored_markdown=work.authored_markdown,
        profile=operation["profile"],
        binding=binding,
    )


def stage(root, app, core, rows):
    from evals.think_with_me.fixture import _database
    from evals.buddy_benchmark.cohort_capture import CORE_DSN
    from application_state.world_catalog.service import create_world, list_worlds
    from apps.live_control_server.services.world_graph_binding import (
        initialize_empty_world_graph,
    )

    rows = tuple(rows)
    _database(app)
    _database(core, CORE_DSN)
    require(
        tuple(row["key"] for row in rows) == ORDER and not list_worlds(),
        "B08 requires a fresh World",
    )
    world = create_world(name="[TEST] Mirathorn").record.world_id
    require(world == WORLD, "B08 wrong World")
    initialize_empty_world_graph(
        world, authorize_world=lambda w: require(w == WORLD, "B08 foreign publication")
    )
    jobs = [_import(root, row) for row in rows]
    for key in ("work_id", "request_id", "operation_id", "revision_id"):
        require(
            len({record[key] for _, record in jobs}) == len(rows), "B08 repeated " + key
        )
    require(len({work.source_id for work, _ in jobs}) == len(rows), "B08 repeated page")
    return jobs
