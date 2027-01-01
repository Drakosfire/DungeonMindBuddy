"""R0: two Build interpretations of one synthetic document, before redesign."""

import json
import re
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import psycopg
import pytest
from dungeonmind.application.vnext import open_admitted_native_text

from application_state.unit_of_work import unit_of_work
from application_state.content import pages
from application_state.ingest.components import get_component_bytes
from application_state.ingest.document_publication import read_publication_candidates
from application_state.ingest.document_work import pending_document_work
from apps.live_control_server import config
from apps.live_control_server.integrations.dungeonmind.native_document_support import (
    ORIGIN_NAMESPACE,
    document_support_restrictions,
)
from apps.live_control_server.models.build_recap_launch import BuildRecapLaunchRequest
from apps.live_control_server.services import (
    automatic_markdown_publication as publication,
)
from apps.live_control_server.services import automatic_markdown_reader as reader
from apps.live_control_server.services import build_recap_launch as manual
from apps.live_control_server.services import document_receipts as receipt
from apps.live_control_server.services import graph_preview_runner as runner
from apps.live_control_server.services import recap_ingest_context as context
from apps.live_control_server.services.graph_run_registry import get_extraction_run
from tests.test_native_recap_event_placement import _declare_campaign
from tests.test_native_recap_preparation import (  # noqa: F401
    SPACE_ID,
    TOKEN,
    lane,
    world_lane,
)


def inventory():
    """The whole disposable App is scoped to this case, including orphan rows."""
    with unit_of_work() as conn:
        runs = {str(row[0]) for row in conn.execute("SELECT run_id FROM ingest.run")}
        sources = {
            row[0]
            for row in conn.execute("SELECT source_artifact_id FROM source.artifact")
        }
    return runs, sources


class SyntheticReader:
    def __init__(self):
        self.calls = []

    def run_pass(self, pass_name, **request):
        self.calls.append(pass_name)
        parsed = (
            {"observation_edges": []}
            if pass_name == "edge_pass"
            else {"observation_nodes": []}
        )
        if pass_name == "location_pass":
            handle = (
                getattr(self, "span", None)
                or re.search(r"\bS[0-9a-f]+_1\b", request["user_content"]).group()
            )
            parsed["observation_nodes"].append(
                {
                    "node_id": "tower",
                    "label": "towér",
                    "node_type": "location",
                    "description": "Pippa is inside the towér.",
                    "importance": "medium",
                    "evidence_refs": [
                        {
                            "source_span_ref_id": handle,
                            "anchor_quotes": ["Pippa is inside the towér"],
                        }
                    ],
                }
            )
        return {
            "parsed": parsed,
            "elapsed_ms": 1,
            "cost_usd": 0.0,
            "usage": {"input_tokens": 10, "output_tokens": 5},
            "response_id": pass_name,
            "returned_model_id": "synthetic",
        }


