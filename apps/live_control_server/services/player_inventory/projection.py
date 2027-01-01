"""Project admitted assertions. No prose matching, name joins or import-order clock."""

from collections import defaultdict
from hashlib import sha256
import json
import re
from typing import Literal

from pydantic import Field, model_validator
from application_state.player_sheets import Record
from .capabilities import Binding, options

AXIS = "dungeonbuddy.scope:campaign"
SAME_CHARACTER = "dungeonbuddy.custom:same_as"
CONTEXT = "dungeonbuddy.domain_metadata:world_context_v1"
LINKS = {
    "dnd5e:possesses": "possesses",
    "dnd5e:owns": "owns",
    "dnd5e:carries": "carries",
    "dnd5e:holds": "holds",
    "dnd5e:contains": "contains",
    "dnd5e:located_in": "located in",
}
CUSTODY = {"holds", "carries", "possesses"}


class Light(Record):
    additional_dim: int = Field(default=0, strict=True, ge=0, le=100000, exclude_if=lambda v: not v)

    @model_validator(mode="after")
    def bands(self):
        if self.additional_dim and self.band != "bright":
            raise ValueError("Only a bright radius can have a dim fringe.")
        return self

    magical: bool | None = Field(default=None, strict=True)
    band: Literal["bright", "dim", "unknown"]
    feet: int = Field(strict=True, ge=1, le=100000)
    exposure: Literal["exposed", "covered", "unknown"]


class Observation(Record):
    binding: Binding | None = Field(default=None, exclude_if=lambda v: v is None)
    session: int = Field(strict=True, ge=1, le=2147483647)
    state: Literal["possessed", "carried", "stored", "transferred", "consumed", "unknown"]
    place: str = Field(max_length=256, default="")
    quantity: int | None = Field(default=None, strict=True, ge=0, le=2147483647)
    note: str = Field(min_length=1, max_length=1000)
    light: Light | None = None

    @model_validator(mode="after")
    def consistent(self):
        if self.binding and self.light and options()[self.binding.definition].get("light", {}).get("shape") == "cone":
            raise ValueError("A cone cannot be treated as a radius.")
        if self.binding and self.binding.ready and (self.state != "carried" or not self.quantity):
            raise ValueError("Ready items must be carried with a known quantity.")
        if self.state in {"consumed", "transferred"} and self.quantity:
            raise ValueError("Record the remaining stack instead.")
        if self.state in {"possessed", "carried", "stored"} and self.quantity == 0:
            raise ValueError("Empty stack cannot be held.")
        return self


