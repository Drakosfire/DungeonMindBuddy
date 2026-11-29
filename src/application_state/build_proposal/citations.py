"""Resolve proposal citations against the producing writer's admitted saved reads."""
from hashlib import sha256
import json

from pydantic import Field

from application_state.build_proposal.types import (
    BuildProposalCitation, BuildRecapProposalCitation, StrictModel,
)


class ProposalCitationSelection(StrictModel):
    source: str
    quote: str = Field(min_length=1, max_length=4000)
    supports: str = Field(min_length=1, max_length=12000)


RECAP_PROPOSAL_FORMAT = "build_document_proposal_recaps_v1"


def recap_excerpt_rows(packet):
    return [row for row in packet.get("native_evidence", {}).get("native_body_evidence", {}).get("excerpts", ())
            if row["extent_kind"] == "section" and "prior_claim" not in row]


def offer_citations(schema, packet, *, enabled=True, include_recaps=True):
    pages = packet.get("surface_work", {}).get("build_work", {}).get("related_pages", ())
    excerpts = recap_excerpt_rows(packet) if include_recaps else []
    schema["properties"].pop("citations", None)
    schema["properties"].pop("recap_citations", None)

    for key in ("BuildProposalCitation", "BuildRecapProposalCitation", "PageReference"):
        schema.get("$defs", {}).pop(key, None)
    if not schema.get("$defs"):
        schema.pop("$defs", None)
    if not enabled or not (pages or excerpts):
        return False
    row = ProposalCitationSelection.model_json_schema()
    row["properties"]["source"]["enum"] = [page["selection"] for page in pages] + [row["excerpt_handle"] for row in excerpts]
    schema["properties"]["citations"] = {"type": "array", "items": row, "maxItems": 16}
    schema["required"].append("citations")
    return True


def normalize_cited_proposal(raw, normalize, *, load_turn, authorization):
    from application_state.agent_conversation.source_writer_output import strict_json

    value = strict_json(raw)
    if "recap_citations" in value:
        raise ValueError("Build recap citations are derived by the proposal owner")
    if "citations" not in value:
        return normalize(raw)
    selections = value.pop("citations")
    if not isinstance(selections, list) or len(selections) > 16:
        raise ValueError("Invalid Build proposal citations")
    result = normalize(json.dumps(value, ensure_ascii=False))
    if not selections:
        return result
    turn = load_turn()
    if turn is None or authorization is None:
        raise ValueError("Build proposal citations require a bound writer")
    from application_state.agent_conversation.native_execution import NATIVE_WRITER_TYPES
    from application_state.agent_conversation.build_primary_context import native_work_frame
    from application_state.agent_conversation.native_build_work_view import semantic_frame, selection_aliases
    from application_state.agent_conversation.build_related_pages import records

    execution = turn.graph_context_execution
    writer, = [event for event in execution.events if type(event) in NATIVE_WRITER_TYPES
        and event.provider_attempt_id == authorization.provider_attempt_id
        and event.envelope_sha256 == authorization.payload_sha256]
    responses = [event for event in execution.events if event.kind == "provider_outcome"
        and event.provider_attempt_id == writer.provider_attempt_id and event.outcome == "response_received"]
    if len(responses) != 1 or responses[0].response_sha256 != sha256(raw.encode()).hexdigest():
        raise ValueError("Build proposal citations differ from the acknowledged writer output")
    prefix = execution.model_copy(update={"events": execution.events[:writer.sequence]})
    frame = native_work_frame(prefix, turn.graph_context_receipt.work_context.source_basis)
    aliases = selection_aliases(frame)
    wire = semantic_frame(frame, prefix)["build_work"]
    offered = {page["selection"]: page["markdown"] for page in wire.get("related_pages", ())}
    sources = {aliases[str(read.read_id)]: read for read in records(prefix)
               if str(read.read_id) in aliases}
    from application_state.agent_conversation.native_writer import model_input_frame, read_evidence_records

    frame = model_input_frame(turn.graph_context_receipt, prefix)
    excerpts = {row["excerpt_handle"]: row for row in recap_excerpt_rows({
        "native_evidence": frame,
    })}
    citations, recap_citations = [], []
    for row in selections:
        selection = ProposalCitationSelection.model_validate(row)
        if selection.source in excerpts:
            excerpt = excerpts[selection.source]
            if (not selection.quote.strip() or selection.quote not in excerpt["text"]
                    or not selection.supports.strip() or selection.supports not in result.replacement_markdown):
                raise ValueError("Build recap citation differs from its offered passage or replacement")
            support, = [item for item in read_evidence_records(prefix, frame)["body_excerpts"]
                        if item.handle == selection.source]
            section, passage = support.passage()
            if selection.quote not in passage:
                raise ValueError("Build recap quote must occur in the original source")
            recap = BuildRecapProposalCitation(excerpt_handle=selection.source,
                read_event_id=support.read.event_id, section_id=section.section_id,
                excerpt_sha256=sha256(passage.encode()).hexdigest(),
                quote=selection.quote, supports=selection.supports)
            if recap in recap_citations:
                raise ValueError("Duplicate Build recap citation")
            recap_citations.append(recap)
            continue
        read = sources.get(selection.source)
        if (read is None or selection.source not in offered or not selection.quote.strip()
                or selection.quote not in offered[selection.source] or selection.quote not in read.markdown
                or not selection.supports.strip() or selection.supports not in result.replacement_markdown):
            raise ValueError("Build proposal citation does not match its offered passage and replacement")
        citation = BuildProposalCitation(read_id=read.read_id, page=read.page,
            quote=selection.quote, supports=selection.supports)
        if citation in citations:
            raise ValueError("Duplicate Build proposal citation")
        citations.append(citation)
    return type(result).model_validate(result.model_dump(mode="python") | {"citations": citations, "recap_citations": recap_citations})

