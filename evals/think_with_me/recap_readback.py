"""Verify a transfer citation against the frozen fixture, API and both browser views."""
from json import dumps

from evals.buddy_benchmark.artifacts import immutable_save
from .citations import _excerpts, _matches
from .reload_evidence import load


def capture(process, path, phase):
    from .mount import exchange

    packet = load(path, {"before": "world-capture", "after": "reloaded-world"}[phase])
    proof = exchange(process, {"savedPages": packet["saved"]})
    immutable_save(path, "passages-" + phase, proof)
    effects = exchange(process, {"drain": True})["effects"]
    immutable_save(path, "passages-effects-" + phase, effects)
    if effects.get("complete") is not True or effects.get("events") != []:
        raise ValueError("Unexpected effect while opening cited passages")


def _same(left, right):
    return dumps(left, sort_keys=True, allow_nan=False) == dumps(right, sort_keys=True, allow_nan=False)


def _rendered(excerpts):
    # Only the two heading-only negatives use Markdown. Preserve all API bytes.
    return "\n\n".join(
        text[2:] if text in {"# The lockhouse", "# Winch"} else text
        for text in excerpts
    )


def verify(path, record, saved):
    """Return UI failures separately. Missing evidence or a different pin stops replay."""
    if saved["world_id"] != record["world"]:
        raise ValueError("Different World")
    segments = (saved.get("citation_preview") or {}).get("answer_segments") or []
    claims = {str(i): c for i, c in enumerate(segments) if c["kind"] == "related_page_claim"}
    expected = {}
    if claims:
        proof = load(path, "related-citation-reopen")
        if proof["turn_id"] != saved["turn_id"]:
            raise ValueError("Different API turn")
        for (index, claim), item in zip(claims.items(), proof["citations"], strict=True):
            excerpts = _excerpts(record, claim)
            binding = record["expected_recap_by_title"][claim["page"]["title"]]
            if ("recap" in claim["page"]) != (binding is not None) or not _same(
                claim["page"].get("recap"), binding
            ):
                raise ValueError("Changed saved recap binding")
            if (
                item["status"] != "verified"
                or item["http_status"] != 200
                or not _same(item["segment_index"], int(index))
                or not _same(item["page"], claim["page"])
                or item["read_id"] != claim["read_id"]
                or not _matches(item["body"], record, saved["turn_id"], int(index), claim, excerpts)
            ):
                raise ValueError("Invalid passage readback")
            expected[index] = dict(title=item["body"]["title"], text=_rendered(excerpts))
    elif (path / "related-citation-reopen.json").exists():
        raise ValueError("Unexpected API readback")
    failures = []
    for phase in ("before", "after"):
        view = load(path, "passages-" + phase)
        effects = load(path, "passages-effects-" + phase)
        if (
            view["turn_id"] != saved["turn_id"]
            or not _same(view["sequence"], saved["sequence"])
            or view["opened"].keys() != claims.keys()
            or effects.get("complete") is not True
            or effects.get("events") != []
        ):
            raise ValueError("Incomplete passage witness")
        for index, value in expected.items():
            observed = view["opened"][index]
            if not (
                (set(observed) == {"error"} and isinstance(observed["error"], str) and observed["error"])
                or (set(observed) == {"title", "text"} and all(type(v) is str for v in observed.values()))
            ):
                raise ValueError("Malformed passage witness")
            if observed != value:
                failures.append((phase, int(index)))
    return dict(page_claims=len(claims), display_failures=failures)
