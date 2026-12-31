from contextlib import contextmanager
from hashlib import sha256
import json
from types import SimpleNamespace

import pytest
from worldkeeper.application import contracts as wk

from application_state.ingest.document_publication import PublicationCandidate
from apps.live_control_server.integrations.dungeonmind.assertion_qualification import CURRENT_WORLD_BUILDING_V6_TARGET
from apps.live_control_server.models.extract_promote import ExactRunReviewAssertion, ExactRunReviewEvidence
from apps.live_control_server.services.automatic_markdown_evidence import AutomaticEvidence
from apps.live_control_server.services.automatic_markdown_identity import (
    IdentityDisposition, PublicationIdentity, resolve_automatic_identity,
)
from apps.live_control_server.services.automatic_markdown_relationships import (
    automatic_relationship_operation, contradicts_admitted_relationship,
)
from apps.live_control_server.services import automatic_markdown_commit as publication
from apps.live_control_server.services import automatic_markdown_grounding as grounding
from apps.live_control_server.services import automatic_markdown_publication as automatic
from apps.live_control_server.services.extract_promote import ExtractPromoteError
from graph_memory.candidate_graph_preview import CandidateEdge, CandidateNode, CorpusRef, EvidenceRef, SemanticState
from graph_memory.source_span import build_source_span_index_for_text


_DRAFT = SemanticState("worldbuilding_draft", "candidate", "source_evidence", "system_derived", "gm_private")
_BINDING = {"native_world_id": "world", "binding_version": 3}


def _source(raw):
    return AutomaticEvidence(SimpleNamespace(
        source_bytes=raw, source_artifact=SimpleNamespace(source_artifact_id="artifact"),
        span_index=SimpleNamespace(spans=[]),
    ))


def _assertion(quote, *, first=2, last=2):
    return ExactRunReviewAssertion(
        assertion_id="location", kind="object", label="Tideglass", summary="",
        evidence=[ExactRunReviewEvidence(
            source_artifact_id="artifact", source_span_ref_id="block", paragraph_text="",
            start_line=first, end_line=last, anchor_quotes=[quote],
        )],
    )


def test_support_binds_the_raw_utf8_bytes_in_the_cited_block():
    first_line = "Élodie guards Tideglass.\r\n"
    raw_quote = "Élodie guards Tideglass".encode()
    source = (first_line + "  Élodie guards Tideglass.\r\n").encode()

    (span,), blocks = _source(source).exact_support(_assertion("élodie guards tideglass"))
    assert blocks == ["  Élodie guards Tideglass.\r\n"]

    assert span.start_byte == len(first_line.encode()) + 2
    assert source[span.start_byte:span.end_byte] == raw_quote
    assert span.expected_slice_sha256 == sha256(raw_quote).hexdigest()


@pytest.mark.parametrize("quote", ["Tideglass", "another place"])
def test_support_rejects_repeated_or_absent_quotes_within_a_block(quote):
    with pytest.raises(ValueError, match="one passage"):
        _source(b"Heading\nTideglass faces Tideglass.\n").exact_support(_assertion(quote))


@pytest.mark.parametrize("evidence_artifact", ["artifact", "substituted-artifact"])
def test_automatic_publication_verifies_reader_evidence_against_the_retained_artifact(evidence_artifact):
    text = "# Tideglass\n\nTideglass is a lighthouse.\n"
    source_bytes = text.encode()
    index = build_source_span_index_for_text(
        source_artifact_id="artifact", content_sha256=sha256(source_bytes).hexdigest(), text=text,
    )
    candidate = CandidateNode(
        "tower", "Tideglass", "location", None, "major", _DRAFT,
        (EvidenceRef(
            "source", evidence_artifact, source_span_ref_id=index.spans[-1].source_span_id,
            anchor_quotes=("Tideglass is a lighthouse",),
        ),), "create", "high",
    )
    data = SimpleNamespace(
        source_bytes=source_bytes, source_artifact=SimpleNamespace(source_artifact_id="artifact"), span_index=index,
    )

    if evidence_artifact == "artifact":
        (span,), _ = AutomaticEvidence(data).support(candidate)
        assert source_bytes[span.start_byte:span.end_byte] == b"Tideglass is a lighthouse"
    else:
        with pytest.raises(ExtractPromoteError, match="does not match"):
            AutomaticEvidence(data).support(candidate)


