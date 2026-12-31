"""Compile one immutable, admitted document into a WorldKeeper change.

Each role is a scoped occurrence. Never use label equality as proof of identity.
The callers own revision fencing and register source spans before compilation.
"""

from dataclasses import dataclass, replace
from hashlib import sha256
import json
from typing import Mapping

from worldkeeper.application import contracts as wk
from graph_memory.extraction.corpus_reader.admission import Finding
from .corpus_claims import CONTEXT, claim_intent


@dataclass(frozen=True)
class BoundClaim:
    finding: Finding
    evidence: Mapping[str, str]


def _key(*parts):
    return sha256(json.dumps(parts, separators=(",", ":")).encode()).hexdigest()


def _qualified(metadata, **data):
    payload = {"schema": "dmb_corpus_topology_v1", **data}
    return replace(
        metadata, domain_metadata=(wk.DomainMetadata.from_json(CONTEXT, payload),)
    )


def _roles(record):
    if "entities" in record:
        for index, label in enumerate(record["entities"]):
            yield "about", index, label
    else:
        for role in ("actor", "target", "reporter", "audience"):
            yield role, 0, record[role]


def _compile(
    space: str,
    producer: str,
    claims: tuple[BoundClaim, ...],
    *,
    document: str,
    revision: str,
    campaign: str | None,
    session: int | None,
    audience_schema: bool,
    external: frozenset[str],
    endpoints: Mapping[str, str] | None,
    target_support: Mapping[str, tuple[str, ...]] | None,
) -> wk.WorldChangeIntent:
    """The batch planner supplies the complete set of external targets."""
    if not claims or not document.strip() or not revision.strip():
        raise ValueError("Expected a nonempty pinned document")
    root = _key(space, campaign, document, revision)
    ids = {c.finding.local_id: _key(root, c.finding.local_id) for c in claims}
    if len(ids) != len(claims):
        raise ValueError("Duplicate claim locator")

    def proposal(meta, other):
        if target_support is not None:
            refs = set(meta.evidence_ref_ids).union(target_support[other])
            meta = replace(meta, evidence_ref_ids=tuple(sorted(refs)))
        return _qualified(meta, kind="proposal")

    objects, links = [], []
    for bound in sorted(claims, key=lambda c: c.finding.local_id):
        f = bound.finding
        key = ids[f.local_id]
        (obj,) = claim_intent(
            space,
            producer,
            f,
            evidence=dict(bound.evidence),
            campaign=campaign,
            session=session,
            audience_schema=audience_schema,
        ).operations
        if endpoints is not None:
            for other in f.related:
                if other in external:
                    links.append(
                        wk.CreateRelationship(
                            _key(key, "proposal", other),
                            wk.DurableObjectRef(endpoints[key]),
                            "dnd5e:associated_with",
                            wk.DurableObjectRef(endpoints[_key(root, other)]),
                            proposal(obj.facts[0].metadata, other),
                        )
                    )
            continue
        facts = []
        for fact in obj.facts:
            meta = fact.metadata
            if fact.predicate == "dnd5e:summary":
                data = wk.thaw_json(meta.domain_metadata[0].payload)
                if f.editorial is not None:
                    data["editorial"] = f.editorial
                data.update(
                    document=document,
                    revision=revision,
                    locator=key,
                    record=f.record,
                    evidence_by_alias=dict(bound.evidence),
                )
                meta = replace(
                    meta, domain_metadata=(wk.DomainMetadata.from_json(CONTEXT, data),)
                )
            facts.append(
                replace(fact, client_op_id=_key(key, fact.client_op_id), metadata=meta)
            )
        objects.append(wk.CreateObject(key, tuple(facts)))
        base = obj.facts[0].metadata
        for role, index, label in _roles(f.record):
            if label.strip() in {"", "?"} or (
                role == "about" and label.strip().lower() in {"none", "unknown"}
            ):
                continue
            target = _key(key, role, index)
            meta = _qualified(
                base,
                kind="occurrence",
                locator=target,
                claim=key,
                role=role,
                index=index,
                surface=label,
            )
            name = wk.CreateFact(
                _key(target, "name"),
                "dnd5e:name",
                wk.LiteralFactValue.from_json(label),
                meta,
            )
            objects.append(wk.CreateObject(target, (name,)))
            links.append(
                wk.CreateRelationship(
                    _key(target, "link"),
                    wk.ResultOf(key),
                    "dnd5e:associated_with",
                    wk.ResultOf(target),
                    _qualified(base, kind="role", role=role, index=index),
                )
            )
        for other in f.related:
            if other in external:
                continue
            if other not in ids or other == f.local_id or "proposition" not in f.record:
                raise ValueError("Invalid local proposal")
            links.append(
                wk.CreateRelationship(
                    _key(key, "proposal", other),
                    wk.ResultOf(key),
                    "dnd5e:associated_with",
                    wk.ResultOf(ids[other]),
                    proposal(base, other),
                )
            )
    return wk.WorldChangeIntent(space, producer, tuple(objects + links))


