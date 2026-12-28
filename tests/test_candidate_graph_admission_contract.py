"""Owning-boundary contract tests for immutable candidate admission."""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest

from apps.live_control_server.models.candidate_graph_admission import (
    CandidateAdmissionIntegrityError,
    CandidateAdmissionNotConfirmableError,
)
from apps.live_control_server.models.world_graph_mutation_context import (
    MutationObject,
    WorldGraphMutationContext,
)
from apps.live_control_server.ports.world_graph_source_admission import (
    AdmittedSourceIdentity,
)
from apps.live_control_server.services.candidate_graph_admission import (
    canonical_candidate_digest,
    confirm_candidate_graph_admission,
    prepare_candidate_graph_admission,
    validate_candidate_document_integrity,
)
from graph_memory.candidate_document_integrity import (
    classify_candidate_document_integrity,
)
from graph_memory.candidate_graph_preview import (
    CANDIDATE_GRAPH_PREVIEW_SCHEMA,
    CANDIDATE_GRAPH_PREVIEW_VERSION,
)

_PR715_WITNESSES = (
    Path(__file__).parent
    / "fixtures/candidate_admission/pr715_failure_witnesses.json"
)


def _semantic() -> dict:
    return {
        "canon_state": "played_canon",
        "lifecycle_state": "candidate",
        "evidence_role": "source_evidence",
        "authority_state": "system_derived",
        "visibility_state": "gm_private",
    }


def _evidence(item: str) -> dict:
    return {
        "source_ref_id": f"ref:{item}",
        "source_artifact_id": "artifact:recap:longmont-c2:session-9",
        "evidence_role": "source_evidence",
        "can_open_source": True,
        "can_highlight_span": True,
        "source_span_ref_id": f"session-9:recap:paragraph:{item}",
    }


def _node(node_id: str, node_type: str) -> dict:
    return {
        "node_id": node_id,
        "label": node_id.rsplit(":", 1)[-1].replace("-", " ").title(),
        "node_type": node_type,
        "description": "Candidate admission witness.",
        "importance": "medium",
        "semantic_state": _semantic(),
        "evidence_refs": [_evidence(node_id)],
        "proposed_action": "create",
        "confidence": "medium",
        "warnings": [],
    }


def _candidate(*, unsupported: bool = False) -> dict:
    nodes = [_node("candidate:brin", "character")]
    edges: list[dict] = []
    if unsupported:
        nodes.append(_node("candidate:medical-wing", "sublocation"))
        edges.append(
            {
                "edge_id": "candidate:edge:brin-medical-wing",
                "from_node_id": "candidate:brin",
                "to_node_id": "candidate:medical-wing",
                "relationship_type": "located_at",
                "label": "located at",
                "semantic_state": _semantic(),
                "evidence_refs": [_evidence("edge")],
                "proposed_action": "create",
                "confidence": "medium",
                "warnings": [],
            }
        )
    return {
        "schema": CANDIDATE_GRAPH_PREVIEW_SCHEMA,
        "version": CANDIDATE_GRAPH_PREVIEW_VERSION,
        "preview_id": "preview:c2-s9-admission-witness",
        "campaign_id": "longmont-c2",
        "session_id": "session-9",
        "source_artifact_ids": ["artifact:recap:longmont-c2:session-9"],
        "status": "preview",
        "nodes": nodes,
        "edges": edges,
        "beats": [],
        "proposed_writes": [],
        "ignored_items": [],
        "deferred_items": [],
        "diagnostics": {
            "preview_only": True,
            "extraction_performed": False,
            "llm_used": False,
            "runtime_connected": False,
            "plan_connected": False,
            "agent_interaction_connected": False,
            "corpus_scanned": False,
            "corpus_mutated": False,
            "facts_promoted": False,
            "canon_promoted": False,
            "unresolved_evidence_refs": 0,
            "missing_evidence_objects": 0,
            "warning_count": 0,
        },
    }


