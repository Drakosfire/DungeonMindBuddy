"""Offline B10 counterfactual only. No intent detection, persistence or grading."""

from hashlib import sha256
import re
import json
from uuid import UUID

from .fixture import BODY, MARKDOWN


def _canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


def propose(*, original, current, capture, addition):
    """Assemble a review body for an explicitly selected end-of-card insertion."""
    if (
        _canonical(original) != _canonical(current)
        or original["content_sha256"] != sha256(MARKDOWN.encode()).hexdigest()
        or not original["world_id"].strip()
        or str(UUID(original["document_id"])) != original["document_id"]
        or str(UUID(original["work_revision_id"])) != original["work_revision_id"]
        or any(
            type(original[k]) is not int or original[k] < 1
            for k in ("object_revision", "revision_n")
        )
        or _canonical(capture)
        != _canonical(
            {
                "scene_saved": True,
                "playable_target": dict(
                    schema="dmb_plan_playable_target_v1",
                    kind="scene",
                    id="scene:crossing",
                ),
                "work": dict(
                    kind="plan",
                    object_id=original["document_id"],
                    expected_revision=original["object_revision"],
                    expected_revision_n=original["revision_n"],
                    expected_content_sha256=original["content_sha256"],
                ),
            }
        )
    ):
        raise ValueError("B10 scope changed")
    # Narrow experimental grammar. Reject ambiguous punctuation and Markdown.
    if not isinstance(addition, str) or not re.fullmatch(
        r"[A-Za-z][A-Za-z0-9 ,’'—-]{0,498}[A-Za-z0-9][.!?]", addition
    ):
        raise ValueError("Expected one plain sentence")

    def words(text):
        return re.findall(r"[a-z0-9]+", text.casefold())

    if any(words(sentence) == words(addition) for sentence in BODY.split(". ")):
        raise ValueError("Repeated sentence")
    return BODY + " " + addition