def test_grounding_prepares_one_source_and_preserves_each_context(monkeypatch):
    decodes = []

    class Document(bytes):
        def decode(self, encoding):
            decodes.append(encoding)
            return super().decode(encoding)

    blocks = ["Élodie does not live at Tideglass.\r\n", "Fern lives at Tideglass."]
    text = "\r\n".join(blocks)
    raw = Document(text.encode())
    index = build_source_span_index_for_text(
        source_artifact_id="artifact", content_sha256=sha256(raw).hexdigest(), text=text,
    )
    data = SimpleNamespace(source_bytes=raw, source_artifact=SimpleNamespace(source_artifact_id="artifact"),
                           span_index=index)
    records = []
    for label, span in zip(("Élodie", "Fern"), index.spans, strict=True):
        ref = EvidenceRef("source", "artifact", source_span_ref_id=span.source_span_id, anchor_quotes=(label,))
        node = CandidateNode(label, label, "npc", None, "major", _DRAFT, (ref,), "create", "high")
        records.append(("node", label, label, node))

    def assess(work, model, claims):
        assert [row["surrounding_blocks"] for row in claims] == [[block] for block in blocks]
        assert [row["excerpts"] for row in claims] == [["Élodie"], ["Fern"]]
        return ["supported", "supported"]

    monkeypatch.setattr(automatic, "assess_markdown_claims", assess)
    support, _ = automatic._ground_candidates(data, records, "work", assessment_model="synthetic")
    assert len(support) == 2
    assert decodes == ["utf-8"]


@pytest.mark.parametrize(("predicate", "subject", "object_", "error"), [
    ("located_in", "keeper", "tower", None),
    ("located_in", "tower", "keeper", "endpoint_kind_not_admitted"),
    ("part_of", "keeper", "tower", "endpoint_kind_not_admitted"),
    ("located_in", "keeper", "held", "relationship_endpoint_unavailable"),
    ("made_up", "keeper", "tower", "unmapped_predicate"),
    ("belongs_to", "tower", "keeper", "ownership_or_membership"),
])
def test_relationship_uses_qualified_durable_endpoints(predicate, subject, object_, error):
    edge = CandidateEdge(
        "edge", subject, object_, "at the tower", predicate,
        _DRAFT, (), "create", "high",
    )
    endpoints = {"keeper": ("durable-keeper", "character"), "tower": ("durable-tower", "location")}
    metadata = wk.AudienceAssertionMetadata(
        scope=(), visibility=wk.Visibility("labels_any", ("gm",)),
        epistemic_basis="asserted", claim_mode="dungeonbuddy.claim:fact", lifecycle="active",
        evidence_ref_ids=("support",), temporal_scope=wk.TemporalScope(),
    )

    if error is None:
        operation = automatic_relationship_operation(edge, endpoints, metadata, target=CURRENT_WORLD_BUILDING_V6_TARGET)
        assert operation == wk.CreateRelationship(
            "edge", wk.DurableObjectRef("durable-keeper"), "dnd5e:located_in", wk.DurableObjectRef("durable-tower"), metadata,
        )
    else:
        with pytest.raises(ValueError, match=error):
            automatic_relationship_operation(edge, endpoints, metadata, target=CURRENT_WORLD_BUILDING_V6_TARGET)


def test_containment_conflict_uses_the_canonical_direction():
    operation = wk.CreateRelationship(
        "edge", wk.DurableObjectRef("tower"), "dnd5e:part_of", wk.DurableObjectRef("city"), None,
    )
    def contains(container, part):
        return SimpleNamespace(
            predicate="dnd5e:contains", subject_entity_id=container,
            value=SimpleNamespace(kind="entity_ref", entity_id=part),
        )

    assert contradicts_admitted_relationship(operation, [contains("tower", "city")])
    assert not contradicts_admitted_relationship(operation, [contains("city", "tower")])


