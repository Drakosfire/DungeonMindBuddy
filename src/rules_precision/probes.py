"""Measure the constructed worker, without benchmark prompts or scores."""

from math import isfinite


def walk_counts(worker):
    # Probe the exact adjacency consumed by traverse, including the mixed walk
    # source. An edge must be able to deliver a different cited destination.
    edges = mechanics = walked = 0
    for node, targets in worker.causal.items():
        if node not in worker.view.objects or not worker.supports.get(node):
            continue
        for target, weight in targets.items():
            if (
                node == target
                or target not in worker.view.objects
                or not worker.supports.get(target)
            ):
                continue
            if weight == 5:
                mechanics += 1
            else:
                edges += 1
            if not walked and weight != 5:
                picked, _ = worker.traverse(worker.view.objects[node].label, [node])
                walked = int(
                    any(
                        t != node
                        and t in targets
                        and targets[t] != 5
                        and worker.supports.get(t)
                        for t in picked
                    )
                )
    return dict(typed_edges=edges, mechanics_links=mechanics, walk_probe=walked)


def vectors(matrix, expected):
    import numpy as np

    if (
        matrix.shape != (expected, 768)
        or not np.isfinite(matrix).all()
        or not np.all(np.any(matrix, axis=1))
    ):
        raise ValueError("Invalid or empty vector row")
    return len(matrix)


def term_probe(graph):
    for node, links in list(graph.edges.items()):
        for dest, kind in sorted(links):
            if kind != "glossary term" or dest == node:
                continue
            term = graph.claims[dest]["node"].get("term")
            if not term:
                continue
            for source in sorted(graph.refs[node]):
                if not graph.refs[dest] - {source}:
                    continue
                current, trace = graph.follow(term, {source}, rank_sources=True)
                if any(
                    t["source"] == node
                    and t["target"] == dest
                    and t["kind"] == kind
                    and set(t["added_ids"]) & (current - {source})
                    for t in trace
                ):
                    return 1
    return 0


def measure():
    import numpy as np
    from rules_precision import core, discovery, pipeline

    index = core.loader.retriever
    query = next(iter(index._idf))
    scores = core.ettin_score(query, [query, "unrelated passage"])
    semantic = index._semantic_scores(query)
    if not np.isfinite(semantic).all() or not np.any(semantic):
        raise ValueError("Inactive semantic scorer")
    catalog = pipeline.projection.catalog
    cells = [cell for _, props in catalog.values() for cell in props]
    bound = sum(bool(c["support"]) for c in core.search_claims)
    if bound != len(core.search_claims):
        raise ValueError("Missing search supports")
    vectors(core.vectors, len(core.claims))
    from .fields import probe

    counts = walk_counts(core)
    counts.update(probe(core))
    counts.update(
        dense_rows=vectors(core.passage_vectors, len(core.chunks)),
        lexical_terms=int(np.count_nonzero(index._lexical_scores(query))),
        claim_rows=vectors(core.search_vectors, len(core.search_claims)),
        bound_claims=bound,
        objects=len(core.view.objects),
        seed_owners=sum(bool(core.owners.get(i)) for i in core.chunks),
        cited_passages=sum(bool(c["pages"]) for c in core.chunks.values()),
        subqueries=len(
            core.subqueries(
                "How is this first item defined? When does the other one apply?"
            )
        ),
        rerank_scores=len(scores)
        if len(scores) == 2 and all(map(isfinite, scores)) and scores[0] != scores[1]
        else 0,
        grids=len(catalog),
        headers=sum(bool(c["headers"]) for c in cells),
        rows=len({(c["passage"], c["table"], c["row"]) for c in cells}),
        role_links=sum(
            1
            for links in discovery.relations.values()
            for _, role, forward in links
            if role and forward
        ),
        term_links=term_probe(pipeline.graph),
    )
    return counts


def route_counts(pipeline):
    """Check the live lookup indexes and follow-ups, including their data."""
    from rules_precision import core, shared_concept_rules, rule_family_dependencies

    condition = pipeline.condition_dependencies
    return reviewed_counts(
        core,
        pipeline.structured,
        condition,
        shared_concept_rules,
        rule_family_dependencies,
    )


def reviewed_counts(core, routes, condition, concepts, families):
    retained = (
        not core.bundle.get("source_only")
        and routes.get("shared_concept") is concepts.follow
        and routes.get("rule_family") is families.follow
        and concepts.rules
        and concepts.aliases
        and families.families
        and condition.entails
        and condition.consequences
        and callable(condition.follow)
    )
    excluded = (
        not core.named
        and not core.classes
        and tuple(routes) == ("shared_concept", "rule_family")
    )
    return dict(
        reviewed_routes_retained=int(bool(retained)), srd_routes_excluded=int(excluded)
    )