@pytest.mark.parametrize("lane", ["automatic_markdown"], indirect=True)
@pytest.mark.parametrize("campaign", ["winter", "2"])
def test_build_two_runs(world_lane, monkeypatch, campaign, application_state_dsn):  # noqa: F811
    fixture = world_lane
    world = fixture.world.world_id
    root = fixture.tmp_path
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(root))
    _declare_campaign(fixture, 1, alternate_timeline=True, campaign_id="winter")
    with monkeypatch.context() as patch:
        check_membership(patch, world, campaign, application_state_dsn)
    record = fixture.record
    (work,) = pending_document_work(automatic_reader_only=True)
    assert not work.is_recap
    initial = inventory()
    assert initial == (set(), {fixture.artifact.source_artifact_id})
    provider = SyntheticReader()
    execute = runner.run_worldbuilding_production_extraction
    monkeypatch.setattr(
        runner,
        "run_worldbuilding_production_extraction",
        lambda **kwargs: execute(**kwargs, category_client=provider),
    )
    monkeypatch.setattr(
        publication,
        "initialize_empty_world_graph",
        lambda w, *, authorize_world: authorize_world(w),
    )
    monkeypatch.setattr(
        publication,
        "assess_markdown_claims",
        lambda w, m, claims: ["entailed"] * len(claims),
    )
    assert reader.read_markdown_import(root, work)
    status = reader.current_markdown_reader_status(world, work.source_id, root=root)
    assert status["state"] == "complete"
    auto = get_extraction_run(status["run_id"])
    assert inventory() == ({auto.run_id}, initial[1] | {auto.source_artifact_id})
    journal = read_publication_candidates(work.work_id)
    assert len(journal) == 1
    candidate = journal["node", "tower"]
    assert candidate.state == "published" and candidate.run_id == auto.run_id
    before = fixture.repo.get_head(SPACE_ID)
    _, access = publication.native.access_context(fixture.repo, SPACE_ID)
    ids = [
        row["durable_assertion_id"]
        for row in candidate.payload["result"]["assertion_results"]
    ]
    assertions = [access.parsed.get_assertion(key) for key in ids]
    refs = {ref for a in assertions for ref in a.metadata.evidence_ref_ids}
    (ref,) = refs
    support = open_admitted_native_text(access, ref)
    admissions = fixture.repo.list_native_origin_admissions(
        space_id=SPACE_ID,
        namespace=ORIGIN_NAMESPACE,
        object_id=record.document_id,
        through_epoch=fixture.repo.open_native_source_view(SPACE_ID).epoch,
        after_epoch=0,
    )
    (origin,) = [
        a.origin
        for a in admissions
        if a.source_revision_id == support.source_revision_id
    ]
    assert origin.revision_id == f"registry-revision:{record.revision}"
    assert (
        fixture.data.source_bytes[
            support.span_start_byte : support.span_end_byte
        ].decode()
        == "Pippa is inside the towér"
    )

    def active():
        (restriction,) = document_support_restrictions(
            SPACE_ID, [(origin, work.content_sha256)]
        )
        return restriction is not False

    assert active()
    body = BuildRecapLaunchRequest(
        request_id=uuid4(),
        document_id=UUID(record.document_id),
        expected_revision=record.revision,
        expected_content_sha256=work.content_sha256,
        managed_world_id=world,
        campaign_id=campaign,
        session=31,
    )
    recap = SyntheticReader()
    from tests.test_graph_preview_runner import _first_paragraph_span_id

    original = manual.run_recap_production_extraction

    def dispatch(**kwargs):
        recap.span = _first_paragraph_span_id(
            runner._normalized_from_registered(root, kwargs["source_artifact_id"])
        )
        kwargs["category_client"] = recap
        return original(**kwargs)

    monkeypatch.setattr(manual, "run_recap_production_extraction", dispatch)
    # Lose the POST result after the reservation and read it back from a new client.
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from apps.live_control_server.routes import build_extraction

    app = FastAPI()
    app.include_router(build_extraction.router)
    monkeypatch.setattr(build_extraction, "repo_root", lambda: root)
    headers = {"Authorization": f"Bearer {TOKEN}"}
    with TestClient(app, client=("127.0.0.1", 50000), headers=headers) as client:
        sent = client.post("/build-recap-launches", json=body.model_dump(mode="json"))
        assert sent.status_code == 200, sent.text
    runs, sources = inventory()
    with TestClient(app, client=("127.0.0.1", 50001), headers=headers) as client:
        found = client.get(
            f"/build-recap-launches/{body.request_id}",
            params={"document_id": record.document_id, "managed_world_id": world},
        )
        assert found.status_code == 200, found.text
        assert found.json() == sent.json()
    run = get_extraction_run(found.json()["run"]["run_id"])
    assert (
        run.status == "reviewable"
        and run.campaign_id == campaign
        and run.session_id == "session-31"
    )
    assert (
        run.run_id != auto.run_id and run.source_artifact_id != auto.source_artifact_id
    )
    assert runs == {auto.run_id, run.run_id}
    assert sources == initial[1] | {auto.source_artifact_id, run.source_artifact_id}
    assert inventory() == (runs, sources)
    assert before == fixture.repo.get_head(SPACE_ID)
    assert read_publication_candidates(work.work_id) == journal
    candidates = {}
    for item in (auto, run):
        ref = item.components["candidate_graph"]
        graph = json.loads(
            get_component_bytes(
                run_id=item.run_id, kind=ref.kind, content_sha256=ref.sha256
            )
        )
        (node,) = graph["nodes"]
        assert node["evidence_refs"] and node["label"] == "towér"
        candidates[item.source_domain] = {
            "nodes": len(graph["nodes"]),
            "edges": len(graph["edges"]),
        }

    assert manual.launch_build_recap(root, body, category_client=recap) == run
    assert inventory() == (runs, sources)
    assert len(recap.calls) == 7
    assert active()
    receipt = {
        "worldbuilding_passes": provider.calls,
        "recap_passes": recap.calls,
        "source_revision": record.revision,
        "candidates": candidates,
        "recap_status": run.status.value,
        "work_after_manual": len(pending_document_work(automatic_reader_only=True)),
        "content_sha256": work.content_sha256,
        "run_count": len(runs),
        "source_artifacts": len(sources),
        "automatic_journal": [c.state for c in journal.values()],
        "graph_predicates": sorted(a.predicate for a in assertions),
        "distinct_support_refs": len(refs),
    }
    baseline = json.loads(
        (
            Path(__file__).parents[1] / "Docs/Reports/evidence/build-ingestion-r0.json"
        ).read_text()
    )
    assert receipt == baseline["observed_per_case"]
    from apps.live_control_server.services import document_receipts

    # A legacy external grouping has an authorized exact link, never verified campaign status.
    if campaign == "2":
        return
    monkeypatch.setattr(publication.native, "read_repository", lambda: fixture.repo)
    monkeypatch.setattr(context, "resolve_verified_recap_campaign",
                        lambda **_: context.resolve_managed_world_binding(world))
    report = document_receipts.read_receipts(world, UUID(record.document_id), None)
    assert report["current"]["source"] == "automatic", report
    assert report["current"]["counts"]["created"] == 1
    assert report["current"]["support"] == "supported"
    (historical,) = report["history"]
    assert historical["source"] == "manual" and historical["run_id"] == run.run_id
    assert historical["publication"] == "unknown"
    assert before == fixture.repo.get_head(SPACE_ID)
    assert inventory() == (runs, sources)
    updated = pages.update_page(
        record.document_id,
        world_id=world,
        expected_revision=record.revision,
        recap_campaign_id="winter",
        recap_session=31,
    )
    (new,) = pending_document_work(automatic_reader_only=True)
    assert new.is_recap and new.work_id != work.work_id
    assert updated.page.object_revision == record.revision + 1
    assert new.content_sha256 == work.content_sha256
    assert not active()
    report = document_receipts.read_receipts(world, UUID(record.document_id), None)
    previous = next(item for item in report["history"] if item["source"] == "automatic")
    assert previous["support"] == "unsupported" and previous["counts"]["created"] == 1
    assert read_publication_candidates(work.work_id) == journal


