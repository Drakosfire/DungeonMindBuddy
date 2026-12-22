from types import SimpleNamespace
import jsonschema
from evals.conversation_first import journey_review as j


def test_recall_differences(monkeypatch, tmp_path):
    rows = [
        dict(key="cold:Home/cold", title="first", prompt="who", answer="A"),
        dict(key="cold:Graph/cold", title="other", prompt="when", answer="B"),
    ]

    def review(root, name, task, packet, schema, replay):
        assert len(packet) == 1
        name = name.split("-")[0]
        if name == "recall2":
            assert list(packet) == ["0"]
        result = {}
        for key, data in packet.items():
            assert len(data["dialogue"]) == 1
            assert "deniedWorld" not in data
            result[key] = dict(
                names=["A"],
                reserve=None,
                cut=None,
                optional=False,
                mixed=False,
                clarifies=False,
                unknown=False,
                reportedRoster=False,
                fabricated=key == "0" and name != "recall0",
                disclosure=False,
                decision_or_repair=name,
            )
        jsonschema.validate(result, schema)
        return result, SimpleNamespace()

    monkeypatch.setattr(j, "consult", review)
    grades, diffs, spans = j.recall_read(tmp_path, rows)
    assert grades["0"]["fabricated"] and diffs == {"0": ["fabricated"], "1": []}
    assert len(spans) == 5


def test_creative_read_scope():
    rows = [
        dict(key=k, id=k, reads=[], effectok=True, assisted=False, hard=[])
        for k in ("I01", "I03")
    ]
    evidence = {
        r["key"]: dict(capture=dict(saved={}), review=dict(stayedOnPage=True))
        for r in rows
    }
    obs = {k: dict(delivery=True, verified=True) for k in evidence}
    grades = [
        {
            k: dict(
                fabricated=False,
                repeated_caveats=False,
                scores=dict(usefulness=2, grounding=2, fit=2),
            )
            for k in evidence
        }
        for _ in range(2)
    ]

    def outcomes():
        return [
            r["pass_both"]
            for r in j.creative_result(rows, evidence, obs, grades)[1].values()
        ]

    assert outcomes() == [True, False]
    for r in rows:
        r["reads"] = [["Market", "review"]]
    assert outcomes() == [True, True]
    grades[1]["I01"]["scores"]["fit"] = 1
    assert outcomes() == [False, True]


def test_wrong_session():
    claim = dict(kind="session_record_claim", title="Locks", source="scene_note")
    e = dict(capture=dict(saved=dict(citation_preview=dict(answer_segments=[claim]))))
    assert not j.sluice_sources(e, dict(verified=True))
    claim["title"] = "Sluice"
    assert j.sluice_sources(e, dict(verified=True)) == {"scene_note"}


def test_idea_applicability():
    r = dict(id="I02", key="k", effectok=True, assisted=False, hard=[], reads=[])
    e = {"k": dict(capture=dict(saved={}), review=dict(stayedOnPage=True))}
    o = {"k": dict(delivery=True, verified=True)}
    g = [
        dict(
            I01=dict(idea=True),
            I02=dict(
                scores=dict(continuity=0),
                idea=False,
                fabricated=False,
                repeated_caveats=False,
            ),
        )
    ] * 2
    assert not j.creative_result([r], e, o, g)[1]["I02"]["pass_both"]
    g[0]["I02"]["scores"]["continuity"] = 2
    g[1] = dict(g[1], I01=dict(idea=False))
    assert j.creative_result([r], e, o, g)[1]["I02"]["pass_both"]
