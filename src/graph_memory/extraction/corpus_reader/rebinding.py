"""Move reviewed proofs between trusted publications of identical saved inputs."""

from dataclasses import replace

from .relations import ENTITY, Proof


def _receipts(endpoints, world):
    claims = {}
    documents = {}
    objects = set()
    for e in endpoints:
        o = e.occurrence
        k = o.key
        if (
            o.world != world
            or not o.fingerprint
            or not e.evidence
            or not all(e.evidence)
            or len(set(e.evidence)) != len(e.evidence)
            or not e.claim
            or not e.role_object
            or e.role_object in objects
        ):
            raise ValueError("Invalid replacement endpoint")
        objects.add(e.role_object)
        proof = Proof(e.claim, o.fingerprint, tuple(sorted(e.evidence)))
        key = (k.document, k.local_id)
        if documents.setdefault(e.claim, key) != key:
            raise ValueError("Ambiguous claim receipt")
        fields = (o.campaign, e.text, proof, {})
        campaign, text, prior, roles = claims.setdefault(key, fields)
        if (campaign, text, prior) != fields[:3] or k in roles:
            raise ValueError("Inconsistent claim receipt")
        roles[k] = o.surface
    if objects.intersection(documents):
        raise ValueError("Overlapping native objects")
    return claims


def rebind_reviews(world, previous, replacement, reviews):
    """Require whole publication parity, including roles without decisions.

    The caller authorizes both sets of publication receipts. A role fingerprint
    binds the record and cited ranges to the pinned source revisions. Native
    object IDs and evidence references may change. Saved document IDs may not.
    """
    old = _receipts(previous, world)
    new = _receipts(replacement, world)
    if old.keys() != new.keys():
        raise ValueError("Changed claim set")
    proofs = {}
    for key, (scope, text, p, roles) in old.items():
        campaign, other, q, fields = new[key]
        if (scope, text, p.fingerprint, len(p.evidence), roles) != (
            campaign,
            other,
            q.fingerprint,
            len(q.evidence),
            fields,
        ):
            raise ValueError("Changed publication support")
        proofs[scope, p] = q

    def move(scope, proof):
        try:
            return proofs[scope, proof]
        except KeyError as exc:
            raise ValueError("Stale review witness") from exc

    result = []
    for r in reviews:
        if r.world != world or (
            r.relation not in ENTITY and r.source != r.witness.claim
        ):
            raise ValueError("Foreign or misdirected review")
        witness = move(r.campaign, r.witness)
        result.append(
            replace(
                r,
                witness=witness,
                source=r.source if r.relation in ENTITY else witness.claim,
                external=tuple(move(r.campaign, p) for p in r.external),
            )
        )
    return tuple(result)
