import pytest
from dungeonmind.application.vnext.frozen_json import freeze_json_value
from types import SimpleNamespace as NS
from graph_memory.extraction.corpus_reader.event_groups import event_groups
from graph_memory.extraction.corpus_reader.identity import (
    Decision,
    Occurrence,
    RoleKey,
    resolve,
)
from graph_memory.extraction.corpus_reader.role_graph import Endpoint, project


@pytest.mark.parametrize("freeze", [dict, freeze_json_value])
def test_only_live_reviewed_roles_with_authorized_evidence(freeze):
    endpoints = []
    decisions = []
    assertions = []
    for i, (role, campaign) in enumerate(
        [
            ("actor", "a"),
            ("target", "a"),
            ("reporter", "a"),
            ("actor", "b"),
            ("actor", "a"),
        ]
    ):
        event, rid, proof = f"event{i}", f"role{i}", f"proof{i}"
        o = Occurrence(RoleKey(str(i), "1", role, 0), "world", campaign, proof, "Fin")
        endpoints.append(Endpoint(event, rid, o, (proof,)))
        if i != 4:
            decisions.append(Decision(str(i), o, "fin", "review"))
        meta = NS(
            claim_mode="dungeonbuddy.claim:observed_event",
            scope=[NS(axis="dungeonbuddy.scope:campaign", value=campaign)],
            evidence_ref_ids=[proof],
            domain_metadata=[
                NS(
                    payload=freeze(
                        dict(
                            schema="dmb_corpus_topology_v1",
                            kind="role",
                            role=role,
                            index=0,
                        )
                    )
                )
            ],
        )
        for k, p, v in [
            (event, "classification", NS(kind="term_ref", term="dnd5e:event")),
            (rid, "name", NS(kind="literal", value="Fin")),
            (event, "associated_with", NS(kind="entity_ref", entity_id=rid)),
        ]:
            assertions.append(
                NS(subject_entity_id=k, predicate="dnd5e:" + p, value=v, metadata=meta)
            )

    def graph():
        return project(
            endpoints, resolve(tuple(e.occurrence for e in endpoints), decisions)
        )

    g = graph()
    assert event_groups(g, reversed(assertions)) == [
        (["role0", "role1"], ["event0", "event1"])
    ]
    for i in range(6):
        assert not event_groups(g, assertions[:i] + assertions[i + 1 :])
    decisions.append(
        Decision("remove", endpoints[0].occurrence, None, "withdraw", ("0",))
    )
    assert not event_groups(graph(), assertions)
    assertions[0].metadata.evidence_ref_ids = ["stale"]
    assert not event_groups(g, assertions)
