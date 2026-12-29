"""Opaque APP keys through ordinary intake; real APP PostgreSQL and memory Core."""

from datetime import UTC, datetime
from hashlib import sha256
from uuid import uuid4

import pytest
from dungeonmind.application.vnext import (
    initialize_empty_knowledge_space,
    open_admitted_native_text,
    open_native_text_source_access_context,
)
from dungeonmind.contracts.vnext.native_source import (
    MAX_NATIVE_TEXT_PASSAGE_BYTES,
    MAX_NATIVE_TEXT_SPANS,
)
from dungeonmind.infrastructure.memory.vnext_sources import (
    InMemoryNativeSourceEvidenceRepository,
)
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from application_state.ingest import service as ingest
from application_state.source import service as sources
from apps.live_control_server import config
from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import (
    _recap_adjacent_spans,
    _recap_passage_spans,
    _recap_source_spans,
    recap_publication_sections,
)
from dungeonmind.contracts.vnext.common import DomainMetadataEntry
from dungeonmind.contracts.vnext.native_source import NativeTextEvidenceSpanRequestV1
from apps.live_control_server.routes import recap_ingest as route
from apps.live_control_server.services import native_recap_source_admission as service
from apps.live_control_server.services.world_container_registry import (
    create_world_container,
)
from tests.test_native_recap_source_admission import HistoricalRecapAuthority
from graph_memory.evidence.source_artifact import (
    GraphMemorySourceArtifact,
    build_world_scoped_recap_source_artifact_id,
)
from graph_memory.ingestion.native_recap_source import KEY, Record, SourceSelection
from graph_memory.vnext.domain_runtime import (
    GM_LABEL,
    dungeonbuddy_dnd5e_custom_predicate_profile,
    dungeonbuddy_world_domain_contract,
)

TOKEN = "synthetic-source-identity-operator"
IDS = ["artifact:recap:campaign:session-8:retained", "opaque/database/source-key", "generated-current-key"]


def _passage(raw, start, end, planned=False):
    return NativeTextEvidenceSpanRequestV1(
        client_ref=f"recap-passage-v1:{start}:{end}", evidence_role="context",
        start_byte=start, end_byte=end,
        expected_slice_sha256=sha256(raw[start:end]).hexdigest(),
        domain_metadata=[DomainMetadataEntry(
            schema_term="dungeonbuddy.domain_metadata:world_context_v1",
            payload={"context_type": "recap_passage", "planned": planned},
        )],
    )


@pytest.mark.parametrize("planned", [False, True])
def test_adjacent_passage_has_exact_utf8_geometry_and_parent(planned):
    left = "Élodie arrived after a long and difficult journey.  The party found the old bridge and crossed it.\n\n"
    right = "  L'été began there! Another event followed.\n"
    raw = (left + right).encode()
    boundary = len(left.encode())
    parent = _passage(raw, 0, boundary, planned)
    adjacent, = _recap_adjacent_spans(raw, [parent, _passage(raw, boundary, len(raw), planned)])
    expected = "The party found the old bridge and crossed it.\n\n  L'été began there!".encode()
    start = len("Élodie arrived after a long and difficult journey.  ".encode())
    end = start + len(expected)
    assert (adjacent.start_byte, adjacent.end_byte) == (start, end)
    assert raw[start:end] == expected and raw[start:end].decode() == expected.decode()
    assert end - start < boundary
    assert adjacent.expected_slice_sha256 == sha256(expected).hexdigest()
    assert dict(adjacent.domain_metadata[0].payload) == {
        "context_type": "recap_adjacent_passage", "planned": planned,
        "start_byte": start, "end_byte": end,
        "parent_start_byte": 0, "parent_end_byte": boundary,
    }


