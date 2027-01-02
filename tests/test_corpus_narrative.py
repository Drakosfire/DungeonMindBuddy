import pytest

from graph_memory.extraction.corpus_reader.narrative import Beat, construct


def row(
    i, p, *, line="2.1", actor="Guide", scene="yard", standing="reported", order="?"
):
    return Beat(
        f"id-{i}",
        i,
        dict(
            predicate=p,
            standing=standing,
            actor=actor,
            target="Stranger",
            scene=scene,
            order=order,
            modality="completed",
            now=[line],
        ),
    )


def test_movement_and_a_summary_can_connect_combat_across_different_places():
    rows = [
        row(0, "finished conversation"),
        row(1, "fought in brawl"),
        row(2, "moves", scene="cellar"),
        row(3, "kills", line="2.3"),
        row(4, "plans a short rest", line="2.3"),
    ]
    before, fight, after = construct(rows)
    assert fight["activity"] == "combat"
    assert fight["members"] == ["id-1", "id-2", "id-3"]
    assert fight["actions"] == ["id-3"]
    assert "id-3" in fight["highlights"]
    assert after["activity"] == "planning"
    assert before["members"] == ["id-0"]


def test_context_and_an_argument_do_not_create_an_alliance():
    rows = [
        row(0, "argues with"),
        row(1, "punches"),
        row(2, "attacks", actor="Bystander"),
        row(3, "shrugs"),
    ]
    (group,) = construct(rows)
    assert group["activity"] == "confrontation"
    assert group["actions"] == ["id-1", "id-2"]
    assert "allies" not in group


def test_standing_and_commands():
    rows = [
        row(0, "attacks", standing="hypothesis"),
        row(1, "kills", standing="proposed"),
        row(2, "commands attacks"),
        row(3, "does not attack"),
        row(4, "reports attacks"),
    ]
    (group,) = construct(rows)
    assert not group["actions"]
    assert group["activity"] != "combat"
    assert group["highlights"][:2] == ["id-0", "id-1"]


def test_scuffle_does_not_swallow_recovery():
    rows = [
        row(0, "reports news"),
        row(1, "berates"),
        row(2, "insults", line="2.2"),
        row(3, "grapples", line="2.2"),
        row(4, "plans a short rest", line="2.2"),
    ]
    assert [x["activity"] for x in construct(rows)] == [
        "scene",
        "confrontation",
        "planning",
    ]


def test_deterministic_membership_reversal_and_withdrawal():
    rows = [row(0, "attacks"), row(1, "misses"), row(2, "moves", line="2.3")]
    a = construct(rows)
    assert a == construct(reversed(rows))
    assert a[1] == construct(rows[1:])[-1]
    assert a[0]["id"] != construct(rows[1:])[0]["id"]
    with pytest.raises(ValueError):
        construct(rows + rows)
    assert construct([]) == []


def test_negative_and_speculative_reports_are_not_attack_markers():
    beats = [
        row(i, p)
        for i, p in enumerate(
            [
                "did not kill",
                "might shoot",
                "never attacks",
                "reports a brawl",
                "plans to fight",
            ]
        )
    ]
    (g,) = construct(beats)
    assert g["activity"] != "combat"
    assert not g["actions"]


