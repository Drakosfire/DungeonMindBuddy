"""Draft-aware output: authored discussion references never become source citations."""
from __future__ import annotations

from pydantic import Field, TypeAdapter, model_validator
from typing import Literal

from .build_draft_context import (
    _Frozen, DraftReferenceClaimV1, context_record, validate_writer_reference, resolve_body_aliases, validate_draft_references,
)
from .source_writer_output import (
    PassageFact, SavedFact, Suggestion, RequestedDetailGap, strict_json, gap_messages,
)

from .build_related_pages import RelatedPageDraftClaim, validate_packet as validate_related_packet, validate_claims as validate_related_claims

from .collaboration import (Collaboration, ConnectedCollaboration, ProposedConnectedPage, saved_excerpt, POLICY as COLLABORATION_POLICY, CONNECTED_POLICY)

from .relationship_review import RelationshipCollaboration, ProposedRelationship, KEY as RELATIONSHIP_KEY, POLICY as RELATIONSHIP_POLICY, validate_quote

FORMAT = "build_working_draft_answer_v1"
STATUSES = ("authored_grounded", "authored_grounded_partial", "source_grounded",
    "source_grounded_partial", "creative_proposal", "insufficient_evidence")


class DraftDiscussionV1(_Frozen):
    kind: Literal["discussion"]
    text: str = Field(min_length=1)


class DraftWriterAnswerV1(_Frozen):
    answer_context_status: Literal["authored_grounded", "authored_grounded_partial", "source_grounded",
        "source_grounded_partial", "creative_proposal", "insufficient_evidence"]
    answer_segments: list[DraftReferenceClaimV1 | RelatedPageDraftClaim | PassageFact | SavedFact | Suggestion | DraftDiscussionV1] = Field(min_length=1)
    limitations: list[Literal["missing_requested_details", "partial_retrieval", "unresolved_conflict"]]
    requested_detail_gaps: list[RequestedDetailGap]

    @model_validator(mode="after")
    def exact_status(self):
        if len(set(self.limitations)) != len(self.limitations):
            raise ValueError("Duplicate draft-answer limitation")
        if any(not segment.text.strip() for segment in self.answer_segments):
            raise ValueError("Blank draft-answer segment")
        has_draft = any(isinstance(s, (DraftReferenceClaimV1,RelatedPageDraftClaim)) for s in self.answer_segments)
        has_source = any(isinstance(s, (PassageFact, SavedFact)) for s in self.answer_segments)
        has_suggestion = any(isinstance(s, Suggestion) for s in self.answer_segments)
        base = "authored_grounded" if has_draft else "source_grounded" if has_source else "creative_proposal" if has_suggestion else "insufficient_evidence"
        if base == "insufficient_evidence" and not self.limitations:
            raise ValueError("An evidence gap requires its explicit qualification")
        expected = base + "_partial" if self.limitations and base in {"authored_grounded","source_grounded"} else base
        if self.answer_context_status != expected:
            raise ValueError("Draft answer status must follow its authored/source segments and limitations")
        if self.requested_detail_gaps and "missing_requested_details" not in self.limitations:
            raise ValueError("Draft answer gaps require missing-details qualification")
        return self


class CollaborationWriterAnswer(DraftWriterAnswerV1):
    collaboration: Collaboration | None


class ConnectedPageWriterAnswer(DraftWriterAnswerV1):
    collaboration: ConnectedCollaboration | None


class RelationshipWriterAnswer(DraftWriterAnswerV1):
    collaboration: RelationshipCollaboration | None


from .collaboration import CollaborationV2, ConnectedCollaborationV2
from .relationship_review import RelationshipCollaborationV2

class CollaborationWriterAnswerV2(DraftWriterAnswerV1):
    collaboration: CollaborationV2 | None

class ConnectedPageWriterAnswerV2(DraftWriterAnswerV1):
    collaboration: ConnectedCollaborationV2 | None

class RelationshipWriterAnswerV2(DraftWriterAnswerV1):
    collaboration: RelationshipCollaborationV2 | None


from .collaboration import CollaborationV3, ConnectedCollaborationV3
from .relationship_review import RelationshipCollaborationV3

class CollaborationWriterAnswerV3(DraftWriterAnswerV1):
    collaboration: CollaborationV3 | None