@pytest.mark.parametrize("left,right,left_planned,right_planned,gap", [
    ("A first sentence. A sufficiently long second sentence.\n\n", "# Heading\nA sentence.", False, False, ""),
    ("A first sentence. A sufficiently long second sentence.\n\n", "A sentence.", False, True, ""),
    ("A first sentence. A sufficiently long second sentence.\n\n", "A sentence.", False, False, "gap"),
    ("No completed sentence in this long left passage\n\n", "A sentence.", False, False, ""),
    ("A first sentence. A sufficiently long second sentence.\n\n", "No completed sentence", False, False, ""),
    ("Short. Tail.\n\n", "A much longer first sentence than the left passage.", False, False, ""),
])
def test_adjacent_passage_refuses_unsafe_boundaries(left, right, left_planned, right_planned, gap):
    raw = (left + gap + right).encode()
    left_end = len(left.encode())
    right_start = len((left + gap).encode())
    spans = [_passage(raw, 0, left_end, left_planned),
             _passage(raw, right_start, len(raw), right_planned)]
    assert list(_recap_adjacent_spans(raw, spans)) == []


@pytest.fixture(params=IDS)
def lane(request, tmp_path, monkeypatch, application_state_dsn, application_state_database):
    from scripts.ci_app_database import verify_assignment

    assignment = application_state_database.assignment
    assert application_state_dsn == assignment.dsn
    verify_assignment(assignment)
    monkeypatch.setenv(config.ARTIFACT_DATA_ROOT_ENV, str(tmp_path))
    monkeypatch.setenv(config.MANAGED_WORLD_DATA_ROOT_ENV, str(tmp_path))
    for key, value in {"DMB_DEPLOYMENT_ENVIRONMENT": "local", "DMB_AUTH_MODE": "local_operator",
                       "DMB_AGENT_GRAPH_AUTH_MODE": "local_operator", "DMB_AGENT_GRAPH_AUTH_ENVIRONMENT": "local",
                       "DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN": TOKEN}.items():
        monkeypatch.setenv(key, value)
    world = create_world_container(name="Opaque source keys", owner_subject="fixture")
    space = world.native_graph_binding.native_world_id
    repo = InMemoryNativeSourceEvidenceRepository()
    initialize_empty_knowledge_space(repository=repo, space_id=space, initialization_id="fixture",
        created_at=datetime(2026, 10, 31, tzinfo=UTC), domain_contract=dungeonbuddy_world_domain_contract(),
        semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile())
    monkeypatch.setattr(
        service, "NativeRecapAuthority",
        lambda root, **options: HistoricalRecapAuthority(root, repository=repo, **options),
    )
    monkeypatch.setattr(route, "repo_root", lambda: tmp_path)
    import httpx
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", lambda *_: pytest.fail("Provider HTTP forbidden"))
    text = "# Exact retained source\r\n\r\nA supported observation without terminal newline."
    digest = sha256(text.encode()).hexdigest()
    identifier = (build_world_scoped_recap_source_artifact_id(world_id=space, campaign_id="campaign",
                  session_id="session-8", content_sha256=digest) if request.param == "generated-current-key" else request.param)
    descriptor = GraphMemorySourceArtifact(source_artifact_id=identifier, source_domain="recap",
        artifact_kind="recap_markdown", world_id=space, campaign_id="campaign", session_id="session-8",
        content_sha256=digest, uri="file:///nonexistent/unused.md")
    source = sources.persist_source_markdown(source_artifact_id=identifier, source_domain="recap",
        world_id=space, campaign_id="campaign", session_id="session-8", markdown=text,
        input_descriptor=descriptor.model_dump(mode="json"))
    selection = dict(source_artifact_id=identifier, source_revision_id=str(source.source_revision_id), content_sha256=digest)
    body = dict(operation="build_graph_preview_bundle", include_graph_extraction=False,
                managed_world_id=world.world_id, campaign_id="campaign", session=8, native_recap_source=selection)
    app = FastAPI()
    app.include_router(route.router)
    client = TestClient(app, client=("127.0.0.1", 50000), headers={"Authorization": "Bearer " + TOKEN})
    return client, body, source, repo, space


