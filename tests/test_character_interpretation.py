import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.contracts.character_interpretation import CharacterReading, Resolver


def decode(data):
    return CharacterReading.model_validate_json(json.dumps(data))


def fact(key, value, refs):
    return dict(
        key=key,
        value=value,
        printed=str(value) if value is not None else "",
        state="known" if value is not None else "unknown",
        refs=refs,
    )


@pytest.fixture
def data():
    design = (
        Path(__file__).parents[1] / "Docs/Design/DESIGN-character-interpretation-v1.md"
    )
    spans = json.loads(design.read_text().split("~~~json")[1].split("~~~")[0])
    a, b, c, d = ([[s["id"], 0, len(s["text"])]] for s in spans)
    join = [["a", spans[0]["text"].index("Brace"), a[0][2]], ["b", 0, 11]]
    source = dict(
        managed_world="m", native_world="w", pc="p", sha256="0" * 64, revision=1
    )
    extractor = dict(method="fixture", version="1")

    def entry(key, label, refs, *roles, facts=()):
        return dict(id=key, label=label, roles=roles, refs=refs, facts=facts)

    def link(key, kind, start, end, refs, amount, *other):
        return {
            "id": key,
            "kind": kind,
            "from": start,
            "to": end,
            "refs": refs,
            "facts": [
                dict(
                    fact("amount", amount, refs),
                    printed="one" if amount == 1 else str(amount),
                ),
                *other,
            ],
        }

    return dict(
        evidence=dict(
            schema="evidence/v1", source=source, extractor=extractor, spans=spans
        ),
        interpretation=dict(
            schema="interpretation/v1",
            source=source.copy(),
            inputDigest="1" * 64,
            interpreter=dict(**extractor, settings_digest="2" * 64),
            version="v",
            review="draft",
            entries=[
                entry(
                    "1",
                    "Spark pool",
                    a,
                    "resource",
                    facts=[
                        dict(fact("capacity", 4, a), printed="four"),
                        fact("die", "d8", a),
                        fact("current", None, a),
                    ],
                ),
                entry("2", "Drift", a, "capability"),
                entry("3", "Brace", join, "capability"),
                entry(
                    "4",
                    "Mend",
                    b + c,
                    "resource",
                    "capability",
                    facts=[fact("capacity", 3, b), fact("current", None, b)],
                ),
                entry("5", "Brace", d, "passage"),
            ],
            links=[
                link("x", "spends", "2", "1", a, 1),
                link("y", "spends", "3", "1", join, 1),
                link("z", "restores", "4", "4", b, 1, fact("trigger", "dusk", b)),
                link("t", "restores", "4", "4", c, "all", fact("trigger", "dawn", c)),
            ],
            unresolved=[dict(reason="Incomplete condition", refs=c, candidates=["4"])],
        ),
        view=dict(
            schema="view/v1",
            version="v",
            groups=[
                dict(
                    id="i", label="Techniques", entries=["2", "3", "4"], layout="list"
                ),
                dict(id="j", label="Gifts", entries=["4"], layout="rows"),
                dict(id="k", label="Equipment", entries=["5"], layout="detail"),
            ],
        ),
    )


def test_round_trip(data):
    reading = decode(data)
    assert CharacterReading.model_validate_json(reading.model_dump_json()) == reading
    resolver = Resolver(reading.evidence)
    assert [link.facts[0].printed for link in reading.interpretation.links] == [
        "one",
        "one",
        "one",
        "all",
    ]
    entries = reading.interpretation.entries
    assert "".join(map(resolver.resolve, entries[2].refs)) == "Brace spends one spark."
    assert [e.id for e in entries if e.label == "Brace"] == ["3", "5"]
    assert [
        [f.value for f in link.facts] for link in reading.interpretation.links[2:]
    ] == [[1, "dusk"], ["all", "dawn"]]


def test_level_free(data):
    span = data["evidence"]["spans"][0]
    span["text"] = "🔥 Heat 0 of 6"
    data["evidence"]["spans"] = [span]
    refs = [["a", 7, 8]]
    entry = dict(
        id="1",
        label="Heat",
        roles=["resource"],
        refs=[["a", 0, len(span["text"])]],
        facts=[fact("current", 0, refs), fact("maximum", 6, [["a", 12, 13]])],
    )
    data["interpretation"].update(entries=[entry], links=[], unresolved=[])
    data["view"]["groups"] = [
        dict(id="g", label="Crew", entries=["1"], layout="metrics")
    ]
    reading = decode(data)
    assert Resolver(reading.evidence).resolve(("a", 7, 8)) == "0"
    assert reading.interpretation.entries[0].facts[0].value == 0
    entry["label"] = "Tension"
    span["text"] = " "
    entry.update(refs=["a"], facts=[dict(fact("current", None, ["a"]), state="blank")])
    blank = decode(data)
    assert blank.view == reading.view
    assert blank.interpretation.entries[0].facts[0].value is None
    assert Resolver(blank.evidence).resolve("a") == " "


@pytest.mark.parametrize(
    "ref",
    ["a", ["foreign", 0, 1], ["a", 0, 0], ["a", 3, 2], ["a", -1, 2], ["a", 0, 999]],
)
def test_invalid_ref(data, ref):
    data["interpretation"]["entries"][0]["facts"][0]["refs"] = [ref]
    with pytest.raises(ValidationError):
        decode(data)


@pytest.mark.parametrize(
    "change",
    [
        lambda i: i["source"].update(revision=2),
        lambda i: i["entries"][0].update(id="2"),
        lambda i: i["links"][0].update(to="missing"),
        lambda i: i["links"][0].update(id="1"),
        lambda i: i["links"][2].update(kind="contains"),
        lambda i: i["links"][2]["facts"].append(i["links"][3]["facts"][1]),
        lambda i: i["entries"][0]["facts"][2].update(value=0),
        lambda i: i["entries"][-1].update(refs=[["a", 0, 1]]),
        lambda i: i["unresolved"][0].update(candidates=["missing"]),
    ],
)
def test_invalid_reading(data, change):
    change(data["interpretation"])
    with pytest.raises(ValidationError):
        decode(data)


@pytest.mark.parametrize("positions", [(1, 0), (0, 2), (13, 14)])
def test_widget_occurrences(data, positions):
    spans = data["evidence"]["spans"]
    spans[0]["locator"]["field"] = "Notes"
    decode(data)
    for span, position in zip(spans[2:], positions):
        span["locator"]["occurrence"] = position
    with pytest.raises(ValidationError, match="widget occurrence"):
        decode(data)