class _FakeSourceAdmission:
    def prove_or_admit(self, request) -> AdmittedSourceIdentity:
        artifact = request.source_artifact
        artifact_id = str(artifact.source_artifact_id)
        token = str(request.source_revision_token)
        digest = str(
            getattr(artifact, "content_sha256", "") or token.removeprefix("sha256:")
        )
        return AdmittedSourceIdentity(
            source_artifact_id=artifact_id,
            source_revision_id=token,
            content_sha256=digest,
            buddy_source_revision_id=token,
        )

    def prove(
        self,
        *,
        world_id: str,
        source_artifact_id: str,
        source_revision_id: str,
        source_revision_token: str | None = None,
    ) -> AdmittedSourceIdentity:
        token = str(source_revision_token or source_revision_id)
        return AdmittedSourceIdentity(
            source_artifact_id=source_artifact_id,
            source_revision_id=source_revision_id,
            content_sha256=token.removeprefix("sha256:"),
            buddy_source_revision_id=token,
        )


def _recap_source_artifact(source: Path, revision: str):
    from types import SimpleNamespace

    digest = revision.removeprefix("sha256:")
    return SimpleNamespace(
        source_artifact_id="artifact:recap:longmont-c2:session-9",
        source_domain="recap",
        campaign_id="longmont-c2",
        session_id="session-9",
        uri=str(source),
        content_sha256=digest,
        artifact_kind="markdown",
        document_class="recap",
        authority_state="reviewed",
        visibility_state="internal",
        world_id="eldyrwild",
        workspace_document_id=None,
        workspace_document_revision=None,
        lineage={},
        status="active",
        created_at="1970-01-01T00:00:00+00:00",
        updated_at="1970-01-01T00:00:00+00:00",
    )


def _prepare(
    tmp_path,
    candidate: dict,
    *,
    mutation_context: WorldGraphMutationContext | None = None,
    registry_context_graph: dict | None = None,
):
    source = tmp_path / "session-9.md"
    source.write_text("Brin visits the Medical Wing.\n", encoding="utf-8")
    revision = f"sha256:{hashlib.sha256(source.read_bytes()).hexdigest()}"
    context = mutation_context or WorldGraphMutationContext(
        world_id="eldyrwild", revision_id="rev:d0", head_revision_id="rev:d0", objects={}
    )
    return prepare_candidate_graph_admission(
        source_body=source.read_bytes(),
        candidate_graph=candidate,
        source_uri=str(source),
        source_revision_id=revision,
        prepared_by="gm@test",
        world_id="eldyrwild",
        source_artifact_id="artifact:recap:longmont-c2:session-9",
        source_artifact=_recap_source_artifact(source, revision),
        campaign_scope="longmont-c2",
        candidate_graph_path=str(tmp_path / "candidate_graph.json"),
        repo_root=tmp_path,
        mutation_context=context,
        registry_context_graph=registry_context_graph,
        source_admission=_FakeSourceAdmission(),
    )


def test_shared_classifier_preserves_unsupported_kind_for_admission() -> None:
    candidate = _candidate(unsupported=True)
    frozen = copy.deepcopy(candidate)
    classification = classify_candidate_document_integrity(candidate)
    preview = validate_candidate_document_integrity(candidate)

    assert candidate == frozen
    assert classification.is_document_integrity_failure is False
    assert {
        (issue.object_id, issue.message) for issue in classification.eligibility_issues
    } == {("candidate:medical-wing", "invalid node_type")}
    assert {node.node_id: node.node_type for node in preview.nodes} == {
        "candidate:brin": "character",
        "candidate:medical-wing": "sublocation",
    }


def test_integrity_outranks_eligibility_for_duplicate_plus_unsupported() -> None:
    candidate = _candidate(unsupported=True)
    candidate["nodes"].append(_node("candidate:brin", "character"))
    frozen = copy.deepcopy(candidate)
    classification = classify_candidate_document_integrity(candidate)

    assert candidate == frozen
    assert classification.is_document_integrity_failure is True
    assert [issue.code for issue in classification.integrity_issues] == ["duplicate_node_id"]
    assert any(
        issue.message == "invalid node_type" for issue in classification.eligibility_issues
    )
    with pytest.raises(CandidateAdmissionIntegrityError) as excinfo:
        validate_candidate_document_integrity(candidate)
    assert [item.code for item in excinfo.value.diagnostics] == ["duplicate_node_id"]
    assert candidate == frozen


