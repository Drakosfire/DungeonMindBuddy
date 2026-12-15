"""Deterministic tests for the accepted-world C1S10 question gauntlet evaluator."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from graph_memory.retrieval.models import RETRIEVAL_RESULT_SCHEMA, RETRIEVAL_SOURCE_ANCHOR_READ_SCHEMA

from evals.graph_benchmark.run_current_corpus_question_gauntlet import (
    AGENT_FORBIDDEN_KEYS,
    AGENT_STOPPED,
    BENCHMARK_ID,
    C2S22_REVISION,
    CAMPAIGN_ID,
    CANDIDATE_NODE_ID,
    GOLD_PATH,
    LOADABILITY_CAMPAIGN_ID,
    LOADABILITY_SESSION_ID,
    PROJECT_ROOT,
    PUBLISHED_OBJECT_ID,
    STATUS_CANDIDATE_NOT_ADMITTED,
    STATUS_EXCERPT_READY,
    STATUS_PRODUCT_UNRESOLVED,
    STATUS_QUOTE_MISMATCH,
    TERMINAL_HEAD,
    UNRESOLVED_OWNING_BOUNDARY,
    WORLD_ID,
    assert_agent_request_sanitized,
    attribute_failure,
    build_agent_live_query_request,
    build_loadability_complete_object_request,
    build_qualitative,
    build_retrieval_search_request,
    candidate_public_view,
    classify_loadability,
    concept_matched,
    evaluate_agent_smoke,
    evaluate_dogfood_readiness,
    extract_agent_runtime_from_trace,
    extract_candidate_node,
    grade_agent_response,
    grade_answer,
    load_gold_questions,
    match_quotes_against_excerpts,
    parse_gold_markdown,
    pre_question_stop_reason,
    render_report,
    resolve_agent_runtime_identity,
    resolve_benchmark_revision,
    resolve_ledger_session_row,
    roll_up_seed_status,
    sealed_world_graph_context,
)

FIXTURE_REVISION = "rev:6d15a3f9f7d2208d444df1097db0166a"


def test_gold_parses_exactly_sixteen_questions_in_order() -> None:
    questions = load_gold_questions()
    assert len(questions) == 16
    assert [q.qid for q in questions] == [f"Q{i:02d}" for i in range(1, 17)]
    assert questions[0].question.startswith("What did the party's arcana check")
    assert "Stormspire Academy" in questions[1].must_include
    assert questions[13].must_not_claim  # Q14
    assert questions[15].must_not_claim  # Q16
    assert GOLD_PATH.exists()


def test_gold_parser_rejects_truncated_suite() -> None:
    text = GOLD_PATH.read_text(encoding="utf-8")
    # Drop Q16 block.
    truncated = text.rsplit("## Q16", 1)[0]
    with pytest.raises(ValueError, match="expected 16"):
        parse_gold_markdown(truncated)


def test_resolve_benchmark_revision_is_c1s10_not_terminal_head() -> None:
    row = resolve_benchmark_revision()
    assert row["campaign_id"] == CAMPAIGN_ID
    assert row["session_id"] == "session-10"
    assert row["receipt_child_revision"] == FIXTURE_REVISION
    assert row["receipt_child_revision"] != TERMINAL_HEAD
    assert row["receipt_child_revision"].startswith("rev:")


def test_sealed_world_graph_context_pins_historical_revision() -> None:
    ctx = sealed_world_graph_context(FIXTURE_REVISION)
    assert ctx["schema"] == "dmb_agent_world_graph_query_context_request_v1"
    assert ctx["world_id"] == WORLD_ID
    assert ctx["campaign_id"] == CAMPAIGN_ID
    assert ctx["revision_pin"] == FIXTURE_REVISION
    assert ctx["revision_pin"] != TERMINAL_HEAD
    assert ctx["focus"]["kind"] == "none"
    assert ctx["scope_mode"] == "campaign"
    assert ctx["admissibility"] == "gm"


def test_agent_request_is_fresh_session_without_gold_leakage() -> None:
    question = load_gold_questions()[0]
    request = build_agent_live_query_request(
        question_text=question.question,
        benchmark_revision=FIXTURE_REVISION,
    )
    assert request["query_backend"] == "hermes"
    assert request["text"] == question.question
    assert "hermes_session_id" not in request
    assert "hermes_session_pointer" not in request
    assert "conversation_history" not in request
    assert request["world_graph_context"]["revision_pin"] == FIXTURE_REVISION
    blob = json.dumps(request)
    assert question.gold_answer not in blob
    for concept in question.must_include:
        assert concept not in blob
    for key in AGENT_FORBIDDEN_KEYS:
        assert key not in request
        assert f'"{key}"' not in blob


def test_assert_agent_request_sanitized_rejects_history_and_gold_keys() -> None:
    request = build_agent_live_query_request(
        question_text="Who is Torbin?",
        benchmark_revision=FIXTURE_REVISION,
    )
    dirty = dict(request)
    dirty["conversation_history"] = [{"role": "user", "content": "prior"}]
    with pytest.raises(AssertionError, match="conversation_history"):
        assert_agent_request_sanitized(dirty)

    dirty2 = dict(request)
    dirty2["gold_answer"] = "secret"
    with pytest.raises(AssertionError, match="gold_answer"):
        assert_agent_request_sanitized(dirty2)

    dirty3 = dict(request)
    dirty3["hermes_session_id"] = "hptr-leak"
    with pytest.raises(AssertionError, match="hermes_session_id"):
        assert_agent_request_sanitized(dirty3)


def test_retrieval_search_request_seals_c1s10_revision() -> None:
    req = build_retrieval_search_request(
        query_text="Torbin",
        benchmark_revision=FIXTURE_REVISION,
    )
    assert req["schema"] == "dmb_world_graph_search_request_v1"
    assert req["worldId"] == WORLD_ID
    assert req["campaignId"] == CAMPAIGN_ID
    assert req["revisionPin"] == FIXTURE_REVISION
    assert req["revisionPin"] != TERMINAL_HEAD
    assert req["focus"]["kind"] == "none"
    assert req["scopeMode"] == "campaign"


def test_concept_matching_supports_slash_alternatives() -> None:
    hay = "The meat was extraplanar in origin."
    assert concept_matched(hay, "the meat is from another plane / extraplanar").matched
    assert not concept_matched(hay, "Stormspire Academy").matched


def test_grade_answer_full_partial_fail_and_must_not_claim() -> None:
    must = ["Head Alchemist", "Stormspire Academy"]
    full = grade_answer(
        answer_text="Take them to the Head Alchemist at Stormspire Academy.",
        must_include=must,
        must_not_claim=[],
    )
    assert full["grade"] == "FULL"

    partial = grade_answer(
        answer_text="Stormspire Academy can help with the mushrooms.",
        must_include=must,
        must_not_claim=[],
    )
    assert partial["grade"] == "PARTIAL"

    fail = grade_answer(
        answer_text="No relevant information.",
        must_include=must,
        must_not_claim=[],
    )
    assert fail["grade"] == "FAIL"

    forbidden = grade_answer(
        answer_text=(
            "Head Alchemist at Stormspire Academy. The Shepherd definitely leads "
            "the conspiracy."
        ),
        must_include=must,
        must_not_claim=["Shepherd definitely leads the conspiracy"],
    )
    assert forbidden["grade"] == "FAIL"
    assert forbidden["must_not_claim_fired"]


def test_artifact_shape_contract_keys() -> None:
    """Document the expected per-question artifact filenames for the runner."""
    expected = {
        "AUTHORITY.json",
        "READINESS.json",
        "SCORECARD.json",
    }
    per_q = {"oracle.json", "agent-request.json", "agent-response.json", "grade.json"}
    assert BENCHMARK_ID == "longmont-c1-sessions-01-10-graph-query-v1"
    assert expected and per_q
    expected.add("LOADABILITY.json")
    expected.add("DOGFOOD.json")
    assert "LOADABILITY.json" in expected
    assert "DOGFOOD.json" in expected


def test_c2s22_loadability_pin_is_not_c1s10_or_terminal_head() -> None:
    row = resolve_ledger_session_row(LOADABILITY_CAMPAIGN_ID, LOADABILITY_SESSION_ID)
    assert row["campaign_id"] == "longmont-c2"
    assert row["session_id"] == "session-22"
    assert row["receipt_child_revision"] == C2S22_REVISION
    assert row["receipt_child_revision"] != TERMINAL_HEAD
    assert row["receipt_child_revision"] != FIXTURE_REVISION


def test_loadability_complete_object_request_seals_c2s22() -> None:
    req = build_loadability_complete_object_request(
        node_id=CANDIDATE_NODE_ID,
        revision_pin=C2S22_REVISION,
        focus_session_id=LOADABILITY_SESSION_ID,
    )
    assert req["schema"] == "dmb_world_graph_object_projection_request_v1"
    assert req["worldId"] == WORLD_ID
    assert req["campaignId"] == LOADABILITY_CAMPAIGN_ID
    assert req["nodeId"] == CANDIDATE_NODE_ID
    assert req["revisionPin"] == C2S22_REVISION
    assert req["revisionPin"] != TERMINAL_HEAD
    assert req["focus"]["kind"] == "session"
    assert req["focus"]["sessionId"] == "session-22"
    assert req["originSurface"] == "ingest"

    published = build_loadability_complete_object_request(
        node_id=PUBLISHED_OBJECT_ID,
        revision_pin=C2S22_REVISION,
    )
    assert published["nodeId"] == PUBLISHED_OBJECT_ID
    assert published["focus"]["kind"] == "none"
    assert published["focus"]["sessionId"] is None


def test_classify_loadability_payload_present_product_missing() -> None:
    assert (
        classify_loadability(
            candidate_present=True,
            payload_present=True,
            product_found=False,
        )
        == STATUS_PRODUCT_UNRESOLVED
    )
    assert (
        classify_loadability(
            candidate_present=True,
            payload_present=False,
            product_found=False,
        )
        == STATUS_CANDIDATE_NOT_ADMITTED
    )
    assert (
        classify_loadability(
            candidate_present=False,
            payload_present=True,
            product_found=True,
            provenance_statuses=["excerpt_ready"],
        )
        == STATUS_EXCERPT_READY
    )
    assert (
        classify_loadability(
            candidate_present=True,
            payload_present=True,
            product_found=True,
            provenance_statuses=["excerpt_ready"],
            quotes_checked=True,
            quotes_all_matched=False,
        )
        == STATUS_QUOTE_MISMATCH
    )
    assert roll_up_seed_status(
        [STATUS_CANDIDATE_NOT_ADMITTED, STATUS_PRODUCT_UNRESOLVED]
    ) == STATUS_PRODUCT_UNRESOLVED


def test_s22_candidate_contains_loc_mireward_with_two_quotes() -> None:
    row = resolve_ledger_session_row(LOADABILITY_CAMPAIGN_ID, LOADABILITY_SESSION_ID)
    extracted = extract_candidate_node(
        PROJECT_ROOT / row["candidate_locator"],
        CANDIDATE_NODE_ID,
    )
    assert extracted["present"] is True
    assert extracted["label"] == "Mireward"
    assert extracted["evidence_ref_count"] == 2
    assert len(extracted["quotes"]) == 2
    public = candidate_public_view(extracted)
    assert "text" not in json.dumps(public)
    assert public["quote_count"] == 2
    # Graph Review evidence[2] is the 0-indexed third live extract, not
    # candidate evidence_refs[1]. Candidate quotes stay 2.
    assert all(quote["char_len"] > 0 for quote in public["quotes"])


def test_quote_mismatch_against_unrelated_excerpt() -> None:
    report = match_quotes_against_excerpts(
        [{"evidence_index": 0, "quote_index": 0, "char_len": 4, "text": "abcd"}],
        ["this paragraph does not contain the quote"],
    )
    assert report["quotes_checked"] is True
    assert report["quotes_all_matched"] is False
    matched = match_quotes_against_excerpts(
        [{"evidence_index": 0, "quote_index": 0, "char_len": 4, "text": "abcd"}],
        ["prefix abcd suffix"],
    )
    assert matched["quotes_all_matched"] is True


def test_dogfood_ready_is_false_when_ingested_object_is_unreadable() -> None:
    dogfood = evaluate_dogfood_readiness(
        harness_ready=True,
        agent_smoke_ok=True,
        loadability={
            "openable": False,
            "seed_status": STATUS_PRODUCT_UNRESOLVED,
            "identity_remap": {
                "from_candidate_id": "loc:mireward",
                "to_published_ids": ["node:location:mireward"],
            },
        },
    )
    assert dogfood["dogfood_ready"] is False
    assert any(b["id"] == "ingested_object_unreadable" for b in dogfood["blockers"])
    assert "cannot dogfood" in dogfood["rule"]


def test_dogfood_ready_is_false_when_hermes_cannot_run() -> None:
    dogfood = evaluate_dogfood_readiness(
        harness_ready=True,
        agent_smoke_ok=False,
        loadability={
            "openable": True,
            "seed_status": STATUS_EXCERPT_READY,
        },
    )
    assert dogfood["dogfood_ready"] is False
    assert any(b["id"] == "hermes_agent" for b in dogfood["blockers"])


def test_dogfood_ready_is_false_when_hermes_returns_no_answers() -> None:
    dogfood = evaluate_dogfood_readiness(
        harness_ready=True,
        agent_smoke_ok=True,
        loadability={
            "openable": True,
            "seed_status": STATUS_EXCERPT_READY,
        },
        agent_ran=True,
        agent_full=0,
        agent_tool_calls=0,
    )
    assert dogfood["dogfood_ready"] is False
    assert any(b["id"] == "hermes_cannot_answer" for b in dogfood["blockers"])


def test_report_status_is_not_ready_when_operator_cannot_dogfood() -> None:
    loadability = {
        "openable": False,
        "seed_status": STATUS_PRODUCT_UNRESOLVED,
        "identity_remap": {
            "from_candidate_id": "loc:mireward",
            "to_published_ids": ["node:location:mireward"],
        },
        "revision_pin": C2S22_REVISION,
        "payload_objects": [
            {"object_id": "node:location:mireward", "kind": "dnd5e:location"}
        ],
        "identities": [
            {
                "node_id": "loc:mireward",
                "payload_present": False,
                "product_found": False,
                "status": STATUS_CANDIDATE_NOT_ADMITTED,
            }
        ],
        "search_world": {"outcome": "empty"},
        "search_campaign": {"outcome": "empty"},
    }
    dogfood = evaluate_dogfood_readiness(
        harness_ready=True,
        agent_smoke_ok=False,
        loadability=loadability,
    )
    report = render_report(
        authority={
            "runtime_git_sha": "deadbeef",
            "acceptance_run_id": "acceptance",
            "acceptance_world_id": WORLD_ID,
            "benchmark_revision": FIXTURE_REVISION,
            "acceptance_terminal_head": TERMINAL_HEAD,
            "benchmark_id": BENCHMARK_ID,
            "gold_sha256": "abc",
            "agent_runtime": {
                "provider": "openai-api",
                "model_id": "gpt-5.6-luna",
                "api_mode": "chat_completions",
                "source": "agent_trace",
            },
        },
        readiness={"ready": True, "harness_ready": True},
        scorecard={
            "oracle_answerable": 0,
            "agent_full": 0,
            "agent_partial": 0,
            "agent_fail": 0,
            "agent_stopped": 0,
            "agent_suite": AGENT_STOPPED,
            "agent_skipped": True,
            "questions_started": False,
            "failure_counts": {k: 0 for k in "ABCDEF"},
            "oracle_unresolved_owning_boundary": 0,
            "head_before": TERMINAL_HEAD,
            "head_after": TERMINAL_HEAD,
            "historical_oracle": {
                "run_id": "gauntlet-dogfood-not-ready",
                "runtime_git_sha": "ff79374fffad38f07c4ce1807e3037015d74f451",
                "status": "superseded",
                "oracle_answerable": 4,
                "question_count": 16,
                "note": "Pre-fix capture. Not the canonical score.",
            },
            "qualitative": {},
            "dogfood": dogfood,
        },
        question_rows=[],
        run_id="test-run",
        loadability=loadability,
        dogfood=dogfood,
    )
    assert "**Status:** NOT READY — operator cannot dogfood this World" in report
    assert "oracle answerable: not started (STOP before Q01)" in report
    canonical = report.split("## Historical diagnostic", 1)[0]
    assert "oracle answerable: 4 / 16" not in canonical
    assert "If the operator cannot dogfood" in report
    status_line = report.split("**Status:**", 1)[1].split("\n", 1)[0]
    assert "COMPLETE" not in status_line
    assert "seed_status:     product_unresolved" in report
    assert "## Handbacks" in report
    assert "A proven:          0" not in report
    assert "ABC-unresolved:    12" not in report
    assert "A: 12" not in report
    assert "fail=A" not in report
    assert "Agent FAIL:        16 / 16" not in report
    assert "Agent suite:       STOPPED (not scored)" in report
    assert "D: 4" not in report
    assert "Readiness ready:" not in report
    assert "Retrieval harness ready" in report
    assert "Q01–Q16 started: `False`" in report
    assert "## Historical diagnostic (superseded; not the canonical score)" in report
    assert "oracle answerable 4 / 16" in report.split("## Historical diagnostic", 1)[1]
    assert "| 01 |" not in report
    assert "model=`gpt-5.6-luna`" in report
    assert "api_mode=`chat_completions`" in report


def test_oracle_miss_does_not_claim_graph_coverage_a() -> None:
    question = load_gold_questions()[2]
    assert (
        attribute_failure(
            question=question,
            oracle={
                "oracle_answerable": False,
                "primary_failure_bucket": UNRESOLVED_OWNING_BOUNDARY,
            },
            agent_grade="FAIL",
            agent_body={},
        )
        == UNRESOLVED_OWNING_BOUNDARY
    )
    assert (
        attribute_failure(
            question=load_gold_questions()[0],
            oracle={"oracle_answerable": True},
            agent_grade="FAIL",
            agent_body={
                "status": "ok",
                "mode": "hermes_graph_agent",
                "agent_trace": {
                    "model_calls": [
                        {
                            "status": "ok",
                            "api_mode": "chat_completions",
                            "requested_model": "gpt-5.6-luna",
                        }
                    ],
                },
            },
        )
        == "D"
    )
    assert (
        attribute_failure(
            question=load_gold_questions()[0],
            oracle={"oracle_answerable": True},
            agent_grade="FAIL",
            agent_body={
                "status": "partial",
                "mode": "hermes_graph_agent",
                "agent_trace": {
                    "model_calls": [
                        {
                            "status": "error",
                            "error_type": "BadRequestError",
                            "status_code": 400,
                        }
                    ],
                },
            },
        )
        is None
    )


def test_wrapped_model_error_is_not_agent_ready() -> None:
    smoke = evaluate_agent_smoke(
        http_status=200,
        body={
            "status": "partial",
            "mode": "hermes_graph_agent",
            "world_graph_context": {"revision_id": FIXTURE_REVISION},
            "agent_trace": {
                "mode": "hermes_graph_agent",
                "provider": "openai-api",
                "model": "gpt-5.6-luna",
                "context_summary": {"revision_id": FIXTURE_REVISION},
                "model_calls": [
                    {
                        "api_mode": "chat_completions",
                        "requested_model": "gpt-5.6-luna",
                        "status": "error",
                        "error_type": "BadRequestError",
                        "status_code": 400,
                    }
                ],
            },
        },
        benchmark_revision=FIXTURE_REVISION,
    )
    assert smoke["ok"] is False
    assert smoke["provider_unavailable"] is True
    assert smoke["mode_ok"] is True
    assert smoke["revision_ok"] is True
    assert smoke["error"]["code"] == "BadRequestError"


def test_model_call_error_stops_agent_grade_instead_of_d() -> None:
    question = load_gold_questions()[0]
    grade = grade_agent_response(
        question=question,
        response_record={
            "status_code": 200,
            "body": {
                "answer": "",
                "status": "partial",
                "mode": "hermes_graph_agent",
                "agent_trace": {
                    "context_summary": {"revision_id": FIXTURE_REVISION},
                    "model_calls": [
                        {
                            "status": "error",
                            "error_type": "BadRequestError",
                            "status_code": 400,
                            "api_mode": "chat_completions",
                            "requested_model": "gpt-5.6-luna",
                        }
                    ],
                },
            },
        },
        oracle={"oracle_answerable": True},
        benchmark_revision=FIXTURE_REVISION,
    )
    assert grade["agent_grade"] == AGENT_STOPPED
    assert grade["primary_failure"] is None
    assert grade["skip_reason"] == "agent_runtime_unavailable"


def test_agent_grade_uses_sealed_revision_not_trace_self_declaration() -> None:
    question = load_gold_questions()[0]
    body = {
        "answer": "usable",
        "status": "ok",
        "mode": "hermes_graph_agent",
        "world_graph_context": {"revision_id": TERMINAL_HEAD},
        "agent_trace": {
            "mode": "hermes_graph_agent",
            "context_summary": {"revision_id": TERMINAL_HEAD},
            "model_calls": [
                {
                    "status": "ok",
                    "api_mode": "chat_completions",
                    "requested_model": "gpt-5.6-luna",
                }
            ],
        },
    }
    self_declared = evaluate_agent_smoke(
        http_status=200,
        body=body,
        benchmark_revision=TERMINAL_HEAD,
    )
    assert self_declared["ok"] is True
    grade = grade_agent_response(
        question=question,
        response_record={"status_code": 200, "body": body},
        oracle={"oracle_answerable": True},
        benchmark_revision=FIXTURE_REVISION,
    )
    assert grade["agent_grade"] == AGENT_STOPPED
    assert grade["skip_reason"] == "agent_revision_mismatch"


def test_questions_do_not_begin_when_agent_readiness_fails() -> None:
    assert (
        pre_question_stop_reason(
            {
                "harness_ready": True,
                "dogfood_agent_ok": False,
                "agent_smoke": {"provider_unavailable": True, "revision_ok": True},
            }
        )
        == "agent_runtime_unavailable"
    )
    assert (
        pre_question_stop_reason(
            {"harness_ready": True, "dogfood_agent_ok": True}
        )
        is None
    )
    assert (
        pre_question_stop_reason(
            {"harness_ready": True, "dogfood_agent_ok": True},
            skip_agent=True,
        )
        == "operator_skip_agent"
    )


def test_qualitative_findings_do_not_claim_unproven_a() -> None:
    notes = build_qualitative(
        [
            {
                "question_id": "Q11",
                "agent_grade": AGENT_STOPPED,
                "primary_failure": UNRESOLVED_OWNING_BOUNDARY,
            },
            {
                "question_id": "Q06",
                "agent_grade": AGENT_STOPPED,
                "primary_failure": UNRESOLVED_OWNING_BOUNDARY,
            },
            {
                "question_id": "Q07",
                "agent_grade": AGENT_STOPPED,
                "primary_failure": None,
            },
            {
                "question_id": "Q08",
                "agent_grade": AGENT_STOPPED,
                "primary_failure": UNRESOLVED_OWNING_BOUNDARY,
            },
            {
                "question_id": "Q09",
                "agent_grade": AGENT_STOPPED,
                "primary_failure": UNRESOLVED_OWNING_BOUNDARY,
            },
            {
                "question_id": "Q10",
                "agent_grade": AGENT_STOPPED,
                "primary_failure": UNRESOLVED_OWNING_BOUNDARY,
            },
            {
                "question_id": "Q14",
                "agent_grade": AGENT_STOPPED,
                "primary_failure": UNRESOLVED_OWNING_BOUNDARY,
            },
            {
                "question_id": "Q15",
                "agent_grade": AGENT_STOPPED,
                "primary_failure": UNRESOLVED_OWNING_BOUNDARY,
            },
            {
                "question_id": "Q16",
                "agent_grade": AGENT_STOPPED,
                "primary_failure": UNRESOLVED_OWNING_BOUNDARY,
            },
        ]
    )
    blob = " ".join(notes.values())
    assert "fail=A" not in blob
    assert "fail=D" not in blob
    assert "Agent STOPPED" in notes["identity_continuity"]
    assert UNRESOLVED_OWNING_BOUNDARY in notes["identity_continuity"]
    assert "not scored" in notes["multi_hop"]


def test_agent_runtime_identity_records_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DUNGEONMIND_HERMES_GRAPH_MODEL", "gpt-5.6-luna")
    identity = resolve_agent_runtime_identity()
    assert identity["query_backend"] == "hermes"
    assert identity["model_id"] == "gpt-5.6-luna"
    assert identity["env_override"] == "gpt-5.6-luna"


def test_extract_agent_runtime_from_trace() -> None:
    observed = extract_agent_runtime_from_trace(
        {
            "mode": "hermes_graph_agent",
            "agent_trace": {
                "provider": "openai-api",
                "model": "gpt-5.6-luna",
                "runtime": "process_isolated",
                "model_calls": [
                    {
                        "api_mode": "chat_completions",
                        "requested_model": "gpt-5.6-luna",
                        "status": "error",
                        "error_type": "BadRequestError",
                        "status_code": 400,
                    }
                ],
            },
        }
    )
    assert observed["model_id"] == "gpt-5.6-luna"
    assert observed["api_mode"] == "chat_completions"
    assert observed["model_call_status_code"] == 400
    assert observed["model_call_error_type"] == "BadRequestError"


def _sealed_packet(operation="search"):
    return {
        "schema": RETRIEVAL_RESULT_SCHEMA, "operation": operation, "outcome": "enough",
        "snapshot": {
            "worldId": WORLD_ID, "campaignId": CAMPAIGN_ID, "scopeMode": "campaign",
            "admissibility": "gm", "focus": {"kind": "none"},
            "revisionId": FIXTURE_REVISION, "headRevisionId": TERMINAL_HEAD, "isHead": False,
        },
    }


@pytest.mark.parametrize("change", [
    {"worldId": "another"}, {"campaignId": "longmont-c2"}, {"scopeMode": "world"},
    {"revisionId": TERMINAL_HEAD}, {"revisionId": None}, {"isHead": True},
    {"headRevisionId": "rev:other"}, {"admissibility": "player"}, {"focus": {"kind": "session"}},
])
def test_wrong_snapshot_stops_before_provider(monkeypatch, change):
    from evals.graph_benchmark import run_current_corpus_question_gauntlet as runner

    body = _sealed_packet()
    body["snapshot"].update(change)
    body["requestSummary"] = {"revisionPin": FIXTURE_REVISION}

    def search(client, path, request):
        assert path.endswith("/retrieval/search")
        return 200, body

    monkeypatch.setattr(runner, "_post_json", search)
    readiness = runner.run_readiness(None, benchmark_revision=FIXTURE_REVISION)
    assert not readiness["harness_ready"]
    assert readiness["agent_smoke"]["skipped"]


def test_oracle_never_grades_search_terms_or_diagnostics(monkeypatch):
    from evals.graph_benchmark import run_current_corpus_question_gauntlet as runner

    def search(client, path, request):
        return 200, {
            **_sealed_packet(), "requestSummary": {"query_text": request["queryText"]},
            "diagnostics": [{"code": "note", "message": "extraplanar"}], "matchReasons": {"node": ["extraplanar"]},
        }

    monkeypatch.setattr(runner, "_post_json", search)
    result = runner.run_oracle_for_question(
        None, question=load_gold_questions()[0], benchmark_revision=FIXTURE_REVISION,
    )
    assert not result["oracle_answerable"]
    assert result["coverage_vs_must_include"]["match_ratio"] == 0


@pytest.mark.parametrize("fault", [None, "foreign_revision", "anchorId", "sourceArtifactId",
                                   "evidenceRefId", "http_error", "foreign_snapshot"])
def test_oracle_follows_only_verified_anchor_chain(monkeypatch, fault):
    from evals.graph_benchmark import run_current_corpus_question_gauntlet as runner

    identity = {"anchorId": "a", "sourceArtifactId": "s", "evidenceRefId": "e"}

    def read(client, path, request):
        assert request["revisionPin"] == FIXTURE_REVISION
        if path.endswith("/read"):
            assert fault != "foreign_revision"
            result = {"schema": RETRIEVAL_SOURCE_ANCHOR_READ_SCHEMA, **identity, "outcome": "enough", "content": "extraplanar", "snapshot": None}
            if fault in identity:
                result[fault] = "foreign"
            if fault == "foreign_snapshot":
                result["snapshot"] = {"revisionId": TERMINAL_HEAD}
            return (500 if fault == "http_error" else 200), result
        operation = path.rsplit("/", 1)[1]
        packet = _sealed_packet(operation)
        if operation == "object":
            revision = TERMINAL_HEAD if fault == "foreign_revision" else FIXTURE_REVISION
            packet["sourceAnchors"] = [{**identity, "revisionId": revision, "sourceDomain": "recap",
                                        "readable": True, "locatorKind": "source_span"}]
        else:
            packet["nodes"] = [{"nodeId": "n", "label": "Guardhouse", "kind": "location", "role": "seed"}]
        return 200, packet

    monkeypatch.setattr(runner, "_post_json", read)
    result = runner.run_oracle_for_question(
        None, question=load_gold_questions()[0], benchmark_revision=FIXTURE_REVISION,
    )
    assert result["oracle_answerable"] is (fault is None)
    if fault:
        assert result["stop_reason"] == "invalid_retrieval_response"
        assert "coverage_vs_must_include" not in result
    else:
        assert result["opened_source_anchors"] == [{"anchor_id": "a", "status_code": 200}]

@pytest.mark.parametrize("invalid", [
    {"schema": "unknown"}, {"nodes": [{"label": "extraplanar"}]},
    {"sourceAnchors": [None]},
    {"diagnostics": [{"severity": "error", "code": "failure", "message": "extraplanar"}]},
])
def test_invalid_oracle_packet_preserved_without_scoring(monkeypatch, invalid):
    from evals.graph_benchmark import run_current_corpus_question_gauntlet as runner

    body = {**_sealed_packet(), **invalid}
    monkeypatch.setattr(runner, "_post_json", lambda *_: (200, body))
    result = runner.run_oracle_for_question(
        None, question=load_gold_questions()[0], benchmark_revision=FIXTURE_REVISION,
    )
    assert result["stop_reason"] == "invalid_retrieval_response"
    assert [op["response"] for op in result["operations"]] == [body]


def test_node_kind_counts_but_unnamed_fallback_identifier_does_not():
    from evals.graph_benchmark.run_current_corpus_question_gauntlet import flatten_retrieval_text

    text = flatten_retrieval_text({"nodes": [
        {"nodeId": "node:extraplanar", "label": "node:extraplanar", "kind": "object"},
    ]})
    assert "object" in text
    assert "extraplanar" not in text


def test_longmont_chain_requires_every_session_in_order():
    from evals.graph_benchmark import historical_fixture as fixture

    parent = fixture.GENESIS
    parents = {parent: None}
    ledger = []
    for ordinal in range(1, 45):
        child = {10: FIXTURE_REVISION, 44: TERMINAL_HEAD}.get(ordinal, f"rev:{ordinal}")
        parents[child] = parent
        campaign, session = (1, ordinal) if ordinal <= 17 else (2, ordinal - 17)
        ledger.append({
            "ordinal": ordinal, "campaign_id": f"longmont-c{campaign}",
            "session_id": f"session-{session}", "sealed_parent_revision": parent,
            "receipt_child_revision": child,
        })
        parent = child
    fixture.verify_chain(parents, ledger)
    with pytest.raises(ValueError, match="lineage"):
        fixture.verify_chain({**parents, "rev:11": "rev:9"}, ledger)
    with pytest.raises(ValueError, match="lineage"):
        fixture.verify_chain(parents, [dict(ledger[0], campaign_id="longmont-c2"), *ledger[1:]])
    with pytest.raises(ValueError, match="44"):
        fixture.verify_chain(parents, ledger[:-1])
    with pytest.raises(ValueError, match="pins"):
        changed = [dict(row) for row in ledger]
        changed[9]["receipt_child_revision"] = changed[10]["sealed_parent_revision"] = "rev:other"
        changed_parents = dict(parents)
        changed_parents["rev:other"] = changed_parents.pop(FIXTURE_REVISION)
        changed_parents["rev:11"] = "rev:other"
        fixture.verify_chain(changed_parents, changed)


@pytest.mark.parametrize("url", [
    "", "postgresql://127.0.0.1:54329/another",
    "postgresql://example.invalid:54329/dmb_current_corpus_acceptance_v1",
    "postgresql://127.0.0.1:54329/dmb_current_corpus_acceptance_v1?hostaddr=192.0.2.1",
    "postgresql://127.0.0.1:54329/dmb_current_corpus_acceptance_v1?service=unknown",
])
def test_longmont_authority_must_be_an_explicit_local_restore(monkeypatch, url):
    from evals.graph_benchmark import historical_fixture as fixture

    monkeypatch.setenv("DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL", url)
    with pytest.raises(ValueError):
        fixture.connection_options()


def test_longmont_authority_uses_same_isolated_port_and_redacts_credentials(monkeypatch, tmp_path):
    from evals.graph_benchmark import run_current_corpus_question_gauntlet as runner

    monkeypatch.setenv("DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL",
                       "postgresql://test:private@127.0.0.1:34567/dmb_current_corpus_acceptance_v1")
    monkeypatch.setattr(runner.fixture, "inspect_fixture", lambda ledger: {"sessions": len(ledger)})
    monkeypatch.setattr(runner, "resolve_agent_runtime_identity", lambda: {})
    path = tmp_path / "ledger.json"
    row = {"campaign_id": CAMPAIGN_ID, "session_id": "session-10", "receipt_child_revision": FIXTURE_REVISION}
    path.write_text(json.dumps({"sessions": [row]}))
    monkeypatch.setattr(runner, "SESSION_LEDGER_PATH", path)
    record = runner.build_authority_record(
        benchmark_revision=FIXTURE_REVISION, ledger_row=resolve_benchmark_revision(path), run_id="test",
    )
    assert record["acceptance_database"]["host_port"] == "127.0.0.1:34567"
    assert "private" not in json.dumps(record)
    assert record["historical_snapshot"]["sessions"] == 1

def test_recomputed_revision_rejects_updated_digest_on_stale_id(monkeypatch):
    from types import SimpleNamespace
    from dungeonmind.domain.canonical import canonical_sha256
    from dungeonmind.domain.revision_ids import compute_revision_id
    from evals.graph_benchmark import historical_fixture as fixture

    payload = {"objects": []}
    fields = dict(world_id=WORLD_ID, parent_revision_id="prior", operation_ids=["one"],
                  graph_schema="dm_union_graph_v6", graph_payload_sha256=canonical_sha256(payload))
    pin = compute_revision_id(**fields)
    monkeypatch.setattr(fixture, "SESSION_TEN", pin)
    revision = SimpleNamespace(**fields, revision_id=pin)
    fixture.verify_revision(revision, payload, "prior")
    with pytest.raises(ValueError, match="identity"):
        fixture.verify_revision(revision, payload, "different")
    payload["objects"].append({"label": "changed"})
    revision.graph_payload_sha256 = canonical_sha256(payload)
    with pytest.raises(ValueError, match="identity"):
        fixture.verify_revision(revision, payload, "prior")


def test_source_pairs_are_scoped_to_the_acceptance_world():
    import sqlite3
    from evals.graph_benchmark import historical_fixture as fixture

    class LocalConnection:
        def execute(self, sql, values):
            return db.execute(sql.replace("%s", "?"), values)

    db = sqlite3.connect(":memory:")
    try:
        db.executescript("""
            ATTACH DATABASE ':memory:' AS dungeonmind;
            CREATE TABLE dungeonmind.source_artifacts (source_artifact_id, world_id);
            CREATE TABLE dungeonmind.source_revisions (source_artifact_id, source_revision_id);
            INSERT INTO dungeonmind.source_revisions VALUES ('recap', 'exact'), ('registry', 'first');
            INSERT INTO dungeonmind.source_artifacts VALUES ('recap', 'another');
        """)
        db.execute("INSERT INTO dungeonmind.source_artifacts VALUES ('registry', ?)", (WORLD_ID,))
        assert fixture.recorded_sources(LocalConnection()) == {("registry", "first")}
    finally:
        db.close()


def test_longmont_recap_bindings_verify_original_bytes_and_scope(tmp_path):
    from hashlib import sha256
    from evals.graph_benchmark.historical_fixture import recap_span_witness

    directory = tmp_path / "corpus/eldyrwild-markdown/Longmont Campaign/Campaign 1/Session Recaps"
    directory.mkdir(parents=True)
    rows, refs = [], []
    for n in range(1, 11):
        path = directory / f"{n}.md"
        raw = f"# Recap {n}\r\n\r\nA hidden fête.\r\nNext morning.".encode()
        path.write_bytes(raw)
        digest = sha256(raw).hexdigest()
        artifact = f"artifact:recap:longmont-c1:session-{n}:{digest[:12]}"
        pair = dict(source_artifact_id=artifact, source_revision_id="sha256:" + digest)
        rows.append(dict(original_path=str(path.relative_to(tmp_path)), original_sha256=digest,
                         campaign_id=CAMPAIGN_ID, session_id=f"session-{n}", **pair))
        binding = dict(schema_version="dm_evidence_ref_v1", source_domain="other",
                       evidence_role="support", can_open_source=False, can_highlight_span=False,
                       locator=None, uri=None, **pair)
        suffix = sha256(json.dumps(binding, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        key = f"evidence:{artifact}:{artifact}:span:{digest[:12]}:3-4:dmv1:{suffix}"
        refs.append(dict(evidence_ref_id=key, **pair))

    witness = recap_span_witness(rows, refs, tmp_path)
    assert witness["recap_count"] == witness["paragraph_count"] == 10
    assert set(witness) == {"recap_count", "paragraph_count", "witness_sha256"}
    assert recap_span_witness(rows, refs[::-1], tmp_path) == witness
    for changed in (
        {"evidence_ref_id": key.replace(":3-4:", ":3-3:")},
        {"evidence_ref_id": key[:-1] + "z"},
        {"source_revision_id": refs[0]["source_revision_id"]},
        {"source_artifact_id": refs[0]["source_artifact_id"]},
    ):
        with pytest.raises(ValueError, match="unique original paragraph"):
            recap_span_witness(rows, refs[:-1] + [refs[-1] | changed], tmp_path)
    with pytest.raises(ValueError, match="unique original paragraph"):
        recap_span_witness(rows, refs + refs[:1], tmp_path)
    with pytest.raises(ValueError, match="incomplete"):
        recap_span_witness(rows, refs[:-1], tmp_path)
    for changed in ({"campaign_id": "longmont-c2"}, {"original_path": "../outside.md"}):
        with pytest.raises(ValueError, match="outside accepted scope"):
            recap_span_witness(rows[:-1] + [rows[-1] | changed], refs, tmp_path)
    path.write_bytes(raw.replace(b"\r\n", b"\n"))
    with pytest.raises(ValueError, match="differs from accepted source"):
        recap_span_witness(rows, refs, tmp_path)