def document_intent(
    space: str,
    producer: str,
    claims: tuple[BoundClaim, ...],
    *,
    document: str,
    revision: str,
    campaign: str | None,
    session: int | None,
    audience_schema: bool,
) -> wk.WorldChangeIntent:
    return _compile(
        space,
        producer,
        claims,
        document=document,
        revision=revision,
        campaign=campaign,
        session=session,
        audience_schema=audience_schema,
        external=frozenset(),
        endpoints=None,
        target_support={c.finding.local_id: tuple(c.evidence.values()) for c in claims},
    )


@dataclass(frozen=True)
class Batch:
    key: str
    findings: tuple[Finding, ...]
    external: frozenset[str]
    proposals_only: bool = False
    targets: tuple[Finding, ...] = ()
    legacy: bool = False

    @property
    def aliases(self):
        return tuple(
            dict.fromkeys(
                alias
                for f in self.findings + self.targets
                for alias in (*f.current, *f.earlier)
            )
        )


def _object_groups(findings, limit):
    """Pin the partition before publishing. Group by evidence, never by names."""
    all_ids = {f.local_id for f in findings}
    if len(all_ids) != len(findings) or limit < 1:
        raise ValueError("Invalid corpus partition")
    groups = []
    seen = set()
    for f in sorted(findings, key=lambda f: f.local_id):
        ids = set(f.related)
        if ids and (
            "proposition" not in f.record
            or not ids <= all_ids
            or f.local_id in ids
            or len(ids) != len(f.related)
        ):
            raise ValueError("Invalid local proposal")
        aliases = set(f.current + f.earlier)
        if not f.current or len(aliases) > limit:
            raise ValueError("Invalid individual support")
        if not groups or len(seen | aliases) > limit:
            seen = set()
            groups.append([])
        seen.update(aliases)
        groups[-1].append(f)
    return groups


def _proposal_batches(key, sources, external, index, limit):
    # A source can span groups. Restrict its links to the exact pairs in
    # each group so a repeated target cannot cause a second write.
    def pack(pairs):
        links = {}
        for x, y in pairs:
            links.setdefault(x, []).append(y)
        targets = frozenset(y for _, y in pairs)
        return Batch(
            "proposals:" + _key("pairs-v2", key, pairs),
            tuple(replace(index[x], related=tuple(ys)) for x, ys in links.items()),
            targets,
            True,
            tuple(index[y] for y in sorted(targets)),
        )

    pairs = []
    seen = set()
    for source in sources:
        for other in sorted(external.intersection(source.related)):
            target = index[other]
            aliases = set(
                source.current + source.earlier + target.current + target.earlier
            )
            if len(aliases) > limit:
                raise ValueError("Proposal support exceeds limit")
            if len(seen | aliases) > limit:
                yield pack(pairs)
                pairs = []
                seen = set()
            pairs.append((source.local_id, other))
            seen.update(aliases)
    if pairs:
        yield pack(pairs)


def plan_batches(
    findings: tuple[Finding, ...], limit: int, *, legacy=False
) -> tuple[Batch, ...]:
    groups = _object_groups(findings, limit)
    index = {f.local_id: f for f in findings}
    creates = []
    pending = []
    for group in groups:
        members = {f.local_id for f in group}
        external = frozenset(t for f in group for t in f.related if t not in members)
        k = _key("corpus-batch-v1", sorted(members), sorted(external))
        creates.append(Batch("objects:" + k, tuple(group), external, legacy=legacy))
        if external:
            sources = tuple(f for f in group if external.intersection(f.related))
            if legacy:
                pending.append(
                    Batch("proposals:" + k, sources, external, True, legacy=True)
                )
                continue
            pending.extend(_proposal_batches(k, sources, external, index, limit))
    return tuple(creates + pending)