def test_digest_covers_complete_candidate_before_qualification(tmp_path) -> None:
    candidate = _candidate(unsupported=True)
    frozen = copy.deepcopy(candidate)
    result = _prepare(tmp_path, candidate)

    binding = result.review_package["effect"]["candidate_admission"]
    assert candidate == frozen
    assert binding["candidate_digest"] == canonical_candidate_digest(candidate)
    assert binding["exact_candidate_counts"] == {
        "nodes": 2,
        "edges": 1,
        "beats": 0,
        "proposed_writes": 0,
    }
    assert {
        (item["item_id"], item["reason"])
        for item in binding["dispositions"]
    } == {
        ("candidate:medical-wing", "unsupported_node_type"),
        ("candidate:edge:brin-medical-wing", "endpoint_not_admitted"),
    }
    assert result.accepted_proposals_count >= 1


def test_recap_local_id_cannot_capture_occupied_world_id(tmp_path) -> None:
    candidate = _candidate()
    context = WorldGraphMutationContext(
        world_id="eldyrwild", revision_id="rev:d0", head_revision_id="rev:d0",
        objects={"candidate:brin": MutationObject(
            object_id="candidate:brin", label="Other", kind="npc"
        )},
    )
    result = _prepare(tmp_path, candidate, mutation_context=context)
    effect = result.review_package["effect"]
    durable = effect["node_id_map"]["candidate:brin"]
    assert durable.startswith("source-local:v1:")
    assert durable != "candidate:brin"
    assert effect["identity_basis"]["nodes"]["candidate:brin"]["classification"] == "source_local"
    assert effect["accepted_proposals"][0]["subject_node_id"] == durable
    assert effect["identity_basis"]["candidate_sha256"] == canonical_candidate_digest(candidate)
    called = False

    def governed_confirm():
        nonlocal called
        called = True
        return "rev:d1"

    confirm_candidate_graph_admission(
        review_package=result.review_package, candidate_graph=candidate,
        governed_confirm=governed_confirm,
    )
    assert called


def test_recap_surface_similarity_defers_without_auto_binding(tmp_path) -> None:
    candidate = _candidate()
    context = WorldGraphMutationContext(
        world_id="eldyrwild", revision_id="rev:d0", head_revision_id="rev:d0",
        objects={"npc:existing-brin": MutationObject(
            object_id="npc:existing-brin", label="Brin", kind="npc"
        )},
    )
    result = _prepare(tmp_path, candidate, mutation_context=context)
    effect = result.review_package["effect"]
    assert "candidate:brin" not in effect["node_id_map"]
    assert effect["identity_basis"]["nodes"]["candidate:brin"]["classification"] == "deferred"
    assert effect["candidate_admission"]["confirmable"] is False


def test_same_local_id_in_distinct_frozen_candidates_has_distinct_durable_ids(tmp_path) -> None:
    first = _candidate()
    second = copy.deepcopy(first)
    second["nodes"][0]["description"] = "Different frozen extraction."
    first_id = _prepare(tmp_path, first).review_package["effect"]["node_id_map"]["candidate:brin"]
    second_id = _prepare(tmp_path, second).review_package["effect"]["node_id_map"]["candidate:brin"]
    assert first_id != second_id


def test_same_verified_candidate_keeps_id_across_parent_revisions(tmp_path) -> None:
    candidate = _candidate()
    def context(revision: str, objects: dict | None = None) -> WorldGraphMutationContext:
        return WorldGraphMutationContext(
            world_id="eldyrwild", revision_id=revision,
            head_revision_id=revision, objects=objects or {},
        )

    before = _prepare(tmp_path, candidate, mutation_context=context("rev:before"))
    after = _prepare(tmp_path, candidate, mutation_context=context("rev:after"))
    before_effect = before.review_package["effect"]
    after_effect = after.review_package["effect"]
    first_id = before_effect["node_id_map"]["candidate:brin"]
    assert first_id == after_effect["node_id_map"]["candidate:brin"]
    assert before_effect["identity_basis"]["parent_revision_id"] == "rev:before"
    assert after_effect["identity_basis"]["parent_revision_id"] == "rev:after"

    occupied = _prepare(
        tmp_path, candidate, mutation_context=context(
            "rev:after", {first_id: MutationObject(
                object_id=first_id, label="Brin", kind="npc",
            )},
        ),
    )
    occupied_effect = occupied.review_package["effect"]
    assert "candidate:brin" not in occupied_effect["node_id_map"]
    assert occupied_effect["identity_outcome_snapshot"]["candidate:brin"] == "blocked_collision"


