"""Evidence-backed review suggestions. Never identity assignments or access grants."""

from collections import defaultdict
from dataclasses import dataclass
import re
from types import MappingProxyType


@dataclass(frozen=True)
class RoleCandidate:
    anchor: str
    # Prior whole roles supporting the unique spelling and its citation.
    supporting_roles: tuple[str, ...]
    cited_roles: tuple[str, ...]


def candidates(roles, recaps):
    """Recompute from active whole roles only, never from other suggestions.

    recaps maps document IDs to (campaign, session) at the same snapshot.
    A campaign's same-session peers cannot supply history to one another.
    """
    groups = defaultdict(lambda: defaultdict(list))
    for role_id, link in roles.items():
        o = link.endpoint.occurrence
        campaign, number = recaps.get(o.key.document, (None, None))
        if (
            not campaign
            or campaign != o.campaign
            or type(number) is not int
            or number < 1
        ):
            continue
        if not re.fullmatch(r"[A-Z][a-zA-Z'-]{2,}(?: [A-Z][a-zA-Z'-]+)*", o.surface):
            continue
        groups[o.world, campaign, o.surface][number].append(role_id)

    result = {}
    for sessions in groups.values():
        previous = {}
        anchors = set()
        reviewed_sessions = 0
        for _, batch in sorted(sessions.items()):
            decisions = [roles[k].assignment for k in batch]
            if any(a.disposition in {"conflict", "withdrawn"} for a in decisions):
                break
            reviewed = [k for k in batch if roles[k].assignment.identity]
            anchors.update(roles[k].assignment.anchor for k in reviewed)
            if len(anchors) > 1:
                break
            if reviewed_sessions >= 2 and len(anchors) == 1:
                for role_id in batch:
                    link = roles[role_id]
                    if link.assignment.disposition != "unresolved":
                        continue
                    refs = set(link.endpoint.evidence)
                    cited = tuple(
                        sorted(k for k, proof in previous.items() if proof < refs)
                    )
                    if cited:
                        result[role_id] = RoleCandidate(
                            next(iter(anchors)), tuple(sorted(previous)), cited
                        )
            if reviewed:
                reviewed_sessions += 1
                for role_id in reviewed:
                    previous[role_id] = frozenset(roles[role_id].endpoint.evidence)
    return MappingProxyType(result)