def test_exact_opaque_key_admits_preserves_origin_and_replays(lane):
    client, body, source, repo, space = lane
    response = client.post("/api/live/recap-ingest", json=body)
    assert response.status_code == 200, response.text
    value = response.json()["native_recap_source"]
    assert value["state"] == "admitted" and value["opening"]["state"] == "verified"
    assert value["app_source_artifact_id"] == source.source_artifact_id
    assert value["origin"]["object_id"] == source.source_artifact_id
    assert value["origin"]["revision_id"] == str(source.source_revision_id)
    assert value["opening"]["body_sha256"] == source.content_sha256
    run = ingest.get_extraction_run(value["run_id"])
    record = Record.model_validate(run.lineage[KEY])
    assert record.app_source_artifact_id == source.source_artifact_id
    assert Record.model_validate(record.model_dump()).admission_id == record.admission_id == value["admission_id"]
    assert record.run_id == value["run_id"]
    head = repo.get_head(space)
    assert client.post("/api/live/recap-ingest", json=body).json() == response.json()
    status = value["status_request"]
    assert client.post(status["path"], json=status["body"]).json()["native_recap_source"] == value
    assert repo.get_head(space) == head and len(ingest.list_extraction_runs()) == 1
    assert sources.get_source_markdown(**body["native_recap_source"]) == source


@pytest.mark.parametrize("legacy", [False, True], ids=["ordinary", "replay-before-sentence-groups"])
def test_ordinary_recap_publication_seals_exact_passage_geometry(lane, monkeypatch, legacy):
    from apps.live_control_server.integrations.dungeonmind import native_recap_source_admission as admission

    client, body, _, repo, space = lane
    intro = "---\r\ntitle: Fixture recap\r\n---\r\n\r\n"
    passages = (
        "Éphanna opened the gate.\r\n\r\n",
        "Planning notes: Check the ward before travel.\r\n",
        "**Recap:** The party camped at the mill.",
    )
    if legacy:
        passages = ("Éphanna opened the gate. " * 120 + "\r\n\r\n",
                    "Planning notes: " + "x" * 1500 + "\r\n", passages[2])
    markdown = intro + passages[0] + passages[1] + "\r\n" + passages[2]
    digest = sha256(markdown.encode()).hexdigest()
    descriptor = GraphMemorySourceArtifact(
        source_artifact_id="recap/passage-publication", source_domain="recap",
        artifact_kind="recap_markdown", world_id=space, campaign_id="campaign", session_id="session-8",
        content_sha256=digest, uri="file:///nonexistent/unused.md",
    )
    selected = sources.persist_source_markdown(
        source_artifact_id=descriptor.source_artifact_id, source_domain="recap",
        world_id=space, campaign_id="campaign", session_id="session-8", markdown=markdown,
        input_descriptor=descriptor.model_dump(mode="json"),
    )
    body["native_recap_source"] = {
        "source_artifact_id": selected.source_artifact_id,
        "source_revision_id": str(selected.source_revision_id),
        "content_sha256": digest,
    }
    with monkeypatch.context() as old:
        if legacy:
            old.setattr(admission, "_sentence_groups", lambda body, span, allowance: (span,))
        response = client.post("/api/live/recap-ingest", json=body)
    if legacy:
        # Recomputing the publication now would change the original citation.
        assert _recap_source_spans(markdown, markdown.encode(), digest)[1].end_byte < len(
            (intro + passages[0]).encode()
        )
    assert response.status_code == 200, response.text
    value = response.json()["native_recap_source"]
    assert value["state"] == "admitted" and value["opening"]["state"] == "verified"
    record = Record.model_validate(ingest.get_extraction_run(value["run_id"]).lineage[KEY])
    whole, *bindings = record.receipt.bindings
    assert whole.client_ref == "whole-canonical-recap-v1"
    assert len(bindings) == len(passages)
    context = open_native_text_source_access_context(
        repository=repo, space_id=space, revision_id=record.receipt.published_revision_id,
        domain_contract=dungeonbuddy_world_domain_contract(), audience_labels=[GM_LABEL],
    )
    coverage, extent = context.parsed.get_evidence(whole.evidence_ref_id).domain_metadata
    assert dict(coverage.payload) == {"context_type": "recap_passage_coverage", "complete": True}
    assert dict(extent.payload) == {
        "context_type": "recap_substantive_extent_v1",
        "body_sha256": digest, "body_bytes": len(markdown.encode()),
        "substantive_start_byte": len(markdown[:markdown.index(passages[0])].encode()),
    }
    for binding, passage, planned in zip(bindings, passages, (False, True, False), strict=True):
        encoded = passage.encode()
        start = len(markdown[:markdown.index(passage)].encode())
        end = start + len(encoded)
        assert binding.client_ref == f"recap-passage-v1:{start}:{end}"
        evidence = context.parsed.get_evidence(binding.evidence_ref_id)
        annotation, = evidence.domain_metadata
        assert annotation.schema_term == "dungeonbuddy.domain_metadata:world_context_v1"
        assert dict(annotation.payload) == {"context_type": "recap_passage", "planned": planned}
        opened = open_admitted_native_text(context, binding.evidence_ref_id)
        assert opened.status == "available" and opened.body_sha256 == digest
        assert (opened.span_start_byte, opened.span_end_byte, opened.span_sha256) == (
            start, end, sha256(encoded).hexdigest(),
        )
    head = repo.get_head(space)
    assert client.post("/api/live/recap-ingest", json=body).json() == response.json()
    assert repo.get_head(space) == head