class ConnectedPageWriterAnswerV3(DraftWriterAnswerV1):
    collaboration: ConnectedCollaborationV3 | None

class RelationshipWriterAnswerV3(DraftWriterAnswerV1):
    collaboration: RelationshipCollaborationV3 | None


def answer_model(packet):
    from .plan_objective import KEY, selection_packet
    if selection_packet(packet):
        return RelationshipWriterAnswerV3 if packet.get(RELATIONSHIP_KEY)==RELATIONSHIP_POLICY else ConnectedPageWriterAnswerV3 if packet.get("connected_page_review_policy")==CONNECTED_POLICY else CollaborationWriterAnswerV3
    modern = KEY in packet
    return ((RelationshipWriterAnswerV2 if modern else RelationshipWriterAnswer) if packet.get(RELATIONSHIP_KEY)==RELATIONSHIP_POLICY
        else (ConnectedPageWriterAnswerV2 if modern else ConnectedPageWriterAnswer) if packet.get("connected_page_review_policy")==CONNECTED_POLICY
        else (CollaborationWriterAnswerV2 if modern else CollaborationWriterAnswer) if packet.get("collaboration_output_policy")==COLLABORATION_POLICY
        else DraftWriterAnswerV1)


def output_schema(packet, *, connected_origins=None):
    from .source_writer_output import finite_output_schema
    from uuid import UUID
    lane = packet.get("working_draft_context")
    if not isinstance(lane, dict):
        raise ValueError("Draft output requires its captured working context")
    record_id = str(UUID(lane["record_id"]))
    source_packet = {key: value for key, value in resolve_body_aliases(packet).items() if key != "working_draft_context"}
    source_schema = finite_output_schema(source_packet, requested_detail_gaps=True)
    schema = answer_model(packet).model_json_schema()
    # The draft wrapper adds authored statuses, but cannot broaden the source
    # status domain already derived from the exact retrieval disposition.
    source_statuses = source_schema["properties"]["answer_context_status"]["enum"]
    if "source_grounded" not in source_statuses:
        schema["properties"]["answer_context_status"]["enum"].remove("source_grounded")
    schema["$defs"]["DraftReferenceClaimV1"]["properties"]["draft_record_id"] = {
        "type": "string", "enum": [record_id]}
    for name, field in (("PassageFact", "passage_handles"), ("SavedFact", "section_read_ids")):
        if name in source_schema["$defs"]:
            schema["$defs"][name]["properties"][field] = source_schema["$defs"][name]["properties"][field]
        else:
            del schema["$defs"][name]
    related = packet.get("related_authored_pages",{}).get("pages",[])
    if related:
        schema["$defs"]["RelatedPageDraftClaim"]["properties"]["read_id"]={"type":"string","enum":[r["read_id"] for r in related]}
    else:
        del schema["$defs"]["RelatedPageDraftClaim"]
    schema["properties"]["answer_segments"]["items"]["anyOf"] = [
        item for item in schema["properties"]["answer_segments"]["items"]["anyOf"]
        if item["$ref"].split("/")[-1] in schema["$defs"]]
    if "ProposedConnectedPage" in schema["$defs"]:
        schema["$defs"]["ProposedConnectedPage"]["properties"]["person_label"]={"type":["string","null"]}
        from .connected_page_origins import packet_rows as connected_origin_rows
        origins = connected_origin_rows(packet) if connected_origins is None else connected_origins
        if origins:
            schema["$defs"]["ProposedConnectedPage"]["properties"]["read_id"]={"type":"string","enum":[r["read_id"] for r in origins]}
        else:
            del schema["$defs"]["ProposedConnectedPage"]
            schema["properties"]["collaboration"]["anyOf"]=[item for item in schema["properties"]["collaboration"]["anyOf"] if item.get("$ref","").split("/")[-1]!="ProposedConnectedPage"]
    if "ProposedRelationship" in schema["$defs"]:
        from .build_primary_context import packet_rows
        rows = packet_rows(packet)
        if rows:
            schema["$defs"]["ProposedRelationship"]["properties"]["read_id"] = {"type":"string", "enum":[r["read_id"] for r in rows]}
        else:
            del schema["$defs"]["ProposedRelationship"]
            schema["properties"]["collaboration"]["anyOf"] = [r for r in schema["properties"]["collaboration"]["anyOf"] if r.get("$ref", "").split("/")[-1] != "ProposedRelationship"]
    from .source_quote_binding import augment
    return augment(schema, packet)


