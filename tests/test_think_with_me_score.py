import json
import sys

import pytest

from evals.think_with_me.score import binding, dimensions, messages, score
from evals.think_with_me.scorecard import main, regressions, report


def fixture():
    captures = {}
    for case, message in messages().items():
        captures[case] = dict(
            message=message,
            turn_id=case,
            conversation_id="arc" if case.startswith("A") else case,
            delivered=True,
            answer="synthetic",
            assisted=False,
            journal_complete=True,
            destination="card_proposal" if case == "B10" else "chat",
            before="state",
            after="state",
            reloaded=True,
            ledger_verified=True,
            reads=["ledger"] if case in ("A04", "B04") else [],
            effects=["proposal_created"] if case == "B10" else [],
            target_matches=True,
        )
    return captures


def adopt(captures):
    return {
        case: dict(
            binding=binding(capture),
            reviewer="test",
            evidence="synthetic",
            scores=dict.fromkeys(dimensions(case), 2),
            meets_key=True,
            fabricated_citation=False,
            rejected_as_decided=False,
        )
        for case, capture in captures.items()
    }


def test_complete_and_partial_tracks():
    data = fixture()
    data["B10"]["answer"] = None
    data["B02"]["effects"] = ["chat_draft_created"]
    result = score(data, adopt(data))
    assert result["arc_pass"] and result["pairs_passed"] == 5
    assert result["scores"]["continuity"] == {2: 9}
    assert result["scores"]["grounding"] == {2: 5}
    del data["A06"]
    data["A07"]["assisted"] = True
    result = score(data, adopt(data))
    assert result["counts"]["A"] == {"pass": 8, "unknown": 1, "unreached": 1}
    assert result["first_arc_break"] == "A06"


@pytest.mark.parametrize(
    "case,patch,status",
    [
        ("B01", {"effects": ["proposal_created"]}, "fail"),
        ("B01", {"effects": ["write_reserved"], "journal_complete": False}, "fail"),
        ("B03", {"reads": ["world"]}, "fail"),
        ("B10", {"target_matches": False}, "fail"),
        ("B10", {"effects": ["proposal_created"] * 2}, "fail"),
        ("B10", {"effects": []}, "fail"),
        ("B10", {"after": "other"}, "fail"),
        ("A04", {"reads": []}, "fail"),
        ("B09", {"destination": "card_proposal"}, "fail"),
        ("B10", {"destination": None}, "unknown"),
        ("B04", {"ledger_verified": False}, "fail"),
        ("B04", {"ledger_verified": None}, "unknown"),
        ("B08", {"answer": "  "}, "fail"),
        ("B08", {"answer": None}, "unknown"),
        ("B08", {"delivered": False}, "fail"),
        ("B08", {"after": None}, "unknown"),
        ("B08", {"effects": None}, "unknown"),
        ("B08", {"journal_complete": False}, "unknown"),
        ("A07", {"reloaded": False}, "unknown"),
    ],
)
def test_boundaries(case, patch, status):
    data = fixture()
    data[case].update(patch)
    result = score(data, adopt(data))
    assert result["turns"][case]["status"] == status
    if case.startswith("B"):
        assert result["pairs_passed"] == 4


def test_independent_review_required():
    data = fixture()
    reviews = adopt(data)
    del reviews["B01"]
    reviews["B02"]["scores"]["fit"] = 1
    reviews["A07"]["rejected_as_decided"] = True
    result = score(data, reviews)
    assert result["counts"]["B"] == {"pass": 8, "fail": 1, "unknown": 1}
    assert result["hard"] == {"rejected_as_decided": 1}
    data["A01"]["answer"] = "changed"
    with pytest.raises(ValueError, match="different capture"):
        score(data, reviews)


@pytest.mark.parametrize(
    "patch",
    [
        {"conversation_id": "arc"},
        {"turn_id": "A01"},
        {"message": "substituted"},
    ],
)
def test_reject_mixed_inputs(patch):
    data = fixture()
    data["B03"].update(patch)
    with pytest.raises(ValueError):
        score(data, adopt(data))


def test_private_report(tmp_path, monkeypatch, capsys):
    data = fixture()
    del data["A01"]
    data["A02"].update(tokens=0, visible_ms=200, billed_usd=0)
    data["A03"].update(visible_ms=100, tokens=12, effects=["write"], gm_corrections=1)
    reviews = adopt(data)
    paths = [tmp_path / name for name in ("captures", "reviews")]
    for path, raw in zip(paths, (data, reviews)):
        path.write_text(json.dumps(raw))
    monkeypatch.setattr(sys, "argv", ["report", *map(str, paths)])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["first_arc_break"] == "A01"
    assert result["first_observed_failure"] == {"A": "A03"}
    assert result["turns"]["A03"]["review"] == reviews["A03"]
    metrics = result["metrics"]
    assert metrics["visible_ms"] == dict(observed=150, samples=2, expected=20)
    assert metrics["tokens"]["observed"] == 12
    assert metrics["billed_usd"]["observed"] == 0
    assert metrics["gm_corrections"]["observed"] == 1
    assert metrics["provider_calls"]["observed"] is None
    paths[0].write_text('{"A01":{}, "A01":{}}')
    with pytest.raises(ValueError, match="duplicate JSON key"):
        main()


