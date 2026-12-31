from dataclasses import replace
import pytest
from graph_memory.extraction.corpus_reader.identity import Occurrence, RoleKey
from graph_memory.extraction.corpus_reader.role_graph import Endpoint
from graph_memory.extraction.corpus_reader.relations import Proof, Review
from graph_memory.extraction.corpus_reader.rebinding import rebind_reviews


def endpoint(label):
    o = Occurrence(RoleKey("book", label, "actor", 0), "w", "c", "revision", "Fin")
    return Endpoint(label, "role" + label, o, ("ref" + label,), "Fin may return.")


a, b = endpoint("1"), endpoint("2")
x, y = tuple(
    replace(
        e,
        claim="new" + e.claim,
        role_object="new" + e.role_object,
        evidence=("new" + e.claim,),
    )
    for e in (a, b)
)


def proof(e):
    return Proof(e.claim, e.occurrence.fingerprint, e.evidence)


review = Review("id", "w", "c", a.claim, "episode_context", "scene", "reason", proof(a))


def test_moves_only_native_pointers():
    parts = replace(
        review,
        identifier="other",
        source="halves",
        relation="parts_of",
        external=(proof(b),),
    )
    moved = rebind_reviews("w", [a, b], [y, x], [review, parts])
    assert moved == (
        replace(review, source=x.claim, witness=proof(x)),
        replace(parts, witness=proof(x), external=(proof(y),)),
    )
    assert rebind_reviews("w", [x, y], [a, b], moved) == (review, parts)


@pytest.mark.parametrize(
    "bad",
    [
        replace(y, occurrence=replace(y.occurrence, world="other")),
        replace(y, occurrence=replace(y.occurrence, campaign=None)),
        replace(y, occurrence=replace(y.occurrence, fingerprint="edited")),
        replace(y, occurrence=replace(y.occurrence, surface="Fin and Ash")),
        replace(y, claim=x.claim),
        replace(y, role_object=x.role_object),
        replace(y, text="Fin returns."),
        replace(y, evidence=()),
        replace(y, evidence=("a", "b")),
    ],
)
def test_even_an_unreviewed_change_blocks_transfer(bad):
    with pytest.raises(ValueError):
        rebind_reviews("w", [a, b], [x, bad], [review])


def test_missing_and_stale():
    with pytest.raises(ValueError, match="claim set"):
        rebind_reviews("w", [a, b], [x], [review])
    for r in (
        replace(review, campaign=None),
        replace(review, world="other"),
        replace(review, external=(proof(x),)),
        replace(review, source="else"),
    ):
        with pytest.raises(ValueError):
            rebind_reviews("w", [a, b], [x, y], [r])