def test_only_shared_proofs_in_campaign_appear_in_chronology():
    from graph_memory.extraction.corpus_reader.narrative_view import project_narrative

    entries = {}
    claims = []

    def add(k, c, n, i, ref, prior=None):
        kind = "link" if prior else "event"
        claims.append(dict(id=k, kind=kind, session=n))
        record = dict(
            row(i, "meets").record,
            kind=kind,
            change="unresolved" if c == "A" else "new",
            now=[f"{n}.3"],
            past=["1.3"] if prior else [],
        )
        alias = {f"{n}.3": ref}
        if prior:
            alias["1.3"] = prior
        entries[k] = [
            (
                (c, tuple(alias.values())),
                dict(
                    record=record,
                    document=c + str(n),
                    session=n,
                    local_id=str(i),
                    current=[ref],
                    earlier=[prior] if prior else [],
                    evidence_by_alias=alias,
                ),
            )
        ]

    add("a", "A", 1, 0, "old")
    add("b", "B", 1, 0, "old")
    add("c", "A", 2, 0, "new")
    add("d", "A", 2, 1, "new", "old")
    add("e", "A", 3, 0, "old")
    data = project_narrative(claims, (entries,))
    assert data["sessions"][1]["positions"]["c"]["development"] == "unresolved"
    assert "development" not in data["sessions"][1]["positions"]["d"]
    assert "development" not in data["sessions"][-1]["positions"]["b"]
    assert data["sessions"][1]["links"] == [dict(id="d", now=["c"], earlier=["a"])]
    assert data == project_narrative(reversed(claims), (entries,))
    assert "old" not in str(data)
    segment = data["sessions"][0]["segments"][0]
    rotated = [dict(c, id="fresh") if c["id"] == "a" else c for c in claims]
    fresh = dict(entries, fresh=entries["a"])

    def published():
        return project_narrative(rotated, (fresh,))["sessions"][0]["segments"][0]

    assert published()["id"] != segment["id"]
    assert published()["editKey"] == segment["editKey"]
    record = fresh["fresh"][0][1]["record"]
    for field in ("target", "modality", "uncertainty", "scene", "order"):
        original = dict(record)
        record[field] = "changed"
        assert published()["editKey"] != segment["editKey"]
        record.clear()
        record.update(original)
    entries["a"][0][1]["current"] = ["changed"]
    stale = project_narrative(claims, (entries,))
    assert stale["unplaced"] == 1
    assert stale["sessions"][0]["links"][0]["earlier"] == []
    add("conflict", "A", 2, 0, "new")
    assert project_narrative(claims, (entries,))["unplaced"] == 4


def test_highlight_choices_and_completed_construction_without_rewriting_roles():
    choice = row(0, "presents choices to")
    choice.record["modality"] = "alternatives"
    craft = row(1, "makes")
    strike = row(2, "makes a saving throw")
    groups = construct([choice, craft, strike])
    assert [i for g in groups for i in g["highlights"]] == ["id-0", "id-1"]
    assert choice.record["modality"] == "alternatives"


def test_series_preserves_child_identity_and_stops_at_a_different_scene():
    from graph_memory.extraction.corpus_reader.narrative import passage_series

    def project(rows):
        groups = construct(rows)
        positions = {b.claim: b.record for b in rows}
        return groups, passage_series(groups, positions)

    rows = [row(i, "represents", scene="Guild", line=f"2.{i}") for i in range(5)]
    groups, series = project(rows)
    assert len(groups) == 5
    assert series[0]["children"] == [g["id"] for g in groups]
    assert project(rows[::-1]) == (groups, series)
    assert project(rows[:2])[1] == []
    rows[2].record["scene"] = "Outside"
    assert project(rows)[1] == []
    rows[2].record["scene"] = "Guild"
    rows[2].record["predicate"] = "attacks"
    assert project(rows)[1] == []


def test_connected_lists_keep_framing_and_do_not_consume_an_unrelated_transition():
    from graph_memory.extraction.corpus_reader.narrative import passage_series

    labels = [
        "upper hall",
        "hall",
        "hall",
        "hall",
        "hall floor",
        "hall floor",
        "hall floor",
        "hall floor",
        "hall exit",
        "street",
    ]
    positions = {str(i): {"scene": label} for i, label in enumerate(labels)}
    groups = [
        dict(
            id=str(i),
            members=[str(i)],
            activity="scene" if i < 4 else "planning",
            actions=[],
        )
        for i in range(len(labels))
    ]
    assert passage_series(groups, positions)[0]["children"] == [
        str(i) for i in range(9)
    ]
    assert passage_series(groups[:4], positions)[0]["children"] == ["1", "2", "3"]


def test_fight_reaction_and_resolution_keep_evidence_and_stop_before_aftermath():
    beats = [
        row(0, "fought in brawl"),
        row(1, "blocks"),
        row(2, "defeats", order="battle ends"),
        row(3, "incinerates", order="after battle"),
    ]
    fight, after = construct(beats)
    assert fight["members"] == ["id-0", "id-1", "id-2"]
    assert fight["highlights"] == ["id-2"]
    assert "id-2" not in fight["actions"]
    assert after["members"] == ["id-3"]


@pytest.mark.parametrize(
    "barrier",
    [
        row(1, "rests"),
        row(1, "shields", order="after combat"),
        row(1, "blocks", standing="hypothesis"),
        row(1, "writes a letter"),
        row(1, "blocks", scene="river", line="3.1"),
        row(1, "plans to heal"),
    ],
)
def test_no_combat_extension_across_transition(barrier):
    assert construct([row(0, "fought in brawl"), barrier, row(2, "incinerates")])[0][
        "members"
    ] == ["id-0"]


