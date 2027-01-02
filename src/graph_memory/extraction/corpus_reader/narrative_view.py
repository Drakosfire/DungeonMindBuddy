"""Read-only chronology over the owner paths admission result."""

from collections import defaultdict
from collections.abc import Mapping
from hashlib import sha256
import json
import re

from .narrative import Beat, consequence, construct, passage_series, words


def _development(b):
    """Reading cues only. Neither tense nor truth follows from a keyword."""
    if b.record["kind"] != "event":
        return {}
    change = b.record.get("change")
    if change in ("resolves", "revises", "unresolved"):
        return {"development": change}
    if words(
        r"discovery|commitment|assignment|permission|approval|forecast|threat|"
        r"decision|warning|plan|alternatives|intention|rescue|captured|acquisition",
        b.record["modality"].casefold(),
    ):
        return {"development": "modality"}
    if words(
        r"received|acquired|obtained|picks? up|picked up|rescued|pulls? out|"
        r"saved from|killed|died|injured|wounded|unconscious|major damage|"
        r"exhaustion|severed|learned|discovered|revealed|approved|promised|"
        r"swore|betrayed|joined forces|threatens?|collapses?",
        b.verb + " " + str(b.record.get("text", "")).casefold(),
    ):
        return {"development": "wording"}
    # Keep existing highlights in their original category. A reported result
    # can be a failed attempt, and an observed change need not be permanent.
    if consequence(b):
        return {}
    if words(r"result|outcome|consequence|aftermath|side effect", b.record["modality"]):
        return {"development": "modality"}
    text = str(b.record.get("text", ""))
    if (
        any(
            words(
                r"transforms? into|turns? into|turned into|"
                r"(?:becomes?|became|feels?|felt) (?:charmed|cursed|frightened|sick|"
                r"paralyzed|poisoned|blinded|stunned|restrained|petrified|invisible)|"
                r"(?:begins?|starts?) (?:absorbing|dissolving|disintegrating|collapsing|burning)",
                field,
            )
            for field in (b.verb, text)
        )
        or words(
            r"(?:is|are|was|were) (?:transported|evacuated|rescued|relocated)|"
            r"(?:everyone|all|group|party) (?:clears? (?:the |a )?(?:gap|obstacle|barrier)|"
            r"crosses|makes? it across|passes? through|pass without (?:trouble|incident|difficulty)|"
            r"takes? (?:a |the )?(?:side path|detour|alternate route|different route))",
            text,
        )
        or words(r"sneaks? past|slips? past|gets? past", b.verb)
    ):
        return {"development": "wording"}
    return {}


def _row(summary, claim):
    pin, p = summary
    r = p.get("record")
    local = p.get("local_id")
    n = p.get("session")
    doc = p.get("document")
    if not (
        isinstance(r, Mapping)
        and isinstance(doc, str)
        and doc
        and isinstance(local, str)
        and re.fullmatch(r"[0-9]{1,9}", local)
        and isinstance(pin[0], str)
        and pin[0]
        and type(n) is int
        and n > 0
        and n == claim["session"]
        and r.get("kind") == claim["kind"]
    ):
        return None
    if not all(
        isinstance(r.get(k), str)
        for k in (
            "actor",
            "target",
            "order",
            "scene",
            "standing",
            "modality",
            "predicate",
        )
    ):
        return None
    aliases = p.get("evidence_by_alias")
    if not isinstance(aliases, Mapping) or not r.get("now"):
        return None
    for key, refs in (("now", "current"), ("past", "earlier")):
        values = r.get(key)
        proofs = p.get(refs)
        if not isinstance(values, (tuple, list)) or not isinstance(
            proofs, (tuple, list)
        ):
            return None
        if not all(
            isinstance(v, str)
            and isinstance(aliases.get(v), str)
            and aliases[v] in pin[1]
            for v in values
        ):
            return None
        if {aliases[v] for v in values} != set(proofs):
            return None
    if set(p["current"]) | set(p["earlier"]) != set(pin[1]):
        return None
    return (pin[0], n, doc), Beat(claim["id"], int(local), r), p


def _line(token):
    match = re.fullmatch(r"[0-9]{1,9}\.([0-9]{1,9})", token)
    return int(match[1]) if match else None


def project_narrative(claims, entries):
    """No raw proofs or extracted role names leave the admitted view."""
    summaries = entries[0]
    buckets = defaultdict(list)
    covered = 0
    eligible = 0
    for claim in claims:
        if claim["kind"] not in ("event", "link"):
            continue
        eligible += 1
        summary = summaries.get(claim["id"], ())
        item = _row(summary[0], claim) if len(summary) == 1 else None
        if item:
            scope, b, p = item
            buckets[scope].append((b, p))
    sessions = []
    current = defaultdict(set)
    links = {}
    for (campaign, n, doc), items in sorted(buckets.items()):
        if len({b.index for b, _ in items}) != len(items):
            continue
        events = []
        notes = []
        positions = {}
        for b, p in sorted(items, key=lambda pair: pair[0].index):
            if b.record["kind"] == "event":
                events.append(b)
                for ref in p["current"]:
                    current[campaign, ref].add((n, b.claim))
            else:
                notes.append(b.claim)
                links[b.claim] = p
            positions[b.claim] = dict(
                index=b.index,
                line=_line(b.passage),
                scene=b.record["scene"],
                order=b.record["order"],
                **_development(b),
            )
        groups = construct(events)
        # Native IDs rotate on republication. Bind browser edits to the exact
        # ordered extraction, including passage aliases and qualifications.
        # This never substitutes for a current claim ID or evidence reference.
        records = {
            b.claim: (b.index, dict(b.record), p.get("editorial"), p.get("related"))
            for b, p in items
        }
        for group in groups:
            members = [records[k] for k in group["members"]]
            payload = json.dumps(
                ["scene-edit-v1", campaign, n, doc, members],
                sort_keys=True,
                separators=(",", ":"),
                default=dict,
            )
            group["editKey"] = sha256(payload.encode()).hexdigest()
        sessions.append(
            dict(
                campaign=campaign,
                session=n,
                source=sha256(doc.encode()).hexdigest(),
                segments=groups,
                series=passage_series(groups, positions),
                positions=positions,
                links=notes,
            )
        )
        covered += len(items)
    for session in sessions:
        campaign, n = session["campaign"], session["session"]

        def witnesses(refs, earlier):
            return sorted(
                {
                    key
                    for ref in refs
                    for m, key in current[campaign, ref]
                    if (m < n if earlier else m == n and key in session["positions"])
                }
            )

        session["links"] = [
            dict(
                id=k,
                now=witnesses(links[k]["current"], False),
                earlier=witnesses(links[k]["earlier"], True),
            )
            for k in session["links"]
        ]
    return dict(sessions=sessions, unplaced=eligible - covered)