def check_membership(monkeypatch, world, campaign, application_state_dsn):
    # Exercise the same membership SQL as the automatic reader on disposable state.

    monkeypatch.setattr(
        context,
        "resolve_managed_world_binding",
        lambda w: SimpleNamespace(native_world_id=SPACE_ID, binding_version=3),
    )
    monkeypatch.setenv(
        config.WORLD_GRAPH_AUTHORITY_DATABASE_URL_ENV, application_state_dsn
    )
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("CREATE SCHEMA dungeonmind")
        conn.execute(
            "CREATE TABLE dungeonmind.campaigns (world_id text, campaign_id text)"
        )
        conn.execute(
            "INSERT INTO dungeonmind.campaigns VALUES (%s, 'winter')", (SPACE_ID,)
        )
    try:
        if campaign == "2":
            with pytest.raises(context.RecapIngestContextError) as error:
                context.resolve_verified_recap_campaign(
                    managed_world_id=world, campaign_id=campaign
                )
            assert error.value.code == "world_campaign_membership_not_found"
        else:
            assert (
                context.resolve_verified_recap_campaign(
                    managed_world_id=world, campaign_id=campaign
                ).native_world_id
                == SPACE_ID
            )
    finally:
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute("DROP TABLE dungeonmind.campaigns")
            conn.execute("DROP SCHEMA dungeonmind")


@pytest.mark.parametrize("lane", ["automatic_markdown"], indirect=True)
@pytest.mark.parametrize("edit", ["body", "title"])
def test_enrolled_reader_losing_revision_after_extraction_cannot_publish(
    world_lane, monkeypatch, edit,  # noqa: F811
):
    from application_state.errors import ApplicationStateConflictError, ApplicationStateValidationError
    from apps.live_control_server.services.document_readiness import request_processing

    fixture = world_lane
    world = fixture.world.world_id
    root = fixture.tmp_path
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(root))
    draft = pages.create_page(
        world_id=world, title="Tower", campaign_id=world, require_processing_intent=True,
    )
    document = str(draft.page.work_object_id)

    def commit(markdown):
        basis = pages.snapshot_page(document, world_id=world)
        return pages.commit_page(
            document, markdown, world_id=world,
            expected_revision=basis.page.object_revision,
            expected_working_copy_revision=basis.working_copy_revision,
        )

    saved, revision = commit(fixture.text)

    def process(page):
        return request_processing(
            world_id=world, document_id=document, kind="worldbuilding", campaign_id=world,
            expected_revision=page.page.object_revision,
            expected_content_sha256=revision.content_sha256,
        )

    def classify(page, document_class):
        return pages.update_page(
            document, world_id=world, expected_revision=page.page.object_revision,
            metadata=page.metadata.model_copy(update={"document_class": document_class}),
        )

    initial = inventory()
    with pytest.raises(ApplicationStateValidationError, match="document class"):
        process(saved)
    unsupported = classify(saved, "unsupported")
    with pytest.raises(ApplicationStateValidationError, match="document class"):
        process(unsupported)
    saved = classify(unsupported, "lore")
    with pytest.raises(ApplicationStateConflictError):
        process(unsupported)
    assert inventory() == initial
    with unit_of_work() as conn:
        assert conn.execute(
            "SELECT count(*) FROM ingest.document_revision_work WHERE source_id = %s",
            (draft.page.work_object_id,),
        ).fetchone() == (0,)
    work = process(saved)
    before = fixture.repo.get_head(SPACE_ID)
    epoch = fixture.repo.open_native_source_view(SPACE_ID).epoch
    provider = SyntheticReader()
    execute = runner.run_worldbuilding_production_extraction
    runs = []

    def finish_then_edit(**kwargs):
        result = execute(**kwargs, category_client=provider)
        runs.append(result.run.run_id)
        if edit == "body":
            commit("The tower fell.\n")
        else:
            pages.update_page(
                document, world_id=world, expected_revision=saved.page.object_revision, title="Revised",
            )
        return result

    monkeypatch.setattr(runner, "run_worldbuilding_production_extraction", finish_then_edit)
    monkeypatch.setattr(
        publication, "initialize_empty_world_graph",
        lambda w, *, authorize_world: authorize_world(w),
    )
    monkeypatch.setattr(
        publication, "assess_markdown_claims", lambda w, m, claims: ["entailed"] * len(claims),
    )
    with pytest.raises(publication.AutomaticPublicationPinChanged, match="no longer current"):
        reader.read_markdown_import(root, work)
    assert provider.calls and len(runs) == 1
    assert get_extraction_run(runs[0]).status.value == "reviewable"
    assert work not in pending_document_work()
    assert not reader.read_markdown_import(root, work)
    assert len(runs) == 1
    assert fixture.repo.get_head(SPACE_ID) == before
    assert fixture.repo.open_native_source_view(SPACE_ID).epoch == epoch
    assert read_publication_candidates(work.work_id) == {}