def test_publication_passage_bounds_preserve_utf8_and_exclude_whole_body():
    limit = 4096
    markdown = "x" * (limit - 1) + "é" + "y" * 2000
    raw = markdown.encode()
    _, first, second = _recap_source_spans(markdown, raw, sha256(raw).hexdigest())
    assert (first.start_byte, first.end_byte) == (0, limit - 1)
    assert (second.start_byte, second.end_byte) == (limit - 1, len(raw))
    assert raw[second.start_byte:].decode() == "é" + "y" * 2000
    for span in (first, second):
        assert span.expected_slice_sha256 == sha256(raw[span.start_byte:span.end_byte]).hexdigest()
    short, = _recap_source_spans("é", "é".encode(), sha256("é".encode()).hexdigest())
    assert short.domain_metadata[0].payload["complete"] is False

    markdown = "\n\n".join(f"Paragraph {i} " + "x" * 800 for i in range(MAX_NATIVE_TEXT_SPANS + 2))
    raw = markdown.encode()
    coverage, *selected = _recap_source_spans(markdown, raw, sha256(raw).hexdigest())
    assert coverage.domain_metadata[0].payload["complete"] is False
    assert len(selected) == MAX_NATIVE_TEXT_SPANS - 1
    assert selected[-1].end_byte < len(raw)


def test_publication_records_exact_substantive_extent_even_with_incomplete_passages():
    frontmatter = "---\r\ntitle: été\r\n---\r\n\r\n"
    markdown = frontmatter + "\r\n\r\n".join(f"Épisode {i} " + "x" * 800 for i in range(MAX_NATIVE_TEXT_SPANS + 2))
    raw = markdown.encode()
    digest = sha256(raw).hexdigest()
    coverage, first, *_ = _recap_source_spans(markdown, raw, digest)
    assert coverage.domain_metadata[0].payload["complete"] is False
    assert coverage.domain_metadata[1].payload == {
        "context_type": "recap_substantive_extent_v1",
        "body_sha256": digest, "body_bytes": len(raw),
        "substantive_start_byte": len(frontmatter.encode()),
    }
    assert first.start_byte == len(frontmatter.encode())
    assert raw[first.start_byte:first.end_byte].decode().startswith("Épisode 0")


def test_publication_adds_one_exact_tail_inside_the_split_played_section():
    played = "\r\n\r\n".join(f"Élodie found marker {index}. " + "x" * 820 for index in range(6))
    planned = "# Prep\r\nPlanning notes: Bring a map.\r\n"
    markdown = "---\r\ntitle: Recap\r\n---\r\n\r\n# Played\r\n" + played + "\r\n\r\n" + planned
    raw = markdown.encode()
    start, sections = recap_publication_sections(markdown, len(raw))
    primary = list(_recap_passage_spans(markdown, raw, sections, start))
    published = _recap_source_spans(markdown, raw, sha256(raw).hexdigest())
    original = [published[0], *primary, *_recap_adjacent_spans(raw, primary)]
    assert published[:len(original)] == original
    tail, = published[len(original):]
    played_sections = [span for span in primary if span.end_byte <= raw.index(planned.encode())]
    left, right = played_sections[-2:]
    assert left.end_byte == right.start_byte
    assert (tail.start_byte, tail.end_byte) == (left.start_byte, right.end_byte)
    assert tail.end_byte <= raw.index(planned.encode())
    assert 0 < tail.end_byte - tail.start_byte <= 4096
    assert tail.expected_slice_sha256 == sha256(raw[tail.start_byte:tail.end_byte]).hexdigest()
    assert dict(tail.domain_metadata[0].payload) == {"context_type": "recap_section_tail_passage", "planned": False}