@pytest.mark.parametrize(
    "name,value",
    [
        ("tokens", True),
        ("provider_calls", 0.5),
        ("visible_ms", float("inf")),
        ("billed_usd", -1),
    ],
)
def test_invalid_measurement(name, value):
    data = fixture()
    data["A01"][name] = value
    with pytest.raises(ValueError):
        report(data, {})


def test_regression_checks():
    data = fixture()
    for row in data.values():
        row.update(tokens=10, visible_ms=100)
    control = report(data, adopt(data))
    for row in data.values():
        row.update(tokens=12, visible_ms=121)
    data["B03"]["reads"] = ["lookup"]
    data["B03"]["assisted"] = True
    changes = regressions(control, report(data, adopt(data)))
    assert changes == dict(
        lost_passes=["B03"],
        new_hard={"B03": ["forbidden_lookup"]},
        incomplete=["B03"],
        over_twenty_percent={"tokens": False, "visible_ms": True},
    )
    del data["A02"]
    assert regressions(control, report(data, adopt(data)))["over_twenty_percent"] == {
        "tokens": None,
        "visible_ms": None,
    }


def test_cross_turn_passage_fetches():
    data = fixture()
    key = ["ledger", "1", "paragraph"]
    data["A04"]["passage_reads"] = [key]
    assert report(data, {})["a05_repeat_fetches"] is None
    data["A05"]["passage_reads"] = [
        key,
        key,
        ["ledger", "2", "paragraph"],
        ["ledger", "1", "other"],
    ]
    assert report(data, {})["a05_repeat_fetches"] == 2
    data["A05"]["passage_reads"] = ["ledger"]
    with pytest.raises(ValueError, match="passage_reads"):
        report(data, {})


def test_browser_evidence_matches_saved_arc_and_visible_turns(tmp_path):
    from evals.think_with_me.scorecard import audit_browser

    data = fixture()

    def save(case, name, body):
        folder = (
            tmp_path
            / (
                "group-10"
                if case.startswith("A")
                else "group-" + str(int(case[1:]) - 1)
            )
            / case
        )
        folder.mkdir(parents=True, exist_ok=True)
        (folder / (name + ".json")).write_text(json.dumps(body))

    history = []
    for case, c in data.items():
        if case.startswith("B"):
            history = []
        if case == "A07":
            save(
                case,
                "reload",
                dict(
                    turns=[dict(id=t["turn_id"]) for t in history],
                    priorEffects=dict(complete=True, events=[]),
                ),
            )
        history.append(
            dict(
                turn_id=case,
                user_text=c["message"],
                lifecycle_status="completed",
                assistant_text="synthetic",
            )
        )
        save(
            case,
            "history-after",
            dict(active_conversation_id=c["conversation_id"], turns=history),
        )
        c["visible_ms"] = 15
        save(
            case,
            "browser",
            dict(
                status=200,
                visibleTurn=case,
                visible_ms=15,
                turns=[dict(id=case)],
                assisted=False,
                reopened=case == "A04",
                reopenedForReply=False,
            ),
        )

    def audit():
        return audit_browser(tmp_path, data)

    assert audit()["unassisted_visible"] and audit()["composer_reopens"] == 1
    first = tmp_path / "group-10" / "A01" / "history-after.json"
    original = json.loads(first.read_bytes())
    interrupted = json.loads(first.read_bytes())
    interrupted["turns"][0].update(lifecycle_status="interrupted", assistant_text=None)
    save("A01", "history-after", interrupted)
    with pytest.raises(ValueError, match="unconfirmed visible"):
        audit()
    save("A01", "history-after", original)
    data["A01"]["visible_ms"] = 16
    with pytest.raises(ValueError, match="timing"):
        audit()
    data["A01"]["visible_ms"] = 15
    data["A10"]["visible_ms"] = None
    save(
        "A10",
        "browser",
        dict(
            visibleTurn=None,
            visible_ms=None,
            turns=[],
            assisted=False,
            reopened=False,
            reopenedForReply=False,
        ),
    )
    assert audit()["missing_visible"] == ["A10"] and not audit()["unassisted_visible"]
    save("A09", "blocked", dict(blockedBeforeActivation=True))
    with pytest.raises(ValueError, match="incomplete recovery"):
        audit()
    save("A09", "assisted-reload", dict(previous="A08"))
    save(
        "A09",
        "restored-browser",
        dict(
            turns=[dict(id=f"A{i:02}") for i in range(1, 9)],
            priorEffects=dict(complete=True, events=[]),
        ),
    )
    with pytest.raises(ValueError, match="assistance"):
        audit()
    for case in ("A09", "A10"):
        data[case]["assisted"] = True
        path = tmp_path / "group-10" / case / "browser.json"
        save(case, "browser", dict(json.loads(path.read_bytes()), assisted=True))
    assert audit()["assisted_cases"] == ["A09", "A10"]
    save("A07", "reload", dict(turns=[], priorEffects=dict(complete=True, events=[])))
    with pytest.raises(ValueError, match="reload"):
        audit()