def source_claim_limitations(packet):
    """Existing source-claim obligations, shared by instructions and validation."""
    disposition = packet.get("retrieval_disposition", {})
    required = set()
    if disposition.get("coverage_status") != "catalog_exhausted" or disposition.get("status") == "insufficient_evidence":
        required.add("partial_retrieval")
    if disposition.get("status") == "unresolved_conflict":
        required.add("unresolved_conflict")
    return required


def normalize(raw, packet):
    from .source_quote_binding import validate_and_project
    body = validate_and_project(strict_json(raw), packet)
    # Status is a host-derived description, not a second model judgment. Keep
    # typed segments/limitations and all later provenance checks authoritative.
    if isinstance(body, dict) and body.get("answer_context_status") in STATUSES and isinstance(body.get("answer_segments"), list) and isinstance(body.get("limitations"), list):
        segment_type = DraftReferenceClaimV1 | RelatedPageDraftClaim | PassageFact | SavedFact | Suggestion | DraftDiscussionV1
        segments = TypeAdapter(list[segment_type]).validate_python(body["answer_segments"])
        base = ("authored_grounded" if any(isinstance(s, (DraftReferenceClaimV1,RelatedPageDraftClaim)) for s in segments)
            else "source_grounded" if any(isinstance(s, (PassageFact, SavedFact)) for s in segments)
            else "creative_proposal" if any(isinstance(s, Suggestion) for s in segments)
            else "insufficient_evidence")
        body = {**body, "answer_context_status": base + "_partial" if body["limitations"] and base in {"authored_grounded", "source_grounded"} else base}
    typed = packet.get("collaboration_output_policy") == COLLABORATION_POLICY
    answer = answer_model(packet).model_validate(body)
    if isinstance(getattr(answer,"collaboration",None),ProposedConnectedPage):
        saved_excerpt(answer.collaboration,packet.get("related_authored_pages",{}).get("pages",[]))
    if isinstance(getattr(answer,"collaboration",None), ProposedRelationship):
        from .build_primary_context import packet_rows
        validate_quote(answer.collaboration, packet_rows(packet))
    lane = packet["working_draft_context"]
    related_ids={r["read_id"] for r in packet.get("related_authored_pages",{}).get("pages",[])}
    if any(isinstance(s,RelatedPageDraftClaim) and str(s.read_id) not in related_ids for s in answer.answer_segments):
        raise ValueError("Related page claim selects an unread page")
    sources = [s for s in answer.answer_segments if isinstance(s, (PassageFact, SavedFact))]
    validate_draft_references(answer.answer_segments,lane["record_id"])
    if sources:
        required = source_claim_limitations(packet)
        if not required.issubset(answer.limitations):
            raise ValueError("Draft answer omitted the related-source retrieval qualification")
    segments = [({"kind": "connective", "text": "Suggestion: " + s.text}
        if isinstance(s, Suggestion) else {"kind":"connective","text":s.text}
        if isinstance(s,DraftDiscussionV1) else s.model_dump(mode="json", by_alias=True)) for s in answer.answer_segments]
    # Missing World details qualify only those exact requested phrases, not the available draft.
    segments.extend(gap_messages(answer, packet))
    if "unresolved_conflict" in answer.limitations:
        segments.append({"kind": "connective", "text": "The related sources leave a conflict unresolved."})
    return {"answer_context_status": answer.answer_context_status, "answer_segments": segments,
        **({"collaboration": answer.collaboration.model_dump(mode="json") if answer.collaboration else None} if typed else {})}