def batch_intent(
    space: str,
    producer: str,
    batch: Batch,
    *,
    document: str,
    revision: str,
    campaign: str | None,
    session: int | None,
    audience_schema: bool,
    evidence: Mapping[str, str],
    receipts: tuple[wk.CommittedObjectResult, ...],
):
    if set(evidence) != set(batch.aliases):
        raise ValueError("Incorrect batch support")
    endpoints = None
    if batch.proposals_only:
        root = _key(space, campaign, document, revision)
        required = {_key(root, i) for i in batch.external} | {
            _key(root, f.local_id) for f in batch.findings
        }
        endpoints = {}
        for receipt in receipts:
            if receipt.client_op_id not in required:
                continue
            if (
                receipt.client_op_id in endpoints
                or not receipt.durable_object_id.strip()
            ):
                raise ValueError("Invalid endpoint receipt")
            endpoints[receipt.client_op_id] = receipt.durable_object_id
        if endpoints.keys() != required or len(set(endpoints.values())) != len(
            required
        ):
            raise ValueError("Missing or aliased endpoint receipt")
    claims = tuple(
        BoundClaim(f, {a: evidence[a] for a in f.current + f.earlier})
        for f in batch.findings
    )
    return _compile(
        space,
        producer,
        claims,
        document=document,
        revision=revision,
        campaign=campaign,
        session=session,
        audience_schema=audience_schema,
        external=batch.external,
        endpoints=endpoints,
        target_support=None
        if batch.legacy
        else {
            f.local_id: tuple(evidence[a] for a in f.current + f.earlier)
            for f in batch.findings + batch.targets
        },
    )


@dataclass(frozen=True)
class PublicationHold:
    local_id: str
    reason: str
    target: str | None = None
    link_index: int | None = None


def publication_batches(findings: tuple[Finding, ...], limit: int, *, legacy=False):
    """Keep the raw record intact, isolating failures to their dependent writes."""
    eligible = {
        f.local_id for f in findings if len(set(f.current + f.earlier)) <= limit
    }
    if len({f.local_id for f in findings}) != len(findings):
        raise ValueError("Duplicate local claim ID")
    support = {f.local_id: set(f.current + f.earlier) for f in findings}
    ready = []
    held = []
    for finding in findings:
        source = finding.local_id
        if source not in eligible:
            held.append(PublicationHold(source, "evidence_limit"))
        accepted = []
        allowed = set(finding.related)
        # Positions must refer to the untouched response even after admission holds.
        for i, target in enumerate(finding.record.get("links", ())):
            if target not in allowed:
                continue
            if source not in eligible or target not in eligible:
                reason = "unavailable_endpoint"
            elif not legacy and len(support[source] | support[target]) > limit:
                reason = "proposal_evidence_limit"
            elif target in accepted:
                reason = "duplicate_proposal"
            else:
                accepted.append(target)
                continue
            held.append(PublicationHold(source, reason, target, i))
        if not allowed.issubset(finding.record.get("links", ())):
            raise ValueError("Proposal absent from source")
        if source in eligible:
            ready.append(replace(finding, related=tuple(accepted)))
    return plan_batches(tuple(ready), limit, legacy=legacy), tuple(held)


def role_manifest(change, result):
    """Capture the exact prepared client IDs before a commit can lose its reply."""
    active = result.active
    claims = {}
    roles = []
    for op in change.operations:
        if not isinstance(op, wk.CreateObject):
            continue
        for fact in op.facts:
            if fact.predicate not in ("dnd5e:name", "dnd5e:summary"):
                continue
            if not fact.metadata.domain_metadata:
                continue
            p = wk.thaw_json(fact.metadata.domain_metadata[0].payload)
            if p.get("kind") == "occurrence":
                if p["locator"] != op.client_op_id:
                    raise ValueError("Wrong role locator")
                roles.append(p)
            elif fact.predicate == "dnd5e:summary":
                if p["locator"] != op.client_op_id or p["document"] != active.document:
                    raise ValueError("Wrong claim locator")
                pins = {}
                proof = {}
                for alias in p["evidence_by_alias"]:
                    passage = result.passages[alias]
                    s = passage.source
                    pins[s.document] = [s.revision, s.digest]
                    proof[alias] = [s.document, passage.start, passage.end]
                raw = json.dumps(
                    [p["record"], proof, pins],
                    sort_keys=True,
                    allow_nan=False,
                    separators=(",", ":"),
                )
                claims[op.client_op_id] = dict(
                    local=p["local_id"],
                    text=p["record"].get("text", p["record"].get("proposition", "")),
                    pins=pins,
                    fingerprint=sha256(raw.encode()).hexdigest(),
                    evidence=list(fact.metadata.evidence_ref_ids),
                )
    if any(r["claim"] not in claims for r in roles):
        raise ValueError("Missing claim for role")
    return {
        "document": active.document,
        "campaign": active.campaign,
        "claims": claims,
        "roles": roles,
    }
