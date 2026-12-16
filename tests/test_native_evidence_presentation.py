"""Losslessness of display, including structure, quoting and citation handles."""
from copy import deepcopy
from hashlib import sha256
import json

import pytest

from application_state.agent_conversation.native_evidence_presentation import (
    flat_native_evidence,
    restore_flat_native_evidence,
    reviewed_qualification_frame,
)


@pytest.mark.parametrize("value", [None, False, 0, 1.25, "_", "a\tb\nc\u2028d", [], {},
    {"0": [None, {"a/b~c": "quote\""}], "empty": []}])
def test_flatten_preserves_every_value_type_container_and_handle(value):
    frame = {"user_question": "Question", "input_status": "partial",
        "native_body_evidence": {"excerpts": [{"excerpt_handle": "body0", "text": "exact\nquote"}]},
        "native_assertions": {"status": "complete", "universal_absence_claimed": False,
            "assertions": [{"assertion_handle": "assertion0", "assertion": {"value": value}},
                {"assertion_handle": "assertion1", "different": {"0": False}}],
            "qualifications": {"qualification0": {"nested": [value], "scope": "campaign"}}}}
    original = deepcopy(frame)
    text, proof = flat_native_evidence(frame)
    assert restore_flat_native_evidence(text, proof) == original
    assert json.dumps(restore_flat_native_evidence(text, proof)) == json.dumps(original)
    assert frame == original
    assert flat_native_evidence(frame) == (text, proof)
    for handle in ["assertion0", "assertion1", "qualification0", "body0"]:
        assert handle in text


def test_flatten_handles_empty_tables_and_preserves_state():
    frame = {"native_assertions": {"assertions": [], "qualifications": {}, "state": None}}
    text, proof = flat_native_evidence(frame)
    assert restore_flat_native_evidence(text, proof) == frame
    assert json.dumps(restore_flat_native_evidence(text, proof)) == json.dumps(frame)


def test_readback_detects_changed_cells():
    frame = {"native_assertions": {"assertions": [{"assertion_handle": "a", "fact": "original"}], "qualifications": {}}}
    text, proof = flat_native_evidence(frame)
    assert restore_flat_native_evidence(text.replace('"original"', '"changed"'), proof) != frame


def test_shared_qualifications_merge_only_byte_identical_values_and_keep_interleaved_order():
    same = {"scope": "session", "uncertain": True, "text": "reported, not verified\nquote\t_"}
    frame = {"native_assertions": {"assertions": [
        {"assertion_handle": "a0", "assertion": {"qualification": "q3", "literal": "exact quote"}}],
        "qualifications": {"q0": same, "q1": {**same, "uncertain": False}, "q2": deepcopy(same),
                           "q3": {"text": same["text"], "uncertain": True, "scope": "session"},
                           "q4": {**same, "text": same["text"] + " "}}}}
    original = deepcopy(frame)
    text, proof = flat_native_evidence(frame)
    assert len(proof["tables"][1]["layouts"]) == 4
    assert '["q0","q2"]' in text
    assert ["qualification_handles"] in proof["tables"][1]["columns"]
    assert ["qualification_handles", 0] not in proof["tables"][1]["columns"]
    restored = restore_flat_native_evidence(text, proof)
    assert json.dumps(restored) == json.dumps(original)
    assert frame == original
    restored["native_assertions"]["qualifications"]["q0"]["scope"] = "changed"
    assert restored["native_assertions"]["qualifications"]["q2"]["scope"] == "session"
    with pytest.raises(ValueError, match="Duplicate shared"):
        restore_flat_native_evidence(text.replace('["q0","q2"]', '["q0","q0"]'), proof)
    with pytest.raises(ValueError, match="handles differ"):
        restore_flat_native_evidence(text.replace('["q0","q2"]', '["q0","unknown"]'), proof)


def test_historical_flat_proof_is_not_a_competing_runtime_reader():
    with pytest.raises(ValueError, match="pinned renderer"):
        restore_flat_native_evidence("historical artifact", {"tables": []})