def validate_completion(completion, receipt, execution, attempt_id):
    from . import types as t
    captured = context_record(execution)
    validate_related_claims(completion,execution)
    from .build_related_pages import POLICY as RELATED_POLICY
    selected = completion.schema_ == "dmb_build_relationship_review_completion_v3"
    if completion.schema_ in {"dmb_build_relationship_review_completion_v1","dmb_build_relationship_review_completion_v2"} or selected and isinstance(completion.collaboration, ProposedRelationship):
        if getattr(execution.policy, RELATIONSHIP_KEY, None) != RELATIONSHIP_POLICY:
            raise ValueError("Relationship review lacks its frozen capability")
        if isinstance(completion.collaboration, ProposedRelationship):
            from .build_primary_context import records
            validate_quote(completion.collaboration, [e.model_dump(mode="json") for e in records(execution, receipt.source_basis)])
    if completion.schema_ in {"dmb_build_connected_page_review_completion_v1", "dmb_build_relationship_review_completion_v1", "dmb_build_relationship_review_completion_v2"} or selected and isinstance(completion.collaboration, ProposedConnectedPage):
        if getattr(execution.policy,"connected_page_review_policy",None)!=CONNECTED_POLICY:
            raise ValueError("Connected page review lacks its frozen capability")
        if isinstance(completion.collaboration,ProposedConnectedPage):
            from .build_related_pages import records
            saved_excerpt(completion.collaboration,[e.model_dump(mode="json") for e in records(execution)])
    if (selected or completion.schema_ in {"dmb_build_collaboration_completion_v1", "dmb_build_connected_page_review_completion_v1", "dmb_build_relationship_review_completion_v1", "dmb_build_relationship_review_completion_v2"}) and getattr(execution.policy,"collaboration_output_policy",None)!=COLLABORATION_POLICY:
        raise ValueError("Collaboration completion lacks its frozen output capability")
    if (selected or completion.schema_ in {"dmb_build_related_page_completion_v1", "dmb_build_collaboration_completion_v1", "dmb_build_connected_page_review_completion_v1", "dmb_build_relationship_review_completion_v1", "dmb_build_relationship_review_completion_v2"}) and getattr(execution.policy,"related_page_context_policy",None)!=RELATED_POLICY:
        raise ValueError("Related completion lacks its frozen authoring capability")
    included = [e for e in execution.events if isinstance(e, t.BuildDraftProviderInclusionV1)
        and e.provider_attempt_id == attempt_id and e.draft_event_id == captured.event_id]
    attempts = [e for e in execution.events if isinstance(e,t.ProviderAttemptAuthorizedEventV1)
        and e.provider_attempt_id == attempt_id]
    if (len(included) != 1 or len(attempts) != 1 or included[0].envelope_sha256 != attempts[0].envelope_sha256
        or captured.record.snapshot.saved_basis() != receipt.source_basis.model_dump(mode="json", by_alias=True)):
        raise ValueError("Draft completion lacks its exact producing input")
    validate_draft_references(completion.answer_segments,captured.record.record_id)


def validate_packet(packet, turn, auth):
    captured = context_record(turn.graph_context_execution)
    if packet.get(RELATIONSHIP_KEY) != getattr(turn.graph_context_execution.policy, RELATIONSHIP_KEY, None):
        raise ValueError("Relationship review differs from its frozen policy")
    if packet.get("collaboration_output_policy") != getattr(turn.graph_context_execution.policy,"collaboration_output_policy",None):
        raise ValueError("Writer collaboration capability differs from its frozen policy")
    if packet.get("connected_page_review_policy") != getattr(turn.graph_context_execution.policy,"connected_page_review_policy",None):
        raise ValueError("Connected page review policy differs from the captured writer")
    from .source_quote_binding import KEY, enabled
    if packet.get(KEY) != getattr(turn.graph_context_execution.policy, KEY, None):
        raise ValueError("Source quote capability differs from its frozen writer policy")
    enabled(packet)
    validate_writer_reference(packet.get("working_draft_context"), captured.record, turn)
    validate_related_packet(packet,turn.graph_context_execution)
    included = [e for e in turn.graph_context_execution.events
        if getattr(e,"kind",None) == "build_draft_provider_inclusion_v1"
        and e.provider_attempt_id == auth.provider_attempt_id]
    if len(included) != 1 or included[0].envelope_sha256 != auth.envelope_sha256:
        raise ValueError("Writer working draft was not included in its producing envelope")