@pytest.mark.parametrize(("explicit_id", "corroborated", "expected"), [
    (None, frozenset(), IdentityDisposition("defer", "ambiguous_identity")),
    ("foreign", frozenset(), IdentityDisposition("defer", "explicit_identity_unavailable")),
    (None, frozenset({"foreign"}), IdentityDisposition("defer", "ambiguous_identity")),
    ("world", frozenset({"local"}), IdentityDisposition("reuse", "explicit_identity", "world")),
    (None, frozenset({"world"}), IdentityDisposition("reuse", "corroborated_identity", "world")),
    (None, frozenset({"world", "local"}), IdentityDisposition("defer", "ambiguous_identity")),
])
def test_same_name_cannot_bridge_campaigns_and_corroboration_can_enrich_world_identity(explicit_id, corroborated, expected):
    node = CandidateNode("node", "Élodie", "character", "Lighthouse keeper", "major", _DRAFT, (), "create", "high")
    identities = (
        PublicationIdentity("world", None, "character", ("Élodie",)),
        PublicationIdentity("local", "local-campaign", "character", ("élodie",)),
        PublicationIdentity("foreign", "foreign-campaign", "character", ("Élodie",), ("Lighthouse keeper",)),
    )

    assert resolve_automatic_identity(
        node, identities, campaign_id="local-campaign", explicit_id=explicit_id, corroborated_ids=corroborated,
    ) == expected


def test_only_a_saved_typed_link_can_supply_an_explicit_identity():
    node = CandidateNode(
        "node", "Pippa", "character", "Lighthouse keeper", "major", _DRAFT, (), "create", "high",
        corpus_ref=CorpusRef("npc", "alice"),
    )
    identities = (
        PublicationIdentity("alice", None, "character", ("Alice",)),
        PublicationIdentity("pippa", None, "character", ("Pippa",)),
    )
    excerpt = "Pippa is the lighthouse keeper."
    assert automatic._candidate_identity(node, identities, None, (excerpt,), (excerpt,)).state == "defer"
    tagged = "[Pippa](#dmb-ref:graph-node:pippa) is the lighthouse keeper."
    assert automatic._candidate_identity(node, identities, None, (excerpt,), (tagged,)).entity_id == "pippa"
    assert "graph-node:pippa" not in grounding.model_visible_passage(tagged)


def test_retry_recovers_a_committed_packet_without_requiring_current_source(monkeypatch):
    parent = {"space_id": "world", "revision_id": "parent", "source_epoch": 2}
    candidate = PublicationCandidate(1, "node", "keeper", "run", "Keeper", "prepared", 1, {
        "parent": parent, "binding": _BINDING, "prepared": {"packet": "original"},
    }, 3)
    operation = publication._operation_id(candidate, 0, "world")
    prepared = SimpleNamespace(
        space_id="world", prepared_change_id=operation, dungeonmind_publication_id=operation, producer=publication.PRODUCER,
    )
    receipt = None
    commits = []
    source_checks = []
    repository = SimpleNamespace(get_publication_receipt=lambda *_: receipt)
    monkeypatch.setattr(publication.transport, "decode_prepared", lambda packet: prepared)
    monkeypatch.setattr(publication.transport, "verify_prepared_parent", lambda *_: None)
    monkeypatch.setattr(publication.native, "access_context", lambda *_: (parent, None))
    monkeypatch.setattr(publication, "save_publication_candidate", lambda row: row)

    @contextmanager
    def current_source():
        assert receipt is None, "Recovery attempted to reopen the now-stale saved source"
        source_checks.append("locked")
        yield

    def commit(repo, packet, *, confirmed_by, commit_fence):
        nonlocal receipt
        assert packet is prepared and repo is repository and confirmed_by == publication.PRODUCER
        with commit_fence():
            if receipt is None:
                commits.append(packet.dungeonmind_publication_id)
                receipt = {"child_revision_id": "child"}
                raise TimeoutError("Commit reply was lost")
            return receipt

    monkeypatch.setattr(publication, "commit_prepared_graph_write", commit)
    with pytest.raises(TimeoutError, match="reply was lost"):
        publication.commit_automatic_candidate(repository, candidate, binding=_BINDING, source_fence=current_source)
    result = publication.commit_automatic_candidate(repository, candidate, binding=_BINDING, source_fence=current_source)

    assert result.state == "published"
    assert result.payload["result"] == {"child_revision_id": "child"}
    assert commits == [operation]
    assert source_checks == ["locked"]