def reopen_proposal_recap(turn, index, *, proposal_service=None):
    """Derive the citation from the proposal bound to the completed turn."""
    from application_state.agent_conversation.build_authoring import proposal_result_digest
    from application_state.agent_conversation.native_corpus import body_citation
    from application_state.agent_conversation.native_execution import NATIVE_WRITER_TYPES
    from application_state.agent_conversation.native_writer import model_input_frame, read_evidence_records
    from application_state.build_proposal.service import BuildProposalService

    completion = turn.completion
    record = (proposal_service or BuildProposalService()).get(turn.world_id, completion.action_id)
    if proposal_result_digest(record) != completion.proposal_result_sha256:
        raise ValueError("Build recap citation lacks its exact proposal")
    if index >= len(record.proposal.recap_citations):
        return None
    selected = record.proposal.recap_citations[index]
    execution = turn.graph_context_execution
    writer, = [event for event in execution.events if type(event) in NATIVE_WRITER_TYPES
        and event.provider_attempt_id == completion.provider_attempt_id
        and event.envelope_sha256 == completion.envelope_sha256]
    prefix = execution.model_copy(update={"events": execution.events[:writer.sequence]})
    frame = model_input_frame(turn.graph_context_receipt, prefix)
    offered = {row["excerpt_handle"]: row for row in recap_excerpt_rows({"native_evidence": frame})}
    row = offered.get(selected.excerpt_handle)
    if row is None or selected.quote not in row["text"]:
        raise ValueError("Build recap citation differs from its producing request")
    support, = [item for item in read_evidence_records(prefix, frame)["body_excerpts"]
                if item.handle == selected.excerpt_handle]
    citation = body_citation(support, index=index, text=selected.supports,
        producer=writer.provider_attempt_id, envelope_sha256=writer.envelope_sha256)
    if (citation.read_event_id, citation.section_id, citation.excerpt_sha256) != (
            selected.read_event_id, selected.section_id, selected.excerpt_sha256):
        raise ValueError("Build recap citation differs from its immutable extent")
    return citation
