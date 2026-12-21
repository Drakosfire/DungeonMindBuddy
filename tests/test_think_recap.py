import pytest
from evals.think_with_me.recap import match, messages


@pytest.mark.parametrize(
    "change", ["missing", "reordered", "role", "prefix", "question", "status"]
)
def test_recap_integrity(change):
    turns = [
        dict(
            sequence=n,
            user_text=messages()[f"A{n:02}"],
            assistant_text=f"reply {n}",
            lifecycle_status="completed",
        )
        for n in range(1, 10)
    ]
    rows = [
        dict(role=r, content=t[r + "_text"])
        for t in turns
        for r in ("user", "assistant")
    ]
    match(turns, rows)
    if change == "missing":
        rows.pop()
    if change == "reordered":
        rows.reverse()
    if change == "role":
        rows[7]["role"] = "user"
    if change == "prefix":
        rows[7]["content"] = "reply"
    if change == "question":
        turns[3]["user_text"] = rows[6]["content"] = "other"
    if change == "status":
        turns[3]["lifecycle_status"] = "interrupted"
    with pytest.raises(ValueError):
        match(turns, rows)
