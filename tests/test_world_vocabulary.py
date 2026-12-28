"""Closure over the real ingestion catalogs and the pinned World profile."""

from types import SimpleNamespace as Row

import pytest
from dungeonmind_dnd.application.world_object_vocabulary import (
    load_builtin_world_object_v5_vocabulary,
    load_builtin_world_object_v6_vocabulary,
)

from graph_memory.candidate_graph_preview import NODE_TYPES
from graph_memory.predicate_catalog import V1_EXACT_PREDICATES
from graph_memory.vnext.domain_runtime import dungeonbuddy_dnd5e_manual_profile
from graph_memory.vnext.vocabulary_audit import audit
from graph_memory.vnext.world_vocabulary import (
    BUDDY_KINDS,
    BUDDY_RELATIONS,
    FORWARD,
    INVERSE,
    KINDS,
    RELATIONS,
    ReviewRequired,
    classification,
    qualify,
    relationship,
)


def test_all_declarations_accounted_for():
    assert not (BUDDY_KINDS & KINDS.keys())
    assert not (BUDDY_RELATIONS & RELATIONS.keys())
    assert set(FORWARD.values()) | set(INVERSE.values()) <= RELATIONS.keys()
    assert len(set(V1_EXACT_PREDICATES) & RELATIONS.keys()) == 35
    for label in NODE_TYPES:
        assert classification(label)
    for label in V1_EXACT_PREDICATES:
        if label != "belongs_to":
            assert relationship(label)
    for domain in (
        load_builtin_world_object_v5_vocabulary(),
        load_builtin_world_object_v6_vocabulary(),
    ):
        assert {t.term for t in domain.object_kinds} <= set(KINDS.values())
        assert {t.term for t in domain.predicates} <= {
            t.term for t in RELATIONS.values()
        }
    profile = dungeonbuddy_dnd5e_manual_profile()
    assert {x.term for x in RELATIONS.values()} - {
        t.term for t in profile.predicates
    } == {
        "dnd5e:located_at",
        "dnd5e:appears_to",
        "dnd5e:communicates_with",
        "dnd5e:governs",
    }
    for kind in KINDS:
        assert classification(kind) == "dnd5e:" + kind
    for label in RELATIONS:
        assert relationship(label).term == "dnd5e:" + label


def test_no_name_or_role_guessing():
    assert classification("character") == "dungeonbuddy:character"
    assert classification("pc") == "dnd5e:player_character"
    assert classification("clue") != classification("mystery")
    assert classification("session_beat") != classification("event")
    assert (
        qualify("holds", classification("character"), "dnd5e:item").term
        == "dnd5e:holds"
    )
    with pytest.raises(ReviewRequired):
        qualify("operates", classification("character"), "dnd5e:location")
    with pytest.raises(ReviewRequired):
        qualify("holds", "dnd5e:item", "dnd5e:item")
    with pytest.raises(ReviewRequired):
        qualify("belongs_to", "dnd5e:item", "dnd5e:faction")
    with pytest.raises(ReviewRequired):
        classification("foreign:item")
    with pytest.raises(ReviewRequired):
        relationship("other:owns")


def test_directions_and_scoped_extensions():
    assert qualify("north_of", "dnd5e:location", "dnd5e:location").reverse
    cause = qualify("caused_by", "dnd5e:event", "dnd5e:npc")
    assert cause.reverse and cause.term == "dnd5e:causes"
    assert (
        qualify("occurred_at", "dnd5e:event", "dnd5e:location").term
        == "dnd5e:occurs_at"
    )
    assert relationship("precedes").term == "dungeonbuddy.custom:precedes"
    assert relationship("on_timeline").term == "dungeonbuddy.custom:on_timeline"


def test_census_preserves_multiplicity_and_distinguishes_unqualified_endpoints():
    def claim(s, p, **value):
        return Row(
            subject_entity_id=s, predicate=p, value=Row(**value), metadata=Row(scope=())
        )

    def kind(s, t):
        return claim(s, "dnd5e:classification", kind="term_ref", term=t)

    def edge(p, target):
        return claim("person", p, kind="entity_ref", entity_id=target)

    claims = [
        edge("dungeonbuddy.custom:possesses", "lamp"),
        edge("dungeonbuddy.custom:possesses", "missing"),
        edge("dungeonbuddy.custom:possesses", "ambiguous"),
        edge("dnd5e:possesses", "lamp"),
        edge("other:possesses", "lamp"),
        edge("dungeonbuddy.custom:precedes", "event"),
        kind("person", "dungeonbuddy:character"),
        kind("lamp", "dungeonbuddy:item"),
        kind("lamp", "dungeonbuddy:item"),
        kind("ambiguous", "dnd5e:item"),
        kind("ambiguous", "dnd5e:location"),
        kind("foreign", "other:item"),
        claim("lamp", "dnd5e:name", kind="literal", value="Private label"),
    ]
    observed = audit(iter(claims))
    assert observed.kinds["dungeonbuddy:item", "replace", "dnd5e:item"] == 2
    assert observed.kinds["other:item", "review", "foreign_kind"] == 1
    assert (
        observed.edges["dungeonbuddy.custom:possesses", "replace", "dnd5e:possesses"]
        == 1
    )
    assert (
        observed.edges["dungeonbuddy.custom:possesses", "review", "unresolved_endpoint"]
        == 2
    )
    assert observed.edges["dnd5e:possesses", "keep", "dnd5e:possesses"] == 1
    assert observed.edges["other:possesses", "review", "foreign_predicate"] == 1
    assert sum(observed.edges.values()) == 6
    assert observed.report() == audit(reversed(claims)).report()
    assert "Private label" not in str(observed.report())


