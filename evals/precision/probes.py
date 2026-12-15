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


def measure():
    import numpy as np
    from . import core, discovery, pipeline

    def vectors(matrix, expected):
        if (
            matrix.shape != (expected, 768)
            or not np.isfinite(matrix).all()
            or not np.all(np.any(matrix, axis=1))
        ):
            raise ValueError("Invalid or empty vector row")
        return len(matrix)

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
    counts = walk_counts(core)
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
        term_links=sum(
            1
            for node, links in pipeline.graph.edges.items()
            for dest, kind in links
            if dest != node
            and kind == "glossary term"
            and pipeline.graph.claims[dest]["node"].get("term")
        ),
    )
    return counts
