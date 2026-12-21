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


def test_replay_rejects_swapped_wire_and_forged_locations(tmp_path, monkeypatch):
    import json
    from evals.think_with_me import reader_audit as audit

    def write(path, value):
        payload = json.dumps(value).encode()
        path.write_bytes(payload)
        return sha256(payload).hexdigest()

    evidence = []
    results = []
    for n, writer in enumerate(audit.WRITERS, 1):
        folder = tmp_path / str(n)
        folder.mkdir()
        rows, record = sample()
        record["entries"][0]["claim"] = "Keep it."
        rows[1]["content"] += str(n)
        if n == 1:
            record["entries"][0]["support"].insert(
                0, dict(speaker="assistant", phrase="It opens.")
            )
        body = json.dumps(dict(input=[dict(content=json.dumps(rows))]))
        write(folder / "wire-request.json", dict(body=body))
        evidence.append(
            dict(
                original=writer,
                wire=dict(size=len(body), sha256=sha256(body.encode()).hexdigest()),
            )
        )
        results.append(write(folder / "result.json", dict(raw_text=json.dumps(record))))
        write(
            folder / "locations.json",
            dict(complete=n != 1, locations=[None if n == 1 else [[0, 0]]]),
        )
    receipt = tmp_path / "receipt.json"
    pin = write(
        receipt,
        dict(family=audit.FAMILY, status="completed", frozen=dict(evidence=evidence)),
    )
    monkeypatch.setattr(audit, "RECEIPT", pin)
    monkeypatch.setattr(audit, "RESULTS", results)
    assert audit.audit(tmp_path, receipt) == [
        dict(message=1, start=0, end=8, labels=[["decided"]] * 3)
    ]
    file = tmp_path / "1" / "wire-request.json"
    original = file.read_bytes()
    file.write_bytes((tmp_path / "2" / file.name).read_bytes())
    with pytest.raises(ValueError, match="evidence changed"):
        audit.audit(tmp_path, receipt)
    file.write_bytes(original)
    write(tmp_path / "1" / "locations.json", dict(complete=True, locations=[[[0, 0]]]))
    with pytest.raises(ValueError, match="Quote audit changed"):
        audit.audit(tmp_path, receipt)