def digest(data):
    return sha256(
        json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def campaign_of(row):
    scope = row.metadata.scope
    if not scope:
        return ""
    if len(scope) == 1 and scope[0].axis == AXIS:
        return scope[0].value
    return None


def active(row):
    return getattr(row.metadata, "lifecycle", "active") == "active"


def qualified(row):
    return (
        getattr(
            row.metadata,
            "standing",
            "established",
        )
        == "established"
        and row.metadata.epistemic_basis == "asserted"
        and row.metadata.claim_mode
        in {
            "dungeonbuddy.claim:observed_event",
            "dungeonbuddy.claim:fact",
        }
    )


def anchor(meta):
    time = meta.temporal_scope
    if (
        time.kind == "domain_ref"
        and time.schema_term == "dungeonbuddy.time:fictional_anchor_v1"
    ):
        bounds = time.payload
        if isinstance(bounds, dict) and set(bounds) <= {"episode", "qualified"}:
            match = re.fullmatch(
                r"session-0*([1-9][0-9]{0,9})", str(bounds.get("episode"))
            )
            if match:
                return int(match[1])
        if isinstance(bounds, dict) and set(bounds) in ({"start"}, {"start", "stop"}):
            start = bounds["start"]
            if (
                isinstance(start, dict)
                and set(start) == {"session"}
                and type(start["session"]) is int
                and start["session"] > 0
                and bounds.get("stop", start) == start
                and type(bounds.get("stop", start)["session"]) is int
            ):
                return start["session"]
    return None


def sheet_rows(snapshot):
    if snapshot is None:
        return []
    # One occurrence, even when two lines print the same item. No quantity guess.
    return [
        dict(
            key=f"sheet:{snapshot.revision}:{i}",
            name=line.strip(),
            revision=snapshot.revision,
            line=i,
        )
        for i, line in enumerate(snapshot.sheet.inventory.splitlines(), 1)
        if line.strip()
    ]


def _reviewed_identity(row, campaign):
    """A GM-reviewed, direct PC to recap link. No alias traversal or name join."""
    meta = row.metadata
    return (
        campaign
        and campaign_of(row) == campaign
        and qualified(row)
        and meta.claim_mode == "dungeonbuddy.claim:fact"
        and meta.temporal_scope.kind == "timeless"
        and bool(meta.evidence_ref_ids)
        and [
            entry.payload
            for entry in meta.domain_metadata
            if entry.schema_term == CONTEXT
        ]
        == [
            {
                "role": "reviewed_player_identity",
                "player": row.subject_entity_id,
                "character": row.value.entity_id,
                "campaign": campaign,
            }
        ]
    )


def facts(assertions, pc, campaign, through, *, verified_holders=None):
    """Admitted exact identities and relevant evidence within one campaign."""
    labels = defaultdict(set)
    types = defaultdict(set)
    edges = []
    links = defaultdict(list)
    players = defaultdict(set)
    characters = defaultdict(set)
    # A timeless reviewed identity can be corroborated by a later role
    # declaration. Never backdate names, item kinds or possession events.
    roles = defaultdict(set)
    role_proofs = defaultdict(list)
    scoped = set()
    identity = defaultdict(list)
    for a in assertions:
        if not active(a) or campaign_of(a) not in ("", campaign):
            continue
        when = anchor(a.metadata)
        unsupported = when is None and a.metadata.temporal_scope.kind not in {
            "unknown",
            "timeless",
        }
        if unsupported and (through is not None or a.predicate not in LINKS):
            continue
        if (
            a.predicate == "dnd5e:classification"
            and a.value.kind == "term_ref"
            and qualified(a)
            and not unsupported
        ):
            roles[a.subject_entity_id].add(a.value.term)
            if campaign_of(a) == campaign:
                scoped.add(a.subject_entity_id)
            role_proofs[a.subject_entity_id].append(digest(a.model_dump(mode="json")))
        if through is not None and when is not None and when > through:
            continue
        s = a.subject_entity_id
        v = a.value
        if (
            a.predicate == "dnd5e:classification"
            and v.kind == "term_ref"
            and qualified(a)
        ):
            types[s].add(v.term)
            identity[s].append(digest(a.model_dump(mode="json")))
        elif (
            a.predicate == "dnd5e:name"
            and v.kind == "literal"
            and qualified(a)
            and isinstance(v.value, str)
        ):
            labels[s].add(v.value)
        elif (
            a.predicate == SAME_CHARACTER
            and v.kind == "entity_ref"
            and _reviewed_identity(a, campaign)
        ):
            players[v.entity_id].add(s)
            characters[s].add(v.entity_id)
            links[s, v.entity_id].append(a)
        elif (
            a.predicate in LINKS
            and v.kind == "entity_ref"
            and (campaign_of(a) == campaign or when is None)
        ):
            edges.append((a, s, v.entity_id, when))
    items = {k for k, v in types.items() if v == {"dnd5e:item"}}
    holders = {pc}
    linked_proofs = defaultdict(set)
    if types[pc] == {"dnd5e:player_character"} and len(characters[pc]) == 1:
        (character,) = characters[pc]
        if (
            players[character] == {pc}
            and character in scoped
            and roles[character] == {"dungeonbuddy:character"}
        ):
            holders.add(character)
    if verified_holders is not None:
        verified_holders.update(holders)
    candidates = {
        t
        for a, s, t, _ in edges
        if s in holders and LINKS[a.predicate] in CUSTODY | {"owns"} and t in items
    }
    evidence = defaultdict(list)

    def label(k):
        return " / ".join(sorted(labels[k])) or k

    for a, s, t, when in edges:
        rel = LINKS[a.predicate]
        item = s if rel == "located in" else t
        if item not in items:
            continue
        if s in holders and s != pc:
            linked_proofs[item].update(role_proofs[s])
            linked_proofs[item].update(
                digest(link.model_dump(mode="json")) for link in links[pc, s]
            )
        evidence[item].append(
            dict(
                assertion=a.assertion_id,
                refs=sorted(a.metadata.evidence_ref_ids),
                **(
                    dict(
                        reviewed_player=pc,
                        identity_refs=sorted(
                            {
                                ref
                                for link in links[pc, s]
                                for ref in [
                                    link.assertion_id,
                                    *link.metadata.evidence_ref_ids,
                                ]
                            }
                        ),
                    )
                    if s != pc and s in holders
                    else {}
                ),
                campaign=campaign_of(a),
                session=when,
                relation=rel,
                subject=s,
                target=t,
                from_name=label(s),
                to_name=label(t),
                claim=a.metadata.claim_mode,
                confirmed=qualified(a)
                and (
                    when is not None
                    or a.metadata.temporal_scope.kind in {"unknown", "timeless"}
                ),
                witness=digest(a.model_dump(mode="json")),
            )
        )
    return (
        types[pc] == {"dnd5e:player_character"},
        sorted(identity[pc]),
        {
            "graph:" + k: dict(
                name=label(k),
                identity=sorted([*identity[k], *linked_proofs[k]]),
                id=k,
                linked=k in candidates,
                history=sorted(
                    evidence[k], key=lambda e: (e["session"] or 0, e["assertion"])
                ),
            )
            for k in items
            if k in candidates or evidence[k]
        },
    )


def infer(history, pc, through):
    """Last custody report. Undated, contradictory and non-factual evidence stays visible."""
    events = [e for e in history if e["confirmed"] and e["relation"] != "owns"]
    latest = max((e["session"] or 0 for e in events), default=0)
    states = set()
    places = set()
    for e in events:
        if e["session"] and e["session"] < latest:
            continue
        if through is not None and not e["session"]:
            states.add("unknown")
        elif e["relation"] in CUSTODY:
            if e["subject"] != pc and e.get("reviewed_player") != pc:
                states.add("held elsewhere")
            else:
                states.add(
                    "carried" if e["relation"] in {"carries", "holds"} else "possessed"
                )
        else:
            states.add("location reported")
            places.add(e["from_name"] if e["relation"] == "contains" else e["to_name"])
    if "carried" in states:
        states.discard("possessed")
    return (
        next(iter(states)) if len(states) == 1 else "unknown",
        ", ".join(sorted(places)),
    )


def project(assertions, pc, campaign, through, sheet, reviews):
    return project_facts(facts(assertions, pc, campaign, through), pc, campaign, through, sheet, reviews)


def project_facts(evidence, pc, campaign, through, sheet, reviews):
    """Project the same authorized identity and custody evidence once per cutoff."""
    from .stock import subtract
    history_rows=reviews
    reviews=[r for r in reviews if not r.get("stock_event") and "bond_event" not in r]
    if sheet is not None and sheet.pc_id != pc:
        raise ValueError("Mismatched player sheet")
    valid, pc_witness, graph = evidence
    entries = {k: v for k, v in graph.items() if v["linked"]}
    for row in sheet_rows(sheet):
        if through is None or any(
            r["key"] == row["key"] and r["observation"]["session"] <= through
            for r in reviews
        ):
            entries[row["key"]] = dict(
                name=row["name"], history=[], identity=[sheet.digest, row["key"]]
            )
    grouped = defaultdict(list)
    for r in reviews:
        if through is None or r["observation"]["session"] <= through:
            grouped[r["key"]].append(r)
    for k, rows in grouped.items():
        rows.sort(key=lambda r: (r["observation"]["session"], r["version"]))
        entries.setdefault(
            k, graph.get(k, dict(name=rows[-1]["name"], history=[], identity=[]))
        )
    result = []
    for key, item in entries.items():
        history = item["history"]
        source = key.split(":", 1)[0]
        state, place = infer(history, pc, through)
        basis = digest(
            [
                pc,
                pc_witness,
                campaign,
                key,
                item["identity"],
                [e["witness"] for e in history],
            ]
        )
        decisions = sorted(
            grouped[key], key=lambda r: (r["observation"]["session"], r["version"])
        )
        latest = decisions[-1] if decisions else None
        available = valid and (source == "gm" or bool(item["identity"]))
        stale = bool(
            latest
            and (
                not available
                or latest["basis"] != basis
                or any(
                    (e["session"] or 0) > latest["observation"]["session"]
                    for e in history
                )
            )
        )
        observed = latest["observation"] if latest and not stale else None
        if observed:
            state, place = observed["state"], observed["place"]
        result.append(
            dict(
                key=key,
                source=source,
                name=item["name"],
                basis=basis,
                history=history,
                reviews=decisions,
                stale=stale,
                available=available,
                state=state,
                place=place,
                quantity=observed["quantity"] if observed else None,
                light=observed["light"] if observed and state == "carried" else None,
            )
        )
    return sorted(subtract(result,history_rows,through), key=lambda x: (x["name"].casefold(), x["key"]))
