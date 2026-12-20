"""Test graph-owned tables whose fields match the question or retrieved rules."""

from collections import defaultdict

from .section_replay import terms


def phrases(tokens):
    return {
        tokens[start:end]
        for start in range(len(tokens))
        for end in range(start + 1, min(start + 6, len(tokens) + 1))
    }


def build_table_index(source):
    named_owners = defaultdict(set)
    for relation in source["relations"]:
        edge = relation["edge"]
        if edge.get("role") == "source" and edge["predicate"] == "uses_concept":
            named_owners[edge["subject"]].add(terms(edge["object"]))
    index = defaultdict(list)
    for record in source["claims"]:
        node = record["node"]
        fields = {
            terms(row[0])
            for row in node.get("rows", [])
            if isinstance(row, list) and row and isinstance(row[0], str)
        }
        fields = {field for field in fields if 1 < len(field) <= 5}
        for owner in named_owners[node["id"]]:
            for support in record["support"]:
                if fields and owner:
                    index[support["evidence_id"]].append((owner, fields))
    return index


def recover(index, chunks, row, question):
    packet = set(row["ids"])
    cues = phrases(terms(question))
    for passage in packet:
        cues.update(phrases(terms(chunks[passage]["section"])))
    query_phrases = phrases(terms(question))
    found = {}
    for passage in sorted(set(row["shortlist"]) - packet):
        if chunks[passage]["unit_type"] != "table":
            continue
        for owner, fields in index.get(passage, ()):
            if owner in query_phrases and fields & cues:
                found[passage] = {"owner": owner, "fields": sorted(fields & cues)}
                break
    return found