def test_census_cannot_borrow_endpoint_type_from_another_campaign():
    def claim(s, p, c, **value):
        scope = [Row(axis="dungeonbuddy.scope:campaign", value=c)] if c else []
        return Row(
            subject_entity_id=s,
            predicate=p,
            value=Row(**value),
            metadata=Row(scope=scope),
        )

    report = audit(
        [
            claim(
                "p",
                "dnd5e:classification",
                None,
                kind="term_ref",
                term="dnd5e:player_character",
            ),
            claim(
                "i",
                "dnd5e:classification",
                "b",
                kind="term_ref",
                term="dungeonbuddy:item",
            ),
            claim("i", "dnd5e:classification", "b", kind="term_ref", term="dnd5e:item"),
            *[
                claim(
                    "p",
                    "dungeonbuddy.custom:possesses",
                    c,
                    kind="entity_ref",
                    entity_id="i",
                )
                for c in ("a", "b", None)
            ],
        ]
    )
    assert report.item_subjects == 1
    assert (
        report.edges["dungeonbuddy.custom:possesses", "review", "unresolved_endpoint"]
        == 2
    )
    assert (
        report.edges["dungeonbuddy.custom:possesses", "replace", "dnd5e:possesses"] == 1
    )


def test_current_graph_profile_and_no_extension_escape():
    from dungeonmind.domain.canonical import canonical_sha256
    from apps.live_control_server.services import native_graph_explorer as graph
    from graph_memory.vnext import domain_runtime as runtime
    from graph_memory.vnext.world_vocabulary import directed

    current = runtime.dungeonbuddy_dnd5e_world_profile()
    assert canonical_sha256(current.model_dump(mode="json")) == runtime.DUNGEONBUDDY_WORLD_PROFILE_DIGEST
    allowed = graph._profile_capabilities(current)["allowed_predicates"]
    assert set(allowed) == RELATIONS.keys()
    for label in allowed:
        assert graph._native_predicate(label, current) == RELATIONS[label].term
    assert graph._native_predicate("met_at", current) == "dungeonbuddy.custom:met_at"
    for label in ("within", "child_of", "belongs_to", "dungeonbuddy.custom:possesses"):
        with pytest.raises(graph.NativeGraphExplorerError):
            graph._native_predicate(label, current)
    for label in ("possesses", "allied_with", "occurred_at"):
        with pytest.raises(graph.NativeGraphExplorerError):
            graph._native_predicate(label, runtime.dungeonbuddy_dnd5e_custom_predicate_profile())
    assert directed("north_of", "one", "two") == ("two", "dnd5e:south_of", "one")
    assert directed("within", "one", "two") == ("one", "dnd5e:located_in", "two")


def test_previous_ownership_guess_cannot_be_dispatched_as_a_new_write():
    from apps.live_control_server.integrations.dungeonmind.world_graph_writes import (
        WorldGraphWriteError, _require_unambiguous_edges,
    )
    from apps.live_control_server.services.graph_object_authoring_prepare import (
        GraphObjectAuthoringError, validate_graph_review_predicates,
    )

    with pytest.raises(GraphObjectAuthoringError):
        validate_graph_review_predicates([Row(assertion_kind="relationship", relationship_type="belongs_to")])
    with pytest.raises(WorldGraphWriteError):
        _require_unambiguous_edges(Row(accepted_assertions=[
            Row(assertion_kind="edge", predicate="belongs_to", value='{"dm_predicate":"dnd5e:owns"}')
        ]))


def test_current_chronology_excludes_retired_event_spelling():
    from apps.live_control_server.services.native_graph_inspection import _event_term

    assert _event_term(Row(profile_revision="4"), "dungeonbuddy:event")
    assert _event_term(Row(profile_revision="5"), "dnd5e:event")
    assert not _event_term(Row(profile_revision="5"), "dungeonbuddy:event")