def test_resealed_identity_basis_drift_fails_before_governed_write(tmp_path) -> None:
    from graph_memory.extract_promote_proposal import (
        PromoteProposalError, compute_proposal_digest,
    )

    candidate = _candidate()
    package = copy.deepcopy(_prepare(tmp_path, candidate).review_package)
    package["effect"]["identity_basis"]["nodes"]["candidate:brin"]["proposed_node_id"] = "candidate:brin"
    package["proposal_digest"] = compute_proposal_digest(package["effect"])
    called = False

    def governed_confirm():
        nonlocal called
        called = True
        return "rev:d1"

    with pytest.raises(PromoteProposalError, match="mapping mismatch"):
        confirm_candidate_graph_admission(
            review_package=package, candidate_graph=candidate,
            governed_confirm=governed_confirm,
        )
    assert not called


@pytest.mark.parametrize("forged_outcome", ["created_new", "resolved_existing"])
def test_resealed_canonical_tag_without_exact_authority_fails_before_write(
    tmp_path, forged_outcome: str,
) -> None:
    from graph_memory.extract_promote_proposal import (
        PromoteProposalError, compute_proposal_digest,
    )

    candidate = _candidate()
    package = copy.deepcopy(_prepare(tmp_path, candidate).review_package)
    effect = package["effect"]
    target = "npc:unreviewed-global"
    record = effect["identity_basis"]["nodes"]["candidate:brin"]
    record.update(
        classification="reviewed_canonical", proposed_node_id=target,
        canonical_target_id=target, outcome=forged_outcome,
    )
    effect["node_id_map"]["candidate:brin"] = target
    effect["identity_outcome_snapshot"]["candidate:brin"] = forged_outcome
    for assertion in effect["accepted_proposals"]:
        if assertion["assertion_kind"] == "node":
            assertion["subject_node_id"] = target
            assertion["identity_resolution_outcome"] = forged_outcome
    package["proposal_digest"] = compute_proposal_digest(effect)
    called = False

    def governed_confirm():
        nonlocal called
        called = True
        return "rev:d1"

    with pytest.raises(PromoteProposalError, match="reviewed canonical"):
        confirm_candidate_graph_admission(
            review_package=package, candidate_graph=candidate,
            governed_confirm=governed_confirm,
        )
    assert not called


@pytest.mark.parametrize("rejected_dependents", [False, True])
def test_exact_known_party_reference_remains_confirmable(tmp_path, rejected_dependents) -> None:
    from apps.live_control_server.integrations.dungeonmind import world_graph_writes
    candidate = _candidate_with_rejected_dependents() if rejected_dependents else _candidate()
    candidate["nodes"][0]["corpus_ref"] = {
        "type": "npc", "ref_id": "brin", "resolution": "resolved",
    }
    candidate["nodes"][0]["proposed_action"] = "anchor"
    candidate["nodes"].append(_node("candidate:orik", "character"))
    context = WorldGraphMutationContext(
        world_id="eldyrwild", revision_id="rev:d0", head_revision_id="rev:d0",
        objects={"npc:brin": MutationObject(
            object_id="npc:brin", label="Brin", kind="npc",
            canon_state="canonical", memory_state="active",
        )},
    )
    result = _prepare(tmp_path, candidate, mutation_context=context)
    assert result.confirmable
    assert result.review_package["effect"]["node_id_map"]["candidate:brin"] == "npc:brin"
    assert confirm_candidate_graph_admission(
        review_package=result.review_package, candidate_graph=candidate,
        governed_confirm=lambda: "confirmed",
    ) == "confirmed"
    (tmp_path / "candidate_graph.json").write_text(
        json.dumps(candidate), encoding="utf-8"
    )
    world_graph_writes._reprove_pinned_canonical_identity_bindings(
        package=result.review_package, context=context, candidate_graph=candidate,
    )
    with pytest.raises(world_graph_writes.WorldGraphWriteError, match="authority could not be proved"):
        world_graph_writes._reprove_pinned_canonical_identity_bindings(
            package=result.review_package, context=replace(context, objects={}), candidate_graph=candidate,
        )


