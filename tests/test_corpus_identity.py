from dataclasses import replace
import pytest
from graph_memory.extraction.corpus_reader.identity import (
    Decision,
    Occurrence,
    RoleKey,
    resolve,
)


def test_scoped_evidence_revision_and_withdrawal():
    a = Occurrence(RoleKey("doc", "a", "actor", 0), "world", "c1", "v1", "Ash")
    b = replace(a, key=replace(a.key, local_id="b"))
    c = replace(a, campaign="c2")
    d = Decision("d", a, "keeper", "approved")
    e = Decision("e", b, "keeper", "approved")
    f = Decision("f", c, "keeper", "approved")
    first, second, third = resolve((a, b, c), (f, d, e, d))
    assert first.identity == second.identity != third.identity
    assert resolve((b, c, a), (e, f, d)) == (first, second, third)
    split = Decision("split", b, "other", "correction", ("e",))
    assert resolve((a, b), (split, d, e))[1].identity != first.identity
    undo = Decision("undo", b, "keeper", "restore", ("split",))
    assert resolve((a, b), (undo, d, e, split))[1].identity == first.identity
    remove = Decision("remove", b, None, "withdraw", ("undo",))
    assert resolve((b,), (undo, split, e, remove))[0].disposition == "withdrawn"
    for changed in [
        replace(a, world="other"),
        replace(a, campaign=None),
        replace(a, surface="Birch"),
        replace(a, fingerprint="v2"),
    ]:
        assert resolve((changed,), (d,))[0].identity is None
    assert resolve((b,), (d, e)) == (second,)


def test_competing_decisions_require_explicit_reconciliation():
    a = Occurrence(RoleKey("doc", "a", "target", 0), "world", None, "v1", "Oak")
    one = Decision("one", a, "A", "evidence")
    two = Decision("two", a, "B", "correction")
    assert resolve((a,), (one, two))[0].disposition == "conflict"
    reconcile = Decision("both", a, "B", "review", ("one", "two"))
    assert resolve((a,), (two, reconcile, one))[0].anchor == "B"
    for bad in [
        (reconcile,),
        (one, replace(one, anchor="B")),
        (replace(one, supersedes=("two",)), replace(two, supersedes=("one",))),
        (one, replace(two, occurrence=replace(a, campaign="c2"), supersedes=("one",))),
    ]:
        with pytest.raises(ValueError):
            resolve((a,), bad)
