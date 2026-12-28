"""Export a read-only reference from the reviewed H4 equipment graph."""
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

# Paired equipment transfer, see the Players roadmap for provenance.
GOLD = "fab956d3ce17ed9890080eed09e57c6f37790e9d981878c092abd7f62031ebc5"
UI = Path(__file__).resolve().parents[1] / "apps/live-control-ui/src"


def export(data):
    if hashlib.sha256(data).hexdigest() != GOLD:
        raise ValueError("Review the new equipment graph before updating the pin.")
    graph = json.loads(data)["graph"]
    sources = graph["sources"]
    pages = {
        e["evidence_ref_id"]: meta["payload"]["pdf_page"]
        for e in sources["evidence"] if e["evidence_role"] == "support"
        for meta in e["domain_metadata"] if meta["schema"] == "gold:unit"
    }
    fields, links, support = defaultdict(dict), defaultdict(list), defaultdict(list)
    for row in graph["assertions"]:
        subject, value = row["subject_entity_id"], row["value"]
        metadata = row["metadata"]
        if metadata["lifecycle"] != "active":
            continue
        path = metadata["domain_metadata"][0]["payload"]
        if row["predicate"] == "gold:field" and len(path) == 1:
            fields[subject][path[0]] = value["value"]
        if row["predicate"] == "gold:uses_concept":
            links[subject].append((path.get("role", ""), value["entity_id"]))
        if row["predicate"] == "gold:supported_by":
            ref = value["value"]
            if ref in pages:  # Only SRD units, never character evidence.
                support[subject].append((pages[ref], sources["units"][ref]))

    rules, items = {}, []
    for role, key in links["action_attack"]:
        if not role.startswith("item_"):
            continue
        row = fields[key]
        ((page, _),) = support[key]
        item = {k: row[k] for k in ("name", "category", "damage", "properties", "weight", "cost", "mastery")}
        sections = []
        for edge, target in links[key]:
            if target in {"weapon_categories", "weapon_table_fields", "weapon_melee_ranged"}:
                continue  # The reference displays those table fields directly.
            [(source_page, text)] = [(p, t) for p, t in support[target] if " — " in t and not t.startswith("Category.")]
            title, body = text.split(" — ", 1)
            rules[title] = {"page": source_page, "text": body}
            if edge == "listed_mastery_requires_unlock":
                if title != item["mastery"]:
                    raise ValueError("Conflicting mastery")
            else:
                sections.append(title)
        if item["mastery"] not in rules or "Mastery Properties" not in sections:
            raise ValueError("Incomplete mastery reference")
        sections.remove("Mastery Properties")
        items.append(dict(item, page=page, rules=sections + ["Mastery Properties", item["mastery"]]))
    if len(items) != 38 or len({w["name"].casefold() for w in items}) != len(items):
        raise ValueError("Unexpected weapon population")
    source = json.loads((UI / "spells/index.json").read_text())
    return dict(pdf=source["pdf"], attribution=source["attribution"], rules=rules, items=items)


if __name__ == "__main__":
    result = export(Path(sys.argv[1]).read_bytes())
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
