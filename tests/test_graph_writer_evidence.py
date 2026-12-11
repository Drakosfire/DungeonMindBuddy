from dataclasses import replace

import pytest
from worldkeeper.application import contracts as wk

from apps.live_control_server.services.graph_writer import compile_evidence_backed_group


def _candidate_group():
    metadata = wk.AudienceAssertionMetadata(
        scope=(),
        visibility=wk.Visibility("labels_any", ("gm",)),
        epistemic_basis="asserted",
        claim_mode="dungeonbuddy.claim:fact",
        lifecycle="active",
        evidence_ref_ids=("claim-span",),
        temporal_scope=wk.TemporalScope(kind="unknown"),
    )
    fact = wk.CreateFact("summary", "dnd5e:summary", wk.LiteralFactValue.from_json("A keeper"), metadata)
    relationship = wk.CreateRelationship(
        "connection", wk.DurableObjectRef("keeper"), "dungeonbuddy.custom:guards",
        wk.DurableObjectRef("lighthouse"), replace(metadata, evidence_ref_ids=("relationship-span",)),
    )
    return wk.UseExisting("keeper", (fact,)), relationship


def test_existing_object_fact_and_relationship_share_one_intent():
    operations = _candidate_group()

    result = compile_evidence_backed_group(
        "world", operations, frozenset({"claim-span", "relationship-span"}), producer="corpus",
    )

    assert result == wk.WorldChangeIntent(space_id="world", producer="corpus", operations=operations)


@pytest.mark.parametrize("relationship_refs", [(), ("foreign-span",), ("relationship-span", "foreign-span")])
def test_group_rejects_missing_or_foreign_support(relationship_refs):
    obj, relationship = _candidate_group()
    relationship = replace(relationship, metadata=replace(relationship.metadata, evidence_ref_ids=relationship_refs))

    with pytest.raises(ValueError, match="admitted support for this source"):
        compile_evidence_backed_group(
            "world", (obj, relationship), frozenset({"claim-span", "relationship-span"}), producer="corpus",
        )


def test_group_cannot_create_a_new_object_with_only_a_supported_summary():
    obj, _ = _candidate_group()
    with pytest.raises(ValueError, match="name and classification"):
        compile_evidence_backed_group(
            "world", (wk.CreateObject("keeper", obj.facts),), frozenset({"claim-span"}), producer="corpus",
        )


@pytest.mark.parametrize(("name", "kind"), [
    (wk.LiteralFactValue("  "), wk.TermRefFactValue("dnd5e:npc")),
    (wk.LiteralFactValue(42), wk.TermRefFactValue("dnd5e:npc")),
    (wk.LiteralFactValue("Mara"), wk.LiteralFactValue("dnd5e:npc")),
    (wk.LiteralFactValue("Mara"), wk.TermRefFactValue("  ")),
])
def test_new_object_requires_a_nonblank_literal_name_and_classification_term(name, kind):
    obj, _ = _candidate_group()
    metadata = obj.facts[0].metadata
    operation = wk.CreateObject("keeper", (
        wk.CreateFact("name", "dnd5e:name", name, metadata),
        wk.CreateFact("kind", "dnd5e:classification", kind, metadata),
    ))

    with pytest.raises(ValueError, match="name and classification"):
        compile_evidence_backed_group("world", (operation,), frozenset({"claim-span"}), producer="corpus")