def normalize_native_segment(row, *, draft_record, saved_sections, related_pages, source_basis, index,
                             projected_pages=False, passage=None):
    """Build work output through actual saved/draft owners, without a legacy packet."""
    from .source_writer_output import project_saved_claim
    from .source_quote_binding import validate_selected_quotes, CURRENT_POLICY
    kind=row.get('kind')
    if kind=='discussion':
        return DraftDiscussionV1.model_validate(row),None
    if kind=='draft_reference_claim':
        segment=DraftReferenceClaimV1.model_validate(row)
        validate_draft_references([segment],None if draft_record is None else draft_record.record_id)
        return segment,None
    if kind=='related_page_claim':
        from .build_related_pages import project_claim
        segment=dict(row)
        quotes=segment.pop('supporting_quotes',None)
        material = {str(read.read_id):read.markdown for read in related_pages}
        selected = segment.get("read_id")
        locate = None
        from .native_execution import FocusedRecapRead
        focused = next((read for read in related_pages if isinstance(read, FocusedRecapRead)
                        and str(read.read_id) == selected), None)
        if focused is not None:
            material[selected], locate = focused.visible_excerpt()[1], focused.locate
            if passage is not None:
                span = focused.offered_spans().get((passage.start, passage.end))
                def locate(quote):
                    return span if quote == passage.text else None
        elif projected_pages and selected in material:
            from .model_markdown import retained_quote_locator
            material[selected], locate = retained_quote_locator(material[selected])
            if passage is not None:
                original_locator = locate
                def locate(quote):
                    return original_locator(quote, passage=passage)
            elif isinstance(quotes, list):
                from .source_quote_binding import projected_page_quote
                quotes = [projected_page_quote(material[selected], quote) for quote in quotes]
        validate_selected_quotes([selected], quotes, material, policy=CURRENT_POLICY, multiple=True)
        if focused is not None and any(locate(quote) is None for quote in quotes):
            raise ValueError("Focused recap quote must match visible saved bytes")
        return project_claim(segment, related_pages, passage_quotes=quotes, locate=locate), None
    if kind=='saved_source_claim':
        segment=dict(row)
        quotes=segment.pop('supporting_quotes',None)
        sections={str(read.read_id):read for read in saved_sections}
        validate_selected_quotes(segment.get('section_read_ids'),quotes,
            {key:read.text for key,read in sections.items()},policy=CURRENT_POLICY)
        return project_saved_claim(segment,sections,source_basis.content_sha256,index=index)
    raise ValueError('Unknown native Build work segment')


def native_variants(frame, prose, *, local=False):
    """Finite Build work choices from the one physically included work frame."""
    from .plan_writer_output_schema import _object, _literal, _array, _enum
    from uuid import UUID
    from .native_build_work_view import selection_aliases
    aliases=selection_aliases(frame) if local else None
    def select(value):
        identity=str(UUID(value))
        return aliases[identity] if aliases is not None else identity
    variants=[_object({'kind':_literal('discussion'),'text':prose})]
    from .native_build_work_view import statblock_pdf_excerpts
    pdf_sources = [excerpt['source'] for _, excerpt in statblock_pdf_excerpts(frame)] if local else []
    from .evidence_selection import indexed_build
    selected = local and indexed_build(frame)
    if pdf_sources and selected:
        variants.append(_object({"kind": _literal("statblock_pdf_claim"), "source": _enum(pdf_sources)}))
    elif pdf_sources:
        variants.append(_object({'kind':_literal('statblock_pdf_claim'),
            'source':_enum(pdf_sources),'quote':prose}))
    lane=frame.get('working_draft_context')
    if lane is not None:
        record_id=select(lane['record_id'])
        variants.append(_object({'kind':_literal('draft_reference_claim'),'text':prose,
            'draft_record_id':_enum([record_id])}))
    rows=frame['artifact_under_edit']['sections']
    if rows and selected:
        variants.append(_object({"kind": _literal("saved_source_claim"), "text": prose,
            "section_read_ids": _array(_enum(select(row["read_id"]) for row in rows), nonempty=True)}))
    elif rows:
        variants.append(_object({'kind':_literal('saved_source_claim'),'text':prose,
            'section_read_ids':_array(_enum(select(row['read_id']) for row in rows),nonempty=True),
            'supporting_quotes':_array(prose,nonempty=True)}))
    related=frame.get('related_authored_pages',{}).get('pages',[])
    if related and selected:
        ids = [k for page in frame["build_work"]["related_pages"] for k in page["passages"]]
        if ids:
            variants.append(_object({"kind": _literal("related_page_claim"), "text": prose,
                                     "passage_id": _enum(ids)}))
    elif related:
        variants.append(_object({'kind':_literal('related_page_claim'),'text':prose,
            'read_id':_enum(select(row['read_id']) for row in related),
            'supporting_quotes':_array(prose,nonempty=True)}))
    return variants