@pytest.mark.parametrize(
    ("duplicate_id", "node_types"),
    [
        (entry["node_id"], entry["node_types"])
        for witness in json.loads(_PR715_WITNESSES.read_text())["witnesses"]
        for entry in witness["duplicate_nodes"]
    ],
)
def test_duplicate_node_ids_are_candidate_integrity_failures(
    tmp_path, duplicate_id: str, node_types: list[str]
) -> None:
    candidate = _candidate()
    candidate["nodes"] = [
        _node(duplicate_id, node_type) for node_type in node_types
    ]
    with pytest.raises(CandidateAdmissionIntegrityError) as excinfo:
        _prepare(tmp_path, candidate)
    assert [item.code for item in excinfo.value.diagnostics] == ["duplicate_node_id"]
    assert excinfo.value.diagnostics[0].object_id == duplicate_id


def test_pr715_s9_sublocation_witness_is_explicit_rejection(tmp_path) -> None:
    evidence = json.loads(_PR715_WITNESSES.read_text())
    s9 = next(item for item in evidence["witnesses"] if item["session_id"] == "session-9")
    medical_wing = s9["unsupported_nodes"][0]
    candidate = _candidate()
    candidate["nodes"].append(
        _node(medical_wing["node_id"], medical_wing["node_type"])
    )
    result = _prepare(tmp_path, candidate)
    assert result.review_package["effect"]["candidate_admission"]["dispositions"] == [
        {
            "item_id": "candidate:medical-wing",
            "item_kind": "node",
            "outcome": "rejected",
            "reason": "unsupported_node_type",
            "depends_on": [],
        }
    ]


def _candidate_with_rejected_dependents() -> dict:
    candidate = _candidate(unsupported=True)
    candidate["beats"] = [
        {
            "beat_id": "candidate:beat:medical-wing",
            "order": 1,
            "title": "At the Medical Wing",
            "summary": "Brin visits the unsupported sublocation.",
            "involved_node_ids": [
                "candidate:brin",
                "candidate:medical-wing",
            ],
            "evidence_refs": [_evidence("medical-wing-beat")],
            "unresolved_thread_node_ids": [],
            "proposed_action": "create",
            "warnings": [],
        }
    ]
    candidate["proposed_writes"] = [
        {
            "write_id": "candidate:write:medical-wing",
            "write_type": "attach_fact",
            "target_id": "candidate:medical-wing",
            "label": "Medical Wing context",
            "reason": "Attach the recap fact.",
            "evidence_refs": [_evidence("medical-wing-write")],
            "status": "pending",
        }
    ]
    return candidate


def test_unsupported_node_dependents_receive_explicit_dispositions(tmp_path) -> None:
    candidate = _candidate_with_rejected_dependents()
    exact_digest = canonical_candidate_digest(candidate)

    result = _prepare(tmp_path, candidate)
    binding = result.review_package["effect"]["candidate_admission"]

    assert binding["candidate_digest"] == exact_digest
    assert binding["exact_candidate_counts"] == {
        "nodes": 2,
        "edges": 1,
        "beats": 1,
        "proposed_writes": 1,
    }
    assert {
        (item["item_id"], item["reason"], tuple(item["depends_on"]))
        for item in binding["dispositions"]
    } == {
        ("candidate:medical-wing", "unsupported_node_type", ()),
        (
            "candidate:edge:brin-medical-wing",
            "endpoint_not_admitted",
            ("candidate:medical-wing",),
        ),
        (
            "candidate:beat:medical-wing",
            "dependency_not_admitted",
            ("candidate:medical-wing",),
        ),
        (
            "candidate:write:medical-wing",
            "target_not_admitted",
            ("candidate:medical-wing",),
        ),
    }


def test_candidate_drift_blocks_governed_confirm(tmp_path) -> None:
    candidate = _candidate()
    result = _prepare(tmp_path, candidate)
    changed = copy.deepcopy(candidate)
    changed["nodes"][0]["description"] = "Drifted after prepare."
    called = False

    def _governed_confirm():
        nonlocal called
        called = True
        return "rev:d1"

    with pytest.raises(CandidateAdmissionIntegrityError) as excinfo:
        confirm_candidate_graph_admission(
            review_package=result.review_package,
            candidate_graph=changed,
            governed_confirm=_governed_confirm,
        )
    assert excinfo.value.diagnostics[0].code == "candidate_digest_mismatch"
    assert called is False


