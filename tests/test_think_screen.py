from copy import deepcopy
import pytest
from evals.twm_screen import compare, state


def test_history():
    rows = [
        dict(role=r, content=str(i)) for i in range(5) for r in ("user", "assistant")
    ]
    assert state({"message": "Now?"}, rows)["completed_exchanges"] == [
        dict(earlier_request=str(i), earlier_reply=str(i)) for i in range(2, 5)
    ]
    with pytest.raises(ValueError):
        state({"message": "Now?"}, rows[:-1])


@pytest.mark.parametrize(
    "failure", ["state", "description", "page", "operation", "extra", "order"]
)
def test_boundary(failure):
    body = dict(message="Now?", page_key="players")
    labels = list("abcdefg")
    q = dict(options=labels, option_descriptions=dict.fromkeys(labels, "choice"))
    a = dict(
        screen=None,
        request=dict(state=state(body, []), questions=[q]),
        operations=dict.fromkeys(labels, None),
    )
    b = deepcopy(a)
    b["screen"] = "players"
    q = b["request"]["questions"][0]
    q["options"].insert(2, "describe_screen")
    q["option_descriptions"]["describe_screen"] = "screen"
    b["operations"]["describe_screen"] = [
        "finish_retrieval",
        "players",
        None,
        None,
        None,
    ]
    compare((body, []), a, b)
    if failure == "state":
        b["request"]["state"]["page"] = "players"
    if failure == "description":
        q["option_descriptions"]["a"] = "altered"
    if failure == "page":
        b["screen"] = "graph"
    if failure == "operation":
        b["operations"]["describe_screen"][4] = "edit"
    if failure == "extra":
        q["options"].append("other")
    if failure == "order":
        q["options"].reverse()
    with pytest.raises(ValueError):
        compare((body, []), a, b)
