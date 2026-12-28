from types import SimpleNamespace
import pytest
from dungeonmind.contracts.vnext.domain import Assertion, AssertionV2
from apps.live_control_server.services.player_inventory.projection import (
    AXIS,
    Observation,
    project,
)


def assertion(k, s, p, t, when=None, scope="", mode="fact", lifecycle=None):
    meta = dict(
        scope=[dict(axis=AXIS, value=scope)] if scope else [],
        visibility=dict(kind="labels_any", labels=["role:gm"]),
        epistemic_basis="asserted",
        claim_mode="dungeonbuddy.claim:" + mode,
        evidence_ref_ids=["source:" + k],
        temporal_scope=dict(
            kind="domain_ref",
            schema="dungeonbuddy.time:fictional_anchor_v1",
            payload={"start": {"session": when}},
        )
        if when
        else dict(kind="unknown"),
    )
    if lifecycle:
        meta["lifecycle"] = lifecycle
    else:
        meta["standing"] = "established"
    value = dict(kind="entity_ref", entity_id=t)
    if p == "name":
        value = dict(kind="literal", value=t)
    if p == "classification":
        value = dict(kind="term_ref", term="dnd5e:" + t)
    return (AssertionV2 if lifecycle else Assertion)(
        assertion_id=k,
        subject_entity_id=s,
        predicate="dnd5e:" + p,
        value=value,
        metadata=meta,
    )


def world():
    return [
        assertion("pc", "pc", "classification", "player_character"),
        assertion("item", "i", "classification", "item"),
        assertion("n", "i", "name", "Lantern"),
        assertion("get", "pc", "possesses", "i", 5, "a"),
    ]


def read(rows, session=None, reviews=(), sheet=None):
    return project(rows, "pc", "a", session, sheet, reviews)


def test_separate_occurrences_and_campaigns():
    sheet = SimpleNamespace(
        pc_id="pc",
        revision=3,
        digest="abc",
        sheet=SimpleNamespace(inventory="Lantern\nLantern"),
    )
    rows = world() + [
        assertion("j", "j", "classification", "item"),
        assertion("nj", "j", "name", "Lantern"),
        assertion("c", "pc", "carries", "j", 8, "a", lifecycle="active"),
        assertion("other", "x", "holds", "j", 9, "b"),
        assertion("gone", "x", "holds", "j", 10, "a", lifecycle="retracted"),
        assertion("creature", "pc", "holds", "fey"),
        assertion("b", "fey", "classification", "creature"),
    ]
    assert [x["key"] for x in read(rows, sheet=sheet)] == [
        "graph:i",
        "graph:j",
        "sheet:3:1",
        "sheet:3:2",
    ]
    assert read(rows, 4, sheet=sheet) == []
    assert [x["state"] for x in read(rows, 9)] == ["possessed", "carried"]
    assert read(rows, 9)[0]["history"][0]["refs"] == ["source:get"]


def test_offer_does_not_transfer_or_set_amount():
    rows = world() + [
        assertion("offer", "other", "holds", "i", 7, "a", "plan"),
        assertion("again", "pc", "possesses", "i", 6, "a"),
    ]
    (item,) = read(rows)
    assert item["state"] == "possessed" and item["quantity"] is None
    assert len(item["history"]) == 3
    rows.append(assertion("box", "chest", "contains", "i", 8, "a"))
    assert read(rows, 8)[0]["place"] == "chest"
    rows.append(assertion("sold", "buyer", "carries", "i", 9, "a"))
    assert read(rows)[0]["state"] == "held elsewhere"
    rows.append(assertion("other", "pc", "holds", "i", 9, "a"))
    assert read(rows)[0]["state"] == "unknown"


def test_gm_witness_and_later_evidence():
    rows = world()
    (item,) = read(rows)
    review = dict(
        version=1,
        key=item["key"],
        name=item["name"],
        basis=item["basis"],
        observation=Observation(
            session=6,
            state="carried",
            quantity=2,
            note="GM count",
            light=dict(feet=5, band="dim", exposure="exposed"),
        ).model_dump(),
    )
    assert read(rows, 5, [review])[0]["quantity"] is None
    assert read(rows, 6, [review])[0]["light"]["feet"] == 5
    changed = rows + [assertion("storage", "i", "located_in", "chest", 9, "a")]
    (stale,) = read(changed, None, [review])
    assert stale["stale"] and not stale["light"] and stale["reviews"] == [review]
    assert read(changed, 7, [review])[0]["quantity"] == 2
    assert read(rows[:-1], None, [review])[0]["stale"]
    assert (
        read(rows + [assertion("else", "pc", "owns", "j")], None, [review])[0][
            "quantity"
        ]
        == 2
    )
    with pytest.raises(ValueError):
        Observation(session=1, state="stored", quantity=0, note="GM")