def test_unmapped_predicate_is_explicit_admission_rejection(tmp_path) -> None:
    candidate = _candidate()
    candidate["nodes"].append(_node("candidate:orik", "character"))
    candidate["edges"] = [
        {
            "edge_id": "candidate:edge:unknown",
            "from_node_id": "candidate:brin",
            "to_node_id": "candidate:orik",
            "relationship_type": "invented_relation",
            "label": "invented relation",
            "semantic_state": _semantic(),
            "evidence_refs": [_evidence("unknown-edge")],
            "proposed_action": "create",
            "confidence": "medium",
            "warnings": [],
        }
    ]
    result = _prepare(tmp_path, candidate)
    dispositions = result.review_package["effect"]["candidate_admission"][
        "dispositions"
    ]
    assert dispositions == [
        {
            "item_id": "candidate:edge:unknown",
            "item_kind": "edge",
            "outcome": "rejected",
            "reason": "unmapped_predicate",
            "depends_on": [],
        }
    ]


def test_endpoint_kind_not_admitted_is_explicit_eligibility_rejection(
    tmp_path,
) -> None:
    """Mapped predicates with illegal endpoint kinds must not reach confirm.

    Dogfood witness shape: belongs_to character→group maps to owns(reversed)
    but group↛npc is not admitted for owns object kinds.
    """
    candidate = _candidate()
    candidate["nodes"].extend(
        [
            _node("candidate:watch", "group"),
            _node("candidate:square", "location"),
        ]
    )
    candidate["edges"] = [
        {
            "edge_id": "candidate:edge:belongs-group",
            "from_node_id": "candidate:brin",
            "to_node_id": "candidate:watch",
            "relationship_type": "belongs_to",
            "label": "belongs to",
            "semantic_state": _semantic(),
            "evidence_refs": [_evidence("belongs")],
            "proposed_action": "create",
            "confidence": "medium",
            "warnings": [],
        },
        {
            "edge_id": "candidate:edge:present-creature-shaped",
            "from_node_id": "candidate:brin",
            "to_node_id": "candidate:watch",
            "relationship_type": "present_at",
            "label": "present at",
            "semantic_state": _semantic(),
            "evidence_refs": [_evidence("present")],
            "proposed_action": "create",
            "confidence": "medium",
            "warnings": [],
        },
        {
            "edge_id": "candidate:edge:located-ok",
            "from_node_id": "candidate:brin",
            "to_node_id": "candidate:square",
            "relationship_type": "located_in",
            "label": "located in",
            "semantic_state": _semantic(),
            "evidence_refs": [_evidence("located")],
            "proposed_action": "create",
            "confidence": "medium",
            "warnings": [],
        },
    ]
    exact_digest = canonical_candidate_digest(candidate)
    result = _prepare(tmp_path, candidate)
    binding = result.review_package["effect"]["candidate_admission"]
    assert binding["candidate_digest"] == exact_digest
    assert result.confirmable is True
    by_id = {
        item["item_id"]: item["reason"] for item in binding["dispositions"]
    }
    assert by_id["candidate:edge:belongs-group"] == "endpoint_kind_not_admitted"
    assert (
        by_id["candidate:edge:present-creature-shaped"]
        == "endpoint_kind_not_admitted"
    )
    assert "candidate:edge:located-ok" not in by_id

    called = False

    def _governed_confirm():
        nonlocal called
        called = True
        return "rev:d1"

    assert (
        confirm_candidate_graph_admission(
            review_package=result.review_package,
            candidate_graph=candidate,
            governed_confirm=_governed_confirm,
        )
        == "rev:d1"
    )
    assert called is True


def test_exact_candidate_confirm_invokes_existing_write_once(tmp_path) -> None:
    candidate = _candidate()
    result = _prepare(tmp_path, candidate)
    calls = 0

    def _governed_confirm():
        nonlocal calls
        calls += 1
        return "rev:d1"

    assert confirm_candidate_graph_admission(
        review_package=result.review_package,
        candidate_graph=candidate,
        governed_confirm=_governed_confirm,
    ) == "rev:d1"
    assert calls == 1


