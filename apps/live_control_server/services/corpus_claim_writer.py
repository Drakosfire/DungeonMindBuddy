"""Prepare a source-scoped corpus statement for the saved-document publication journal."""

from dataclasses import replace
from hashlib import sha256

from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
from dungeonmind.contracts.vnext.native_source import NativeTextEvidenceSpanRequestV1

from worldkeeper.application import contracts as wk

from graph_memory.extraction.corpus_reader import reader
from ..integrations.worldkeeper.corpus_claims import claim_intent
from ..integrations.worldkeeper.corpus_repair import comparison
from ..integrations.worldkeeper.corpus_topology import (
    Batch,
    batch_intent,
    role_manifest,
)
from . import automatic_record_document as document
from . import corpus_support
from .automatic_record_identity import CandidateReader
from .automatic_markdown_commit import PRODUCER, AutomaticPublicationPinChanged


def _place_observed(change, candidates):
    """Reuse an admitted campaign timeline only for newly created events."""
    events = [
        (op.client_op_id, fact.metadata)
        for op in change.operations
        if isinstance(op, wk.CreateObject)
        for fact in op.facts
        if fact.predicate == "dnd5e:classification"
        and fact.value == wk.TermRefFactValue("dnd5e:event")
        and fact.metadata.claim_mode == "dungeonbuddy.claim:observed_event"
    ]
    if not events:
        return change
    from .native_recap_preparation import TIMELINE_PREDICATE

    timeline = candidates.timeline(None, TIMELINE_PREDICATE)
    if timeline is None:
        return change
    placements = tuple(
        wk.CreateRelationship(
            sha256(("placement:" + key).encode()).hexdigest(),
            wk.ResultOf(key),
            TIMELINE_PREDICATE,
            wk.DurableObjectRef(timeline),
            metadata,
        )
        for key, metadata in events
    )
    return replace(change, operations=change.operations + placements)


def prepare(*args, **kwargs):
    parent, packet, _ = prepare_with_roles(*args, **kwargs)
    return parent, packet


def prepare_with_roles(
    repo,
    fence: corpus_support.SavedPages,
    result: reader.Result,
    local_id: str,
    operation_id: str,
    *,
    batch: Batch | None = None,
    receipts=(),
):
    """The source list starts with the active page and contains only cited history.

    Source.revision is the decimal saved object revision. The work owner pins
    the separate immutable content revision and persists the packet before commit.
    """
    if batch is None:
        (finding,) = [f for f in result.admission.findings if f.local_id == local_id]
        findings = (finding,)
    else:
        if batch.key != local_id or not batch.findings:
            raise ValueError("Wrong corpus batch")
        findings = batch.findings + batch.targets
    active = result.active
    if (
        not fence.pages
        or fence.pages[0].document_id != active.document
        or fence.campaign != active.campaign
    ):
        raise ValueError("Claim belongs to a different source")
    selected = {}
    for finding in findings:
        for alias in dict.fromkeys(finding.current + finding.earlier):
            passage = result.passages[alias]
            source = passage.source
            if (
                (alias in finding.current) != (source == active)
                or (source.world, source.campaign, source.recap)
                != (active.world, active.campaign, active.recap)
                or source != active
                and source.ordinal >= active.ordinal
            ):
                raise ValueError("Invalid historical support")
            selected.setdefault(source.document, {})[alias] = passage
    if len(selected) != len(fence.pages) or selected.keys() != {
        p.document_id for p in fence.pages
    }:
        raise ValueError("Missing or extra saved document")
    groups = []
    aliases = []
    sessions = []
    for page in fence.pages:
        passages = selected[page.document_id]
        source = next(iter(passages.values())).source
        if (source.revision, source.world, source.digest) != (
            str(page.loaded_revision),
            page.world_id,
            page.body_sha256,
        ):
            raise ValueError("Stale reader input")
        verified = reader._lines(source)
        body = source.markdown.encode()
        sessions.append(source.ordinal if source.recap else None)
        group = []
        for alias, passage in passages.items():
            if verified.get(alias) != passage:
                raise ValueError("Changed source coordinates")
            lo, hi = passage.start, passage.end
            group.append(
                NativeTextEvidenceSpanRequestV1(
                    client_ref=f"support:{lo}:{hi}",
                    evidence_role="support",
                    start_byte=lo,
                    end_byte=hi,
                    expected_slice_sha256=sha256(body[lo:hi]).hexdigest(),
                )
            )
            aliases.append(alias)
        groups.append(tuple(group))

    fence = replace(fence, expected_sessions=tuple(sessions))
    context, ordered = corpus_support.register_ordered(repo, fence, groups)
    head = document.current(repo, fence.binding)
    if head is None or (head.revision_id, head.source_epoch) != (
        context["revision_id"],
        context["source_epoch"],
    ):
        raise AutomaticPublicationPinChanged("Graph changed while preparing a claim")
    evidence = dict(
        zip(aliases, (ref for group in ordered for ref in group), strict=True)
    )
    options = dict(
        evidence=evidence,
        campaign=active.campaign,
        session=sessions[0],
        audience_schema=head.graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA,
    )
    if batch is None:
        change = claim_intent(head.space_id, PRODUCER, findings[0], **options)
    else:
        change = batch_intent(
            head.space_id,
            PRODUCER,
            batch,
            document=active.document,
            revision=active.revision,
            receipts=receipts,
            **options,
        )
    if active.recap and active.campaign:
        change = _place_observed(
            change, CandidateReader(repo, fence.binding, active.campaign, head)
        )
    packet = document.prepare(
        repo, fence.binding, context, operation_id, change, frozenset(evidence.values())
    )
    manifest = role_manifest(change, result) if batch else None
    if batch and not batch.legacy and not batch.proposals_only:
        by_id = {f.local_id: f for f in batch.findings}
        for claim in manifest["claims"].values():
            claim["comparison_v1"] = comparison(result, by_id[claim["local"]])
    return context, packet, manifest