def test_first_publication_cannot_commit_after_native_source_or_graph_pin_changes(monkeypatch):
    parent = {"space_id": "world", "revision_id": "parent", "source_epoch": 2}
    candidate = PublicationCandidate(1, "edge", "edge", "run", "near", "prepared", 1, {
        "parent": parent, "binding": _BINDING, "prepared": {"packet": "original"},
    }, 3)
    operation = publication._operation_id(candidate, 0, "world")
    prepared = SimpleNamespace(
        space_id="world", prepared_change_id=operation, dungeonmind_publication_id=operation, producer=publication.PRODUCER,
    )
    repository = SimpleNamespace(get_publication_receipt=lambda *_: None)
    monkeypatch.setattr(publication.transport, "decode_prepared", lambda _: prepared)
    monkeypatch.setattr(publication.transport, "verify_prepared_parent", lambda *_: None)
    monkeypatch.setattr(publication.native, "access_context", lambda *_: ({**parent, "source_epoch": 3}, None))

    @contextmanager
    def source_fence():
        yield

    def commit(*_, commit_fence, **__):
        with commit_fence():
            pytest.fail("Stale publication reached Graph commit")

    monkeypatch.setattr(publication, "commit_prepared_graph_write", commit)
    with pytest.raises(publication.AutomaticPublicationPinChanged, match="changed before publication"):
        publication.commit_automatic_candidate(repository, candidate, binding=_BINDING, source_fence=source_fence)


@pytest.mark.parametrize("world", ["world", "other-space"])
def test_rebinding_cannot_commit_a_prepared_packet_in_its_previous_space(world):
    candidate = PublicationCandidate(1, "node", "keeper", "run", "Keeper", "prepared", 1, {
        "parent": {"space_id": "world"}, "binding": _BINDING, "prepared": {"packet": "not-opened"},
    }, 3)
    changed = {"native_world_id": world, "binding_version": 4}
    with pytest.raises(publication.AutomaticPublicationBindingChanged, match="previous World binding"):
        publication.commit_automatic_candidate(None, candidate, binding=changed, source_fence=None)


@pytest.mark.parametrize("change", [{"revision_id": "next"}, {"source_epoch": 3}])
def test_ambiguous_mention_reopens_only_after_the_graph_or_source_epoch_changes(monkeypatch, tmp_path, change):
    raw = b"A keeper guarded Tideglass.\n"
    digest = sha256(raw).hexdigest()
    work = SimpleNamespace(work_id=1, world_id="world", source_id="page", content_sha256=digest, campaign_id=None)
    run = SimpleNamespace(run_id="saved-run", source_domain="worldbuilding")
    artifact = SimpleNamespace(workspace_document_id="page", world_id="world", campaign_id=None, content_sha256=digest)
    node = SimpleNamespace(node_id="keeper", label="Keeper")
    journal = PublicationCandidate(1, "node", "keeper", run.run_id, "Keeper", "deferred", 1, {
        "reason": "ambiguous_identity", "pin": ["head", 2],
    }, 1)
    head = {"revision_id": "head", "source_epoch": 2}
    monkeypatch.setattr(automatic, "load_reviewable_extraction_data", lambda *_: SimpleNamespace(run=run, source_artifact=artifact, source_bytes=raw))
    monkeypatch.setattr(automatic, "_reviewable_preview", lambda *_: SimpleNamespace(nodes=[node], edges=[], source_observations=[]))
    monkeypatch.setattr(automatic, "read_publication_candidates", lambda *_a, **_k: {("node", "keeper"): journal})
    monkeypatch.setattr(automatic, "initialize_empty_world_graph", lambda *_a, **_k: None)
    monkeypatch.setattr(automatic.native, "binding", lambda *_: {"native_world_id": "native", "binding_version": 1})
    repo = SimpleNamespace(
        get_head=lambda space: SimpleNamespace(head_revision_id=head["revision_id"]),
        open_native_source_view=lambda space: SimpleNamespace(epoch=head["source_epoch"]),
    )
    monkeypatch.setattr(automatic.native, "repository", lambda: repo)
    monkeypatch.setattr(automatic.native, "access_context", lambda *_: pytest.fail("parsed graph on poll"))
    resumed = []

    def validate_current_source(*_, **__):
        resumed.append(True)
        raise RuntimeError("reopened source under a fresh pin")

    monkeypatch.setattr(automatic.sources, "admit_native_world_source", validate_current_source)
    assert not automatic.publish_markdown_run(tmp_path, work, run, 1, is_current=lambda: True)
    # An explicit operation must settle on the retained decisions even when
    # the next lease sees the same Graph head and source epoch.
    for _ in range(2):
        assert automatic.publish_markdown_run(
            tmp_path, work, run, 1, is_current=lambda: True, settle_holds=True,
        )
    assert journal.state == "deferred"
    assert resumed == []
    head.update(change)
    assert automatic.publish_markdown_run(tmp_path, work, run, 1, is_current=lambda: True, settle_holds=True)
    assert resumed == []
    with pytest.raises(RuntimeError, match="fresh pin"):
        automatic.publish_markdown_run(tmp_path, work, run, 1, is_current=lambda: True)
    assert resumed == [True]