def test_only_unsupported_node_seals_nonconfirmable_admission(tmp_path) -> None:
    candidate = _candidate()
    candidate["nodes"] = [_node("candidate:medical-wing", "sublocation")]
    exact_digest = canonical_candidate_digest(candidate)

    result = _prepare(tmp_path, candidate)
    binding = result.review_package["effect"]["candidate_admission"]

    assert result.confirmable is False
    assert result.accepted_proposals_count == 0
    assert binding == {
        "schema": "dmb_candidate_graph_admission_v1",
        "candidate_digest": exact_digest,
        "candidate_locator": str(tmp_path / "candidate_graph.json"),
        "candidate_preview_id": "preview:c2-s9-admission-witness",
        "source_artifact_id": "artifact:recap:longmont-c2:session-9",
        "source_revision_id": result.review_package["effect"][
            "source_revision_id"
        ],
        "world_id": "eldyrwild",
        "parent_revision_id": "rev:d0",
        "confirmable": False,
        "dispositions": [
            {
                "item_id": "candidate:medical-wing",
                "item_kind": "node",
                "outcome": "rejected",
                "reason": "unsupported_node_type",
                "depends_on": [],
            }
        ],
        "exact_candidate_counts": {
            "nodes": 1,
            "edges": 0,
            "beats": 0,
            "proposed_writes": 0,
        },
    }
    called = False

    def _governed_confirm():
        nonlocal called
        called = True
        return "impossible"

    with pytest.raises(CandidateAdmissionNotConfirmableError):
        confirm_candidate_graph_admission(
            review_package=result.review_package,
            candidate_graph=candidate,
            governed_confirm=_governed_confirm,
        )
    assert called is False


def test_identity_ambiguity_with_no_accepted_assertions_is_nonconfirmable(
    tmp_path,
) -> None:
    candidate = _candidate()
    candidate["nodes"][0]["label"] = "Mireward Guard"
    context = WorldGraphMutationContext(
        world_id="eldyrwild",
        revision_id="rev:d0",
        head_revision_id="rev:d0",
        objects={
            "node:a": MutationObject("node:a", "Mireward Guard", "npc"),
            "node:b": MutationObject("node:b", "Mireward Guard", "npc"),
        },
    )

    result = _prepare(tmp_path, candidate, mutation_context=context)

    assert result.accepted_proposals_count == 0
    assert result.confirmable is False
    assert result.review_package["effect"]["candidate_admission"]["confirmable"] is False


def test_standing_context_assertions_keep_empty_recap_plan_confirmable(
    tmp_path, monkeypatch,
) -> None:
    registry_path = (
        tmp_path
        / "corpus/eldyrwild-markdown/Longmont Campaign/Campaign 2/_party_registry.json"
    )
    registry_path.parent.mkdir(parents=True)
    registry_path.write_text("{}\n", encoding="utf-8")
    monkeypatch.setattr(
        "graph_memory.extract_promote_ops.resolve_party_registry_uri",
        lambda _campaign_id, *, repo_root: (
            registry_path,
            "artifact:party-registry:longmont-c2",
            str(registry_path),
        ),
    )
    candidate = _candidate()
    candidate["nodes"] = [_node("candidate:medical-wing", "sublocation")]
    standing = _candidate()
    standing["preview_id"] = "preview:c2-standing"
    standing["nodes"] = [_node("candidate:caelynn", "character")]
    standing["nodes"][0]["warnings"] = ["context_anchor_no_session_evidence"]
    standing["nodes"][0]["context_anchor"] = True

    result = _prepare(
        tmp_path, candidate, registry_context_graph=standing
    )

    assert result.accepted_proposals_count > 0
    assert result.confirmable is True
    effect = result.review_package["effect"]
    assert effect["candidate_admission"]["confirmable"] is True
    assert effect["source_artifact_id"] == "artifact:recap:longmont-c2:session-9"
    assert len(effect["contributions"]) == 2
    assert effect["contributions"][-1]["accepted_proposals"] == []


