from dataclasses import replace

import pytest
from worldkeeper.application import contracts as wk

from apps.live_control_server.integrations.worldkeeper.corpus_claims import claim_intent
from graph_memory.extraction.corpus_reader import admission
from graph_memory.vnext.domain_runtime import GM_LABEL
from tests.test_corpus_reader import claim, statement


def _recap(**fields):
    data = dict(kind="event", now=["2.3"], past=[]) | fields
    [finding] = admission.recap(
        {"records": [claim(**data)], "decisions": []}, {"2.3": None}, {"1.1": None}
    ).findings
    return finding


def _intent(finding, **changes):
    options = (
        dict(
            campaign="voyage",
            session=2,
            audience_schema=True,
            evidence={"2.3": "ev:current"},
        )
        | changes
    )
    return claim_intent("lab", "source", finding, **options)


@pytest.mark.parametrize(
    ("standing", "mode"),
    [
        ("proposed", "plan"),
        ("hypothesis", "belief"),
        ("reported", "fact"),
        ("observed", "observed_event"),
    ],
)
def test_only_the_observed_event_receives_an_occurrence(standing, mode):
    finding = _recap(standing=standing)
    (operation,) = _intent(finding).operations
    assert isinstance(operation, wk.CreateObject)
    facts = {item.predicate: item for item in operation.facts}
    assert ("dnd5e:classification" in facts) == (standing == "observed")
    for item in facts.values():
        assert item.metadata.visibility == wk.Visibility("labels_any", (GM_LABEL,))
        assert item.metadata.scope[0].value == "voyage"
        assert item.metadata.claim_mode == "dungeonbuddy.claim:" + mode
        assert (item.metadata.temporal_scope.kind == "domain_ref") == (
            standing == "observed"
        )
    summary = facts["dnd5e:summary"]
    payload = wk.thaw_json(summary.metadata.domain_metadata[0].payload)
    assert payload["statement"]["standing"] == standing
    assert payload["statement"]["modality"] == "intent"
    assert "Unconfirmed" in summary.value.value and "Sol" in summary.value.value
    assert "ship" in _intent(_recap(text="?")).operations[0].facts[1].value.value


def test_history_and_reference_are_not_events_or_unchecked_links():
    finding = _recap(kind="link", standing="observed", past=["1.1"])
    refs = {"2.3": "ev:current", "1.1": "ev:earlier"}
    result = _intent(finding, evidence=refs)
    (name, summary) = result.operations[0].facts
    assert summary.metadata.epistemic_basis == "inferred"
    assert name.metadata.temporal_scope.kind == "unknown"
    assert wk.thaw_json(summary.metadata.domain_metadata[0].payload)["earlier"] == [
        "ev:earlier"
    ]
    for bad in (
        dict(session=3),
        dict(campaign=None),
        dict(evidence={"2.3": "same", "1.1": "same"}),
        dict(evidence={"2.3": "one"}),
    ):
        with pytest.raises(ValueError):
            _intent(finding, **(dict(evidence=refs) | bad))
    sealed = admission.reference(
        {
            "brief": "Example",
            "assertions": [statement("A1", links=["A2", "A3", "A1"]), statement("A2")],
        },
        {"W2.1": None},
        {},
    )
    (obj,) = _intent(
        sealed.findings[0], campaign=None, session=None, evidence={"W2.1": "ev:source"}
    ).operations
    _, summary = obj.facts
    assert not summary.metadata.scope
    payload = wk.thaw_json(summary.metadata.domain_metadata[0].payload)
    assert payload["related"] == ["A2"] and "links" not in payload["statement"]
    with pytest.raises(ValueError):
        _intent(replace(finding, earlier=()), evidence={"2.3": "ev:a"})


@pytest.mark.parametrize("historical", [False, True])
def test_disputed_statement_is_never_an_occurrence(historical):
    fields = {"kind": "link", "past": ["1.1"]} if historical else {}
    refs = {"2.3": "ev:new"} | ({"1.1": "ev:old"} if historical else {})
    result = _intent(_recap(standing="disputed", **fields), evidence=refs)
    name, summary = result.operations[0].facts
    assert "Disputed" in name.value.value
    assert summary.metadata.epistemic_basis == "speculative"
    assert summary.metadata.claim_mode == "dungeonbuddy.claim:belief"
    assert summary.metadata.temporal_scope.kind == "unknown"
    assert (
        wk.thaw_json(summary.metadata.domain_metadata[0].payload)["statement"][
            "standing"
        ]
        == "disputed"
    )