def test_world_edge_checks_exclude_admitted_claims_from_unrelated_campaigns(monkeypatch):
    def claim(campaign):
        scope = (SimpleNamespace(axis=automatic.CAMPAIGN_SCOPE_AXIS, value=campaign),) if campaign else ()
        return SimpleNamespace(predicate="dnd5e:contains", metadata=SimpleNamespace(scope=scope))

    assertions = {"world": claim(None), "campaign": claim("another-campaign")}
    parsed = SimpleNamespace(get_assertion=assertions.get)
    access = SimpleNamespace(parsed=parsed)
    listing = SimpleNamespace(admitted_assertion_ids=tuple(assertions), completeness=SimpleNamespace(status="complete"))
    monkeypatch.setattr(automatic.native, "read_context", lambda *_a, **_k: (None, access, None, None))
    monkeypatch.setattr(automatic, "EntityReadService", lambda: SimpleNamespace(
        list_entities_with_support=lambda _: SimpleNamespace(listing=listing),
    ))

    assert automatic._current_identities(None, "world", "head", None)[2] == ("world",)
    assert automatic._current_identities(None, "world", "head", "another-campaign")[2] == ("world", "campaign")


def test_source_assessment_retains_negation_and_reuses_only_the_exact_request(monkeypatch):
    source = b"Heading\nElodie does not live at Tideglass.\n"
    witness = _assertion("live at Tideglass")
    _, blocks = _source(source).exact_support(witness)
    assert blocks == ["Elodie does not live at Tideglass.\n"]
    claims = [{
        "assertion": {"source": "Elodie", "predicate": "located_in", "target": "Tideglass"},
        "excerpts": ["live at Tideglass"], "surrounding_blocks": blocks,
    }]
    receipts = {}
    sent = []

    def request(model, body):
        sent.append((model, body))
        assert json.loads(body) == [{"index": 0, **claims[0]}]
        return {"response": {"judgments": [{"index": 0, "verdict": "contradicted"}]}}

    monkeypatch.setattr(grounding, "_request_assessment", request)
    monkeypatch.setattr("application_state.ingest.processing_operation.claim_assessment", lambda *_: None)
    monkeypatch.setattr(grounding, "read_publication_assessment", lambda work, digest: receipts.get((work, digest)))
    monkeypatch.setattr(grounding, "save_publication_assessment", lambda work, digest, receipt: receipts.update({(work, digest): receipt}))
    assert grounding.assess_markdown_claims(17, "assessor", claims) == ["contradicted"]
    assert grounding.assess_markdown_claims(17, "assessor", claims) == ["contradicted"]
    assert len(sent) == 1
    assert "17" not in sent[0][1]


