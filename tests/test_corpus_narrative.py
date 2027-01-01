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
