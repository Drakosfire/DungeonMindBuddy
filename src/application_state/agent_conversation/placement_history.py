"""The placement vote and its retained proof must see the same admitted exchanges."""
from .jev_retrieval_contract import RetrievalDialogue, _completed_pairs, _recent_pairs


def placement_history(dialogue, *, legacy=False):
    rows = tuple(RetrievalDialogue.model_validate(row) for row in dialogue)
    if legacy:
        return _recent_pairs(rows)
    return [row.model_dump() for pair in _completed_pairs(rows) for row in pair]