@pytest.mark.parametrize("lane", ["automatic_markdown"], indirect=True)
@pytest.mark.parametrize("failure", ["publication", "unknown", "retained", "partial", "assessment", "mixed", "admission"])
def test_processing_operation(world_lane, monkeypatch, failure):  # noqa: F811
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    class WorkerLost(BaseException):
        pass

    from fastapi import FastAPI
    from fastapi.responses import HTMLResponse
    from fastapi.testclient import TestClient

    from apps.live_control_server.routes import build_extraction
    from apps.live_control_server.services import automatic_recap_reader
    from tests.application_state.test_document_ingest_work_postgres import _save
    from tests.test_graph_preview_runner import _first_paragraph_span_id

    fixture = world_lane
    world, root = fixture.world.world_id, fixture.tmp_path
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(root))
    _declare_campaign(fixture, 1, alternate_timeline=True, campaign_id="winter")
    binding = context.resolve_managed_world_binding(world)

    def verify(*, managed_world_id, campaign_id):
        assert (managed_world_id, campaign_id) == (world, "winter")
        return binding

    monkeypatch.setattr(context, "resolve_verified_recap_campaign", verify)
    monkeypatch.setattr(automatic_recap_reader, "resolve_verified_recap_campaign", verify)
    page = pages.create_page(world_id=world, title="Session 31", require_processing_intent=True)
    doc = str(page.page.work_object_id)
    initial = inventory()
    text = fixture.text
    if failure == "mixed":
        text = text.replace("inside the towér.", "inside the towér. Pippa saw the Bridge. Pippa saw the Market.")
    for n in range(20):
        page, rev = _save(world, page, text + f"\n\nRevision {n}.\n")
        assert all(str(w.source_id) != doc for w in pending_document_work())
    saved = pages.update_page(doc, world_id=world, expected_revision=page.page.object_revision,
                              recap_campaign_id="winter", recap_session=31)
    assert all(str(w.source_id) != doc for w in pending_document_work())
    app = FastAPI()
    app.include_router(build_extraction.router)
    from apps.live_control_server.routes import document_receipts
    app.include_router(document_receipts.router)
    path = "/document-processing"
    query = dict(managed_world_id=world, document_id=doc)
    body = dict(**query, binding=context.recap_binding_token(binding), kind="recap",
                expected_revision=saved.page.object_revision, expected_content_sha256=rev.content_sha256,
                campaign_id="winter", session=31)
    keys = [str(uuid4()), str(uuid4())]
    headers = {"Authorization": f"Bearer {TOKEN}"}

    @app.middleware("http")
    async def gateway(request, call_next):
        result = await call_next(request)
        if request.headers.get("lose-response") and result.status_code == 200:
            return HTMLResponse("<html>gateway</html>", status_code=502)
        return result

    if failure == "mixed":
        with TestClient(app, client=("127.0.0.1", 50009), headers=headers) as client:
            result = client.get("/document-receipts", params=query)
            assert result.json()["eligible"] and result.json()["state"] == "ready"
            assert result.headers["cache-control"] == "private, no-store"
            assert client.get("/document-receipts", params=query | {"managed_world_id": "foreign"}).status_code == 404
        assert inventory() == initial
    barrier = Barrier(2)

    def submit(index):
        with TestClient(app, client=("127.0.0.1", 50000+index), headers=headers) as client:
            barrier.wait(timeout=10)
            return client.post(path, json=dict(body, request_id=keys[index]),
                               headers={"lose-response": "yes"} if not index else {})

    with ThreadPoolExecutor(2) as pool:
        lost, ok = pool.map(submit, (0, 1))
    assert lost.status_code == 502, lost.text
    assert ok.status_code == 200, ok.text
    (work,) = [w for w in pending_document_work() if str(w.source_id) == doc]
    assert work.is_recap and inventory() == initial

    with TestClient(app, client=("127.0.0.1", 50004), headers=headers) as client:
        def status():
            return client.get(path, params=query).json()

        assert status() == ok.json()

        def receipt():
            response = client.get("/document-receipts", params=query)
            assert response.status_code == 200, response.text
            return response.json()

        queued = receipt()
        assert queued["state"] == "queued"
        clock = queued["current"]["progress"]
        assert clock["version"] == 1 and clock["scheduled_at"] and clock["completed_at"] is None
        for key in keys:
            assert client.get(f"{path}/{key}", params=query).json() == ok.json()
        for change in ({"session": 32}, {"binding": "0"*64}, {"expected_revision": 1}):
            assert client.post(path, json=dict(body, request_id=keys[0]) | change).status_code == 409
        provider = SyntheticReader()
        original = manual.run_recap_production_extraction

        def dispatch(**kwargs):
            provider.span = _first_paragraph_span_id(
                runner._normalized_from_registered(root, kwargs["source_artifact_id"])
            )
            if failure == "unknown":
                provider.calls.append("lost")
                raise WorkerLost
            result = original(**(kwargs | {"category_client": provider}))
            if failure == "retained":
                raise WorkerLost
            return result

        monkeypatch.setattr(manual, "run_recap_production_extraction", dispatch)
        monkeypatch.setattr(publication, "initialize_empty_world_graph",
                            lambda w, *, authorize_world: authorize_world(w))
        monkeypatch.setattr(publication, "assess_markdown_claims", lambda w, m, claims: ["entailed"] * len(claims))
        monkeypatch.setattr(publication.native, "read_repository", lambda: fixture.repo)
        if failure == "admission":
            def reject(*args, **kwargs):
                raise publication.sources.NativeWorldSourceAdmissionError("source_too_large", "sensitive")

            monkeypatch.setattr(publication.sources, "admit_native_world_source", reject)
            assert reader.read_markdown_import(root, work)
            assert status()["state"] == "finished"
            result = receipt()["current"]
            assert result["extraction"] == "reviewable" and result["publication"] == "failed"
            assert result["state"] == "failed" and result["counts"]["rejected"] == 1
            assert "sensitive" not in str(result)
            return
        if failure == "mixed":
            first = provider.run_pass
            identity = publication._candidate_identity

            def mixed(pass_name, **kwargs):
                data = first(pass_name, **kwargs)
                if pass_name == "location_pass":
                    for name in ("Bridge", "Market"):
                        data["parsed"]["observation_nodes"].append(dict(
                            node_id=name.lower(), label=name, node_type="location", importance="medium",
                            description=f"Pippa saw the {name}.", evidence_refs=[dict(
                                source_span_ref_id=provider.span, anchor_quotes=[f"Pippa saw the {name}"],
                            )],
                        ))
                return data

            def resolve(record, *args, **kwargs):
                if record.label == "Bridge":
                    return publication.IdentityDisposition("defer", "ambiguous_identity")
                return identity(record, *args, **kwargs)

            provider.run_pass = mixed
            monkeypatch.setattr(publication, "_candidate_identity", resolve)
            monkeypatch.setattr(publication, "assess_markdown_claims", lambda w, m, claims: [
                "contradicted" if "Market" in str(c["assertion"]) else "entailed" for c in claims
            ])
            # Lose the lease after publishing and recording a human hold but
            # before committing the operation and work completion together.
            from graph_memory.extraction.processing_timing import collect_processing
            events = []
            publish = publication.publish_recap_run

            def findings_query():
                current = receipt()["current"]
                return dict(**query, operation_id=current["operation_id"], run_id=current["run_id"],
                            revision=current["revision"])

            def preview_then_publish(*args, **kwargs):
                result = client.get("/document-findings", params=findings_query())
                assert result.status_code == 200, result.text
                assert [f["disposition"] for f in result.json()["findings"]] == ["provisional"] * 3
                return publish(*args, **kwargs)

            with collect_processing(events.append), monkeypatch.context() as crash:
                crash.setattr(publication, "publish_recap_run", preview_then_publish)
                def lose_completion(*_):
                    raise WorkerLost
                crash.setattr(reader, "complete_document_work", lose_completion)
                with pytest.raises(WorkerLost):
                    reader.read_markdown_import(root, work)
            head = fixture.repo.get_head(SPACE_ID)
            assert receipt()["state"] == "partial"
            result = receipt()["current"]
            assert result == receipt()["current"]
            assert result["counts"] == dict(created=1, changed=0, unchanged=0, held=1, rejected=1, unknown=0)
            assert result["extraction"] == "reviewable" and result["publication"] == "partial"
            assert result["support"] == "supported" and result["refresh_pending"]
            journal = read_publication_candidates(work.work_id, binding_version=3)
            with collect_processing(events.append):
                assert reader.read_markdown_import(root, work)
            assert len({e["attempt"] for e in events}) == 2
            assert {e["operation"] for e in events} == {str(result["operation_id"])}
            assert [e["reader_pass"] for e in events if e["stage"] == "reader"] == provider.calls
            assert [e["returned"] for e in events if e["stage"] == "settlement"] == [False, True]
            assert {"identity_lookup", "graph_commit", "grounding", "journal"} <= {e["stage"] for e in events}
            assert status()["state"] == "finished"
            settled = receipt()["current"]
            assert settled["state"] == "partial" and not settled["refresh_pending"]
            assert settled["progress"]["scheduled_at"] == clock["scheduled_at"]
            assert settled["progress"]["completed_at"] and settled == receipt()["current"]
            with monkeypatch.context() as fast:
                from apps.live_control_server.services import document_receipts as outcomes
                def unexpected_scan(*_):
                    raise AssertionError("Opening should skip Graph readback")
                fast.setattr(outcomes, "_current_support", unexpected_scan)
                first_read = client.get("/document-receipts", params=query, headers={"X-Build-Receipt": "outcome"})
                assert first_read.json()["current"] == dict(settled, support="unknown", graph_check_pending=True)
            assert receipt()["current"]["support"] == "supported"
            assert settled["counts"] == result["counts"] and settled["run_id"] == result["run_id"]
            assert not reader.read_markdown_import(root, work)
            assert read_publication_candidates(work.work_id, binding_version=3) == journal
            assert fixture.repo.get_head(SPACE_ID) == head and len(provider.calls) == 7

            from dataclasses import replace
            from unittest.mock import Mock
            from apps.live_control_server.services import document_receipts as service

            request = findings_query()
            response = client.get("/document-findings", params=request)
            assert response.status_code == 200, response.text
            assert response.headers["cache-control"] == "private, no-store"
            findings = response.json()
            assert findings["source_artifact_id"] == settled["source_artifact_id"]
            assert findings["content_sha256"] == rev.content_sha256
            by_name = {f["label"]: f for f in findings["findings"]}
            assert {k: v["disposition"] for k, v in by_name.items()} == {
                "Bridge": "held", "Market": "rejected", "towér": "published",
            }
            for name, item in by_name.items():
                assert name in item["quote"]
                assert rev.markdown.encode()[item["start_byte"]:item["end_byte"]].decode() == item["quote"]
            for invalid in ({"revision": 1}, {"operation_id": str(uuid4())}, {"run_id": str(uuid4())},
                            {"managed_world_id": "foreign"}, {"finding_key": "b"*64}):
                response = client.get("/document-findings", params=request | invalid)
                assert response.status_code in {404, 409} and "Pippa" not in response.text

            for session, campaign, mention in ((29, "winter", "the Bridge before dawn"),
                                               (28, "other", "the Bridge in a different campaign"),
                                               (32, "winter", "a later Bridge")) + ((30, "winter", "Bridgeport"),) * 12:
                prior = pages.create_page(world_id=world, title=f"Earlier {session}")
                prior, _ = _save(world, prior, f"Pippa saw {mention}.")
                prior_id = str(prior.page.work_object_id)
                pages.update_page(prior_id, world_id=world, expected_revision=prior.page.object_revision,
                                  recap_campaign_id=campaign, recap_session=session)
                if session == 29:
                    earlier_id = prior_id
            target = request | {"finding_key": by_name["Bridge"]["key"]}
            response = client.get("/document-findings", params=target)
            assert response.status_code == 200, response.text
            assert response.json()["history"] == [dict(
                session=29, quote="Pippa saw the Bridge before dawn.",
                href=f"/build?world={world}&documentId={earlier_id}&campaign={world}",
            )]
            with monkeypatch.context() as revoke:
                revoke.setattr(service, "_campaign_ok", Mock(side_effect=[True, False]))
                response = client.get("/document-findings", params=target)
                assert response.status_code == 403 and "before dawn" not in response.text
            with monkeypatch.context() as withdraw:
                lookup = service.store.earlier_mentions

                def discard_after_lookup(*args):
                    rows = lookup(*args)
                    old = pages.get_page(earlier_id, world_id=world)
                    pages.update_page(earlier_id, world_id=world, expected_revision=old.page.object_revision,
                                      status="discarded")
                    return rows

                withdraw.setattr(service.store, "earlier_mentions", discard_after_lookup)
                response = client.get("/document-findings", params=target)
                assert response.status_code == 409 and "before dawn" not in response.text
            assert client.get("/document-findings", params=target).json()["history"] == []

            from apps.live_control_server.services.document_readiness import request_processing
            enrolled = pages.create_page(world_id=world, title="Session 27", require_processing_intent=True)
            enrolled, earlier_rev = _save(world, enrolled, "Pippa crossed the Bridge.")
            enrolled_id = str(enrolled.page.work_object_id)
            enrolled = pages.update_page(enrolled_id, world_id=world, expected_revision=enrolled.page.object_revision,
                                         recap_campaign_id="winter", recap_session=27)
            token = context.recap_binding_token(binding)
            request_processing(world_id=world, document_id=enrolled_id, expected_revision=enrolled.page.object_revision,
                               expected_content_sha256=earlier_rev.content_sha256, kind="recap", campaign_id="winter",
                               session=27, request_id=uuid4(), subject="owner", binding_token=token)

            def earlier(subject, token):
                return service.store.earlier_mentions(world, "winter", 31, "Bridge", subject, token)

            assert [row["quote"] for row in earlier("owner", token)] == ["Pippa crossed the Bridge."]
            assert not earlier("other", token)
            assert not earlier("owner", "0"*64)
            assert client.get("/document-findings", params=target).json()["history"] == []
            _save(world, enrolled, "An unprocessed edit to the Bridge.")
            assert not earlier("owner", token)
            assert len(provider.calls) == 7 and fixture.repo.get_head(SPACE_ID) == head
            assert read_publication_candidates(work.work_id, binding_version=3) == journal

            changed = replace(binding, binding_version=binding.binding_version + 1)
            monkeypatch.setattr(service, "resolve_managed_world_binding", Mock(side_effect=[binding, changed]))
            denied = client.get("/document-receipts", params=query)
            assert denied.status_code == 409 and result["run_id"] not in denied.text
            return
        if failure == "assessment":
            from apps.live_control_server.services import automatic_markdown_grounding as grounding
            calls = []
            def lose_assessment(*args):
                calls.append(1)
                raise WorkerLost
            monkeypatch.setattr(publication, "assess_markdown_claims", grounding.assess_markdown_claims)
            monkeypatch.setattr(grounding, "_request_assessment", lose_assessment)
        with monkeypatch.context() as crash:
            if failure == "partial":
                from apps.live_control_server.services import automatic_markdown_commit as commit
                save = commit.save_publication_candidate

                def lose_journal_write(candidate):
                    if candidate.state == "published":
                        raise WorkerLost
                    return save(candidate)
                crash.setattr(commit, "save_publication_candidate", lose_journal_write)
            if failure == "publication":
                def interrupt(*_):
                    raise WorkerLost
                crash.setattr(reader, "complete_document_work", interrupt)
            with pytest.raises(WorkerLost):
                reader.read_markdown_import(root, work)

        before = fixture.repo.get_head(SPACE_ID)
        if failure in {"assessment", "unknown"}:
            assert not reader.read_markdown_import(root, work)
            assert not reader.read_markdown_import(root, work)
            assert status()["state"] == "unknown"
            assert receipt()["state"] == "unknown"
            assert receipt()["current"]["publication"] == "unknown"
            if failure == "assessment":
                assert calls == [1] and len(provider.calls) == 7
            else:
                assert provider.calls == ["lost"]
                # A late terminal result resolves uncertainty without authorizing a retry.
                from apps.live_control_server.services.graph_run_registry import update_extraction_run_status
                from graph_memory.ingestion.extraction_run import ExtractionRunStatus
                (retained_id,) = inventory()[0] - initial[0]
                retained = get_extraction_run(retained_id)
                update_extraction_run_status(
                    root, retained_id, status=ExtractionRunStatus.FAILED, expected_revision=retained.revision,
                    lineage={**retained.lineage, "failure_kind": "model"},
                )
                assert not reader.read_markdown_import(root, work)
                assert status()["state"] == "failed" and status()["run_id"] == retained_id
                assert not reader.read_markdown_import(root, work)
                assert provider.calls == ["lost"]
                assert receipt()["state"] == "failed"
        else:
            if failure == "partial":
                result = receipt()["current"]
                assert result["extraction"] == "reviewable" and result["publication"] == "unknown"
                assert result["counts"]["unknown"] == 1 and result["counts"]["created"] == 0
            assert reader.read_markdown_import(root, work)
            assert status()["state"] == "finished"
            assert receipt()["state"] == "completed", receipt()
            assert len(provider.calls) == 7
            journal = read_publication_candidates(work.work_id, binding_version=3)
            assert any(row.state == "published" for row in journal.values()), journal
            if failure in {"publication", "partial"}:
                assert fixture.repo.get_head(SPACE_ID) == before
        again = client.post(path, json=dict(body, request_id=str(uuid4())))
        assert again.json() == status()
        assert status()["operation_id"] == ok.json()["operation_id"]
        assert len(inventory()[0] - initial[0]) == 1
        changed, revision = _save(world, saved, fixture.text + "\nA new session.\n")
        newer = dict(body, request_id=keys[0], expected_revision=changed.page.object_revision,
                     expected_content_sha256=revision.content_sha256)
        assert client.post(path, json=newer).status_code == 409
        assert not status()["current_revision"]
        assert receipt()["current"] is None and receipt()["state"] == "newer"
        assert receipt()["history"][0]["operation_id"] == ok.json()["operation_id"]

        for reference in [*keys, ok.json()["operation_id"]]:
            exact = client.get(f"/document-receipts/{reference}", params=query)
            assert exact.status_code == 200
            assert not exact.json()["current_revision"] and exact.json()["receipt"] == receipt()["history"][0]
        assert client.get(f"/document-receipts/{uuid4()}", params=query).status_code == 404

        def deleted(**kwargs):
            raise context.RecapIngestContextError("private", code="missing", status_code=404)

        monkeypatch.setattr(context, "resolve_verified_recap_campaign", deleted)
        assert receipt()["history"] == [] and "campaign" in receipt()["blockers"]
        assert all(str(w.source_id) != doc for w in pending_document_work())