def test_opaque_key_still_requires_exact_source_and_scope(lane, monkeypatch):
    monkeypatch.setattr(service, "create_extraction_run",
        lambda *a, **k: pytest.fail("invalid source reached generic candidate storage"))
    client, body, source, repo, space = lane
    before = repo.get_head(space)
    for changes in [{"source_artifact_id": "unknown/exact-key"}, {"source_revision_id": str(uuid4())},
                    {"content_sha256": "0" * 64}]:
        rejected = client.post("/api/live/recap-ingest", json={**body,
            "native_recap_source": {**body["native_recap_source"], **changes}})
        assert rejected.status_code == 409, rejected.text
    for changes in [{"campaign_id": "foreign"}, {"session": 9}]:
        rejected = client.post("/api/live/recap-ingest", json={**body, **changes})
        assert rejected.status_code == 409, rejected.text
        assert rejected.json()["detail"]["code"] == "native_recap_source_grouping_mismatch"
    for suffix, world, domain in [("foreign-world", space + "-other", "recap"), ("foreign-domain", space, "external")]:
        identifier = "opaque/" + suffix
        descriptor = GraphMemorySourceArtifact(source_artifact_id=identifier, source_domain=domain,
            artifact_kind="recap_markdown", world_id=world, campaign_id="campaign", session_id="session-8",
            content_sha256=source.content_sha256, uri="file:///unused.md")
        other = sources.persist_source_markdown(source_artifact_id=identifier, source_domain=domain,
            world_id=world, campaign_id="campaign", session_id="session-8", markdown=source.markdown,
            input_descriptor=descriptor.model_dump(mode="json"))
        rejected = client.post("/api/live/recap-ingest", json={**body, "native_recap_source": dict(
            source_artifact_id=identifier, source_revision_id=str(other.source_revision_id), content_sha256=other.content_sha256)})
        assert rejected.status_code == 409, rejected.text
        expected = "native_recap_source_world_mismatch" if suffix == "foreign-world" else "native_recap_source_descriptor_mismatch"
        assert rejected.json()["detail"]["code"] == expected
    assert repo.get_head(space) == before and ingest.list_extraction_runs() == []
    assert sources.get_source_markdown(**body["native_recap_source"]) == source


@pytest.mark.parametrize("identifier", ["", " ", "\t\n"])
def test_blank_identity_rejected_without_normalizing(identifier):
    selection = dict(source_artifact_id=identifier, source_revision_id=str(uuid4()), content_sha256="a" * 64)
    with pytest.raises(ValidationError):
        SourceSelection.model_validate(selection)
    record = dict(managed_world_id="world", native_world_id="world", binding_version=1,
        campaign_id="campaign", session_id="session-8", app_source_artifact_id=identifier,
        app_source_revision_id=selection["source_revision_id"], app_body_sha256="a" * 64,
        created_by="fixture", created_authority_basis="local_gm", created_at=datetime.now(UTC))
    with pytest.raises(ValidationError):
        Record.model_validate(record)


def test_publication_splits_oversized_section_on_paragraphs_and_keeps_small_sections():
    frontmatter = '---\ntitle: Voyage\n---\n\n'
    small = '# Arrival\nA brief arrival.\n\n'
    heading = '# Journey\n'
    first = 'First paragraph ' + 'a' * 2500 + '\n\n'
    second = 'Second paragraph ' + 'é' * 1250 + '\n\n'
    last = '# Home\nA brief return.\n'
    markdown = frontmatter + small + heading + first + second + last
    raw = markdown.encode()
    coverage, *spans = _recap_source_spans(markdown, raw, sha256(raw).hexdigest())
    assert coverage.domain_metadata[0].payload['complete'] is True
    slices = [raw[span.start_byte:span.end_byte] for span in spans]
    assert slices == [small.encode(), (heading + first).encode(), second.encode(), last.encode()]
    assert b''.join(slices) == raw[len(frontmatter.encode()):]
    for span, content in zip(spans, slices, strict=True):
        assert 0 < len(content) <= 4096
        assert content.decode('utf-8')
        assert span.expected_slice_sha256 == sha256(content).hexdigest()


