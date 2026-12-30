"""Enrich authorized saved revisions for comparison only. Never a grant source."""

from functools import lru_cache

from application_state.errors import ApplicationStateConflictError

from . import attack_worker
from .action_economy import ranks_for


class _Unsupported(Exception):
    pass


@lru_cache(maxsize=512)
def _bonus(ranks, total):
    # Cache only verified public table results in the immutable release process.
    row = attack_worker.ask({"rank_lookup": {"ranks": ranks, "total": total}})
    if (
        not isinstance(row, dict)
        or type(row.get("total")) is not int
        or row["total"] != total
        or type(row.get("bonus")) is not int
        or "status" in row
    ):
        raise _Unsupported
    return row["bonus"]


def compare_progression(snapshots):
    result = []
    available = True
    for record in snapshots:
        view = record.model_dump(mode="json")
        result.append(view)
        level = record.sheet.level
        if not available or level is None:
            continue
        ranks = ranks_for(view["sheet"])
        if not ranks:
            continue
        try:
            bonus = _bonus(tuple(sorted(ranks.items())), level)
        except _Unsupported:
            continue
        except ApplicationStateConflictError:
            # Avoid repeated startup timeouts on the rest of this roster.
            available = False
            continue
        view["progression"] = {"bonus": bonus, "total": level}
    return result
