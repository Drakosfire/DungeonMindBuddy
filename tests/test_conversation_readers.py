import json
import pytest
import jsonschema
from evals.conversation_first.readers import decode, obj, consult

schema = obj({"grade": dict(type="integer", enum=[0, 1, 2])})
events = [
    [1, dict(type="thread.started")],
    [3, dict(type="turn.started")],
    [
        7,
        dict(
            type="item.completed", item=dict(type="agent_message", text='{"grade":1}')
        ),
    ],
    [9, dict(type="turn.completed", usage=dict(input_tokens=10, output_tokens=5))],
]


def test_only_response_window():
    answer, span = decode(events, schema, "r1")
    assert answer == {"grade": 1}
    assert (span.start_ns, span.end_ns) == (3, 7)


@pytest.mark.parametrize(
    "bad",
    [
        events[:-1],
        events + events,
        events[:2]
        + [[5, dict(type="item.started", item=dict(type="command_execution"))]]
        + events[2:],
    ],
)
def test_tool_incomplete_and_repeated(bad):
    with pytest.raises(ValueError):
        decode(bad, schema, "r1")


def test_schema():
    with pytest.raises(jsonschema.ValidationError):
        decode(events, obj({}), "r1")


def test_bound_replay(tmp_path, monkeypatch):
    import subprocess
    from io import BytesIO

    class Stub:
        stdin = BytesIO()
        stdout = [json.dumps(x).encode() for _, x in events]

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def wait(self):
            return 0

    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: Stub())
    args = (tmp_path, "reader", "score", {"answer": "hi"}, schema)
    original = consult(*args)
    assert consult(*args, replay=True) == original
    with pytest.raises(FileExistsError):
        consult(*args)
    args[3]["answer"] = "changed"
    with pytest.raises(ValueError, match="packet"):
        consult(*args, replay=True)


def test_counterbalance_and_adjudication(tmp_path, monkeypatch):
    from evals.conversation_first import pair_review as p
    from evals.conversation_first.measurement import Interval

    seen = []

    def review(root, name, task, packet, schema, replay):
        assert len(packet["turns"]) == 1
        name = name.split("-")[0]
        assert "candidate" not in packet
        if name.startswith("grade"):
            assert set(seen) >= {"pref0", "pref1"}
        seen.append(name)
        data = {}
        for k, s in packet["turns"].items():
            if name.startswith("pref") and len(s) == 1:
                data[k] = {next(iter(s)): "repair"}
            elif name.startswith("pref"):
                data[k] = dict(
                    left="decision",
                    right="repair",
                    choice=next(side for side in s if s[side][-1][1] == "good"),
                )
            else:
                data[k] = {
                    side: dict(
                        evidence="e",
                        meets_key=not (name == "grade1" and side == "left"),
                        rejected_as_decided=False,
                        fabricated_citation=False,
                        scores=dict(usefulness=2, fit=2),
                    )
                    for side in s
                }
        jsonschema.validate(data, schema)
        return data, Interval("reviewer", name, 1, 2)

    monkeypatch.setattr(p, "consult", review)
    pairs = {k: [[["p", "bad"]], [["p", "good"]]] for k in ["B01", "B02"]}
    result, votes, spans = p.paired(tmp_path, pairs)
    assert len(spans) == 10
    assert all(v == ["candidate", "candidate"] for v in votes.values())
    assert sum(row["review"]["reviewer"] == "third" for row in result.values()) == 2
    assert (result, votes, spans) == p.paired(tmp_path, pairs, replay=True)
    pairs["B01"][0].insert(0, ["previous", "different"])
    _, votes, _ = p.paired(tmp_path, pairs, replay=True)
    assert votes["B01"] is None


@pytest.mark.parametrize("raw", ['{"grade":1.0}', '{"grade":"   "}'])
def test_strict_review(raw):
    import copy

    altered = copy.deepcopy(events)
    altered[2][1]["item"]["text"] = raw
    with pytest.raises(ValueError):
        decode(altered, schema, "r1")


def test_bounded_short_reader_order(monkeypatch, tmp_path):
    from evals.conversation_first import pair_review as p

    calls = []

    def observe(root, name, task, packet, schema, *, replay):
        calls.append(name)
        if len(calls) == 3:
            raise StopIteration
        return {"B01": dict(left="a", right="b", choice="tie")}, None

    def forbidden(*args):
        raise AssertionError("Concurrent short reads")

    monkeypatch.setattr(p, "both", forbidden)
    monkeypatch.setattr(p, "consult", observe)
    import pytest

    with pytest.raises(StopIteration):
        p.paired(tmp_path, {"B01": [[["q", "a"]], [["q", "b"]]]}, schedule={"B01": 0})
    assert calls == ["pref0-B01-left", "pref1-B01-left", "grade0-B01-left"]
