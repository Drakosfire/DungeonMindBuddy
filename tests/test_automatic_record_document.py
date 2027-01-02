"""Publish one automatic object with several exact excerpts of a saved page."""

from hashlib import sha256
from dataclasses import replace
from types import SimpleNamespace

import psycopg
import pytest
from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
from dungeonmind.contracts.vnext.native_source import NativeTextEvidenceSpanRequestV1
from dungeonmind.infrastructure.postgres.record_add import RecordAddCommand
from dungeonmind.infrastructure.postgres.record_extension import RecordExtensionCommand

from application_state.ingest.document_publication import PublicationCandidate, read_publication_candidates
from apps.live_control_server.services import automatic_markdown_publication as worker
from apps.live_control_server.services import automatic_record_document as document
from tests.test_demo_j1_native_world_source_admission import _admit, _committed_source, native
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_record_statement_write import convert_lane


def _span(body, text):
    start = body.index(text)
    return NativeTextEvidenceSpanRequestV1(
        client_ref=f"support:{start}:{start+len(text)}", start_byte=start, end_byte=start+len(text),
        evidence_role="support", expected_slice_sha256=sha256(text).hexdigest(),
    )


@pytest.fixture(autouse=True)
def legacy_origin(monkeypatch):
    """These cases start on snapshots and exercise the conversion boundary."""
    from tests.historical_saved_page import install_historical_page_writer

    install_historical_page_writer(monkeypatch)
    monkeypatch.setattr(native, "_genesis_repository", lambda repo: repo)


