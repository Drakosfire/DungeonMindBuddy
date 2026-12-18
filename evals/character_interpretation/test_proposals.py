import json
import pytest

from evals.character_interpretation.admission import probe_record
from evals.character_interpretation.proposals import Proposal, bind, fields, Quote
from src.contracts.character_interpretation import CharacterReading


def refs(text):
    return [dict(field=0, quote=text)]


@pytest.fixture
def sample():
    return dict(
        entries=[
            dict(
                id="a",
                label="Paths",
                roles=["collection"],
                refs=refs("Paths: North Gate, East, South"),
                facts=[],
            ),
            dict(
                id="b",
                label="North Gate",
                roles=["option"],
                refs=refs("North Gate"),
                facts=[],
            ),
            dict(
                id="c",
                label="Marker",
                roles=["resource"],
                refs=refs("Marker • 2 / Cycle\nMove carefully."),
                facts=[
                    dict(
                        key="count",
                        value=2,
                        unit=None,
                        state="known",
                        refs=refs("2 / Cycle"),
                    )
                ],
            ),
        ],
        links=[
            dict(
                kind="contains",
                origin="a",
                target="b",
                facts=[],
                refs=refs("North Gate"),
            )
        ],
        issues=[
            dict(reason="Unclear remaining uses", refs=refs("Marker"), candidates=["c"])
        ],
    )


def decode(data):
    return bind(
        probe_record(), Proposal.model_validate_json(json.dumps(data)), "test", "a" * 64
    )


def test_host_binds_scope_and_version(sample):
    draft = decode(sample)
    assert draft.interpretation.review == "draft"
    assert draft.interpretation.source == probe_record().source
    assert draft.interpretation.entries[-1].facts[0].printed == "2 / Cycle"
    assert draft.view.groups[0].entries == ("a", "b", "c")
    assert CharacterReading.model_validate_json(draft.model_dump_json()) == draft
    sample["entries"][0]["label"] = "Routes"
    assert decode(sample).view.version != draft.view.version


def test_only_semantic_fields_visible():
    data = probe_record()
    span = data.spans[0].model_copy(
        update=dict(id="secret", text="Keep this", path=("Workshop",))
    )
    assert fields(data.model_copy(update=dict(spans=(span,)))) == [
        dict(field=0, page=1, headings=["Workshop"], label="Options", text="Keep this")
    ]
    for definition in Proposal.model_json_schema()["$defs"].values():
        assert not definition["additionalProperties"]
        assert set(definition["required"]) == set(definition["properties"])


@pytest.mark.parametrize(
    "field,quote",
    [(-1, "Paths"), (1, "Paths"), (0, ""), (0, "  "), (0, "a"), (0, "Missing")],
)
def test_bad_quotation(field, quote):
    with pytest.raises(ValueError):
        Quote(field=field, quote=quote).resolve(probe_record())


@pytest.mark.parametrize(
    "mutate",
    [
        lambda p: p.update(review="accepted"),
        lambda p: p["links"][0].update(target="foreign"),
        lambda p: p["links"][0].update(target="a"),
        lambda p: p["entries"][0].update(refs=[]),
        lambda p: p["entries"][1].update(id="a"),
        lambda p: p["entries"][2]["facts"][0].update(state="unknown"),
        lambda p: p["entries"][2]["facts"][0].update(value=None),
        lambda p: p["links"][0].update(kind="restores"),
        lambda p: p["issues"][0].update(candidates=["foreign"]),
    ],
)
def test_reject_unsafe_shapes(sample, mutate):
    mutate(sample)
    with pytest.raises(ValueError):
        decode(sample)


def test_unicode_and_blank_fields():
    record = probe_record()
    s = record.spans[0]
    changed = record.model_copy(
        update=dict(
            spans=(
                s.model_copy(update=dict(text="🔥 0")),
                s.model_copy(update=dict(text=" ", id="empty", ordinal=1, page=2)),
            )
        )
    )
    assert Quote(field=0, quote="0").resolve(changed) == (s.id, 2, 3)
    assert Quote(field=1, quote="").resolve(changed) == "empty"


@pytest.mark.parametrize(
    "change",
    [
        lambda p: p["entries"][0].update(refs=refs("East") + refs("Paths")),
        lambda p: p["entries"][0].update(refs=refs("North Gate") + refs("Gate")),
        lambda p: p["entries"][2]["facts"][0].update(refs=refs("Paths")),
        lambda p: p["links"][0].update(refs=refs("Cycle")),
    ],
)
def test_local_ranges(sample, change):
    change(sample)
    with pytest.raises(ValueError):
        decode(sample)


def test_source_order_collision_and_disjoint_quotes(sample):
    sample["entries"][0]["id"] = "rel-0"
    sample["links"][0]["origin"] = "rel-0"
    sample["entries"][2]["facts"][0]["refs"] = refs("Marker") + refs("Cycle")
    sample["entries"].reverse()
    result = decode(sample)
    assert result.view.groups[0].entries == ("rel-0", "b", "c")
    assert result.interpretation.links[0].id != "rel-0"
    assert result.interpretation.entries[0].facts[0].printed == "Marker […] Cycle"
