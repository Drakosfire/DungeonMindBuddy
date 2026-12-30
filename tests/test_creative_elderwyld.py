import json
from hashlib import sha256

import pytest

from evals.creative_partner import elderwyld as elder
from evals.creative_partner import suite


def test_distinct_version_and_group_boundaries(tmp_path, monkeypatch):
    rows = list(suite.cases().values())
    path = tmp_path / "development.jsonl"
    path.write_text("\n".join(map(json.dumps, rows)))
    with pytest.raises(ValueError, match="version"):
        elder.schedule(path, quick=True)
    monkeypatch.setattr(elder, "CASES", sha256(path.read_bytes()).hexdigest())
    groups = elder.schedule(path, quick=True)
    assert [len(g) for g in groups] == [6, 1, 1, 1, 1]
    assert [g[0][0] for g in groups] == ["A1", "P1a", "P1b", "P5a", "P5b"]
    for group in groups:
        for i, (key, text) in enumerate(group):
            case = suite.cases()[key]
            assert text == ("" if i else case["context"] + "\n\n") + case["message"]
    rest = elder.remainder(path)
    assert [len(g) for g in rest] == [6] + [1] * 12
    assert tuple(k for k, _ in rest[0]) == suite.ARCS[1]
    assert sorted(groups + rest) == sorted(elder.schedule(path, quick=False))
    assert sum(map(len, groups + rest)) == len(set(suite.IDS)) == 28


@pytest.mark.parametrize("field", ["grade", "context", "id"])
def test_reject_mixed_or_leaked_inputs(field):
    rows = list(suite.cases().values())
    rows[0][field] = "changed"
    with pytest.raises(ValueError):
        elder._groups(rows, True)
