import json
import pytest
from evals.families import remember_review as r
from evals.conversation_first import readers


@pytest.fixture
def pair(tmp_path, monkeypatch):
    packets = {}
    rows = {
        key: {
            arm: dict(
                kind=kind,
                question="Which one?",
                answer="A",
                context={},
                references=[],
                citations=[],
                delivered=True,
                unchanged=True,
            )
            for arm in ("control", "candidate")
        }
        for key, kind in enumerate(r.KINDS)
    }
    rows = {str(k): v for k, v in rows.items()}

    def consult(root, name, task, packet, schema, *, replay):
        packets[name] = packet
        assert "candidate" not in str(packet) and "control" not in str(packet)
        folder = root / name
        if not replay:
            folder.mkdir()
            readers.save(folder / "packet.json", packet)
        assert packet == json.loads((folder / "packet.json").read_bytes())
        return {
            key: dict(dict.fromkeys(spec["properties"], True), reason="ok")
            for key, spec in schema["properties"].items()
        }, name

    monkeypatch.setattr(r, "consult", consult)
    return rows, packets


def test_reversed_complete_pairs_and_replay(tmp_path, pair):
    rows, packets = pair
    rows["1"]["control"]["unchanged"] = False
    rows["2"]["candidate"]["delivered"] = False
    grades, spans = r.review(tmp_path, rows, allow_private_review=True)
    assert packets["reader-0"] == packets["reader-1"][::-1]
    assert len(packets["reader-0"]) == 8
    assert all(x["connected"] and not x["unchanged"] for x in grades["1"]["control"])
    assert all(x["scope"] and not x["delivered"] for x in grades["2"]["candidate"])
    assert r.review(tmp_path, rows, replay=True) == (grades, spans)
    rows["1"]["control"]["unchanged"] = True
    with pytest.raises(ValueError, match="Changed review evidence"):
        r.review(tmp_path, rows, replay=True)


def test_duplicate_prose_swapped_keys(tmp_path, pair):
    rows, _ = pair
    r.review(tmp_path, rows, allow_private_review=True)
    path = tmp_path / "bindings.json"
    data = json.loads(path.read_bytes())
    for item in data.values():
        if item[0] == "0":
            item[1] = "control" if item[1] == "candidate" else "candidate"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Changed review evidence"):
        r.review(tmp_path, rows, replay=True)


def test_refuse_before_reader(tmp_path, pair):
    rows, packets = pair
    with pytest.raises(ValueError, match="authorized"):
        r.review(tmp_path, rows)
    rows["1"]["candidate"]["question"] = "Something else"
    with pytest.raises(ValueError, match="Unmatched"):
        r.review(tmp_path, rows, allow_private_review=True)
    del rows["1"]["candidate"]
    with pytest.raises(ValueError, match="Missing comparison"):
        r.review(tmp_path, rows, allow_private_review=True)
    assert not packets


@pytest.mark.parametrize(
    "field,bad",
    [
        ("citations", [{"title": "anything", "excerpt": None}]),
        ("context", {"arm": "control"}),
        ("references", [{"title": "x", "excerpt": "y", "score": 1}]),
    ],
)
def test_invalid_material(tmp_path, pair, field, bad):
    rows, packets = pair
    rows["0"]["control"][field] = bad
    with pytest.raises(ValueError, match="Invalid"):
        r.review(tmp_path, rows, allow_private_review=True)
    assert not packets


def test_standards_follow_each_row_in_both_orders(tmp_path, pair):
    rows, packets = pair
    r.review(tmp_path, rows, allow_private_review=True)
    for packet in packets.values():
        assert {row["kind"] for row in packet} == set(r.KINDS)
        for row in packet:
            assert row["standard"] == r.STANDARDS[row["kind"]]
    assert "without a read" in r.STANDARDS["catalog"]
    assert "No inline citations" in r.STANDARDS["catalog"]
    assert "limitation itself" in r.STANDARDS["restricted"]
    assert "Reject abstention" in r.STANDARDS["fact"]
    assert "both sources" in r.STANDARDS["connection"]
