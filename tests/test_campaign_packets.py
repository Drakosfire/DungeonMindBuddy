from dataclasses import replace

import pytest

from evals.think_with_me import campaign_packets as packets


def test_labels_follow_verified_writer_order_without_reordering_reader_sources():
    case = packets.CASES[1]
    a, b = case.documents
    for titles in ([b.title, a.title], [b.title], [packets.NEUTRAL.title, b.title]):
        rows = packets.records(case, titles)
        assert [(r["title"], r["campaign"]) for r in rows] == [(a.title, 2), (b.title, 1)]
    assert [r["campaign"] for r in packets.records(case, [])] == [1, 2]
    assert [r["campaign"] for r in packets.records(packets.CASES[2], [b.title])] == [1, 1]
    assert packets.records(packets.CASES[3], ["Session 18 recap"])[0]["campaign"] is None


def test_foreign_and_repeated_pages():
    case = packets.CASES[1]
    a, b = case.documents
    case = replace(case, documents=(a, replace(b, foreign=True)))
    assert len(packets.records(case, [])) == 1
    for titles in ([a.title, a.title], [b.title], ["absent"]):
        with pytest.raises(ValueError):
            packets.records(case, titles)


def test_order_and_separate_codes(monkeypatch):
    monkeypatch.setattr(packets, "load", lambda _, name: {"status": name})
    monkeypatch.setattr(packets, "answer", lambda *args: {"answer": "private"})
    readers, key = packets.packets(None)
    assert len(key) == 48
    for i in range(0, 24, 2):
        left, right = [r[i:i+2] for r in readers]
        assert [key[x["code"]][1:] for x in left] == [key[x["code"]][1:] for x in reversed(right)]
        assert all(set(x) == {"code", "answer"} for x in left + right)


def test_reject_reordered_report_even_with_matching_assessment_hash(monkeypatch, tmp_path):
    case = packets.CASES[1]
    a, b = case.documents
    row = dict(prompt=case.message, answer="example", pages=dict(forwarded=[a.title,b.title]))
    data = {
        "assessment": row, "fixture": {"record": {}}, case.key: {},
        case.key + "-control": dict(assessment=packets.digest(row), fixture="pin"),
        "reloaded-world": dict(saved=dict(user_text=case.message, assistant_text="example")),
    }
    monkeypatch.setattr(packets, "load", lambda _, name: data[name])
    monkeypatch.setattr(packets, "fixture_digest", lambda *args: "pin")
    monkeypatch.setattr(packets, "audit", lambda *args: dict(forwarded=[b.title,a.title]))
    with pytest.raises(ValueError, match="Changed page assessment"):
        packets.answer(tmp_path, 1, "control")
