"""Source-only traversal cues. These edges carry no rule authority."""

from collections import defaultdict


def field_routes(source, supports):
    # Preserve the existing adapter's exact, directed subject matches. Abstain
    # when one field points to several proposals or contributes no evidence.
    matches = defaultdict(set)
    for relation in source["relations"]:
        edge = relation["edge"]
        if edge["predicate"] == "uses_concept" and edge.get("role") in (
            "object",
            "references",
        ):
            matches[edge["subject"], edge["role"]].add(edge["object"])
    routes = defaultdict(dict)
    for (node, role), targets in matches.items():
        if len(targets) != 1 or not supports.get(node):
            continue
        (target,) = targets
        if set(supports.get(target, ())) - set(supports[node]):
            routes[node][target] = role
    return dict(routes)


def probe(worker):
    routes = worker.bundle.get("field_routes", {})
    count = reached = 0
    for node, targets in routes.items():
        for dest in targets:
            if dest not in worker.causal.get(node, {}):
                continue
            count += 1
            if not reached:
                picked, _ = worker.traverse(worker.view.objects[node].label, [node])
                reached = int(
                    dest in picked
                    and bool(set(worker.supports[dest]) - set(worker.supports[node]))
                )
    return dict(
        field_routes=count,
        field_walk=reached,
        indexed_walk=indexed_probe(worker.dependency_index, routes),
    )


def indexed_probe(graph, routes):
    for node, targets in routes.items():
        for dest, role in targets.items():
            kind = "field " + role
            if (dest, kind) not in graph.edges.get(node, ()):
                continue
            start = graph.refs[node]
            current, trace = graph.follow(
                graph.claims[dest]["node"]["claim"], start, rank_sources=True
            )
            if any(
                t["source"] == node
                and t["target"] == dest
                and t["kind"] == kind
                and set(t["added_ids"]) & (current - start)
                for t in trace
            ):
                return 1
    return 0
