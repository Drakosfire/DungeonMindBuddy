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
    """Only same-revision proposal targets may bind to a local ID."""
    if not claims or not document.strip() or not revision.strip():
        raise ValueError("Expected a nonempty pinned document")
    root = _key(space, campaign, document, revision)
    ids = {c.finding.local_id: _key(root, c.finding.local_id) for c in claims}
    if len(ids) != len(claims):
        raise ValueError("Duplicate claim locator")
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
        facts = []
        for fact in obj.facts:
            meta = fact.metadata
            if fact.predicate == "dnd5e:summary":
                data = wk.thaw_json(meta.domain_metadata[0].payload)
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
            if not label.strip() or label == "?":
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
            if other not in ids or other == f.local_id or "proposition" not in f.record:
                raise ValueError("Invalid local proposal")
            links.append(
                wk.CreateRelationship(
                    _key(key, "proposal", other),
                    wk.ResultOf(key),
                    "dnd5e:associated_with",
                    wk.ResultOf(ids[other]),
                    _qualified(base, kind="proposal"),
                )
            )
    return wk.WorldChangeIntent(space, producer, tuple(objects + links))
