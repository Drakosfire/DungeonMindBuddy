import pytest

from evals.think_with_me.score import binding, dimensions, messages, score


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