def test_destruction_requires_a_recent_participant():
    end = row(1, "destroys")
    end.record["target"] = "evidence"
    assert construct([row(0, "fought in brawl"), end])[0]["members"] == ["id-0"]


def test_explicit_final_blow_on_same_target_can_cross_passage_and_scene():
    end = row(1, "delivers final blow", scene="river", line="3.1")
    assert construct([row(0, "fought in brawl"), end])[0]["members"] == ["id-0", "id-1"]


@pytest.mark.parametrize(
    "predicate, text, modality, expected",
    [
        ("tries", "The lock holds.", "attempt and result", "modality"),
        ("sees", "Only smoke remains.", "observed aftermath", "modality"),
        ("changes", "She becomes invisible.", "completed", "wording"),
        ("slips past", "The door opens.", "completed", "wording"),
        ("guides", "Everyone clears the gap.", "completed", "wording"),
        ("casts", "They all cast Pass Without a Trace.", "completed", None),
        ("plays", "The band begins playing.", "completed", None),
        ("shoots", "An arrow passes through.", "attack", None),
        ("works", "The group clears the table.", "completed", None),
        ("turns", "Into the mist.", "completed", None),
        ("agrees", "He becomes invisible.", "completed", None),
    ],
)
def test_reading_cues_keep_existing_highlights_and_qualification(
    predicate, text, modality, expected
):
    from graph_memory.extraction.corpus_reader.narrative_view import _development

    b = row(1, predicate)
    b.record.update(kind="event", text=text, modality=modality, change="new")
    before = dict(b.record)
    assert _development(b).get("development") == expected
    assert b.record == before
    b.record["change"] = "unresolved"
    assert _development(b) == {"development": "unresolved"}
    b.record["kind"] = "link"
    assert not _development(b)


@pytest.mark.parametrize(
    "order,scene,verb",
    [
        ("meanwhile", "stables", "asks"),
        ("next morning", "harbor", "sees"),
        ("after market", "bridge", "notices"),
        ("after fair visit", "harbor", "asks"),
        ("after sunset", "inn", "arrives at"),
    ],
)
def test_one_passage_can_span_multiple_settings(order, scene, verb):
    groups = construct(
        [
            row(0, "looks", scene="covered market", order="fair entry"),
            row(1, verb, scene=scene, order=order),
        ]
    )
    assert [g["members"] for g in groups] == [["id-0"], ["id-1"]]


@pytest.mark.parametrize(
    "order,scene,verb",
    [
        ("after market", "market stalls", "looks"),
        ("after market", "inn", "reacts to news"),
        ("after lunch", "inn", "looks"),
        ("meanwhile", "?", "looks"),
        ("meanwhile", "market", "looks"),
        ("next action", "inn", "looks"),
        ("2", "inn", "looks"),
    ],
)
def test_weak_location_changes_keep_context(order, scene, verb):
    groups = construct(
        [
            row(0, "looks", scene="market", order="1"),
            row(1, verb, scene=scene, order=order),
        ]
    )
    assert len(groups) == 1


def test_timing_change_does_not_fragment_combat():
    groups = construct(
        [
            row(0, "attacks", scene="hill"),
            row(1, "attacks", scene="road", order="meanwhile"),
        ]
    )
    assert len(groups) == 1 and groups[0]["activity"] == "combat"


@pytest.mark.parametrize(
    "predicate, modality, standing, expected",
    [
        ("shouts to kill", "warning", "observed", False),
        ("calls for strikes", "request", "reported", False),
        ("hits but does not fell", "attack", "reported", True),
        ("shoots but fails to wound", "attack", "observed", True),
        ("does not hit but retreats", "attack", "reported", False),
        ("hits but does not fell", "attack", "proposed", False),
    ],
)
def test_speech_and_result_scope(predicate, modality, standing, expected):
    beat = row(1, predicate, standing=standing)
    beat.record["modality"] = modality
    groups = construct([row(0, "attacks"), beat, row(2, "shoots")])
    assert any(beat.claim in g["actions"] for g in groups) is expected
    assert beat.record["predicate"] == predicate