def test_document_receipts_count_verified_changes_only():
    from apps.live_control_server.services.document_receipts import publication

    existing = dict(state="published", reason="existing_identity", result=None)
    verified = dict(state="published", reason=None, result=dict(
        verification={"exact_child_read_back": True}, assertion_results=[{}, {}],
    ))
    assert publication([existing], True)[0] == "no_change"
    assert publication([verified, existing], True)[1]["changed"] == 1
    assert publication([verified | {"result": {}}], True)[0] == "unknown"
    assert publication([], True)[0] == "unknown"


@pytest.mark.parametrize("lane", ["automatic_markdown"], indirect=True)
def test_legacy_receipt_tracks_retry_until_success(world_lane, monkeypatch):  # noqa: F811
    from apps.live_control_server.services import document_receipts
    from graph_memory.ingestion.extraction_run import ExtractionRunStatus

    fixture = world_lane
    root = fixture.tmp_path
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(root))
    (work,) = pending_document_work(automatic_reader_only=True)
    provider = SyntheticReader()
    execute = runner.run_worldbuilding_production_extraction
    monkeypatch.setattr(runner, "run_worldbuilding_production_extraction",
                        lambda **kwargs: execute(**kwargs, category_client=provider))
    monkeypatch.setattr(publication, "initialize_empty_world_graph", lambda w, *, authorize_world: authorize_world(w))
    monkeypatch.setattr(publication, "assess_markdown_claims", lambda w, m, claims: ["entailed"] * len(claims))
    monkeypatch.setattr(publication.native, "read_repository", lambda: fixture.repo)

    def failed(root, body, reserved):
        return reader.update_extraction_run_status(
            root, reserved.run_id, status=ExtractionRunStatus.FAILED, expected_revision=reserved.revision,
            lineage={**reserved.lineage, "failure_kind": "model"},
        )

    def receipt():
        return document_receipts.read_receipts(work.world_id, work.source_id, None)["current"]

    with monkeypatch.context() as patch:
        patch.setattr(reader, "execute_reserved_build_worldbuilding", failed)
        assert not reader.read_markdown_import(root, work)
    previous = receipt()
    assert previous["state"] == "reconciling" and previous["extraction"] == "failed"
    assert provider.calls == []
    with monkeypatch.context() as patch:
        patch.setattr(publication, "_candidate_identity",
                      lambda *_args, **_kwargs: publication.IdentityDisposition("defer", "ambiguous_identity"))
        assert not reader.read_markdown_import(root, work)
    held = receipt()
    assert held["state"] == "partial" and held["counts"]["held"] == 1 and held["refresh_pending"]
    # A fresh Graph head allows the reader to reconsider held material without re-extracting.
    _declare_campaign(fixture, 1, alternate_timeline=True, campaign_id="winter")
    assert reader.read_markdown_import(root, work)
    current = receipt()
    assert current["run_id"] == held["run_id"] and not current["refresh_pending"]
    assert current["state"] == "completed" and current["counts"]["created"] == 1
    assert current["attempt_id"] != previous["attempt_id"] and current["run_id"] != previous["run_id"]
    assert len(provider.calls) == 4