def test_source_assessment_rejects_an_incomplete_response_before_saving(monkeypatch):
    monkeypatch.setattr("application_state.ingest.processing_operation.claim_assessment", lambda *_: None)
    monkeypatch.setattr(grounding, "read_publication_assessment", lambda *_: None)
    monkeypatch.setattr(grounding, "_request_assessment", lambda *_: {"response": {"judgments": []}})
    monkeypatch.setattr(grounding, "save_publication_assessment", lambda *_: pytest.fail("Incomplete judgment persisted"))
    with pytest.raises(ValueError, match="account for every claim"):
        grounding.assess_markdown_claims(1, "assessor", [{"assertion": {"description": "A note"}}])


def test_recap_chronology_uses_explicit_played_endpoints_and_rejects_cycle():
    from apps.live_control_server.services.automatic_markdown_relationships import recap_precedence_operation

    edge = SimpleNamespace(edge_id="order", from_node_id="early", to_node_id="late")
    endpoints = {"early": ("arrived", "event"), "late": ("departed", "event")}
    operation = recap_precedence_operation(edge, endpoints, None, ())
    assert operation.predicate == "dungeonbuddy.custom:precedes"
    assert operation.source.durable_object_id == "arrived"
    assert operation.target.durable_object_id == "departed"

    def precedence(source, target):
        return SimpleNamespace(
            predicate=operation.predicate, subject_entity_id=source,
            value=SimpleNamespace(kind="entity_ref", entity_id=target),
        )

    with pytest.raises(ValueError, match="precedence_would_create_cycle"):
        recap_precedence_operation(
            edge, endpoints, None, [precedence("departed", "reported"), precedence("reported", "arrived")],
        )
    with pytest.raises(ValueError, match="precedence_requires_event_occurrences"):
        recap_precedence_operation(edge, endpoints | {"late": ("town", "location")}, None, ())


@pytest.mark.parametrize(
    ("status", "lineage"),
    [
        ("failed", {"failure_kind": "model"}),
        ("failed", {"failure_kind": "schema"}),
        ("incomplete", {"execution_evidence_state": "needs_reconciliation"}),
    ],
)
def test_recap_reader_does_not_dispatch_after_terminal_or_exhausted_attempt(tmp_path, monkeypatch, status, lineage):
    from apps.live_control_server.services import automatic_recap_reader

    work = SimpleNamespace(campaign_id="campaign", world_id="world", revision_id="revision", content_sha256="digest")
    saved = SimpleNamespace(
        metadata=SimpleNamespace(recap_campaign_id="campaign", recap_session=7),
        page=SimpleNamespace(status="active"),
        revision=SimpleNamespace(work_revision_id="revision", content_sha256="digest"),
    )
    retained = SimpleNamespace(status=status, lineage=lineage)
    attempts = []

    def recover(_root, _work, binding_version, attempt):
        assert binding_version == 3
        attempts.append(attempt)
        return retained

    monkeypatch.setattr(automatic_recap_reader, "resolve_verified_recap_campaign", lambda **_: SimpleNamespace(binding_version=3))
    monkeypatch.setattr(automatic_recap_reader, "recover_recap_reader_run", recover)
    monkeypatch.setattr(automatic_recap_reader, "launch_build_recap", lambda *args, **kwargs: pytest.fail("unexpected retry"))
    assert automatic_recap_reader.read_saved_recap_run(tmp_path, work, saved, is_current=lambda: True) is retained
    assert attempts == ([1, 2, 3] if lineage.get("failure_kind") == "model" else [1])


