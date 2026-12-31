"""Reversible grouping of admitted, scoped role occurrences.

The caller supplies authorized decisions and current occurrence proofs. No name
matching, mutation of source records, or authorization by opaque ID occurs here.
"""

from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True, order=True)
class RoleKey:
    document: str
    local_id: str
    role: str
    index: int
    # Unicode code-point offsets within the immutable role. Zero/zero is whole.
    start: int = 0
    end: int = 0


@dataclass(frozen=True)
class Occurrence:
    key: RoleKey
    world: str
    campaign: str | None
    fingerprint: str
    surface: str


@dataclass(frozen=True)
class Decision:
    identifier: str
    occurrence: Occurrence
    anchor: str | None
    basis: str
    supersedes: tuple[str, ...] = ()
    world_decision: str | None = None
    world_anchor: str | None = None


@dataclass(frozen=True)
class Assignment:
    occurrence: Occurrence
    anchor: str | None
    active_decisions: tuple[str, ...]
    disposition: str
    world_decision: str | None = None
    world_anchor: str | None = None

    @property
    def identity(self):
        if self.anchor is None:
            return None
        return self.occurrence.world, self.occurrence.campaign, self.anchor


ROLE_FIELDS = frozenset({"actor", "target", "reporter", "audience", "about"})
MENTION_FIELDS = frozenset(
    "mention:" + field for field in ROLE_FIELDS | {"text", "type"}
)


SUBJECT_FIELDS = frozenset("subject:" + field for field in ROLE_FIELDS | {"text"})
SPAN_FIELDS = MENTION_FIELDS | SUBJECT_FIELDS


def resolve(
    current: tuple[Occurrence, ...], decisions: tuple[Decision, ...]
) -> tuple[Assignment, ...]:
    """Reduce immutable evidence-specific decisions in any order. Forks defer."""
    by_key = {}
    for o in current:
        if (
            not all(
                (
                    o.world,
                    o.fingerprint,
                    o.key.document,
                    o.key.local_id,
                    o.surface.strip(),
                )
            )
            or o.key.index < 0
            or o.key.start < 0
            or (
                (o.key.start, o.key.end) != (0, 0)
                and o.key.end - o.key.start != len(o.surface)
            )
            or o.key.role not in ROLE_FIELDS | SPAN_FIELDS
            or (o.key.role in SPAN_FIELDS and not o.key.end)
        ):
            raise ValueError("Incomplete occurrence")
        if by_key.setdefault((o.world, o.campaign, o.key), o) != o:
            raise ValueError("Conflicting current revisions")
    by_id = {}
    active = defaultdict(set)
    for d in decisions:
        if (
            not d.identifier
            or not d.basis.strip()
            or (d.anchor is not None and not d.anchor.strip())
        ):
            raise ValueError("Invalid decision")
        if by_id.setdefault(d.identifier, d) != d:
            raise ValueError("Conflicting decision ID")
        active[d.occurrence].add(d.identifier)
    for d in by_id.values():
        if d.world_anchor is not None and (
            not d.world_decision
            or not isinstance(d.world_anchor, str)
            or not d.world_anchor.strip()
        ):
            raise ValueError("Invalid reviewed World reference")
        if d.world_decision is None:
            continue
        ref = by_id.get(d.world_decision)
        o = d.occurrence
        if (
            not o.campaign
            or o.key.role not in ROLE_FIELDS
            or not d.anchor
            or ref is None
            or ref.occurrence.world != o.world
            or ref.occurrence.campaign is not None
            or ref.occurrence.key.role not in ROLE_FIELDS
            or ref.anchor != (d.world_anchor or d.anchor)
        ):
            raise ValueError("Invalid reviewed World reference")
    remaining = {}
    children = defaultdict(set)
    for key, d in by_id.items():
        remaining[key] = len(set(d.supersedes))
        for parent in d.supersedes:
            if parent not in by_id or by_id[parent].occurrence != d.occurrence:
                raise ValueError("Decision history has missing or foreign parent")
            children[parent].add(key)
            active[d.occurrence].discard(parent)
    ready = [i for i, count in remaining.items() if not count]
    while ready:
        for child in children[ready.pop()]:
            remaining[child] -= 1
            if not remaining[child]:
                ready.append(child)
    if any(remaining.values()):
        raise ValueError("Cyclic decision history")
    result = []
    for o in sorted(by_key.values(), key=lambda v: (v.world, v.campaign or "", v.key)):
        heads = tuple(sorted(active[o]))
        targets = {by_id[k].anchor for k in heads}
        target = None
        if not heads:
            status = "unresolved"
        elif len(targets) > 1:
            status = "conflict"
        else:
            target = targets.pop()
            status = "assigned" if target is not None else "withdrawn"
        result.append(Assignment(o, target, heads, status))
    current_world = {
        head
        for a in result
        if a.identity and a.occurrence.campaign is None
        for head in a.active_decisions
    }
    linked = []
    for a in result:
        refs = {
            (by_id[h].world_decision, by_id[h].world_anchor) for h in a.active_decisions
        }
        # Divergent heads cannot extend access to World evidence. A stale
        # World decision does not invalidate the local role assignment.
        if a.identity and len(refs) == 1 and next(iter(refs))[0] in current_world:
            linked.append(
                Assignment(
                    a.occurrence,
                    a.anchor,
                    a.active_decisions,
                    a.disposition,
                    *refs.pop(),
                )
            )
        else:
            linked.append(a)
    return tuple(linked)