def test_ownership_and_uncertain_scope():
    rows = world()[:-1] + [
        assertion("title", "pc", "owns", "i"),
        assertion("plan", "pc", "holds", "i", 2, "a", "rumor"),
    ]
    assert read(rows)[0]["state"] == "unknown"
    assert (
        read(rows + [assertion("time", "pc", "carries", "i")], 8)[0]["state"]
        == "unknown"
    )


def test_unsupported_intervals_do_not_leak_and_foreign_sheet_rejected():
    edge = assertion("new", "pc", "carries", "i", 6, "a")
    before = read(world(), 5)
    for payload in (
        {"start": {"session": 6}, "stop": {"session": 7}},
        {"episode": "session-9"},
    ):
        e = edge.model_dump(mode="json")
        e["metadata"]["temporal_scope"]["payload"] = payload
        rows = world() + [Assertion.model_validate(e)]
        assert read(rows, 5) == before
        assert read(rows)[0]["state"] == (
            "carried" if "episode" in payload else "possessed"
        )
    with pytest.raises(ValueError, match="Mismatched"):
        read(world(), sheet=SimpleNamespace(pc_id="other"))


def test_gm_identity_and_order():
    def review(v, name):
        return dict(
            key="gm:1",
            basis="",
            version=v,
            name=name,
            observation=Observation(
                session=6, state="stored", note="inspected"
            ).model_dump(),
        )

    a, b = review(1, "First"), review(2, "Last")
    rows = world()[:1]
    b["basis"] = read(rows, None, [a, b])[0]["basis"]
    result = read(rows, None, [b, a])
    assert result == read(rows, None, [a, b])
    assert result[0]["name"] == "Last" and not result[0]["stale"]
    assert read(
        [assertion("new", "pc", "classification", "player_character")], None, [b]
    )[0]["stale"]


def test_strict_endpoints_and_padded_session_ids():
    from apps.live_control_server.services.player_inventory.projection import anchor

    edge = assertion("new", "pc", "holds", "i", 1, "a")
    for payload, expected in [
        ({"episode": "session-007"}, 7),
        ({"start": {"session": 1}, "stop": {"session": True}}, None),
    ]:
        e = edge.model_dump(mode="json")
        e["metadata"]["temporal_scope"]["payload"] = payload
        assert anchor(Assertion.model_validate(e).metadata) == expected


def test_external_light_needs_a_review_and_observation():
    from apps.live_control_server.services.player_inventory.lighting import sources

    rows = world()
    (item,) = read(rows)
    roles = dict(
        inner_brightness="bright_light",
        outer_brightness="dim_light",
        observer_sense="glossary_darkvision",
    )
    vision = {"Darkness": "Dim Light", "Dim Light": "Bright Light"}

    def sample(
        distance=5,
        state="carried",
        graph=None,
        binding=1,
        item=item,
        sheet=None,
        **changes,
    ):
        info = dict(band="dim", feet=5, exposure="exposed", magical=True) | changes
        observation = Observation(session=6, state=state, note="Reviewed", light=info)
        review = dict(
            key=item["key"],
            version=1,
            basis=item["basis"],
            name=item["name"],
            observation=observation.model_dump(),
        )
        return sources(
            read(graph or rows, None, [review], sheet),
            scope=["harbor", binding, "a"],
            distances={item["key"]: distance},
            roles=roles,
            vision=vision,
        )

    (source,) = sample()
    assert source["kind"] == "Dim Light" and source["magical"]
    assert sample(band="bright")[0]["kind"] == "Bright Light"
    assert sample(0) == sample() and not sample(6) and not sample(None)
    assert not sample(state="stored") and not sample(state="transferred")
    assert not sample(exposure="covered") and not sample(exposure="unknown")
    assert not sample(band="unknown") and not sample(magical=None)
    assert not sample(graph=rows + [assertion("lost", "x", "holds", "i", 7, "a")])
    assert not sample(True)
    assert sample(binding=2)[0]["source"] != source["source"]
    sheet = SimpleNamespace(
        pc_id="pc", revision=2, digest="abc", sheet=SimpleNamespace(inventory="Lantern")
    )
    line = next(x for x in read(rows, sheet=sheet) if x["source"] == "sheet")
    assert not sample(item=line, sheet=sheet)
    seed = dict(
        key="gm:new", basis="", name="Lantern", version=1, observation={"session": 6}
    )
    gm = next(x for x in read(rows, None, [seed]) if x["source"] == "gm")
    assert sample(item=gm)[0]["source"] != source["source"]
    roles.pop("observer_sense")
    with pytest.raises(ValueError):
        sample()


