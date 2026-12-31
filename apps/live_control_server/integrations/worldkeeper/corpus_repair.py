"""Plan a repair of one authorized topology-v2 publication after source withdrawal."""

from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json

from worldkeeper.application import contracts as wk

from .corpus_topology import Batch, _key, _proposal_batches, publication_batches


@dataclass(frozen=True)
class Repair:
    retained: tuple[wk.CommittedObjectResult, ...]
    batches: tuple[Batch, ...]


def _index(result, limit):
    if result.admission.holds:
        raise ValueError("Resolve admission holds before repair")
    batches, holds = publication_batches(result.admission.findings, limit)
    if holds:
        raise ValueError("Resolve publication holds before repair")
    index = {}
    for batch in batches:
        if batch.proposals_only:
            continue
        for f in batch.findings:
            for alias in f.current + f.earlier:
                p = result.passages[alias].source
                a = result.active
                if (p.world, p.campaign, p.recap) != (a.world, a.campaign, a.recap):
                    raise ValueError("Foreign repair evidence")
                if alias in f.current:
                    if p != a:
                        raise ValueError("Wrong active evidence")
                elif p.document == a.document or p.ordinal >= a.ordinal:
                    raise ValueError("Wrong historical evidence")
            index[f.local_id] = f
    return index


def repair_batches(before, after, *, space, receipts, retired, limit):
    """Caller supplies complete scoped results, prior claim receipts and verified
    retired durable IDs. Never infer retirement from absence in a new response.
    This is a compiler only. The caller must fence authority and native liveness
    before writing, and use a separate operation namespace for each repair.
    """
    if before.active != after.active:
        raise ValueError("Repair requires the same active source")
    prior = {i: comparison(before, f) for i, f in _index(before, limit).items()}
    return from_comparisons(
        prior, after, space=space, receipts=receipts, retired=retired, limit=limit
    )


def comparison(result, finding):
    """Compare the exact admitted claim without storing obsolete source text."""

    def pin(s):
        return [
            s.world,
            s.campaign,
            s.document,
            s.revision,
            s.digest,
            s.ordinal,
            s.recap,
        ]

    evidence = []
    for alias in finding.current + finding.earlier:
        p = result.passages[alias]
        evidence.append([alias, pin(p.source), p.start, p.end, p.text])
    raw = json.dumps(
        [asdict(finding), evidence],
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    )
    return dict(
        active=pin(result.active),
        digest=sha256(raw.encode()).hexdigest(),
        earlier=[pin(result.passages[k].source)[2:5] for k in finding.earlier],
    )


def from_comparisons(prior, after, *, space, receipts, retired, limit):
    a = after.active
    fresh = _index(after, limit)
    active = [a.world, a.campaign, a.document, a.revision, a.digest, a.ordinal, a.recap]
    if not prior or any(old["active"] != active for old in prior.values()):
        raise ValueError("Repair requires the same active source")
    root = _key(space, a.campaign, a.document, a.revision)
    by_key = {r.client_op_id: r for r in receipts}
    durable = {r.durable_object_id for r in receipts}
    if (
        len(by_key) != len(receipts)
        or len(durable) != len(receipts)
        or not all(d.strip() for d in durable)
        or set(by_key) != {_key(root, i) for i in prior}
        or not retired
        or not set(retired) <= durable
    ):
        raise ValueError("Expected exact prior claim receipts and withdrawals")

    def pin(source):
        return source.document, source.revision, source.digest

    available = {pin(p.source) for p in after.passages.values()}
    kept = {}
    for i, old in prior.items():
        receipt = by_key[_key(root, i)]
        if receipt.durable_object_id in retired:
            if all(tuple(k) in available for k in old["earlier"]):
                raise ValueError("Expected a historical withdrawal")
            continue
        if i not in fresh or comparison(after, fresh[i]) != old:
            raise ValueError("Surviving claim changed, needs supersession")
        kept[i] = receipt

    # Use the ordinary compiler for all new objects and new-to-new edges.
    # Links touching a retained object require durable references at both ends.
    new = fresh.keys() - kept.keys()
    additions = tuple(
        replace(fresh[i], related=tuple(t for t in fresh[i].related if t in new))
        for i in sorted(new)
    )
    creates, holds = publication_batches(additions, limit)
    if holds:
        raise ValueError("Unexpected repair hold")
    jobs = []
    for batch in creates:
        if not batch.proposals_only:
            # Persist complete admitted metadata even when the edge is deferred.
            findings = tuple(fresh[f.local_id] for f in batch.findings)
            deferred = frozenset(t for f in findings for t in f.related if t in kept)
            batch = replace(
                batch, findings=findings, external=batch.external | deferred
            )
        jobs.append(batch)
    for sources, targets in ((new, kept.keys()), (kept.keys(), new)):
        for i in sorted(sources):
            links = frozenset(fresh[i].related) & targets
            if links:
                jobs.extend(
                    _proposal_batches(
                        _key("repair", root, i), (fresh[i],), links, fresh, limit
                    )
                )
    return Repair(tuple(kept[i] for i in sorted(kept)), tuple(jobs))
