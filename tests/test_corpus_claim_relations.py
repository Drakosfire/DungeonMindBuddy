from graph_memory.extraction.corpus_reader.claim_relations import Argument, interpret


def reference(text, names=("Ada", "North Forge", "Port")):
    return interpret(
        "reference",
        dict(proposition=text, entities=names),
        [Argument(str(i), "about", name) for i, name in enumerate(names)],
    )


def test_reference_does_not_imply_ownership():
    assert reference("Ada operates North Forge in Port.")["edges"] == [
        ("0", "operates", "1"),
        ("1", "located in", "2"),
    ]
    assert reference("Ada owns and operates North Forge in Port, repairing carts.")[
        "edges"
    ] == [("0", "operates", "1"), ("0", "owns", "1"), ("1", "located in", "2")]
    assert reference("Ada leads the North Forge.")["edges"] == [("0", "leads", "1")]
    for text in (
        "Ada might own North Forge.",
        "Ada owns North Forge West.",
        "Ada owns North Forge in Port?",
        "A report says Ada owns North Forge.",
        "Ada operates North Forge in Port County.",
        "Ada owns North Forge and Port.",
    ):
        assert not reference(text)["edges"]
    assert not reference("Ada owns North Forge.", ("Ada", "Ada", "North Forge"))[
        "edges"
    ]
    assert not interpret(
        "reference",
        dict(proposition="Ada owns North Forge.", entities=["Ada", "North Forge"]),
        [Argument("0", "about", "Ada")],
    )["edges"]


def test_item_is_a_local_facet_with_original_direction():
    record = dict(
        predicate="crafts", modality="completed", standing="reported", uncertainty="?"
    )
    roles = [
        Argument("a", "actor", "Kit"),
        Argument("b", "target", "moon-shaped amulet"),
    ]
    expected = interpret("event", record, roles)
    assert expected["edges"] == [("a", "crafts", "b")]
    assert expected["facets"] == [("b", "item")]
    assert expected == interpret("event", record, roles[::-1])
    for change in (
        dict(standing="rumor"),
        dict(modality="attempt"),
        dict(uncertainty="possibly"),
        dict(predicate="offers"),
        dict(predicate="does not make"),
    ):
        result = interpret("event", record | change, roles)
        assert not result["edges"] and not result["facets"]
    for label in (
        "an image of a sword",
        "a wand or a ring",
        "a new plan",
        "a spell charm",
    ):
        assert not interpret(
            "event", record, roles[:1] + [Argument("b", "target", label)]
        )["facets"]
    assert not interpret("event", record, roles[1:])["edges"]
    assert not interpret("link", record, roles)["edges"]


def test_beneficiary_is_preserved_without_inventing_delivery():
    roles = [Argument("a", "actor", "Kit"), Argument("b", "target", "string of beads")]
    record = dict(
        predicate="makes for the captain",
        modality="completed",
        standing="observed",
        uncertainty="?",
    )
    assert not interpret("event", record, roles)["edges"]
    roles[1] = Argument("b", "target", "brass shield")
    assert interpret("event", record, roles)["edges"] == [
        ("a", "makes for the captain", "b")
    ]
    assert not interpret(
        "event", record | dict(predicate="makes for Ada but not"), roles
    )["edges"]
