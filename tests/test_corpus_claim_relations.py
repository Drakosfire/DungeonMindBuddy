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


def test_reference_subject_requires_local_proof_and_preserves_review():
    from types import SimpleNamespace as NS
    from graph_memory.extraction.corpus_reader.subject_facets import subject
    from graph_memory.extraction.corpus_reader.continuity import Passage

    o = NS(key=NS(document="d"), surface="North Forge")
    endpoint = NS(occurrence=o, evidence=("a", "b"))
    decision = NS(disposition="unresolved")
    graph = NS(roles={"f": NS(endpoint=endpoint, assignment=decision)}, components={})
    roles = [("f", "about", 0)]
    record = dict(category="location", proposition="The North Forge stands here.",
                  entities=["North Forge"])
    candidate = subject(record, roles, graph)
    assert candidate.facet == "location" and candidate.role == "f"
    proofs = {"a": Passage("d", "North Forge"), "b": Passage("other", "North Forge")}
    assert candidate.supported(proofs)
    assert not candidate.supported({"a": proofs["a"]})
    assert not candidate.supported({**proofs, "a": Passage("d", "North Forgery")})
    assert not subject(record, [("f", "about", 1)], graph)
    for text in ("North Forge is not a town.", "North Forge is a random option.",
                 "North Forge East is here.", "A visitor left North Forge."):
        assert not subject(dict(record, proposition=text), roles, graph)
    assert not subject(dict(record, category="loot option"), roles, graph)
    assert not subject(dict(record, entities=["North Forge"] * 2), roles, graph)
    for state in ("withdrawn", "conflict"):
        decision.disposition = state
        assert not subject(record, roles, graph)
    decision.disposition = "assigned"
    graph.components["f"] = ("part",)
    assert not subject(record, roles, graph)


def test_reference_titles_require_scoped_whole_endpoints():
    def read(text, names=("Ada", "North Forge", "Port"), category="person"):
        return interpret(
            "reference",
            dict(proposition=text, entities=names, category=category),
            [Argument(str(i), "about", name) for i, name in enumerate(names)],
        )["edges"]

    for sentence in (
        "Ada is an elf, head of the North Forge and representative of trade.",
        "Ada is the human leader of the North Forge, usually quiet.",
        "Dwarf Ada heads the North Forge and represents miners.",
        "Ada is the leader of North Forge. She lives in Port.",
    ):
        assert read(sentence) == [("0", "leads", "1")]
    assert read("Ada is the owner of North Forge.") == [("0", "owns", "1")]
    for sentence in (
        "Ada is the ostensible leader of North Forge.",
        "Ada is the former owner of North Forge.",
        "Ada is a candidate, head of North Forge.",
        "Ada is the leader of North Forge West.",
        "Ada is the owner of North Forge and Port.",
        "Ada is the leader of North Forge, usually only if elected.",
        "Ada is the owner of North Forge?",
        "Ada heads toward Port.",
        "Ada is the owner of North Forge, usually according to rumors.",
        "Former Ada leads North Forge.",
        "Rumor has it Ada is the owner of North Forge.",
    ):
        assert read(sentence) == []
    assert not read("Ada is the head of Port.", category="rumor")
    assert not read("Elf Ada heads the Port.", ("Ada", "Elf Ada", "Port"))
    assert not read("Ada is the owner of North Forge.", ("Ada", "Port"))
