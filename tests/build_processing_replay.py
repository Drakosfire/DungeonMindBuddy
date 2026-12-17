"""Explicit pytest entry point for the packaged Build latency replay."""

import os, subprocess, socket, time, threading
from pathlib import Path
import pytest, uvicorn
from fastapi import FastAPI
from tests.test_build_ingestion_r0 import (
    world_lane,
    lane,
    TOKEN,
    SPACE_ID,
    SyntheticReader,
    publication,
    context,
    manual,
    runner,
    inventory,
    _declare_campaign,
)
from tests.test_graph_preview_runner import _first_paragraph_span_id
from apps.live_control_server.routes import live, workspace_documents, build_extraction
from apps.live_control_server.services import (
    automatic_recap_reader,
    automatic_markdown_reader,
)
from application_state.content import pages
from application_state.ingest.document_work import pending_document_work
from application_state.ingest.document_publication import read_publication_candidates


@pytest.mark.parametrize("lane", ["automatic_markdown"], indirect=True)
def test_browser(world_lane, monkeypatch):
    import re

    sample = os.environ["SAMPLE"]
    assert re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", sample)
    assert not (Path(os.environ["TMPDIR"]) / (sample + ".json")).exists()
    fixture = world_lane
    root = fixture.tmp_path
    world = fixture.world.world_id
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(root))
    _declare_campaign(fixture, 1, alternate_timeline=True, campaign_id="winter")
    binding = context.resolve_managed_world_binding(world)

    def verify(*, managed_world_id, campaign_id):
        assert (managed_world_id, campaign_id) == (world, "winter")
        return binding

    for m in (context, automatic_recap_reader):
        monkeypatch.setattr(m, "resolve_verified_recap_campaign", verify)
    monkeypatch.setattr(
        context,
        "list_recap_campaigns",
        lambda w: (context.recap_binding_token(binding), ["winter", "other"]),
    )
    for m in (live, workspace_documents, build_extraction):
        monkeypatch.setattr(m, "repo_root", lambda: root)
    if os.getenv("EARLIER") == "1":
        from tests.application_state.test_document_ingest_work_postgres import _save

        prior = pages.create_page(world_id=world, title="Session 29")
        prior, _ = _save(world, prior, "Pippa saw the Bridge before dawn.")
        pages.update_page(
            str(prior.page.work_object_id),
            world_id=world,
            expected_revision=prior.page.object_revision,
            recap_campaign_id="winter",
            recap_session=29,
        )
    provider = SyntheticReader()
    first = provider.run_pass

    def mixed(pass_name, **kwargs):
        time.sleep(float(os.getenv("PASS_SECONDS", "0.1")))
        data = first(pass_name, **kwargs)
        if pass_name == "location_pass":
            for name in ("Bridge", "Market"):
                data["parsed"]["observation_nodes"].append(
                    dict(
                        node_id=name.lower(),
                        label=name,
                        node_type="location",
                        description="Pippa saw the " + name + ".",
                        importance="medium",
                        evidence_refs=[
                            dict(
                                source_span_ref_id=provider.span,
                                anchor_quotes=["Pippa saw the " + name],
                            )
                        ],
                    )
                )
        return data

    provider.run_pass = mixed
    identity = publication._candidate_identity

    def resolve(record, *args, **kwargs):
        if record.label == "Bridge":
            return publication.IdentityDisposition("defer", "ambiguous_identity")
        return identity(record, *args, **kwargs)

    monkeypatch.setattr(publication, "_candidate_identity", resolve)
    original = manual.run_recap_production_extraction

    def dispatch(**kwargs):
        provider.span = _first_paragraph_span_id(
            runner._normalized_from_registered(root, kwargs["source_artifact_id"])
        )
        kwargs["category_client"] = provider
        return original(**kwargs)

    monkeypatch.setattr(manual, "run_recap_production_extraction", dispatch)
    monkeypatch.setattr(
        publication,
        "initialize_empty_world_graph",
        lambda w, *, authorize_world: authorize_world(w),
    )

    def assess(w, m, claims):
        time.sleep(float(os.getenv("GROUND_SECONDS", "0")))
        return [
            "contradicted" if "Market" in str(c["assertion"]) else "entailed"
            for c in claims
        ]

    monkeypatch.setattr(publication, "assess_markdown_claims", assess)
    from apps.live_control_server.routes import document_receipts

    monkeypatch.setattr(publication.native, "read_repository", lambda: fixture.repo)
    from apps.live_control_server.services import document_receipts as receipt_service

    support = receipt_service._current_support

    def slow_support(*args):
        time.sleep(float(os.environ.get("SUPPORT_SECONDS", "0")))
        return support(*args)

    monkeypatch.setattr(receipt_service, "_current_support", slow_support)
    initial = inventory()
    monkeypatch.setenv("DMB_BUILD_AUTOSAVE", "1")
    from fastapi.responses import Response
    import secrets

    key = secrets.token_hex()
    app = FastAPI()

    @app.middleware("http")
    async def local_only(request, call_next):
        if request.headers.get("x-replay") != key:
            return Response(status_code=403)
        return await call_next(request)

    app.include_router(live.router)
    app.include_router(workspace_documents.router)
    app.include_router(build_extraction.router, prefix="/api/live/graph-preview")
    if not any(route.path.endswith("/document-receipts") for route in app.routes):
        app.include_router(document_receipts.router, prefix="/api/live/graph-preview")
    from fastapi.testclient import TestClient

    with TestClient(
        app,
        client=("127.0.0.1", 49999),
        headers={"x-replay": key, "Authorization": "Bearer " + TOKEN},
    ) as create:
        response = create.post(
            "/api/live/workspace-documents",
            json=dict(
                title="Session 31 - Crossing",
                campaign_id=world,
                world_id=world,
                kind="worldbuilding_source",
                source_domain="worldbuilding",
                authority_state="draft",
                visibility_state="internal",
                require_processing_intent=True,
            ),
        )
        assert response.status_code == 200, response.text
        doc = response.json()["document_id"]
        assert response.json()["require_processing_intent"]

    def jobs():
        return [
            w
            for w in pending_document_work(automatic_reader_only=True)
            if str(w.source_id) == doc
        ]

    @app.get("/measure")
    def measure():
        record = pages.committed_page(doc, world_id=world)
        return dict(
            rev=record.page.object_revision,
            sha=record.revision.content_sha256 if record.revision else None,
            body=record.revision.markdown if record.revision else None,
            campaign=record.metadata.recap_campaign_id,
            session=record.metadata.recap_session,
            work=len(jobs()),
            calls=len(provider.calls),
            runs=len(inventory()[0] - initial[0]),
        )

    import asyncio
    from graph_memory.extraction.processing_timing import collect_processing
    from collections import deque

    events = deque(maxlen=2048)
    seen = []
    read = automatic_markdown_reader.read_markdown_import

    def traced(root, work):
        if str(work.source_id) != doc:
            return False
        seen.append(work)
        if os.getenv("UNTIMED") == "1":
            return read(root, work)
        with collect_processing(events.append):
            return read(root, work)

    monkeypatch.setattr(automatic_markdown_reader, "read_markdown_import", traced)
    stop = asyncio.Event()
    tasks = []

    @app.post("/start")
    async def start():
        assert not tasks
        app.state.reader_wake = automatic_markdown_reader.ReaderWake()
        tasks.append(
            asyncio.create_task(
                automatic_markdown_reader.run_markdown_import_reader(
                    root, stop, wake=app.state.reader_wake
                )
            )
        )

    @app.on_event("shutdown")
    async def shutdown():
        stop.set()
        if tasks:
            await asyncio.gather(*tasks)

    @app.get("/results")
    def results():
        (work,) = seen
        return dict(
            **measure(),
            events=list(events),
            journal=[
                r.state
                for r in read_publication_candidates(
                    work.work_id, binding_version=3
                ).values()
            ],
        )

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    t = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    t.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        assert server.started
        env = dict(
            os.environ,
            VITE_BUILD_AUTOSAVE="true",
            VITE_BUILD_RECEIPTS="1",
            DOC=doc,
            WORLD=world,
            API=f"http://127.0.0.1:{port}",
            TEST_TOKEN=TOKEN,
            REPLAY_KEY=key,
        )
        subprocess.run(
            [
                "flock",
                f"/tmp/dungeonmind-frontend-verification-{os.getuid()}.lock",
                "node",
                str(Path(__file__).resolve().with_suffix(".cjs")),
            ],
            cwd=Path.cwd() / "apps/live-control-ui",
            env=env,
            check=True,
            timeout=210,
        )
    finally:
        server.should_exit = True
        t.join(timeout=6)
        sock.close()
