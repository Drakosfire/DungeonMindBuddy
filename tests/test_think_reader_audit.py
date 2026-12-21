from hashlib import sha256
import pytest

from evals.think_with_me.reader_audit import checked, compare


def sample(
    label="decided", phrase="Keep it.", speaker="user", text="Keep it. Then wait."
):
    rows = [
        dict(role="user", content=text),
        dict(role="assistant", content="It opens."),
    ]
    entry = dict(status=label, support=[dict(speaker=speaker, phrase=phrase)])
    return rows, dict(entries=[entry])


def test_compare():
    rows, record = sample()
    record["entries"].append(sample("reported")[1]["entries"][0])
    assert compare([(rows, record), sample("suggested"), sample()]) == [
        dict(
            message=1,
            start=0,
            end=8,
            labels=[["decided", "reported"], ["suggested"], ["decided"]],
        )
    ]
    assert compare([sample(), sample(), sample(phrase="Keep")]) == []
    assert compare([sample(phrase="It opens.", speaker="assistant")] * 3) == []


@pytest.mark.parametrize(
    "bad",
    [
        sample(speaker="assistant"),
        sample(phrase="Missing"),
        sample(text="Keep it. Keep it."),
        sample(text="Keep it. Then stop."),
    ],
)
def test_reject_unmatched(bad):
    with pytest.raises(ValueError):
        compare([sample(), sample(), bad])


def test_reject_swapped_payload():
    pin = sha256(b'{"n":1}').hexdigest()
    assert checked(b'{"n":1}', pin) == {"n": 1}
    with pytest.raises(ValueError, match="evidence changed"):
        checked(b'{"n":2}', pin)