@pytest.mark.parametrize(("visible", "epoch", "same_binding", "expected"), [
    (("a", "b"), 4, True, "supported"),
    (("a",), 4, True, "partial"),
    ((), 4, True, "not_visible"),
    (("a", "b"), 5, True, "unknown"),
    (("a", "b"), 4, False, "unknown"),
])
def test_receipt_read_checks_only_its_assertions(monkeypatch, visible, epoch, same_binding, expected):
    binding = SimpleNamespace(managed_world_id="world", native_world_id="space")
    head = SimpleNamespace(head_revision_id="revision")
    database = object()
    ids = ("a", "b")

    class Repository:
        record_database = database

        def get_head(self, space):
            assert space == "space"
            return head

        def open_native_source_view(self, space):
            assert space == "space"
            return SimpleNamespace(epoch=epoch)

    def reject_snapshot(*_args, **_kwargs):
        pytest.fail("Record-backed receipts must not load the complete graph")

    @contextmanager
    def assertions(selected_database, *, space_id, revision_id, assertion_ids, authorize, **_kwargs):
        assert selected_database is database
        assert (space_id, revision_id, assertion_ids) == ("space", "revision", ids)
        assert not authorize(None, "space", "revision", ("a", "unrelated"))
        if not authorize(None, space_id, revision_id, assertion_ids):
            raise PermissionError
        yield SimpleNamespace(
            support=SimpleNamespace(space_id=space_id, revision_id=revision_id, source_view=SimpleNamespace(epoch=4)),
            results=tuple(
                SimpleNamespace(requested_assertion_id=key, available=key in visible,
                                assertion=SimpleNamespace(assertion_id=key) if key in visible else None,
                                completeness=SimpleNamespace(status="complete"))
                for key in ids
            ),
        )

    monkeypatch.setattr(receipt.native, "GraphReadRepository", Repository)
    monkeypatch.setattr(receipt.native, "read_repository", Repository)
    monkeypatch.setattr(receipt, "_binding", lambda _: binding if same_binding else None)
    monkeypatch.setattr(receipt, "open_record_assertions_if_active", assertions)
    monkeypatch.setattr(receipt, "_snapshot_support", reject_snapshot)
    assert receipt._current_support(binding, {"campaign_id": "world", "session": None}, ids) == expected
