"""Plan a repair of one authorized topology-v2 publication after source withdrawal."""

from dataclasses import dataclass, replace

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
    a = before.active
    if a != after.active:
        raise ValueError("Repair requires the same active source")
    prior = _index(before, limit)
    fresh = _index(after, limit)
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
            if all(pin(before.passages[k].source) in available for k in old.earlier):
                raise ValueError("Expected a historical withdrawal")
            continue
        if fresh.get(i) != old or any(
            before.passages[k] != after.passages[k] for k in old.current + old.earlier
        ):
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
