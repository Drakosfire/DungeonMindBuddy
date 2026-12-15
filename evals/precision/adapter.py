"""Construct a retrieval snapshot from saved physical units and accepted proposals."""

from collections import defaultdict
from html import escape
import json


def grid(cells):
    rows = defaultdict(list)
    for c in cells:
        tag = "th" if c["column_header"] or c["row_header"] else "td"
        attrs = "".join(
            f' {key}span="{c[key + "_span"]}"'
            for key in ("row", "col")
            if c[key + "_span"] > 1
        )
        rows[c["start_row_offset_idx"]].append(
            (c["start_col_offset_idx"], f"<{tag}{attrs}>{escape(c['text'])}</{tag}>")
        )
    return (
        "<table><tbody>"
        + "".join(
            "<tr>" + "".join(t for _, t in sorted(rows[r])) + "</tr>"
            for r in sorted(rows)
        )
        + "</tbody></table>"
    )


def passages(items, tables):
    chunks = {}
    unit = {}
    for key, v in items.items():
        for ref in v["refs"]:
            if ref in unit:
                raise ValueError("Duplicate physical anchor")
            unit[ref] = key
        table = tables.get(v["refs"][0].split("::")[0])
        content = v["text"]
        if table:
            content = (v["heading"] + " — " if v["heading"] else "") + grid(
                table["cells"]
            )
        chunks[key] = dict(
            id=key,
            content=content,
            section=v["heading"],
            pages=[v["page"]],
            unit_type="table" if table else "",
        )
    return chunks, unit


def norm(s):
    return " ".join(s.casefold().split()).strip(" .")


def support(chunks, keys):
    return [
        dict(evidence_id=k, pdf_page=chunks[k]["pages"][0]) for k in dict.fromkeys(keys)
    ]


def project(chunks, unit, records, nodes, index, version, terms=False):
    if list(nodes) != list(index):
        raise ValueError("Claim vector order mismatch")
    claims = []
    labels = defaultdict(list)
    objects = {}
    supports = {}
    owners = defaultdict(list)
    edges = []
    adjacent = defaultdict(set)
    for key, refs in nodes.items():
        r = records[key]
        if r["rejection"] or not r["binding"] or not refs:
            raise ValueError("Unbound claim")
        citations = r["binding"]["citations"]
        if {c["key"] for c in citations} != set(refs):
            raise ValueError("Citation mismatch")
        for c in citations:
            if (
                chunks[unit[c["key"]]]["pages"] != [c["physical"]]
                or c["source"]["version"] != version
            ):
                raise ValueError("Wrong physical source")
        text, ids = index[key]
        if set(ids) != {unit[ref] for ref in refs}:
            raise ValueError("Cached support mismatch")
        subject = r["subject"].strip()
        label = subject or chunks[ids[0]]["section"]
        if norm(subject):
            labels[norm(subject)].append(key)
        objects[key] = dict(
            object_id=key,
            label=label,
            kind="Rule",
            summary=text,
            aliases=[],
            admitted_property_assertions=[],
        )
        supports[key] = ids
        for p in ids:
            owners[p].append(key)
        claims.append(
            dict(
                node=dict(id=key, type="Rule", claim=text), support=support(chunks, ids)
            )
        )
    for claim in claims:
        key = claim["node"]["id"]
        r = records[key]
        for field in ("object", "references"):
            for other in labels.get(norm(r[field]), ()):
                if other == key:
                    continue
                edges.append(
                    dict(
                        edge=dict(
                            subject=key,
                            object=other,
                            predicate="uses_concept",
                            role=field,
                        )
                    )
                )
                adjacent[key].add(other)
                adjacent[other].add(key)
        if terms:
            name = norm(r["subject"])
            if name and len(labels[name]) <= 6:
                claim["node"]["term"] = name
    return dict(
        chunks=chunks,
        objects=objects,
        supports=supports,
        owners=owners,
        adjacent={k: sorted(v) for k, v in adjacent.items()},
        source=dict(claims=claims, relations=edges, evidence=list(chunks)),
    )


def native(folder, cache, terms):
    def read(path):
        return json.loads(path.read_bytes())

    source = read(folder / "native.json")
    chunks, unit = passages(read(folder / "passages.json"), source["tables"])
    return project(
        chunks,
        unit,
        read(folder / "assembled.json")["records"],
        read(folder / "auto.json")["nodes"],
        read(cache / "claim.json"),
        source["source"]["version"],
        terms,
    )