@pytest.mark.parametrize("bad", [None, "binding", "pending", "incomplete", "duplicate", "reconstruction", "digest", "erasure"])
def test_reviewed_qualification_separation_preserves_every_other_value(bad):
    frame = {"native_assertions": {"assertions": [{"assertion_handle": "a0", "literal": "audit-id is an exact quote"}],
        "qualifications": {"q0": {"standing": "provisional", "domain_metadata": [
            {"world_context": {"source_qualification": "A report. audit-id Not omniscient.", "other": "audit-id"}}]}}},
        "native_body_evidence": {"text": "audit-id"}, "user_question": "audit-id?"}
    original = deepcopy(frame)
    compact = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    parts = [{"role": "meaning", "text": "A report. "}, {"role": "host_audit", "text": "audit-id "},
             {"role": "meaning", "text": "Not omniscient."}]
    record = {"qualification_handle": "q0", "domain_index": 0,
              "original_sha256": sha256("A report. audit-id Not omniscient.".encode()).hexdigest(), "parts": parts}
    review = {"schema": "dmb_reviewed_qualification_parts_v1", "reviewer": "Independent reviewer",
              "source_frame_sha256": sha256(compact(frame).encode()).hexdigest(), "records": [record]}
    if bad == "binding": review["source_frame_sha256"] = "wrong"
    elif bad == "pending": parts[0]["role"] = "pending"
    elif bad == "incomplete": review["records"] = []
    elif bad == "duplicate": review["records"].append(deepcopy(record))
    elif bad == "reconstruction": parts[0]["text"] = "Other meaning"
    elif bad == "digest": record["original_sha256"] = "wrong"
    elif bad == "erasure":
        for part in parts: part["role"] = "host_audit"
    if bad:
        with pytest.raises(ValueError): reviewed_qualification_frame(frame, review)
    else:
        result, proof = reviewed_qualification_frame(frame, review)
        expected = deepcopy(frame)
        expected["native_assertions"]["qualifications"]["q0"]["domain_metadata"][0]["world_context"]["source_qualification"] = "A report. Not omniscient."
        assert result == expected
        assert proof["original_frame_sha256"] != proof["presented_frame_sha256"]
    assert frame == original


@pytest.mark.parametrize("schema_fields", [
    {"standing": "provisional"},
    {"lifecycle": "active"},
    {"lifecycle": "active", "explicit_release_allowed": False},
])
def test_semantic_evidence_reads_both_graph_qualification_schemas(schema_fields):
    from application_state.agent_conversation.native_evidence_view import (
        expected_semantic_frame,
        semantic_frame,
    )

    host = {
        "schema": "dmb_surface_native_writer_evidence_v2",
        "input_status": "ready",
        "user_question": "What was reported?",
        "native_body_evidence": {"source_authority_status": "ready", "excerpts": []},
        "native_statements": {"status": "complete", "statements": []},
        "native_assertions": {
            "status": "complete",
            "assertions": [{"assertion": {
                "subject_entity_id": "host-entity-id",
                "predicate": "dnd5e:name",
                "value": {"kind": "literal", "value": "Witness"},
                "metadata": {
                    "scope": [],
                    "visibility": {"kind": "labels_any", "labels": ["gm"]},
                    "claim_mode": "dungeonbuddy.claim:belief",
                    "epistemic_basis": "reported",
                    "evidence_ref_ids": ["host-evidence-id"],
                    "temporal_scope": {"kind": "timeless"},
                    "domain_metadata": [],
                    **schema_fields,
                },
            }}],
        },
    }
    original = deepcopy(host)
    frame = semantic_frame(host)
    qualification = frame["native_assertions"]["qualifications"]["qualification0"]
    expected = {
        "scope": [],
        "claim_mode": "dungeonbuddy.claim:belief",
        "epistemic_basis": "reported",
        "temporal_scope": {"kind": "timeless"},
        "domain_metadata": [],
    }
    if "standing" in schema_fields:
        expected["standing"] = "provisional"
    assert qualification == expected
    assert expected_semantic_frame(host, frame) == frame
    assert host == original


def test_relationship_names_follow_the_directed_aliases_and_admitted_support():
    from application_state.agent_conversation.native_evidence_view import expected_semantic_frame, semantic_frame

    def row(subject, predicate, value, standing="established"):
        return {"assertion": dict(subject_entity_id=subject, predicate=predicate, value=value,
            metadata=dict(scope=[], visibility={}, claim_mode="fact", epistemic_basis="asserted",
                          evidence_ref_ids=["private"], temporal_scope={}, domain_metadata=[], standing=standing))}

    def name(subject, label, **kwargs):
        return row(subject, "dnd5e:name", dict(kind="literal", value=label), **kwargs)

    def edge(source, target):
        return row(source, "custom:mentors", dict(kind="entity_ref", entity_id=target))

    rows = [edge("b", "a"), edge("a", "c"), name("a", "Dara"), name("b", "Jory"),
            name("c", "Unconfirmed", standing="provisional")]
    host = dict(schema="dmb_surface_native_writer_evidence_v2", input_status="ready", user_question="Who mentors Dara?",
                native_body_evidence=dict(source_authority_status="ready", excerpts=[]),
                native_statements=dict(status="complete", statements=[]),
                native_assertions=dict(status="complete", assertions=rows))
    frame = semantic_frame(host)
    assert expected_semantic_frame(host, frame) == frame
    incoming, outgoing = frame["native_assertions"]["assertions"][:2]
    assert incoming["assertion"]["directed_relationship"] == (
        '[assertion0] "Jory" → mentors → "Dara" (names: assertion3, assertion2)')
    assert outgoing["assertion"]["directed_relationship"] == '[assertion1] "Dara" → mentors → entity2 (names: assertion2)'
    assert "private" not in json.dumps(frame)
    assert "relationship_facts" not in frame["native_assertions"]
    incoming["assertion"]["directed_relationship"] = "forged"
    assert expected_semantic_frame(host, frame) != frame
    with pytest.raises(ValueError, match="Malformed"):
        expected_semantic_frame(host, {"native_assertions": {"assertions": [{}]}})
    for item in (incoming, outgoing):
        del item["assertion"]["directed_relationship"]
    assert expected_semantic_frame(host, frame) == frame
    rows.append(name("a", "Another name"))
    rows.pop(3)
    projected = semantic_frame(host)["native_assertions"]["assertions"]
    assert all("directed_relationship" not in item["assertion"] for item in projected)