@pytest.mark.parametrize("converted", [True, False, "lost_snapshot", "unsaved_snapshot"])
def test_automatic_document_retry(application_state_dsn, native_core_dsn, tmp_path, monkeypatch, converted):
    monkeypatch.setattr(native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    text = "Nera walks to the harbor.\n"
    world, page = _committed_source(tmp_path, markdown=text)
    space = world.world_id
    original = _admit(tmp_path, page.document_id)
    repo = worker.native.repository()
    snapshot = isinstance(converted, str)
    if not snapshot:
        convert_lane(repo.record_database, space, original.published_revision_id)
    if not converted:
        _, page = _committed_source(tmp_path, world=world, provisioned=True, markdown=text+"A new page.\n")
    admission = _admit(tmp_path, page.document_id)
    binding = worker.native.binding(space)
    fence = native.bind_native_source_write(
        tmp_path, page.document_id, expected_revision=admission.loaded_revision,
        expected_body_sha256=admission.body_sha256, expected_campaign_id=space,
        authorize_world=lambda *_: None,
    )
    with psycopg.connect(application_state_dsn) as conn:
        work_id, = conn.execute(
            "SELECT max(work_id) FROM ingest.document_revision_work WHERE source_id=%s", (page.document_id,)
        ).fetchone()
    assert work_id
    body = native.get_committed_page_snapshot(tmp_path, page.document_id).markdown.encode()
    spans = (_span(body, b"Nera"), _span(body,b"harbor"))
    def forbidden(*args, **kwargs):
        pytest.fail("document publication requested the full graph")
    if not snapshot:
        monkeypatch.setattr(type(repo), "get_revision", forbidden)
        monkeypatch.setattr(worker.native, "access_context", forbidden)
    counts = []
    for command in (RecordAddCommand, RecordExtensionCommand):
        def dispatch(self, db, intent, original=command.dispatch):
            counts.append(intent.publication_id)
            return original(self, db, intent)
        monkeypatch.setattr(command, "dispatch", dispatch)
    worker.register_candidate_support(repo, admission, spans[:1], source_fence=fence)
    context, refs = worker.register_candidate_support(repo, admission, spans, source_fence=fence)
    assert len(refs) == 2
    assert (context,refs) == worker.register_candidate_support(repo, admission, spans, source_fence=fence)
    assert len(counts) == (0 if snapshot else 2)
    schema = (repo.get_revision(space,context["revision_id"]).revision.graph_schema if snapshot
              else document.current(repo,binding).graph_schema)
    metadata = worker._metadata(refs,None, schema == NATIVE_AUDIENCE_GRAPH_SCHEMA)
    person = SimpleNamespace(node_id="nera", node_type="character", label="Nera")
    operations = worker._node_operations(person,None,metadata,identity_scope=(), supported_summary=None)
    row = PublicationCandidate(work_id, "node","nera","test","Nera","deferred",0,{},binding["binding_version"])
    prepared = worker.prepare_automatic_candidate(repo, context,row,operations,refs,binding=binding,assessment={})
    with pytest.raises(ValueError, match="operation identity"):
        worker.commit_automatic_candidate(repo,replace(prepared, candidate_id="other"), binding=binding,source_fence=forbidden)
    from apps.live_control_server.services import automatic_markdown_commit as commit
    if not converted:
        _, other = _committed_source(tmp_path, world=world, provisioned=True, markdown="Unrelated page.\n")
        _admit(tmp_path, other.document_id)
        with pytest.raises(worker.AutomaticPublicationPinChanged):
            worker.commit_automatic_candidate(repo,prepared,binding=binding,source_fence=forbidden)
        assert len(counts) == 2
        deferred = worker._mark(prepared, "deferred", "native_pin_changed")
        context, same = worker.register_candidate_support(repo, admission, spans, source_fence=fence)
        assert same == refs
        prepared = worker.prepare_automatic_candidate(
            repo, context, deferred, operations, refs, binding=binding, assessment={},
        )
    if converted == "unsaved_snapshot":
        convert_lane(repo.record_database, space, context["revision_id"])
        with pytest.raises(worker.AutomaticPublicationPinChanged):
            worker.commit_automatic_candidate(repo,prepared,binding=binding,source_fence=forbidden)
        assert repo.get_head(space).head_revision_id == context["revision_id"]
        return
    with monkeypatch.context() as patch:
        def lost(row):
            raise ConnectionError("lost journal response")
        patch.setattr(commit,"save_publication_candidate",lost)
        with pytest.raises(ConnectionError, match="lost journal"):
            worker.commit_automatic_candidate(repo,prepared,binding=binding,source_fence=fence)
    assert len(counts) == (0 if snapshot else 3)
    packet = read_publication_candidates(work_id)["node","nera"]
    if snapshot:
        convert_lane(repo.record_database, space, repo.get_head(space).head_revision_id)
        from dungeonmind.infrastructure.postgres import vnext_knowledge
        monkeypatch.setattr(vnext_knowledge, "_insert_revision", forbidden)
    elif converted:
        repo.withdraw_native_source(space_id=space, source_artifact_id=admission.source_artifact_id,
                                    source_revision_id=admission.source_revision_id)
    saved = worker.commit_automatic_candidate(repo,packet,binding=binding,source_fence=forbidden)
    assert saved.state == "published"
    assert worker._committed_endpoint(saved,person)[0]
    assert saved.payload["result"]["child_revision_id"] == repo.get_head(space).head_revision_id
    assert len(counts) == (0 if snapshot else 3)


@pytest.mark.parametrize("recap", [False, "with_timeline", "legacy"])
def test_publish_saved_run_on_records(application_state_dsn, native_core_dsn, tmp_path, monkeypatch, recap):
    from application_state.ingest.document_work import pending_document_work
    from graph_memory.candidate_graph_preview import CandidateEdge, CandidateNode, EvidenceRef, SemanticState
    from graph_memory.source_span import build_source_span_index_for_text

    monkeypatch.setattr(native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    if recap == "with_timeline":
        from graph_memory.vnext.domain_runtime import (
            dungeonbuddy_dnd5e_custom_predicate_profile, dungeonbuddy_world_domain_contract,
        )
        monkeypatch.setattr(native, "_genesis_descriptors", lambda: (
            dungeonbuddy_world_domain_contract(), dungeonbuddy_dnd5e_custom_predicate_profile(),
        ))
    campaign = "record-campaign" if recap else None
    world, page = _committed_source(tmp_path, markdown="Nera lives in Tideglass.\n", campaign_id=campaign)
    space = world.world_id
    snapshot = native.get_committed_page_snapshot(tmp_path, page.document_id)
    admission = native.admit_native_world_source(
        tmp_path, page.document_id, expected_revision=snapshot.loaded_revision,
        expected_body_sha256=snapshot.content_sha256, expected_campaign_id=campaign or space,
    )
    repo = worker.native.repository()
    if recap:
        from tests import test_native_recap_event_placement as timeline
        monkeypatch.setattr(timeline, "SPACE_ID", space)
        monkeypatch.setattr(timeline, "META", {k:v for k,v in timeline.META.items() if k!="standing"} | {"lifecycle":"active"})
        timeline._declare_campaign(SimpleNamespace(repo=repo, body={}), 1, alternate_timeline=True, campaign_id=campaign)
    convert_lane(repo.record_database, space, repo.get_head(space).head_revision_id)
    work, = [job for job in pending_document_work() if str(job.source_id) == page.document_id]
    text = native.get_committed_page_snapshot(tmp_path, page.document_id).markdown
    index = build_source_span_index_for_text(source_artifact_id="saved", content_sha256=work.content_sha256, text=text)
    run = SimpleNamespace(run_id="test-saved", source_domain="worldbuilding", lineage={"model_id": "test"})
    artifact = SimpleNamespace(
        source_artifact_id="saved", workspace_document_id=page.document_id, content_sha256=work.content_sha256,
        world_id=space, campaign_id=work.campaign_id,
    )
    data = SimpleNamespace(source_bytes=text.encode(),source_artifact=artifact,run=run,span_index=index)
    state = SemanticState("worldbuilding_draft","candidate","source_evidence","system_derived","gm_private")
    def cite(*quotes):
        return (EvidenceRef("source","saved",source_span_ref_id=index.spans[-1].source_span_id,anchor_quotes=quotes),)
    preview = SimpleNamespace(nodes=(
        CandidateNode("keeper","Nera","character","Nera lives in Tideglass","major",state,
                      cite("Nera", "Nera lives in Tideglass"),"create","high"),
        CandidateNode("place","Tideglass","location",None,"major",state,cite("Tideglass"),"create","high"),
    ), edges=(CandidateEdge("at","keeper","place","home","located_in",state,
                            cite("Nera lives in Tideglass"),"create","high"),), source_observations=())
    if recap:
        run.source_domain = artifact.source_domain = "recap"
        run.session_id = artifact.session_id = "session-8"
        run.campaign_id = campaign
        run.lineage["world_campaign_ingest_context"] = {**worker.native.binding(space), "campaign_id": campaign}
        state = replace(state, canon_state="played")
        event = CandidateNode("arrival", "Arrival", "event", "Nera lives in Tideglass","major",state,
                              cite("Nera lives in Tideglass"),"create","high")
        preview.nodes = (event, replace(event, node_id="duplicate"))
        preview.edges = ()
    monkeypatch.setattr(worker,"load_reviewable_extraction_data",lambda *_: data)
    monkeypatch.setattr(worker,"_reviewable_preview",lambda _: preview)
    monkeypatch.setattr(worker,"assess_markdown_claims",lambda work, model, claims: ["entailed"]*len(claims))
    def forbidden(*args, **kwargs):
        pytest.fail("automatic worker requested a snapshot")
    monkeypatch.setattr(type(repo),"get_revision",forbidden)
    monkeypatch.setattr(worker.native,"access_context",forbidden)
    monkeypatch.setattr(worker.native,"read_context",forbidden)
    def publish():
        if recap:
            saved = SimpleNamespace(
                page=SimpleNamespace(object_revision=page.revision, campaign_id=campaign),
                metadata=SimpleNamespace(recap_session=8),
            )
            return worker.publish_recap_run(tmp_path,work,run,saved,is_current=lambda: True)
        return worker.publish_markdown_run(tmp_path,work,run,page.revision,is_current=lambda: True)
    assert publish()
    saved = read_publication_candidates(work.work_id)
    if recap:
        first = saved["node", "arrival"]
        second = saved["node", "duplicate"]
        assert first.state == second.state == "published"
        assert worker._committed_endpoint(first, preview.nodes[0])[0] == second.payload["entity_id"]
        placed = "arrival:placement" in {r["client_op_id"] for r in first.payload["result"]["assertion_results"]}
        assert placed == (recap == "with_timeline")
        assert "duplicate:placement" not in {r["client_op_id"] for r in second.payload["result"]["assertion_results"]}
        assert publish()
        return
    assert {key: item.state for key,item in saved.items()} == {
        ("node","keeper"):"published", ("node","place"):"published", ("edge","at"):"published",
    }
    head = repo.get_head(space)
    assert publish() and repo.get_head(space) == head
    reader = worker.automatic_record_identity.select(repo, worker.native.binding(space), None)
    resolved = reader.identity(preview.nodes[0], ["Nera lives in Tideglass"], [], None, admission, ())
    assert resolved.state == "reuse"
    assert resolved.entity_id == worker._committed_endpoint(saved["node","keeper"],preview.nodes[0])[0]
    ambiguous = reader.identity(replace(preview.nodes[0], description=None), [], [], None, admission, ())
    assert ambiguous.state == "defer"


def test_occurrence_evidence_and_precedence_stay_in_campaign(
    application_state_dsn, native_core_dsn, tmp_path, monkeypatch,
):
    from datetime import UTC, datetime

    from graph_memory.vnext.domain_runtime import (
        dungeonbuddy_dnd5e_custom_predicate_profile, dungeonbuddy_world_domain_contract,
    )
    from tests.test_native_recap_preparation import META, PublishKnowledgeRevisionCommand

    monkeypatch.setattr(native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    monkeypatch.setattr(native, "_genesis_descriptors", lambda: (
        dungeonbuddy_world_domain_contract(), dungeonbuddy_dnd5e_custom_predicate_profile(),
    ))
    world, page = _committed_source(tmp_path, markdown="Arrival by boat. Arrival on foot.\n")
    admission = _admit(tmp_path, page.document_id)
    space = world.world_id
    repo = worker.native.repository()
    body = native.get_committed_page_snapshot(tmp_path, page.document_id).markdown.encode()
    spans = (_span(body, b"Arrival by boat"), _span(body, b"Arrival on foot"))
    fence = native.bind_native_source_write(
        tmp_path, page.document_id, expected_revision=admission.loaded_revision,
        expected_body_sha256=admission.body_sha256, expected_campaign_id=space, authorize_world=lambda *_: None,
    )
    boat, foot = [
        next(iter(worker.register_candidate_support(repo, admission, [span], source_fence=fence)[1]))
        for span in spans
    ]
    head = repo.get_head(space).head_revision_id
    snapshot = repo.get_revision(space, head)
    payload = snapshot.graph_payload
    payload["entities"].extend({"entity_id": key} for key in ("a", "b", "c", "d"))
    meta = {k: v for k, v in META.items() if k != "standing"} | {"lifecycle": "active"}

    def add(key, predicate, value, campaign, **extra):
        scope = [{"axis": worker.CAMPAIGN_SCOPE_AXIS, "value": campaign}] if campaign else []
        payload["assertions"].append({
            "assertion_id": f"fixture:{len(payload['assertions'])}", "subject_entity_id": key,
            "predicate": predicate, "value": value, "metadata": meta | {"scope": scope} | extra,
        })

    for scope, evidence in ((None, boat), ("voyage", foot)):
        add("a", "dnd5e:name", {"kind":"literal", "value":"Arrival"}, scope)
        add("a", "dnd5e:classification", {"kind":"term_ref","term":"dnd5e:event"}, scope)
        add("a", "dnd5e:summary", {"kind":"literal","value":"Arrival"}, scope,
            evidence_ref_ids=[evidence], claim_mode="dungeonbuddy.claim:observed_event",
            temporal_scope={"kind":"domain_ref","schema_term":worker.FICTIONAL_ANCHOR,
                            "payload":{"start":{"session":8}}})
    for source, target, scope in (("a","b","voyage"), ("b","c","voyage"), ("c","d","other")):
        add(source, "dungeonbuddy.custom:precedes", {"kind":"entity_ref","entity_id":target}, scope)
    repo.publish_revision(PublishKnowledgeRevisionCommand(
        space_id=space, parent_revision_id=head, expected_parent_revision_id=head, operation_ids=["fixture"],
        graph_schema=snapshot.revision.graph_schema, graph_payload=payload, created_at=datetime.now(UTC),
        domain_contract_ref=snapshot.revision.domain_contract_ref, semantic_profile_ref=snapshot.revision.semantic_profile_ref,
    ))
    convert_lane(repo.record_database, space, repo.get_head(space).head_revision_id)
    reader = worker.automatic_record_identity.select(repo,worker.native.binding(space),"voyage")
    record = SimpleNamespace(label="Arrival", node_type="event", description=None)
    assert reader.identity(record, [], [], 8, admission, spans[:1]).state == "create"
    assert reader.identity(record, [], [], 8, admission, spans[1:]).entity_id == "a"
    edge = SimpleNamespace(edge_id="order", from_node_id="start", to_node_id="end")
    def link(key):
        _, facts = reader.edge(key,"a",precedence=True)
        return worker.recap_precedence_operation(edge,{"start":(key,"event"),"end":("a","event")},None,facts)
    with pytest.raises(ValueError,match="precedence_would_create_cycle"):
        link("c")
    assert link("d").target.durable_object_id == "a"


@pytest.mark.parametrize("edit_earlier", [False, True])
def test_two_saved_pages_hold_every_revision(
    application_state_dsn, native_core_dsn, tmp_path, monkeypatch, edit_earlier,
):
    from application_state.content import pages
    from apps.live_control_server.services import corpus_support as support

    first, latest, fence, repo = _claim_pages(tmp_path, monkeypatch, native_core_dsn)
    earlier = first
    active = latest
    space, campaign, binding = first.world_id, fence.campaign, fence.binding
    groups = tuple(
        (_span(native.get_committed_page_snapshot(tmp_path, page.document_id).markdown.encode(), passage),)
        for page, passage in ((active, b"Nera returned the token"), (earlier, b"Nera received a token"))
    )
    context, refs = support.register(repo, fence, groups)
    assert len(refs) == 2
    assert support.register(repo, fence, groups) == (context, refs)
    with pytest.raises(ValueError, match="support set"):
        support.register(repo, replace(fence, pages=(first, first)), groups)
    with pytest.raises(native.NativeWorldSourceAdmissionError):
        support.register(repo, replace(fence, storage_owners=(campaign, campaign)), groups)
    with pytest.raises(ValueError, match="campaign"):
        support.register(repo, replace(fence, campaign="other"), groups)
    with pytest.raises(ValueError, match="recap order"):
        support.register(repo, replace(fence, pages=(first, latest), storage_owners=(space, campaign)), groups[::-1])
    with psycopg.connect(application_state_dsn) as conn:
        work_id, = conn.execute(
            "SELECT max(work_id) FROM ingest.document_revision_work WHERE source_id=%s", (active.document_id,)
        ).fetchone()
    head = document.current(repo, binding)
    meta = worker._metadata(refs, None, head.graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA)
    record = SimpleNamespace(node_id="nera", node_type="character", label="Nera")
    operations = worker._node_operations(record, None, meta, identity_scope=(), supported_summary=None)
    row = PublicationCandidate(work_id, "node", "nera", "test", "Nera", "deferred", 0, {}, binding["binding_version"])
    prepared = worker.prepare_automatic_candidate(repo, context, row, operations, refs, binding=binding, assessment={})
    packet = read_publication_candidates(work_id)["node", "nera"]
    assert packet.payload["parent"] == prepared.payload["parent"]
    with pytest.raises(ValueError, match="reviewed saved revisions"):
        worker.commit_automatic_candidate(repo, packet, binding=binding, source_fence=replace(fence, pages=(latest,)))
    if edit_earlier:
        snapshot = pages.snapshot_page(earlier.document_id, world_id=space)
        pages.commit_page(
            earlier.document_id, "Nera refused the token.\n", world_id=space,
            expected_revision=first.loaded_revision, expected_working_copy_revision=snapshot.working_copy_revision,
        )
        with pytest.raises(native.NativeWorldSourceAdmissionError):
            worker.commit_automatic_candidate(repo, packet, binding=binding, source_fence=fence)
        assert document.current(repo, binding).revision_id == head.revision_id
        return
    from apps.live_control_server.services import automatic_markdown_commit as commit
    with monkeypatch.context() as patch:
        def lost(*args, **kwargs):
            raise ConnectionError("lost journal response")
        patch.setattr(commit, "save_publication_candidate", lost)
        with pytest.raises(ConnectionError, match="lost journal"):
            worker.commit_automatic_candidate(repo, packet, binding=binding, source_fence=fence)
    saved_head = document.current(repo, binding).revision_id
    assert saved_head != head.revision_id
    saved = worker.commit_automatic_candidate(repo, packet, binding=binding, source_fence=lambda: pytest.fail("retry"))
    assert saved.state == "published"
    assert saved.payload["result"]["child_revision_id"] == document.current(repo, binding).revision_id == saved_head


def test_claim_campaign_readback(
    application_state_dsn, native_core_dsn, tmp_path, monkeypatch
):
    from apps.live_control_server.services import corpus_claim_writer
    from apps.live_control_server.services.automatic_markdown_commit import PRODUCER
    from apps.live_control_server.services.automatic_record_identity import select
    from graph_memory.extraction.corpus_reader import reader
    from tests.test_corpus_reader import claim, response

    first, latest, fence, repo = _claim_pages(tmp_path, monkeypatch, native_core_dsn)
    binding = fence.binding

    def source(page, session):
        snapshot = native.get_committed_page_snapshot(tmp_path, page.document_id)
        return reader.Source(
            page.world_id,
            "voyage",
            page.document_id,
            str(page.loaded_revision),
            page.body_sha256,
            session,
            True,
            snapshot.markdown,
        )

    def extract(session):
        outputs = iter(
            [
                response({"needs": []}),
                response(
                    {
                        "records": [
                            claim(
                                actor="Nera",
                                predicate="returned",
                                target="token",
                                reporter="Sol",
                                now=[f"{session}.1"],
                                past=["1.1"],
                                answers=[],
                                text="Nera returned the token she received.",
                                uncertainty="Return location uncertain",
                            )
                        ],
                        "decisions": [],
                    }
                ),
            ]
        )
        return reader.read(
            source(latest, session), [source(first, 1)], respond=lambda _: next(outputs)
        )

    with pytest.raises(ValueError, match="Source session differs"):
        corpus_claim_writer.prepare(repo, fence, extract(3), "0", "test:wrong-session")
    result = extract(2)
    with pytest.raises(ValueError, match="extra saved document"):
        corpus_claim_writer.prepare(
            repo, replace(fence, pages=(latest,)), result, "0", "test:missing"
        )
    changed = replace(
        result,
        passages={**result.passages, "1.1": replace(result.passages["1.1"], start=3)},
    )
    with pytest.raises(ValueError, match="coordinates"):
        corpus_claim_writer.prepare(repo, fence, changed, "0", "test:stale")
    context, packet = corpus_claim_writer.prepare(
        repo, fence, result, "0", "test:statement"
    )
    saved = document.commit(
        repo, binding, context, packet, fence, PRODUCER, "test:statement"
    )
    key = saved.object_results[0].durable_object_id
    _, assertions, _ = select(repo, binding, "voyage")._subject(key)
    (summary,) = [a for a in assertions if a.predicate == "dnd5e:summary"]
    assert summary.value.value.startswith("Historical connection · Reported · Sol")
    structured = summary.metadata.domain_metadata[0].payload
    assert structured["statement"]["uncertainty"] == "Return location uncertain"
    assert structured["earlier"] == tuple(
        context["companion_documents"][0]["evidence_ref_ids"]
    )
    assert set(structured["current"] + structured["earlier"]) == set(
        summary.metadata.evidence_ref_ids
    )
    for other in ("other", None):
        _, assertions, _ = select(repo, binding, other)._subject(key)
        assert not assertions


def _claim_pages(tmp_path, monkeypatch, native_core_dsn, *, timeline_campaign=None):
    from application_state.content import pages
    from apps.live_control_server.services import corpus_support as support

    monkeypatch.setattr(native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    world, earlier = _committed_source(tmp_path, markdown="Nera received a token at the harbor.\n")
    space = world.world_id
    campaign = "voyage"

    def recap(page, session, owner):
        saved = pages.snapshot_page(page.document_id, world_id=space)
        pages.update_page(
            page.document_id, world_id=space, expected_revision=page.revision,
            metadata=saved.metadata.model_copy(update={"document_class": "recap"}),
            recap_campaign_id=campaign, recap_session=session,
        )
        selected = native.get_committed_page_snapshot(tmp_path, page.document_id)
        return native.admit_native_world_source(
            tmp_path, page.document_id, expected_revision=selected.loaded_revision,
            expected_body_sha256=selected.content_sha256, expected_campaign_id=owner,
        )

    first = recap(earlier, 1, space)
    repo = worker.native.repository()
    if timeline_campaign:
        from tests import test_native_recap_event_placement as timeline
        monkeypatch.setattr(timeline, "SPACE_ID", space)
        monkeypatch.setattr(timeline, "META", {k:v for k,v in timeline.META.items() if k!="standing"} | {"lifecycle":"active"})
        timeline._declare_campaign(SimpleNamespace(repo=repo, body={}), 1,
                                   alternate_timeline=True, campaign_id=timeline_campaign)
    convert_lane(repo.record_database, space, repo.get_head(space).head_revision_id)
    _, active = _committed_source(
        tmp_path, world=world, provisioned=True, markdown="Nera returned the token she received.\n",
        campaign_id=campaign,
    )
    latest = recap(active, 2, campaign)
    binding = worker.native.binding(space)
    def authorize(managed, selected):
        assert managed == selected == space
    fence = support.SavedPages(tmp_path, binding, (latest, first), (campaign, space), campaign, authorize)
    return first, latest, fence, repo


@pytest.mark.parametrize("mode", ["legacy_profile", "legacy_retry", "single", "catalog", "window_refresh", "cycle", "cycle_v1", "legacy_repair", "legacy_safe", "repair", "repair_interrupted", "repair_unknown", "dependent_refresh", "title_refresh", "format_reuse", "text_change", "subject_change", "earlier_edit", "restore_bytes", "visibility", "earlier_restore", "review_journal", "archive"])
def test_reserved_corpus_worker(application_state_dsn, native_core_dsn, tmp_path, monkeypatch, mode):
    cycle = mode in ("cycle", "cycle_v1", "legacy_repair", "legacy_safe", "repair", "repair_interrupted", "repair_unknown", "dependent_refresh", "title_refresh")
    if mode not in ("legacy_profile", "legacy_retry"):
        from graph_memory.vnext.domain_runtime import dungeonbuddy_dnd5e_manual_profile, dungeonbuddy_world_domain_contract
        monkeypatch.setattr(native, "_genesis_descriptors", lambda: (
            dungeonbuddy_world_domain_contract(), dungeonbuddy_dnd5e_manual_profile()))
    from uuid import uuid4
    from application_state.ingest import processing_operation as ops
    from apps.live_control_server.services import automatic_markdown_reader as worker_entry
    from apps.live_control_server.services import corpus_worker, document_readiness, recap_ingest_context
    from apps.live_control_server.services.managed_world_graph_projection import resolve_managed_world_binding
    from apps.live_control_server.services import hosted_native_graph_access
    from tests.test_corpus_reader import response, statement

    monkeypatch.setattr(native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    world, page = _committed_source(tmp_path, markdown="Fin may be a ghost.\n")
    admission = _admit(tmp_path, page.document_id)
    space = world.world_id
    repo = worker.native.repository()
    convert_lane(repo.record_database, space, admission.published_revision_id)
    binding = resolve_managed_world_binding(space)
    monkeypatch.setattr(hosted_native_graph_access, "_owned_world", lambda subject, world: None)
    from application_state.content import pages
    if mode == "single":
        for label,owner,subject in (("Unready",space,None),("Foreign","elsewhere","owner"),("Unrelated",space,"other")):
            earlier=pages.create_page(world_id=space,title=label,campaign_id=owner,require_processing_intent=True,
                metadata=pages.PageMetadata(document_class="lore"))
            earlier_id=str(earlier.page.work_object_id)
            prior,prior_rev=pages.commit_page(earlier_id,label+" SECRET.\n",world_id=space,
                expected_revision=earlier.page.object_revision,expected_working_copy_revision=None)
            if subject:
                document_readiness.request_processing(
                    world_id=space,document_id=earlier_id,expected_revision=prior.page.object_revision,
                    expected_content_sha256=prior_rev.content_sha256,kind="worldbuilding",campaign_id=owner,
                    request_id=uuid4(),subject=subject,binding_token=recap_ingest_context.recap_binding_token(binding))
    if mode == "window_refresh":
        extra = pages.create_page(world_id=space, title="Earlier", campaign_id=space,
            require_processing_intent=True, metadata=pages.PageMetadata(document_class="lore"))
        extra_id = str(extra.page.work_object_id)
        def authorize_extra(text):
            state = pages.snapshot_page(extra_id, world_id=space)
            page_state, revision = pages.commit_page(extra_id, text, world_id=space,
                expected_revision=state.page.object_revision,
                expected_working_copy_revision=state.working_copy_revision)
            document_readiness.request_processing(
                world_id=space, document_id=extra_id, expected_revision=page_state.page.object_revision,
                expected_content_sha256=revision.content_sha256, kind="worldbuilding", campaign_id=space,
                request_id=uuid4(), subject="owner", binding_token=recap_ingest_context.recap_binding_token(binding))
        monkeypatch.setenv("DMB_CORPUS_READER", "v1.1")
        authorize_extra("large " * 6000)
    draft=pages.create_page(world_id=space,title="Fin",campaign_id=space,require_processing_intent=True,
        metadata=pages.PageMetadata(document_class="lore"))
    doc=str(draft.page.work_object_id)
    saved,rev=pages.commit_page(doc,"Fin may be a ghost.\nFin knows Ash.\n", world_id=space, expected_revision=draft.page.object_revision,
        expected_working_copy_revision=pages.snapshot_page(doc,world_id=space).working_copy_revision)
    monkeypatch.setenv("DMB_CORPUS_READER","v1.1")
    request = dict(
        world_id=space, document_id=doc, expected_revision=saved.page.object_revision,
        expected_content_sha256=rev.content_sha256, kind="worldbuilding",campaign_id=space,
        request_id=uuid4(),subject="owner",binding_token=recap_ingest_context.recap_binding_token(binding),
    )
    if mode == "legacy_profile":
        with pytest.raises(document_readiness.CorpusProfileRequired):
            document_readiness.request_processing(**request)
        return
    with monkeypatch.context() as admission:
        if mode == "legacy_retry":
            admission.setattr(corpus_worker, "supports_topology", lambda *args: True)
        job = document_readiness.request_processing(**request)
    if mode == "legacy_retry":
        # A pre-deployment reservation already has a pinned unversioned plan.
        run = str(ops.get_operation(job.work_id)["operation_id"])
        plan = corpus_worker.digest([corpus_worker.PROFILE, run, binding.binding_version, "expected"])
        corpus_worker.journal.save_publication_assessment(job.work_id, plan, {"keys": ["claim:A1"]})
        assert document_readiness.request_processing(**request).work_id == job.work_id
    monkeypatch.setenv("DMB_CORPUS_READER", "legacy")
    retry = document_readiness.request_processing(
        world_id=space, document_id=doc, expected_revision=saved.page.object_revision,
        expected_content_sha256=rev.content_sha256, kind="worldbuilding", campaign_id=space,
        request_id=uuid4(), subject="owner", binding_token=recap_ingest_context.recap_binding_token(binding),
    )
    assert retry.work_id == job.work_id
    assert ops.get_operation(job.work_id)["profile"] == corpus_worker.PROFILE
    calls=[]
    def fake(req):
        calls.append(req)
        assert "SECRET" not in req["input"]
        assert "Earlier documents\nW1.1 Fin may be a ghost." in req["input"]
        assert "Current document\nW2.1 Fin may be a ghost." in req["input"]
        if cycle:
            return response({"brief":"Fin", "assertions":[
                statement("A1", evidence=["W2.1"], links=[] if mode=="legacy_safe" else ["A2"]),
                statement("A2", evidence=["W2.2","W1.1"], links=["A1"], entities=["Ash"], proposition="Fin knows Ash.")]})
        if mode == "format_reuse":
            return response({"brief":"Fin", "assertions":[statement("A1", evidence=["W2.1","W2.2","W1.1"])]})
        return response({"brief":"Fin", "assertions":[statement("A1", evidence=["W2.1","W1.1"])]})
    monkeypatch.setattr(corpus_worker,"respond",fake)
    if cycle:
        from apps.live_control_server.integrations.worldkeeper import corpus_topology
        groups = corpus_topology._object_groups
        monkeypatch.setattr(corpus_topology, "_object_groups", lambda findings, limit: groups(findings, 2))
        if mode in ("cycle_v1","legacy_repair","legacy_safe"):
            run = str(ops.get_operation(job.work_id)["operation_id"])
            plan = corpus_worker.digest([corpus_worker.PROFILE, run, binding.binding_version, "expected"])
            keys = [corpus_topology._key("corpus-batch-v1", [x], [] if mode=="legacy_safe" and x=="A1" else [y])
                    for x,y in (("A1","A2"), ("A2","A1"))]
            corpus_worker.journal.save_publication_assessment(job.work_id, plan, {
                "layout":"topology-v1",
                "keys":[prefix+k for prefix in ("objects:", "proposals:") for k in keys if not (mode=="legacy_safe" and prefix=="proposals:" and k==keys[0])],
                "reviews":corpus_worker.editorial.digest({}),
            })
    with monkeypatch.context() as patch:
        def lost(*args,**kwargs):
            raise ConnectionError("lost app response")
        patch.setattr(corpus_worker.commit,"save_publication_candidate",lost)
        with pytest.raises(ConnectionError,match="lost app"):
            worker_entry.read_markdown_import(tmp_path,job)
    original_manifest=corpus_worker._manifest
    def changed_history(*args):
        raise ValueError("Corpus history changed")
    if not cycle:
        monkeypatch.setattr(corpus_worker, "_manifest", changed_history)
    assert worker_entry.read_markdown_import(tmp_path,job)
    assert len(calls)==1
    assert ops.get_operation(job.work_id)["state"]=="finished"
    from apps.live_control_server.services.corpus_input_comparison import compare_completed, InputComparison
    def compare():
        return compare_completed(binding=binding, subject="owner")
    assert compare_completed(binding=binding, subject="other") == ()
    assert compare() == (InputComparison(job.work_id, True, True),)
    assert len(calls) == 1
    if mode == "catalog":
        from application_state.ingest import reference_catalog
        from application_state.ingest.reference_history import earlier_pages

        monkeypatch.setenv("DMB_CORPUS_READER", "v1.1")
        monkeypatch.setattr(corpus_worker, "_manifest", original_manifest)
        def capture(req):
            calls.append(req)
            text = req["input"].split("Current document\n")[1]
            return response({"brief":"Fin", "assertions":[statement("A1", evidence=[text.split()[0]])]})

        monkeypatch.setattr(corpus_worker, "respond", capture)

        def add(label):
            draft = pages.create_page(world_id=space, title=label, campaign_id=space,
                require_processing_intent=True, metadata=pages.PageMetadata(document_class="lore"))
            ident = str(draft.page.work_object_id)
            ready, content = pages.commit_page(ident, label + " may be a ghost.\n", world_id=space,
                expected_revision=draft.page.object_revision, expected_working_copy_revision=None)
            reserved = document_readiness.request_processing(**{**request, "document_id":ident,
                "request_id":uuid4(), "expected_revision":ready.page.object_revision,
                "expected_content_sha256":content.content_sha256})
            assert worker_entry.read_markdown_import(tmp_path, reserved)
            return ident, reserved

        a, first = add("First")
        b, second = add("Second")
        options = dict(world=space, subject="owner", binding=request["binding_token"],
                       profile=corpus_worker.PROFILE)
        catalog = [(b,second.work_id,[]),(a,first.work_id,[]),(doc,job.work_id,[b,a])]
        with psycopg.connect(application_state_dsn) as conn:
            with pytest.raises(ValueError,match="active binding"):
                reference_catalog.install(conn, **{**options, "binding":"expired"}, entries=catalog)
            with pytest.raises(ValueError,match="arrival order"):
                reference_catalog.install(conn, **options, entries=list(reversed(catalog)))
            with pytest.raises(ValueError,match="selection in arrival order"):
                reference_catalog.install(conn, **options, entries=catalog[:2]+[(doc,job.work_id,[a,b])])
            with pytest.raises(ValueError,match="Unverified"):
                reference_catalog.install(conn, **options, entries=catalog[:2]+[(doc,-1,[])])
            assert reference_catalog.selections(conn, **options) is None
            reference_catalog.install(conn, **options, entries=catalog)
            reference_catalog.install(conn, **options, entries=catalog)
            with pytest.raises(ValueError,match="already installed"):
                reference_catalog.install(conn, **options, entries=catalog[:2])
        assert not earlier_pages(first,ops.get_operation(first.work_id),None)
        op = ops.get_operation(job.work_id)
        assert [r[0] for r in earlier_pages(job,op,None)] == [b,a]
        assert [r[0] for r in earlier_pages(job,op,[a])] == [a]
        assert not earlier_pages(job,op,[])
        assert compare()[0] == InputComparison(job.work_id,False,False)
        state = pages.snapshot_page(doc,world_id=space)
        ready,content = pages.commit_page(doc,"Fin may be a ghost.\nNew text.\n",world_id=space,
            expected_revision=state.page.object_revision,
            expected_working_copy_revision=state.working_copy_revision)
        new = document_readiness.request_processing(**{**request,"request_id":uuid4(),
            "expected_revision":ready.page.object_revision,"expected_content_sha256":content.content_sha256})
        assert worker_entry.read_markdown_import(tmp_path,new)
        assert "Earlier documents\nW1.1 Second may be a ghost.\nW2.1 First may be a ghost." in calls[-1]["input"]
        assert "Current document\nW3.1 Fin" in calls[-1]["input"]
        assert compare()[-1] == InputComparison(new.work_id,True,True)
        other, later = add("Later")
        assert [r[0] for r in earlier_pages(later,ops.get_operation(later.work_id),None)] == [doc,a,b]
        assert [r[0] for r in earlier_pages(new,ops.get_operation(new.work_id),None)] == [b,a]
        state = pages.snapshot_page(b, world_id=space)
        pages.commit_page(b,"No longer approved.\n",world_id=space,
            expected_revision=state.page.object_revision,
            expected_working_copy_revision=state.working_copy_revision)
        assert [r[0] for r in earlier_pages(new,ops.get_operation(new.work_id),None)] == [a]
        assert not earlier_pages(new,ops.get_operation(new.work_id),[b])
        return
    if mode == "window_refresh":
        monkeypatch.setenv("DMB_CORPUS_READER", "v1.1")
        authorize_extra("Short enough to enter the request.")
        assert compare() == (InputComparison(job.work_id, False, False),)
        assert len(calls) == 1
        assert ops.get_operation(job.work_id)["state"] == "finished"
        from apps.live_control_server.services import corpus_input_comparison
        monkeypatch.setattr(corpus_input_comparison, "_requests", lambda *args: {})
        assert compare() == (InputComparison(job.work_id, None, None),)
        return
    if mode == "legacy_retry":
        row, = read_publication_candidates(job.work_id).values()
        assert row.state == "published" and row.candidate_id == "claim:A1"
        return
    from application_state.ingest.role_publication import current_graph, evidence_gaps
    from graph_memory.extraction.corpus_reader.identity import Decision
    def graph(*decisions):
        with psycopg.connect(application_state_dsn) as conn:
            return current_graph(conn, world=space, native_world=binding.native_world_id,
                                 version=binding.binding_version, additions=decisions)
    with psycopg.connect(application_state_dsn) as conn:
        assert not evidence_gaps(conn, world=space, native_world=binding.native_world_id,
                                 version=binding.binding_version)
    snapshot = graph()
    assert len(snapshot.roles) == (2 if cycle else 1)
    fin = next(link.endpoint for link in snapshot.roles.values()
               if link.endpoint.occurrence.surface == "Fin")
    if mode in ("format_reuse", "text_change", "subject_change"):
        monkeypatch.setattr(corpus_worker, "_manifest", original_manifest)
        monkeypatch.setenv("DMB_CORPUS_READER", "v1.1")
        before = pages.snapshot_page(doc, world_id=space)
        text = "Fin may be a ghost.\r\nFin knows Ash.\r\n\r\n"
        if mode == "text_change":
            text += "A new arrival.\n"
        updated, revision = pages.commit_page(
            doc, text, world_id=space, expected_revision=before.page.object_revision,
            expected_working_copy_revision=before.working_copy_revision)
        next_job = document_readiness.request_processing(**{
            **request, "request_id": uuid4(), "expected_revision": updated.page.object_revision,
            "subject": "other" if mode == "subject_change" else "owner",
            "expected_content_sha256": revision.content_sha256})
        assert next_job.work_id != job.work_id
        read = corpus_worker._read
        def checked_read(*args):
            result = read(*args)
            span = result.passages["W2.2"]
            # Saved pages canonicalize CRLF before admission.
            assert span.source.digest == revision.content_sha256
            assert span.start == len("Fin may be a ghost.\n")
            assert revision.markdown.encode()[span.start:span.end] == b"Fin knows Ash."
            return result
        monkeypatch.setattr(corpus_worker, "_read", checked_read)
        assert worker_entry.read_markdown_import(tmp_path, next_job)
        assert len(calls) == (1 if mode == "format_reuse" else 2)
        link, = graph().roles.values()
        assert link.endpoint.text == fin.text
        assert set(link.endpoint.evidence) - set(fin.evidence)
        return
    decision = Decision("test-fin",fin.occurrence,"entity/Fin","review")
    approved = graph(decision)
    assert graph() == approved
    assert approved.identities[space,None,"entity/Fin"][0].endpoint == fin
    from dataclasses import replace as changed
    assert fin.text=="Fin may be a ghost."
    pos=fin.text.index("ghost")
    mention=changed(fin.occurrence,surface="ghost",key=changed(
        fin.occurrence.key,role="mention:text",start=pos,end=pos+5))
    from application_state.ingest import role_decisions
    from graph_memory.extraction.corpus_reader import role_graph

    build_mentions = role_graph.mention_sources
    builds = []

    def count_mentions(endpoints):
        builds.append(endpoints)
        return build_mentions(endpoints)

    with monkeypatch.context() as patch:
        patch.setattr(role_graph, "mention_sources", count_mentions)
        # Count the replay-side import too if replay builds its own index.
        if hasattr(role_decisions, "mention_sources"):
            patch.setattr(role_decisions, "mention_sources", count_mentions)
        cited = graph(Decision("ghost", mention, "type/ghost", "literal mention only"))
        assert len(builds) == 1
        assert graph() == cited
        assert len(builds) == 2
        assert builds[0] == builds[1] and builds[0] is not builds[1]
    assert cited.identities==approved.identities
    assert cited.mentioned_by[space,None,"type/ghost"]==cited.mentions[fin.claim]
    assert cited.mentions[fin.claim][0].evidence==fin.evidence
    with pytest.raises(ValueError,match="Stale occurrence"):
        graph(Decision("wrong",changed(mention,surface="ghoul"),"type/ghoul","bad"))
    if cycle:
        withdrawn=graph(Decision("withdraw-ghost",mention,None,"review",("ghost",)))
        assert not withdrawn.mentioned_by and withdrawn.identities==approved.identities
        history, = withdrawn.mentions[fin.claim]
        assert history.assignment.disposition == "withdrawn" and history.assignment.identity is None
    if cycle:
        rows = list(read_publication_candidates(job.work_id).values())
        assert len(rows)==(3 if mode=="legacy_safe" else 4) and all(r.state=="published" for r in rows)
        assert len([r for r in rows if r.candidate_id.startswith("proposals:")])==(1 if mode=="legacy_safe" else 2)
        from apps.live_control_server.services.automatic_record_identity import select
        reader = select(repo, worker.native.binding(space), None)
        ids = [obj["durable_object_id"] for r in rows for obj in r.payload["result"]["object_results"]]
        assert len(set(ids)) == len(ids) == 4
        claims, names, directed = {}, {}, []
        summary_refs, link_refs = {}, {}
        for obj in ids:
            identities, assertions, _ = reader._subject(obj)
            if not any(a.predicate == "dnd5e:summary" for a in assertions):
                assert identities == ()
            for a in assertions:
                if a.predicate == "dnd5e:summary":
                    claims[obj] = a.metadata.domain_metadata[0].payload["local_id"]
                    summary_refs[obj] = set(a.metadata.evidence_ref_ids)
                if a.predicate == "dnd5e:name":
                    names[obj] = a.value.value
                if a.predicate == "dnd5e:associated_with":
                    assert a.metadata.evidence_ref_ids
                    directed.append((a.subject_entity_id, a.metadata.domain_metadata[0].payload, a.value.entity_id))
                    link_refs[a.subject_entity_id, a.value.entity_id] = set(a.metadata.evidence_ref_ids)
        assert {claims[x]: len(refs) for x, refs in summary_refs.items()} == {"A1": 1, "A2": 2}
        for x, meta, y in directed:
            expected = summary_refs[x] | summary_refs[y] if meta["kind"] == "proposal" and mode not in ("cycle_v1","legacy_repair","legacy_safe") else summary_refs[x]
            assert link_refs[x,y] == expected
        assert sorted((claims[x], claims[y]) for x, meta, y in directed
                      if meta["kind"] == "proposal") == ([("A2","A1")] if mode=="legacy_safe" else [("A1","A2"), ("A2","A1")])
        assert sorted((claims[x], meta["role"], names[y]) for x, meta, y in directed
                      if meta["kind"] == "role") == [("A1","about","Fin"), ("A2","about","Ash")]
        assert set(snapshot.claims) == set(claims)
        assert all((x in snapshot.claims and snapshot.roles[y].endpoint.claim==x)
                   for x,meta,y in directed if meta["kind"]=="role")
        if mode in ("repair","repair_interrupted"):
            def read_window(respond):
                with pages.page_read_snapshot() as conn:
                    saved = pages.saved_page_in_transaction(conn, doc, world_id=space)
                    active, earlier, owners = corpus_worker._inputs(
                        job, saved, ops.get_operation(job.work_id), snapshot=conn)
                return corpus_worker.reader.read(active, earlier, respond=respond), owners

        if mode in ("legacy_repair","legacy_safe"):
            from apps.live_control_server.services import corpus_repair_publication as repair
            from apps.live_control_server.integrations.worldkeeper.corpus_repair import comparison
            op = ops.get_operation(job.work_id)
            with pages.page_read_snapshot() as conn:
                saved = pages.saved_page_in_transaction(conn,doc,world_id=space)
                active, earlier, owners = corpus_worker._inputs(job,saved,op,snapshot=conn)
            result = corpus_worker.reader.read(active,earlier,respond=fake)
            known = {f.local_id:f for f in result.admission.findings}
            ids_by_local = {v:k for k,v in claims.items()}
            supplement = {}
            for row in rows:
                for locator,c in row.payload["assessment"]["corpus_roles_v1"]["claims"].items():
                    f = known[c["local"]]
                    supplement[locator] = dict(object=ids_by_local[f.local_id],
                        fingerprint=c["fingerprint"], comparison=comparison(result,f),
                        targets=[ids_by_local[t] for t in f.related])
            scope = [job.work_id,str(op["operation_id"]),binding.binding_version,binding.native_world_id]
            with psycopg.connect(application_state_dsn) as conn, conn.cursor() as cur:
                with pytest.raises(ValueError,match="Missing verified"):
                    repair._require_complete(cur,job.work_id,binding.binding_version,binding.native_world_id)
            corpus_worker.journal.save_publication_assessment(job.work_id,repair.legacy_key(*scope),
                dict(scope=scope,legacy_comparisons_v1=supplement))
            with psycopg.connect(application_state_dsn) as conn, conn.cursor() as cur:
                assert repair._require_complete(cur,job.work_id,binding.binding_version,binding.native_world_id)==supplement
            with pytest.raises(ValueError,match="Mismatched legacy"):
                repair._supplement(c,locator,"wrong-object",supplement,set())
        if mode in ("cycle", "legacy_repair", "legacy_safe", "dependent_refresh", "repair", "repair_interrupted", "repair_unknown"):
            earlier_doc = str(page.document_id)
            before = pages.snapshot_page(earlier_doc, world_id=space)
            pages.commit_page(earlier_doc, "Earlier statement retracted.\n", world_id=space,
                expected_revision=before.page.object_revision,
                expected_working_copy_revision=before.working_copy_revision)
            assert set(graph().claims) == {fin.claim}
            _, remaining, _ = reader._subject(fin.claim)
            assert any(a.predicate == "dnd5e:summary" for a in remaining)
            assert any(a.predicate == "dnd5e:associated_with" and
                       a.metadata.domain_metadata[0].payload["kind"] == "proposal"
                       for a in remaining) == (mode == "legacy_repair")
            with psycopg.connect(application_state_dsn) as conn:
                gap, = evidence_gaps(conn, world=space, native_world=binding.native_world_id,
                                     version=binding.binding_version)
                assert (gap.document, gap.sources, claims[gap.claim]) == (doc, (earlier_doc,), "A2")
        if mode in ("legacy_repair","legacy_safe"):
            from apps.live_control_server.services import corpus_repair_worker as scheduler
            if mode == "legacy_safe":
                monkeypatch.setenv("DMB_CORPUS_READER","v1.1")
                monkeypatch.setenv("DMB_CORPUS_REPAIR_WORLD",space)
                def updated_answer(req):
                    assert "Earlier statement retracted" in req["input"]
                    return response({"brief":"Fin","assertions":[
                        statement("A1",evidence=["W2.1"]),
                        statement("A2",evidence=["W2.2"],links=["A1"],entities=["Ash"],
                                  proposition="Fin knows Ash.")]})
                monkeypatch.setattr(corpus_worker,"respond",updated_answer)
                assert scheduler.scan(tmp_path)==1
                repaired=graph()
                assert len(repaired.claims)==2 and set(repaired.claims)&set(claims)=={fin.claim}
                assert repaired.identities==approved.identities
                assert scheduler.scan(tmp_path)==0
                return
            with pages.page_read_snapshot() as conn:
                saved = pages.saved_page_in_transaction(conn,doc,world_id=space)
                active, earlier, owners = corpus_worker._inputs(job,saved,op,snapshot=conn)
                with pytest.raises(ValueError,match="Legacy proposal"):
                    repair.prior_snapshot(conn, worker.native.binding(space),job.work_id,
                        active,earlier,owners,{gap.claim})
            monkeypatch.setenv("DMB_CORPUS_READER","v1.1")
            monkeypatch.setenv("DMB_CORPUS_REPAIR_WORLD",space)
            previous=len(calls)
            assert scheduler.scan(tmp_path)==0 and len(calls)==previous
            # An incomplete supplement must not bypass the independent Core check.
            with monkeypatch.context() as patch:
                complete = repair._require_complete
                def missing_targets(*args):
                    return {k:dict(v,targets=[]) for k,v in complete(*args).items()}
                patch.setattr(repair,"_require_complete",missing_targets)
                current_job = scheduler.document_work.current_markdown_reader_work(space,job.source_id)
                with pytest.raises(ValueError,match="Native relationship still points"):
                    scheduler._process(tmp_path,current_job,worker.native.binding(space),{gap.claim})
                assert len(calls) == previous
            return
        if mode == "repair_unknown":
            from apps.live_control_server.services import corpus_repair_worker as scheduler
            monkeypatch.setenv("DMB_CORPUS_READER", "v1.1")
            monkeypatch.setenv("DMB_CORPUS_REPAIR_WORLD", space)
            attempts = []
            def unknown(req):
                attempts.append(req)
                raise ConnectionError("unknown model result")
            monkeypatch.setattr(corpus_worker, "respond", unknown)
            with monkeypatch.context() as patch:
                def denied(*a, **kw):
                    raise PermissionError()
                patch.setattr(hosted_native_graph_access, "_owned_world", denied)
                assert scheduler.scan(tmp_path) == 0
                assert not attempts
            assert scheduler.scan(tmp_path) == 0
            assert scheduler.scan(tmp_path) == 0
            assert len(attempts) == 1
            assert set(graph().claims) == {fin.claim}
            return
        if mode in ("repair","repair_interrupted"):
            from apps.live_control_server.services import corpus_repair_publication as repair

            def edited(req):
                assert "Earlier statement retracted." in req["input"]
                return response({"brief":"Fin", "assertions":[
                    statement("A1", evidence=["W2.1"], links=["A2"]),
                    statement("A2", evidence=["W2.2","W1.1"], links=["A1"], entities=["Ash"],
                              proposition="Fin knows Ash.")]})

            refreshed, owners = read_window(edited)
            bound = worker.native.binding(space)
            def plan_after_edit(result, withdrawn):
                with psycopg.connect(application_state_dsn) as conn:
                    return repair.plan_from_snapshot(conn, bound, job.work_id, result, owners, withdrawn)
            with pytest.raises(ValueError,match="Stale repair gaps"):
                plan_after_edit(refreshed, {fin.claim})
            stale_claim, = (claim for row in rows for claim in
                row.payload["assessment"]["corpus_roles_v1"]["claims"].values()
                if claim["local"] == "A2")
            comparison = dict(stale_claim["comparison_v1"])
            with pytest.raises(ValueError,match="comparison pins"):
                repair._comparison_receipt(dict(stale_claim,comparison_v1=dict(
                    comparison, earlier=[["fabricated","1","unknown"]])), doc)
            comparison.pop("digest")
            with pytest.raises(ValueError,match="comparison digest"):
                repair._comparison_receipt(dict(stale_claim,comparison_v1=comparison),doc)
            plan = plan_after_edit(refreshed, {gap.claim})
            assert len(calls) == 1
            assert [r.durable_object_id for r in plan.retained] == [fin.claim]
            assert len(plan.batches) == 3
            receipts = list(plan.retained)

            def authorize(world, space_id=None):
                assert world == space and space_id in (None,binding.native_world_id)

            args = (tmp_path, repo, bound, job.work_id, plan, refreshed, owners, authorize, {gap.claim})
            source_pins, lines = repair._passage_pins(refreshed.passages)
            assert len(source_pins) == 2 and len(lines) == 3
            assert lines["W2.1"][0] == lines["W2.2"][0] == doc
            assert refreshed.active.markdown not in repr(source_pins)
            real_commit = repair.document.commit
            lost = set()

            def lose_reply(*params, **kw):
                result = real_commit(*params, **kw)
                if not kw.get("recover_only"):
                    assert params[-1] not in lost
                    lost.add(params[-1])
                    raise ConnectionError("lost repair receipt")
                return result

            with monkeypatch.context() as patch:
                patch.setattr(repair.document, "commit", lose_reply)
                for i in range(3):
                    with pytest.raises(ConnectionError, match="lost repair"):
                        repair.publish_batches(*args)
                    assert len(lost) == i + 1
                    assert graph().claims.keys() == {fin.claim}
                def unavailable(*args, **kwargs):
                    pytest.fail("Recovery must not readmit a source")
                patch.setattr(repair, "batch_fence", unavailable)
                identity, seal_key, additions = repair.publish_batches(*args)
                assert repair.publish_batches(*args) == (identity, seal_key, additions)
            receipts.extend(corpus_worker.CommittedObjectResult(**r)
                            for _, objects in additions for r in objects)
            current_reader = select(repo, bound, None)
            new_claim, = (r.durable_object_id for r in receipts
                          if any(r.client_op_id in m["claims"] for m,_ in additions))
            assert new_claim not in ids
            _, withdrawn, _ = current_reader._subject(gap.claim)
            assert not any(a.predicate == "dnd5e:summary" for a in withdrawn)
            expected_support = set()
            observed_support = []
            for x,y in ((fin.claim,new_claim),(new_claim,fin.claim)):
                _, facts, _ = current_reader._subject(x)
                links = [a for a in facts if a.predicate=="dnd5e:associated_with"
                         and a.metadata.domain_metadata[0].payload["kind"]=="proposal"]
                assert [a.value.entity_id for a in links] == [y]
                assert len(links[0].metadata.evidence_ref_ids) == 3
                summary, = (a for a in facts if a.predicate == "dnd5e:summary")
                assert len(summary.metadata.evidence_ref_ids) == (1 if x == fin.claim else 2)
                expected_support.update(summary.metadata.evidence_ref_ids)
                observed_support.append(set(links[0].metadata.evidence_ref_ids))
                role, = (a.value.entity_id for a in facts if a.predicate=="dnd5e:associated_with"
                         and a.metadata.domain_metadata[0].payload["kind"]=="role")
                if x == fin.claim:
                    assert names[role] == "Fin"
                else:
                    assert role not in ids
                    _, role_facts, _ = current_reader._subject(role)
                    assert [a.value.value for a in role_facts if a.predicate=="dnd5e:name"] == ["Ash"]
            assert observed_support == [expected_support, expected_support]
            from application_state.ingest.role_publication import finish_repair
            def finish(key=seal_key):
                with psycopg.connect(application_state_dsn) as conn:
                    finish_repair(conn, world=space, native_world=binding.native_world_id,
                        version=binding.binding_version, document=doc, work_id=job.work_id,
                        identity=identity, seal_key=key)
            with pytest.raises(ValueError, match="Missing completed repair"):
                finish("0"*64)
            assert set(graph().claims) == {fin.claim}
            finish()
            repaired = graph()
            assert set(repaired.claims) == {fin.claim,new_claim}
            assert repaired.identities == approved.identities
            finish()
            assert graph() == repaired
            with psycopg.connect(application_state_dsn) as conn:
                assert not evidence_gaps(conn, world=space,native_world=binding.native_world_id,
                                         version=binding.binding_version)
            state = pages.snapshot_page(earlier_doc, world_id=space)
            pages.commit_page(earlier_doc,"Earlier statement retracted. Again.\n",world_id=space,
                expected_revision=state.page.object_revision,
                expected_working_copy_revision=state.working_copy_revision)
            assert set(graph().claims) == {fin.claim}
            with pytest.raises(ValueError,match="Stale refreshed source"):
                plan_after_edit(refreshed, {new_claim})
            from apps.live_control_server.services import corpus_repair_worker as scheduler
            monkeypatch.setenv("DMB_CORPUS_READER","v1.1")
            monkeypatch.delenv("DMB_CORPUS_REPAIR_WORLD", raising=False)
            assert scheduler.scan(tmp_path) == 0
            monkeypatch.setenv("DMB_CORPUS_REPAIR_WORLD",space)
            attempts = []
            def refresh(req):
                attempts.append(req)
                return edited(req)
            monkeypatch.setattr(corpus_worker, "respond", refresh)
            with scheduler.document_work.claim_markdown_import_work(job) as acquired:
                assert acquired and scheduler.scan(tmp_path) == 0
            assert not attempts
            with monkeypatch.context() as patch:
                patch.setattr(corpus_worker.editorial, "digest", lambda _: "different-review-digest")
                assert scheduler.scan(tmp_path) == 0
                assert not attempts
            with monkeypatch.context() as patch:
                patch.setattr(repair.document, "commit", lose_reply)
                assert scheduler.scan(tmp_path) == 0
                assert len(attempts) == 1 and len(lost) == 4
            if mode == "repair_interrupted":
                # An unselected blank recap can change owners without changing the request.
                original_window = scheduler._window
                def extra_owner(*args):
                    a, earlier, owners, subject = original_window(*args)
                    return a, earlier, {**owners, "unselected":space}, subject
                with monkeypatch.context() as patch:
                    patch.setattr(scheduler, "_window", extra_owner)
                    with pytest.raises(ValueError, match="publication identity changed"):
                        scheduler._process(tmp_path, scheduler.document_work.current_markdown_reader_work(space, job.source_id), bound, {new_claim})
                assert len(attempts) == 1
                state = pages.snapshot_page(earlier_doc, world_id=space)
                pages.commit_page(earlier_doc,"Earlier statement retracted. Again. Third edit.\n",
                    world_id=space, expected_revision=state.page.object_revision,
                    expected_working_copy_revision=state.working_copy_revision)
                assert scheduler.scan(tmp_path) == 0
                assert len(attempts) == 1
                assert set(graph().claims) == {fin.claim}
                return
            assert scheduler.scan(tmp_path) == 1
            assert scheduler.scan(tmp_path) == 0
            assert len(attempts) == 1
            final = graph()
            assert len(final.claims) == 2 and set(final.claims) & set(repaired.claims) == {fin.claim}
            assert final.identities == approved.identities
            state = pages.snapshot_page(doc, world_id=space)
            updated = pages.update_page(doc, world_id=space,
                expected_revision=state.page.object_revision, title="Repaired Fin and Ash")
            monkeypatch.setenv("DMB_CORPUS_READER", "v1.1")
            alias = document_readiness.request_processing(**{**request,
                "expected_revision":updated.page.object_revision, "request_id":uuid4()})
            assert alias.completed and alias.work_id != job.work_id
            assert graph() == final
            state = pages.snapshot_page(doc, world_id=space)
            pages.commit_page(doc,"Replacement text.\n", world_id=space,
                expected_revision=state.page.object_revision,
                expected_working_copy_revision=state.working_copy_revision)
            assert not graph().claims
            return
        if mode in ("dependent_refresh", "title_refresh"):
            from application_state.errors import ApplicationStateConflictError
            monkeypatch.setenv("DMB_CORPUS_READER", "v1.1")
            prior = graph()
            assert document_readiness.request_processing(**request).work_id == job.work_id
            if mode == "dependent_refresh":
                with pytest.raises(ApplicationStateConflictError, match="evidence review"):
                    document_readiness.request_processing(**{**request, "request_id":uuid4()})
                assert graph() == prior
            for title in ("Fin and Ash", "Ash and Fin"):
                before = pages.snapshot_page(doc, world_id=space)
                updated = pages.update_page(doc, world_id=space,
                    expected_revision=before.page.object_revision, title=title)
                current = {**request, "expected_revision":updated.page.object_revision,
                           "request_id":uuid4()}
                with pytest.raises(ApplicationStateConflictError):
                    document_readiness.request_processing(**{**current, "subject":"other"})
                if mode == "dependent_refresh":
                    with pytest.raises(ApplicationStateConflictError, match="evidence review"):
                        document_readiness.request_processing(**current)
                    assert graph() == prior
                    return
                # A concurrent editor has changed the dependent source but has not
                # committed yet. Refuse this request before moving the ready key.
                earlier_doc = str(page.document_id)
                source = pages.snapshot_page(earlier_doc, world_id=space)
                with psycopg.connect(application_state_dsn) as editor:
                    editor.execute("SELECT 1")
                    pages.commit_page_in_transaction(editor, earlier_doc, "Revised.\n", world_id=space,
                        expected_revision=source.page.object_revision,
                        expected_working_copy_revision=source.working_copy_revision)
                    with pytest.raises(ApplicationStateConflictError, match="being edited"):
                        document_readiness.request_processing(**current)
                    editor.rollback()
                assert graph() == prior
                refreshed = document_readiness.request_processing(**current)
                assert refreshed.work_id != job.work_id and refreshed.completed
                assert graph() == prior
                assert ops.get_operation(refreshed.work_id)["run_id"] == str(ops.get_operation(job.work_id)["operation_id"])
                assert document_readiness.request_processing(**current) == refreshed
                assert not read_publication_candidates(refreshed.work_id)
                from apps.live_control_server.services.document_receipts import read_receipts
                receipt = read_receipts(space, doc, "owner", current["request_id"], defer_support=True)
                assert compare() == (InputComparison(refreshed.work_id, True, True),)
                assert receipt["current_revision"]
                assert receipt["receipt"]["state"] == "completed"
                assert receipt["receipt"]["publication"] == "published"
                assert receipt["receipt"]["revision"] == updated.page.object_revision
                alias = receipt["receipt"]
                assert alias["publication_origin_run_id"] == alias["run_id"] == str(ops.get_operation(job.work_id)["operation_id"])
                assert str(alias["operation_id"]) != alias["run_id"]
                assert len(calls) == 1
            # Changing the text must still reserve real work.
            state = pages.snapshot_page(doc, world_id=space)
            edited, revision = pages.commit_page(doc,"Fin may be a ghost.\nFin knows Ash.\nNew text.\n",
                world_id=space,expected_revision=state.page.object_revision,
                expected_working_copy_revision=state.working_copy_revision)
            new = document_readiness.request_processing(**{**request, "request_id":uuid4(),
                "expected_revision":edited.page.object_revision, "expected_content_sha256":revision.content_sha256})
            assert not new.completed
            assert worker_entry.read_markdown_import(tmp_path,new)
            assert len(calls)==2
            assert len(graph().claims)==2
            return
        # A review waiting for the binding lock must observe a concurrent page edit.
        from concurrent.futures import ThreadPoolExecutor
        import time
        with ThreadPoolExecutor(max_workers=1) as pool, psycopg.connect(application_state_dsn) as waiting:
            with psycopg.connect(application_state_dsn) as editor:
                editor.execute("SELECT 1 FROM workspace.world_native_binding WHERE world_id=%s FOR UPDATE", (space,))
                pending = pool.submit(current_graph, waiting, world=space,
                                      native_world=binding.native_world_id, version=binding.binding_version)
                deadline = time.monotonic() + 10
                while not editor.execute("SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s))",
                                         (waiting.info.backend_pid,)).fetchone()[0]:
                    assert time.monotonic() < deadline
                    time.sleep(0.02)
                pages.commit_page_in_transaction(editor, doc, "Changed.\n", world_id=space,
                    expected_revision=saved.page.object_revision,
                    expected_working_copy_revision=pages.snapshot_page(doc,world_id=space).working_copy_revision)
            assert not pending.result(timeout=10).roles
        return
    (row,) = read_publication_candidates(job.work_id).values()
    from apps.live_control_server.services.automatic_record_identity import select
    from apps.live_control_server.services import document_support_reconciliation as support

    def visible(endpoint):
        reader = select(repo, worker.native.binding(space), None)
        return [sorted(a.predicate for a in reader._subject(key)[1])
                for key in (endpoint.claim, endpoint.role_object)]

    assert len(fin.evidence)==2
    original=visible(fin)
    assert "dnd5e:summary" in original[0] and "dnd5e:associated_with" in original[0]
    assert original[1]==["dnd5e:name"]
    assert row.state == "published" and row.candidate_id.startswith("objects:")
    assert len(row.payload["result"]["object_results"]) == 2
    if mode == "archive":
        state = saved
        for status in ("discarded", "active"):
            state = pages.update_page(doc, world_id=space, expected_revision=state.page.object_revision,
                                      status=status)
            with psycopg.connect(application_state_dsn) as conn:
                assert not conn.execute(
                    "SELECT 1 FROM ingest.current_document_ingest_input WHERE source_id=%s", (doc,)
                ).fetchone()
            if status == "discarded":
                assert not graph().roles and visible(fin) == [[], []]
        assert visible(fin) == original
        assert graph() == cited
        assert len(calls) == 1
        return
    if mode == "review_journal":
        from types import MappingProxyType

        from application_state.ingest import role_read_cache
        from application_state.ingest.relation_reviews import current_snapshot
        from apps.live_control_server.services import native_graph_paths
        from apps.live_control_server.services.world_container_registry import create_world_container
        from graph_memory.extraction.corpus_reader.relations import Proof, Review
        from graph_memory.extraction.corpus_reader.role_candidates import RoleCandidate

        _roles = native_graph_paths._roles
        def snapshot(**kwargs):
            with psycopg.connect(application_state_dsn) as conn:
                return current_snapshot(conn, world=space, native_world=binding.native_world_id,
                                        version=binding.binding_version, **kwargs)
        proof = Proof(fin.claim, fin.occurrence.fingerprint, tuple(sorted(fin.evidence)))
        review = Review("proof", space, None, fin.claim, "episode_context", "scene", "review", proof)
        roles, relations = snapshot(reviews=[review])
        assert roles == cited and relations.by_claim[fin.claim] == (review,)
        selected = {"managed_world_id": space, "native_world_id": binding.native_world_id,
                    "binding_version": binding.binding_version}
        cached_graph, checked_relations, _ = _roles(selected)
        assert (cached_graph, checked_relations) == (roles, relations)
        assert _roles(selected)[0] is cached_graph

        empty_world, _ = _committed_source(
            tmp_path, world=create_world_container(name="Empty Corpus World"),
            markdown="A World without corpus claims.\n",
        )
        assert empty_world.world_id != space
        empty_binding = resolve_managed_world_binding(empty_world.world_id)
        empty_selected = {
            "managed_world_id": empty_world.world_id,
            "native_world_id": empty_binding.native_world_id,
            "binding_version": empty_binding.binding_version,
        }
        empty_graph = _roles(empty_selected)[0]
        assert not empty_graph.claims and not empty_graph.roles
        assert _roles(empty_selected)[0] is empty_graph
        assert _roles(selected)[0] is cached_graph
        assert snapshot() == snapshot(reviews=[review]) == (roles, relations)
        withdrawal = [("proof", "correction")]
        with pytest.raises(ValueError, match="Unsupported"):
            snapshot(reviews=[changed(review, identifier="bad", witness=changed(proof, evidence=()))],
                     withdrawals=withdrawal,
                     decisions=[Decision("withdraw-fin", fin.occurrence, None, "test", ("test-fin",))])
        assert snapshot() == (roles, relations)
        prior = snapshot(withdrawals=withdrawal)
        assert prior == snapshot() == snapshot(reviews=[review])
        assert prior[1].held == {"proof": "withdrawn"}
        same_graph, checked_relations, _ = _roles(selected)
        assert same_graph is cached_graph and checked_relations == prior[1]
        assert not prior[1].by_claim
        second = changed(review, identifier="new")
        assert snapshot(reviews=[second])[1].by_claim[fin.claim] == (second,)
        withdrawn_roles = graph(Decision("withdraw-ghost", mention, None, "review", ("ghost",)))
        refreshed_graph = _roles(selected)[0]
        assert refreshed_graph is not cached_graph and refreshed_graph == withdrawn_roles
        assert not refreshed_graph.mentioned_by
        assert _roles(selected)[0] is refreshed_graph
        with monkeypatch.context() as patch:
            patch.setattr(role_read_cache, "_MAX_INPUT_BYTES", 0)
            bypass = _roles(selected)[0]
            assert bypass == refreshed_graph and bypass is not refreshed_graph

        project_checked_snapshot = role_read_cache._project_snapshot
        suggestion = RoleCandidate("Fin", (fin.role_object,), (fin.role_object,))

        def project_with_suggestion(*args):
            projected = project_checked_snapshot(*args)
            return changed(
                projected,
                review_candidates=MappingProxyType({fin.role_object: suggestion}),
            )

        with monkeypatch.context() as patch:
            patch.setattr(native_graph_paths, "_retained_roles", role_read_cache.RoleGraphReadCache())
            patch.setattr(role_read_cache, "_MAX_REVIEW_REFERENCES", 1)
            patch.setattr(role_read_cache, "_project_snapshot", project_with_suggestion)
            expanded = _roles(selected)[0]
            rebuilt = _roles(selected)[0]
            assert expanded.review_candidates[fin.role_object] == suggestion
            assert rebuilt == expanded and rebuilt is not expanded
        earlier_doc = str(page.document_id)
        before = pages.snapshot_page(earlier_doc, world_id=space)
        pages.commit_page(earlier_doc, "Retraction.\n", world_id=space,
            expected_revision=before.page.object_revision,
            expected_working_copy_revision=before.working_copy_revision)
        retracted_graph, checked_relations = snapshot()
        assert checked_relations.held["new"] == "missing or stale evidence"
        assert _roles(selected)[:2] == (retracted_graph, checked_relations)
        assert not retracted_graph.roles
        return
    if mode == "visibility":
        earlier_doc = str(page.document_id)
        state = pages.get_page(earlier_doc, world_id=space)
        for visibility in ("player_safe", "internal"):
            state = pages.update_page(
                earlier_doc, world_id=space, expected_revision=state.page.object_revision,
                metadata=state.metadata.model_copy(update={"visibility_state": visibility}),
            )
            assert visible(fin) == original
            assert graph() == cited
        return
    if mode in ("earlier_edit", "earlier_restore"):
        earlier_doc=str(page.document_id)
        before=pages.snapshot_page(earlier_doc,world_id=space)
        pages.commit_page(earlier_doc,"Earlier statement retracted.\n",world_id=space,
            expected_revision=before.page.object_revision,
            expected_working_copy_revision=before.working_copy_revision)
        assert not graph().roles
        assert visible(fin)==[[],[]]
        if mode == "earlier_restore":
            changed_page = pages.snapshot_page(earlier_doc, world_id=space)
            pages.commit_page(earlier_doc, "Fin may be a ghost.\n", world_id=space,
                expected_revision=changed_page.page.object_revision,
                expected_working_copy_revision=changed_page.working_copy_revision)
            assert not graph().roles
            assert visible(fin) == [[], []]
            # Simulate a pre-cutoff page with more than one historical body.
            with psycopg.connect(application_state_dsn) as conn:
                conn.execute("UPDATE content.page_metadata SET recap_source_revision_floor=NULL "
                             "WHERE work_object_id=%s", (earlier_doc,))
                assert not current_graph(conn, world=space, native_world=binding.native_world_id,
                                         version=binding.binding_version).roles
                conn.rollback()
        pending,=[w for w in support.pending_document_support_work() if str(w.source_id)==earlier_doc]
        assert support.reconcile_retired_document_support(pending)
        assert visible(fin)==[[],[]]
        return
    updated,revision=pages.commit_page(doc,"Ash knows Fin.\n",world_id=space,expected_revision=saved.page.object_revision,
        expected_working_copy_revision=pages.snapshot_page(doc,world_id=space).working_copy_revision)
    assert not graph().roles
    immediate=visible(fin)
    if mode=="restore_bytes":
        assert immediate==[[],[]]
        updated,revision=pages.commit_page(doc,"Fin may be a ghost.\nFin knows Ash.\n",world_id=space,
            expected_revision=updated.page.object_revision,
            expected_working_copy_revision=pages.snapshot_page(doc,world_id=space).working_copy_revision)
        assert not graph().roles
        assert visible(fin)==[[],[]]
    pending,=[w for w in support.pending_document_support_work() if str(w.source_id)==doc]
    assert support.reconcile_retired_document_support(pending)
    withdrawn=visible(fin)
    assert (immediate,withdrawn)==([[],[]],[[],[]])
    with pytest.raises(ValueError,match="Stale occurrence"):
        graph(Decision("after-edit",fin.occurrence,"entity/Fin","stale"))
    monkeypatch.setattr(corpus_worker, "_manifest", original_manifest)
    monkeypatch.setenv("DMB_CORPUS_READER","v1.1")
    replacement = document_readiness.request_processing(
        world_id=space, document_id=doc, expected_revision=updated.page.object_revision,
        expected_content_sha256=revision.content_sha256, kind="worldbuilding",campaign_id=space,
        request_id=uuid4(),subject="owner",binding_token=recap_ingest_context.recap_binding_token(binding),
    )
    def edited(req):
        if mode == "restore_bytes":
            return fake(req)
        calls.append(req)
        return response({"brief":"Ash", "assertions":[
            statement("A1", evidence=["W2.1"], entities=["Fin"], proposition="Ash knows Fin.")]})
    monkeypatch.setattr(corpus_worker,"respond",edited)
    assert worker_entry.read_markdown_import(tmp_path,replacement)
    # Restored text can reuse an exact authorized answer. It cannot reuse
    # the retired graph publication, evidence or identity decisions.
    assert len(calls)==(1 if mode=="restore_bytes" else 2)
    fresh=graph()
    assert not fresh.mentions and not fresh.mentioned_by
    assert not fresh.identities
    (new_role,)=fresh.roles.values()
    assert new_role.endpoint.occurrence.key==fin.occurrence.key
    assert new_role.endpoint.occurrence.surface==fin.occurrence.surface
    assert new_role.endpoint.occurrence.fingerprint!=fin.occurrence.fingerprint
    assert new_role.endpoint.role_object!=fin.role_object
    assert new_role.endpoint.evidence != fin.evidence
    assert visible(fin)==[[],[]]
    assert visible(new_role.endpoint)==original


def test_reserved_recap_history(application_state_dsn, native_core_dsn, tmp_path, monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4
    from application_state.content import pages
    from apps.live_control_server.services import corpus_worker as corpus
    from tests.test_corpus_reader import response
    first, latest, fence, repo = _claim_pages(tmp_path, monkeypatch, native_core_dsn)
    world = latest.world_id
    work = SimpleNamespace(world_id=world,campaign_id="voyage",is_recap=True,work_id=73)
    operation = dict(operation_id=uuid4(),state="queued",subject="owner",binding="token")
    with pages.page_read_snapshot() as conn:
        saved=pages.saved_page_in_transaction(conn, latest.document_id, world_id=world)
    receipts={}
    monkeypatch.setattr(corpus.journal,"read_publication_assessment",lambda work,key:receipts.get(key))
    monkeypatch.setattr(corpus.journal,"save_publication_assessment",lambda work,key,data:receipts.setdefault(key,data))
    monkeypatch.setattr(corpus.operations,"begin",lambda *args:True)
    replies=iter([response({"needs":[]}),response({"records":[],"decisions":[]})])
    monkeypatch.setattr(corpus,"respond",lambda req:next(replies))
    def run():
        active, earlier, owners, manifest, verify = corpus._manifest(work,saved,operation)
        assert [p.document for p in earlier] == [str(first.document_id)]
        return corpus._read(work,operation,active,earlier,lambda:True,manifest,verify)
    run()
    operation["state"]="publishing"
    original=corpus._inputs
    def expanded(w,s,o,pinned=None):
        assert pinned==[str(first.document_id)]
        return original(w,s,o,pinned)
    monkeypatch.setattr(corpus,"_inputs",expanded)
    run()
    assert len(receipts)==3


@pytest.mark.parametrize("timeline_campaign", ["voyage", "other", None])
def test_corpus_event_placement(
    application_state_dsn, native_core_dsn, tmp_path, monkeypatch, timeline_campaign
):
    from apps.live_control_server.services import corpus_claim_writer
    from apps.live_control_server.services.automatic_markdown_commit import PRODUCER
    from apps.live_control_server.services.automatic_record_identity import select
    from apps.live_control_server.integrations.worldkeeper.corpus_topology import Batch
    from graph_memory.extraction.corpus_reader import reader, admission
    from tests.test_corpus_reader import claim

    from graph_memory.vnext.domain_runtime import (
        dungeonbuddy_dnd5e_manual_profile,
        dungeonbuddy_world_domain_contract,
    )

    monkeypatch.setattr(
        native,
        "_genesis_descriptors",
        lambda: (
            dungeonbuddy_world_domain_contract(),
            dungeonbuddy_dnd5e_manual_profile(),
        ),
    )
    first, latest, fence, repo = _claim_pages(
        tmp_path, monkeypatch, native_core_dsn, timeline_campaign=timeline_campaign
    )
    saved = native.get_committed_page_snapshot(tmp_path, latest.document_id)
    page = reader.Source(
        latest.world_id,
        "voyage",
        latest.document_id,
        str(latest.loaded_revision),
        latest.body_sha256,
        2,
        True,
        saved.markdown,
    )
    findings = tuple(
        admission.Finding(
            str(i),
            claim(
                kind="event",
                standing=standing,
                actor="Nera",
                now=["2.1"],
                past=[],
                answers=[],
                text="Nera returned the token.",
                predicate="returned",
                target="token",
            ),
            ("2.1",),
            (),
        )
        for i, standing in enumerate(("observed", "reported", "proposed"))
    )
    batch = Batch("objects:test", findings, frozenset())
    result = reader.Result(
        page, reader._lines(page), admission.Admission(findings, ()), ()
    )
    fence = replace(fence, pages=(latest,), storage_owners=("voyage",))
    context, packet, manifest = corpus_claim_writer.prepare_with_roles(
        repo, fence, result, batch.key, "test:events", batch=batch
    )
    committed = document.commit(
        repo, fence.binding, context, packet, fence, PRODUCER, "test:events"
    )
    retry = document.commit(
        repo, fence.binding, context, packet, fence, PRODUCER, "test:events"
    )
    assert retry.object_results == committed.object_results
    ids = {r.client_op_id: r.durable_object_id for r in committed.object_results}
    selected = select(repo, fence.binding, "voyage")
    assert len(manifest["claims"]) == 3
    for key, info in manifest["claims"].items():
        _, assertions, _ = selected._subject(ids[key])
        (summary,) = [a for a in assertions if a.predicate == "dnd5e:summary"]
        placements = [
            a for a in assertions if a.predicate == "dungeonbuddy.custom:on_timeline"
        ]
        if timeline_campaign == "voyage" and info["local"] == "0":
            (placement,) = placements
            assert placement.value.entity_id == "ent:location"
            assert placement.metadata.temporal_scope == summary.metadata.temporal_scope
            assert (
                placement.metadata.evidence_ref_ids == summary.metadata.evidence_ref_ids
            )
            assert placement.metadata.scope == summary.metadata.scope
            assert placement.metadata.claim_mode == "dungeonbuddy.claim:observed_event"
        else:
            assert not placements


def test_corpus_rechecks_history_after_reuse_miss(monkeypatch):
    from apps.live_control_server.services import corpus_worker as corpus
    from tests.test_corpus_reader import page

    active, earlier = page(2), page(1)
    invalidated = []
    def miss(request):
        invalidated.append(earlier.document)
        return None

    def verify():
        if invalidated:
            raise ValueError("Corpus history changed")

    monkeypatch.setattr(corpus.operations, "begin", lambda *_: True)
    monkeypatch.setattr(corpus.operations, "transition", lambda *_: None)
    monkeypatch.setattr(corpus.journal, "read_publication_assessment", lambda *_: None)
    monkeypatch.setattr(corpus, "_prior_reader", lambda *_: miss)
    monkeypatch.setattr(corpus, "respond", lambda *_: pytest.fail("Dispatched withdrawn history"))
    with pytest.raises(ValueError, match="Corpus history changed"):
        corpus._read(SimpleNamespace(work_id=1), {"operation_id":"test", "state":"queued"},
                     active, [earlier], lambda: True, {"sources":[[None]*6]*2}, verify)