def linked(pc="pc", who="recap", campaign="a"):
    from dungeonmind.contracts.vnext.common import DomainMetadataEntry
    from apps.live_control_server.services.player_inventory.projection import (
        SAME_CHARACTER,
        CONTEXT,
    )

    a = assertion("link", pc, "same_as", who, scope=campaign)
    a.predicate = SAME_CHARACTER
    data = a.model_dump(mode="json")
    data["metadata"]["temporal_scope"] = {"kind": "timeless"}
    data["metadata"]["domain_metadata"] = [
        DomainMetadataEntry(
            schema_term=CONTEXT,
            payload=dict(
                role="reviewed_player_identity",
                player=pc,
                character=who,
                campaign=campaign,
            ),
        ).model_dump(mode="json")
    ]
    return Assertion.model_validate(data)


def test_reviewed_player_link_preserves_campaign_evidence_and_ownership():
    rows = world()[:3] + [
        assertion(
            "person", "recap", "classification", "character", scope="a"
        ).model_copy(
            update={
                "value": world()[0].value.model_copy(
                    update={"term": "dungeonbuddy:character"}
                )
            }
        ),
        assertion("report", "recap", "possesses", "i", 5, "a"),
    ]
    assert read(rows) == []
    assert read(rows + [linked(campaign="b")]) == []
    assert read(rows + [linked()], 4) == []
    (item,) = read(rows + [linked()], 5)
    assert item["state"] == "possessed" and item["quantity"] is None
    (edge,) = item["history"]
    assert edge["subject"] == "recap" and edge["refs"] == ["source:report"]
    assert edge["identity_refs"] == ["link", "source:link"]
    assert read(rows + [linked(), linked(pc="other")]) == []
    assert read(rows + [linked(), linked(who="duplicate")]) == []
    unreviewed = linked()
    unreviewed.metadata.domain_metadata = []
    assert read(rows + [unreviewed]) == []
    sale = assertion("sale", "other", "holds", "i", 6, "a")
    assert read(rows + [linked(), sale])[0]["state"] == "held elsewhere"


def test_link_witness_changes_only_relevant_items_and_requires_unique_context():
    role = assertion("role", "recap", "classification", "character", scope="a")
    role.value.term = "dungeonbuddy:character"
    rows = world() + [role]
    (direct,) = read(rows)
    assert read(rows + [linked()])[0]["basis"] == direct["basis"]
    rows.append(assertion("get2", "recap", "possesses", "i", 6, "a"))
    (before,) = read(rows)
    (after,) = read(rows + [linked()])
    assert after["basis"] != before["basis"]
    assert after["state"] == "possessed" and before["state"] == "held elsewhere"
    bad = linked()
    bad.metadata.domain_metadata += linked(pc="other").metadata.domain_metadata
    assert read(rows + [bad]) == [before]


def test_timeless_reviewed_identity_does_not_move_custody_to_first_role_date():
    role = assertion("role", "recap", "classification", "character", 6, "a")
    role.value.term = "dungeonbuddy:character"
    rows = world()[:3] + [
        role, linked(), assertion("get", "recap", "possesses", "i", 3, "a"),
        assertion("later", "recap", "name", "Private future name", 6, "a"),
        assertion("sale", "other", "holds", "i", 5, "a"),
    ]
    assert not read(rows, 2)
    (item,) = read(rows, 3)
    assert item["state"] == "possessed"
    assert item["history"][0]["from_name"] == "recap"
    assert read(rows, 5)[0]["state"] == "held elsewhere"
    assert not read(rows + [assertion("wrong", "recap", "classification", "item", 7, "a")], 3)
    assert not read(rows[1:], 3)


def test_timeless_role_proof_still_binds_world_and_campaign_witnesses():
    from apps.live_control_server.services.player_inventory.projection import digest, facts

    local = assertion("local", "recap", "classification", "character", scope="a")
    shared = assertion("shared", "recap", "classification", "character")
    local.value.term = shared.value.term = "dungeonbuddy:character"
    rows = world()[:3] + [linked(), local, shared, assertion("get", "recap", "possesses", "i", 3, "a")]
    _, _, graph = facts(rows, "pc", "a", None)
    assert graph["graph:i"]["identity"] == sorted(
        digest(a.model_dump(mode="json")) for a in (rows[1], rows[3], local, shared)
    )