@pytest.mark.parametrize("change", [
    "missing", "prepared", "wrong_run", "wrong_binding", "unknown_reason", "missing_pin",
    "unverified", "empty_result", "unexpected",
])
def test_explicit_settlement_requires_complete_same_run_decisions(change):
    records = [("node", "n", "", None), ("edge", "e", "", None)]
    result = {"verification": {"exact_child_read_back": True}, "object_results": ["n"]}
    held = {"reason": "relationship_endpoint_unavailable", "pin": ["head", 1]}
    journal = {
        ("node", "n"): PublicationCandidate(7, "node", "n", "run", "", "published", 1,
                                             {"binding": _BINDING, "result": result}, 3),
        ("edge", "e"): PublicationCandidate(7, "edge", "e", "run", "", "deferred", 1, held, 3),
    }
    assert automatic._review_ready(records, journal, "run", _BINDING)
    from dataclasses import replace
    key = ("edge", "e")
    if change == "missing":
        del journal[key]
    elif change == "prepared":
        journal[key] = replace(journal[key], state="prepared")
    elif change == "wrong_run":
        journal[key] = replace(journal[key], run_id="other")
    elif change == "wrong_binding":
        journal[key] = replace(journal[key], binding_version=4)
    elif change == "unknown_reason":
        held["reason"] = "native_pin_changed"
    elif change == "missing_pin":
        del held["pin"]
    elif change == "unverified":
        result["verification"]["exact_child_read_back"] = False
    elif change == "empty_result":
        del result["object_results"]
    elif change == "unexpected":
        journal[("edge", "extra")] = replace(journal[key], candidate_id="extra")
    assert not automatic._review_ready(records, journal, "run", _BINDING)


@pytest.mark.parametrize("term,allowed", [
    ("dnd5e:npc", True), ("dnd5e:player_character", False), ("dungeonbuddy:character", False),
])
def test_identity_match_preserves_exact_role_for_relationships(term, allowed):
    def claim(predicate, **value):
        return SimpleNamespace(subject_entity_id="keeper", predicate=predicate,
                               metadata=SimpleNamespace(scope=()), value=SimpleNamespace(**value))

    identities, _ = automatic._identity_rows({
        "n": claim("dnd5e:name", kind="literal", value="Keeper"),
        "c": claim("dnd5e:classification", kind="term_ref", term=term),
    }, "a")
    (identity,) = identities
    assert identity.node_type == "character"
    endpoints = {"keeper": ("keeper", identity.endpoint_kind), "tower": ("tower", "location")}
    edge = CandidateEdge("edge", "keeper", "tower", "part", "part_of", _DRAFT, (), "create", "high")

    def make():
        return automatic_relationship_operation(edge, endpoints, automatic._metadata(("e",), "a", True),
                                                target=CURRENT_WORLD_BUILDING_V6_TARGET)

    if allowed:
        assert make().predicate == "dnd5e:part_of"
    else:
        with pytest.raises(ValueError, match="endpoint_kind_not_admitted"):
            make()


def test_unnamed_campaign_role_cannot_hide_a_conflict_with_world_role():
    def claim(predicate, scope, **value):
        return SimpleNamespace(subject_entity_id="keeper", predicate=predicate,
                               metadata=SimpleNamespace(scope=scope), value=SimpleNamespace(**value))
    rows, _ = automatic._identity_rows({
        "n": claim("dnd5e:name", (), kind="literal", value="Keeper"),
        "c": claim("dnd5e:classification", (), kind="term_ref", term="dnd5e:npc"),
        "role": claim("dnd5e:classification", (wk.ScopeBinding(automatic.CAMPAIGN_SCOPE_AXIS, "a"),),
                      kind="term_ref", term="dnd5e:player_character"),
    }, "a")
    (identity,) = rows
    assert identity.node_type == "character"
    assert identity.endpoint_kind == ""


def test_occurrence_is_traversable_but_cannot_resolve_a_namesake():
    def named(key, *payloads):
        return SimpleNamespace(
            subject_entity_id=key, predicate="dnd5e:name",
            metadata=SimpleNamespace(scope=(), domain_metadata=tuple(
                SimpleNamespace(payload=p) for p in payloads)),
            value=SimpleNamespace(kind="literal", value="Ash"),
        )

    records = {
        "real": named("real", {"kind": "occurrence", "schema": "other"}),
        "surface": named("surface", {"schema": "dmb_corpus_topology_v1", "kind": "occurrence"}),
    }
    rows, scoped = automatic._identity_rows(records, None)
    assert scoped == records
    assert len(rows) == 1
    assert rows[0].entity_id == "real"