def test_relationship_selection_binds_claim_and_both_names():
    from application_state.agent_conversation.native_evidence_view import (
        expected_semantic_frame, semantic_frame, selected_relationship,
    )

    def row(subject, predicate, **value):
        return {"assertion": dict(subject_entity_id=subject, predicate=predicate, value=value,
            metadata=dict(scope=[], visibility={}, claim_mode="fact", epistemic_basis="asserted",
                          evidence_ref_ids=[], temporal_scope={}, domain_metadata=[], standing="established"))}

    rows = [row("a", "custom:leads", kind="entity_ref", entity_id="b"),
            row("b", "custom:leads", kind="entity_ref", entity_id="c")]
    rows.extend(row(subject, "dnd5e:name", kind="literal", value=name)
                for subject, name in zip("abc", ["Anya", "Basil", "Cleo"]))
    host = dict(schema="dmb_surface_native_writer_evidence_v2", input_status="ready", user_question="Who leads Basil?",
                native_body_evidence=dict(source_authority_status="ready", excerpts=[]),
                native_statements=dict(status="complete", statements=[]),
                native_assertions=dict(status="complete", assertions=rows))
    frame = semantic_frame(host)
    assert expected_semantic_frame(host, frame) == frame
    choice = dict(kind="relationship_fact", lookup="? → leads → Basil [assertion0.0]")
    assert frame["native_assertions"]["relationship_facts"]["assertion0"]["lookups"] == [
        '? → leads → "Basil"', '"Anya" → leads → ?']
    roles = deepcopy(host)
    for entry in roles["native_assertions"]["assertions"][:2]:
        entry["assertion"]["predicate"] = "custom:guardian_of"
    offers = semantic_frame(roles)["native_assertions"]["relationship_facts"]
    assert offers["assertion0"]["lookups"] == ['"Basil"’s guardian is who?', 'Whose guardian is "Anya"?']
    assert offers == semantic_frame(roles | {"user_question": "A different question"})["native_assertions"]["relationship_facts"]
    assert selected_relationship(frame, choice) == dict(kind="native_assertion_claim",
        text='"Anya" → leads → "Basil"', assertion_handles=["assertion0", "assertion2", "assertion3"])
    for change in (dict(lookup="? → leads → Basil [assertion1.0]"), dict(lookup=[]), dict(text="forged"), dict(assertion_handles=[])):
        with pytest.raises(ValueError, match="offered relationship"):
            selected_relationship(frame, choice | change)
    unrelated = deepcopy(host)
    unrelated["native_assertions"]["assertions"].append(row("a", "custom:follows", kind="entity_ref", entity_id="c"))
    assert set(semantic_frame(unrelated)["native_assertions"]["relationship_facts"]) == {"assertion0", "assertion1"}
    unrelated["native_assertions"]["assertions"].append(row("d", "dnd5e:name", kind="literal", value="  bASIL  "))
    assert "relationship_facts" not in semantic_frame(unrelated)["native_assertions"]
    frame["native_assertions"]["relationship_facts"]["assertion0"]["target"] = "Cleo"
    assert expected_semantic_frame(host, frame) != frame
    del frame["native_assertions"]["relationship_facts"]
    assert expected_semantic_frame(host, frame) == frame
    with pytest.raises(ValueError, match="offered relationship"):
        selected_relationship(frame, choice)
    rows[0]["assertion"]["metadata"]["standing"] = "provisional"
    assert "relationship_facts" not in semantic_frame(host)["native_assertions"]


def test_relationship_labels_keep_quotes_out_of_schema_and_preserve_citation_identity():
    from application_state.agent_conversation.native_evidence_view import relationship_choices

    question = 'Whose guardian is "A\\nΩ"?'
    facts = {h: {"lookups": [question, question]} for h in ("assertion0", "assertion1")}
    choices = relationship_choices(facts)
    assert len(choices) == 4
    assert all('"' not in key and "\\" not in key and "Ω" in key for key in choices)
    assert set(choices.values()) == set(facts)