def test_oversized_section_groups_short_paragraphs_without_crossing_headings():
    frontmatter = '---\ntitle: Grouping\n---\n\n'
    paragraphs = [f'Paragraph {i}: ' + 'x' * 180 + '\n\n' for i in range(25)]
    first_heading = '# First\n'
    second_section = '# Second\nA short closing section.\n'
    raw = (frontmatter + first_heading + ''.join(paragraphs) + second_section).encode()
    coverage, *spans = _recap_source_spans(raw.decode(), raw, sha256(raw).hexdigest())
    spans = [
        span for span in spans
        if span.domain_metadata[0].payload["context_type"] == "recap_passage"
    ]
    slices = [raw[span.start_byte:span.end_byte] for span in spans]
    assert coverage.domain_metadata[0].payload['complete'] is True
    assert b''.join(slices) == raw[len(frontmatter.encode()):]
    assert slices[-1] == second_section.encode()
    assert any(chunk.count(b'Paragraph ') > 1 for chunk in slices)
    assert all(len(chunk) <= 4096 for chunk in slices)
    assert all(sha256(chunk).hexdigest() == span.expected_slice_sha256
               for chunk, span in zip(slices, spans, strict=True))


def test_tiny_recap_fails_closed_for_unsplittable_scalar_and_preserves_crlf():
    raw = 'é'.encode()
    coverage, *spans = _recap_source_spans(raw.decode(), raw, sha256(raw).hexdigest())
    assert not spans and coverage.domain_metadata[0].payload['complete'] is False
    raw = 'aé'.encode()
    coverage, *spans = _recap_source_spans(raw.decode(), raw, sha256(raw).hexdigest())
    assert coverage.domain_metadata[0].payload['complete'] is True
    assert [(span.start_byte, span.end_byte) for span in spans] == [(0, 1), (1, 3)]
    raw = b'a\r\nb'
    coverage, *spans = _recap_source_spans(raw.decode(), raw, sha256(raw).hexdigest())
    assert spans
    for span in spans:
        assert not (0 < span.start_byte < len(raw) and raw[span.start_byte - 1:span.start_byte + 1] == b'\r\n')
        assert not (0 < span.end_byte < len(raw) and raw[span.end_byte - 1:span.end_byte + 1] == b'\r\n')


def test_large_recap_sentence_groups_retain_exact_bytes_and_authority(monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_recap_source_admission as admission

    played = "# Played\r\n" + "x" * 1800 + "\r\n\r\n"
    prep = "Planning notes: " + ("Élodie " + "y" * 300 + "!” ") * 10 + "\r\n"
    raw = (played + prep).encode()
    digest = sha256(raw).hexdigest()
    coverage, *spans = _recap_source_spans(raw.decode(), raw, digest)
    primary = [s for s in spans if s.domain_metadata[0].payload["context_type"] == "recap_passage"]
    assert coverage.domain_metadata[0].payload["complete"]
    assert len(primary) > 2
    assert primary[0].end_byte == len(played.encode())
    assert b"".join(raw[s.start_byte:s.end_byte] for s in primary) == raw
    for i, span in enumerate(primary):
        piece = raw[span.start_byte:span.end_byte]
        assert piece.decode().strip()
        assert span.expected_slice_sha256 == sha256(piece).hexdigest()
        assert span.domain_metadata[0].payload["planned"] is (i > 0)
    monkeypatch.setattr(admission, "MAX_NATIVE_TEXT_SPANS", 3)
    coverage, first, last = _recap_source_spans(raw.decode(), raw, digest)
    assert coverage.domain_metadata[0].payload["complete"]
    assert first.end_byte == last.start_byte == len(played.encode())
    assert last.end_byte == len(raw)