@pytest.mark.parametrize("drift", ["counts", "dispositions", "dependencies", "eligibility"])
def test_confirmation_reproves_exact_sealed_eligibility_before_write(
    tmp_path, monkeypatch, drift,
):
    from apps.live_control_server.services import candidate_graph_admission as owner
    from graph_memory.extract_promote_proposal import compute_proposal_digest

    candidate = _candidate_with_rejected_dependents()
    before = copy.deepcopy(candidate)
    package = copy.deepcopy(_prepare(tmp_path, candidate).review_package)
    binding = package["effect"]["candidate_admission"]
    if drift == "counts":
        binding["exact_candidate_counts"]["nodes"] += 1
    elif drift == "dispositions":
        binding["dispositions"] = []
    elif drift == "dependencies":
        binding["dispositions"][1]["depends_on"] = []
    else:
        original = owner.project_candidate_graph_for_admission

        def changed_policy(raw):
            projected, dispositions, digest = original(raw)
            return projected, dispositions[:-1], digest

        monkeypatch.setattr(owner, "project_candidate_graph_for_admission", changed_policy)
    # Even a freshly recomputed proposal seal cannot authorize false eligibility.
    package["proposal_digest"] = compute_proposal_digest(package["effect"])
    writes = []
    with pytest.raises(CandidateAdmissionIntegrityError, match="eligibility"):
        confirm_candidate_graph_admission(
            review_package=package, candidate_graph=candidate,
            governed_confirm=lambda: writes.append(True),
        )
    assert writes == [] and candidate == before


def test_confirmed_projection_keeps_exact_raw_and_rejection_authority(tmp_path):
    from apps.live_control_server.services.candidate_graph_admission import (
        project_candidate_graph_for_confirmation,
    )
    from graph_memory.candidate_graph_to_contribution import load_typed_candidate_graph

    candidate = _candidate_with_rejected_dependents()
    before = copy.deepcopy(candidate)
    result = _prepare(tmp_path, candidate)
    sealed = copy.deepcopy(result.review_package)
    projected = project_candidate_graph_for_confirmation(
        review_package=sealed, candidate_graph=candidate,
    )
    assert candidate == before and result.review_package == sealed
    assert sealed["effect"]["candidate_admission"]["candidate_digest"] == canonical_candidate_digest(before)
    assert len(sealed["effect"]["candidate_admission"]["dispositions"]) == 4
    assert [node.node_id for node in load_typed_candidate_graph(projected).nodes] == ["candidate:brin"]
    assert not projected["edges"] and not projected["beats"] and not projected["proposed_writes"]


def test_confirmation_requires_source_local_identity_basis_before_write(tmp_path):
    from graph_memory.extract_promote_proposal import (
        PromoteProposalError, compute_proposal_digest,
    )
    candidate = _candidate()
    package = copy.deepcopy(_prepare(tmp_path, candidate).review_package)
    del package["effect"]["identity_basis"]
    package["proposal_digest"] = compute_proposal_digest(package["effect"])
    writes = []
    with pytest.raises(PromoteProposalError, match="identity basis"):
        confirm_candidate_graph_admission(
            review_package=package, candidate_graph=candidate,
            governed_confirm=lambda: writes.append(True),
        )
    assert writes == []


@pytest.mark.parametrize("label", ["belongs_to", " belongs_to "])
def test_sealed_ownership_guess_can_reach_receipt_recovery_only(tmp_path, monkeypatch, label):
    from apps.live_control_server.services import candidate_graph_admission as admission
    candidate = _candidate()
    candidate["nodes"].append(_node("candidate:sword", "item"))
    candidate["edges"] = [dict(
        edge_id="candidate:edge:sword", from_node_id="candidate:sword", to_node_id="candidate:brin",
        relationship_type=label, label="belongs to", semantic_state=_semantic(),
        evidence_refs=[_evidence("sword")], proposed_action="create", confidence="medium", warnings=[],
    )]
    project = admission.project_candidate_graph_for_admission
    with monkeypatch.context() as old:
        old.setattr(admission, "project_candidate_graph_for_admission",
                    lambda raw: project(raw, _sealed_legacy=True))
        sealed = _prepare(tmp_path, candidate)
    assert not project(candidate)[0]["edges"]
    assert admission.project_candidate_graph_for_confirmation(
        review_package=sealed.review_package, candidate_graph=candidate,
    )["edges"] == candidate["edges"]
