"""Public display projection of validated World conversation records."""

from . import types
from .authored_graph_references import reference_input
from .native_plan_assertions import NativeAssertionCitationV1
from .native_plan_graph_need import NativePlanGraphClarificationCompletionV1
from .plan_authoring import turn_parts
from .rules_authority_reads import MixedCompletedTurnV1

_CITATION_FAMILIES = {
    "source_citations": "source_passage",
    "native_source_citations": "native_source_section",
    "native_body_citations": "native_body_excerpt",
    "native_clause_citations": "native_source_clause",
    "native_assertion_citations": "native_assertion_source",
}


def _attachments(turn, meta, base, plan_action_id, draft_count):
    from .library import _reply_object

    context = {"turn_id": str(meta.turn_id)}
    completion = getattr(base, "completion", None)
    if completion is not None:
        yield {
            "kind": "completion",
            "schema": completion.schema_,
            "answer_basis": getattr(completion, "answer_basis", None),
            "answer_context_status": getattr(completion, "answer_context_status", None),
        }
    if isinstance(completion, NativePlanGraphClarificationCompletionV1):
        yield {
            "kind": "clarification",
            "family": "plan_graph_scope",
            "question": completion.answer_segments[0].text,
            **context,
        }
    for index, segment in enumerate(getattr(completion, "answer_segments", ())):
        if isinstance(segment, types.SessionSummaryV1):
            for support in segment.supports:
                yield {
                    "kind": "citation",
                    "family": "session_summary",
                    "segment_index": index,
                    "source": support.model_dump(mode="json", include={
                        "source_name", "object_id", "revision", "entry_kind", "source_ordinal",
                        "entry_identity", "body_sha256", "owner_sha256", "checkpoint_content_sha256",
                    }),
                    **context,
                }
        elif isinstance(segment, types.SurfaceAuthoredQuoteV1) and segment.source_kind == "session":
            yield {
                "kind": "citation",
                "family": "authored_session",
                "segment_index": index,
                "source": segment.model_dump(mode="json", include={"source_name", "object_id", "revision"}),
                **context,
            }
        if getattr(segment, "kind", None) == "session_record_claim":
            yield {"kind": "citation", "family": "session_record", "segment_index": index,
                   "read_id": str(segment.read_event_id), "title": segment.title, **context}
        if isinstance(segment, types.RelatedPageClaim):
            yield {
                "kind": "citation",
                "family": "related_page",
                "segment_index": index,
                "read_id": str(segment.read_id),
                "title": segment.page.title,
                **context,
            }
        if isinstance(segment, types.PlayContextClaimV1):
            yield {
                "kind": "citation",
                "family": "play_source",
                "segment_index": index,
                "source_ids": segment.source_ids,
                **context,
            }
    query = getattr(getattr(base, "graph_context_receipt", None), "native_query", None)
    authority = getattr(query, "authority", None)
    for citation in getattr(completion, "native_assertion_citations", ()):
        if (isinstance(citation, NativeAssertionCitationV1) and authority is not None
                and citation.managed_world_id == authority.managed_world_id
                and citation.native_world_id == authority.native_world_id
                and citation.read_revision_id == authority.revision_id):
            yield {
                "kind": "citation",
                "family": "related_session_recap",
                "segment_index": citation.segment_index,
                "scope": authority.model_dump(mode="json", include={
                    "managed_world_id", "native_world_id", "binding_version", "revision_id",
                    "scope_mode", "campaign_id",
                }),
                "source": citation.model_dump(mode="json", include={
                    "assertion_id", "evidence_ref_id", "source_artifact_id", "source_revision_id",
                    "span_sha256", "body_sha256",
                }),
                **context,
            }
    for field, family in _CITATION_FAMILIES.items():
        for index, citation in enumerate(getattr(completion, field, ())):
            yield {
                "kind": "citation",
                "family": family,
                "citation_index": index,
                "segment_index": citation.segment_index,
                **context,
            }
    for binding in getattr(completion, "saved_source_citations", ()):
        yield {
            "kind": "citation",
            "family": "saved_section",
            "segment_index": binding.segment_index,
            "section_event_ids": [str(event_id) for event_id in binding.section_event_ids],
            **context,
        }
    for citation in getattr(getattr(completion, "citation_map", None), "entries", ()):
        yield {
            "kind": "citation",
            "family": "graph_evidence",
            "claim_id": citation.claim_id,
            "evidence_ref_ids": citation.evidence_ref_ids,
            **context,
        }
    if isinstance(turn, MixedCompletedTurnV1):
        yield {
            "kind": "answer_ranges",
            "ranges": [
                {
                    "domain": item.domain,
                    "text_start": item.text_start,
                    "text_end": item.text_end,
                    "base_segment_index": item.base_segment_index,
                    "support_ids": [str(ref.support_id) for ref in item.support_refs],
                }
                for item in turn.accepted_binding.segment_map
            ],
        }
        for support in turn.accepted_binding.support_table:
            yield {
                "kind": "citation",
                "family": "rules_support",
                "support_id": str(support.support_id),
                "source_label": support.source_label,
                "attempt": turn.accepted_binding.product_attempt,
                "support_sha256": support.support_sha256,
                **context,
            }
    if (play := meta.play_context_receipt) is not None:
        yield {
            "kind": "play_context",
            "value": play.model_dump(mode="json", include={
                "run_id", "run_revision", "runbook_object_id", "runbook_object_revision",
                "runbook_work_revision_id", "runbook_revision_n", "edition_revision",
                "edition_revision_id", "beat_id", "scene_id", "inspected_scene_id",
            }),
        }

    reply_object = _reply_object(turn, meta.world_id, meta.conversation_id)
    if reply_object is not None:
        yield {"kind": "reply_object", "value": reply_object}
        if reply_object.get("object_kind") == "connected_page":
            yield {"kind": "citation", "family": "connected_page_origin", **context}
    from .selected_passage import selected_passage
    if passage := selected_passage(turn):
        yield {"kind": "selected_passage", "value": passage}
    references = reference_input(turn)
    if references is not None:
        yield {"kind": "authored_references", "value": references.model_dump(mode="json", by_alias=True)}
    if draft_count:
        from .conversation_drafts import editable_chat_requested
        if editable_chat_requested(getattr(base, "graph_context_execution", None)):
            yield {"kind": "action", "family": "chat_drafts", "draft_count": draft_count, **context}
        else:
            yield {"kind": "action", "family": "conversation_draft", **context}
    if meta.status == "completed" and meta.provenance.surface_id == "build":
        from .conversation_variant_save import requested_approval

        if requested_approval(turn):
            yield {"kind": "action", "family": "variant_approval", **context}
    if plan_action_id is not None:
        yield {"kind": "action", "family": "plan_authoring", "action_id": str(plan_action_id), **context}
    if isinstance(completion, types.BuildAuthoringCompletionV1):
        yield {"kind": "action", "family": "build_authoring", "action_id": str(completion.action_id), **context}
    if isinstance(completion, types.BuildImagePreparationCompletionV1):
        yield {"kind": "action", "family": "build_image_preparation", "action_id": str(completion.action_id), **context}
    if isinstance(completion, types.BuildGeneratedImageCompletionV1) and completion.placement is not None:
        placement = completion.placement
        yield {
            "kind": "action",
            "family": "build_generated_image",
            "asset_id": str(placement.asset_id),
            "document_id": placement.basis.document_id,
            "registry_revision": placement.basis.registry_revision,
            "pointer_revision": placement.pointer_revision,
            **context,
        }
    if isinstance(completion, types.LoreSaveReviewReference):
        yield {
            "kind": "action",
            "family": "lore_save_review",
            "conversation_id": str(completion.conversation_id),
            "turn_id": str(completion.turn_id),
            "review_sha256": completion.review_sha256,
            "title": completion.title,
        }


def project_saved_turn(
    turn, *, client_turn_id, retry_context, retry_lineage,
    plan_action_id=None, suggestion=None, build_link=None, draft_count=0, delivery_status=None, client_thread_id=None,
    user_question=None, previous_question=None,
):
    """Keep execution, prompts and current write authority at their owning reads."""
    meta, base = turn_parts(turn)
    execution = getattr(base, "graph_context_execution", None)
    action = getattr(getattr(execution, "policy", None), "action", None)
    intent = getattr(action, "intent", None)
    if client_thread_id is None and isinstance(intent, types.WorldQuestionIntentV1):
        client_thread_id = intent.client_thread_id
    from .revision_commit import saved_passage_link
    from .saved_citation_preview import delivery_preview
    completed = (delivery_status or meta.status) == "completed"
    from .world_statblock_selection import references as sheet_references
    sheets = sheet_references(execution) if completed and isinstance(intent, types.WorldQuestionIntentV1) else ()
    from .surface_action_catalog import requested_accent
    accent = requested_accent(execution) if completed else None
    from .build_reservation import build_opening
    chat_only = (completed and not build_link and isinstance(intent, types.WorldQuestionIntentV1)
                 and build_opening(execution) is not None
                 and not any(getattr(event, "build_suggestion", None) for event in execution.events))
    roster = getattr(meta, "prepared_roster", None) if completed else None
    reversal = getattr(meta, "document_reversal", None) if completed else None
    document = getattr(meta, "saved_document", None) if completed else None
    loose_end = getattr(meta, "saved_loose_end", None) if completed else None
    passage = saved_passage_link(meta) if completed else None
    preview = delivery_preview(turn) if completed and isinstance(turn, types.Turn) else None
    attachments = list(_attachments(turn, meta, base, plan_action_id, draft_count if completed else 0))
    if completed and build_link:
        attachments.append(dict(kind="action", family="build_authoring",
                                action_id=build_link["build_suggestion_id"], turn_id=str(meta.turn_id)))
    return {
        "schema": "dmb_saved_turn_v1",
        **(build_link if completed and build_link else {}),
        **(suggestion or {}),
        "world_id": meta.world_id,
        "conversation_id": str(meta.conversation_id),
        "turn_id": str(meta.turn_id),
        "idempotency_key": str(meta.idempotency_key),
        "client_turn_id": client_turn_id,
        **({"graph_write_receipt": meta.graph_write_receipt.model_dump(mode="json")}
           if getattr(meta, "graph_write_receipt", None) else {}),
        **({"client_thread_id": client_thread_id} if client_thread_id else {}),
        **({"saved_statblocks": sheets} if sheets else {}),
        **({"build_chat_only": True} if chat_only else {}),
        **({"accent_preview": accent} if accent else {}),
        **({"document_reversal": reversal.model_dump(mode="json", exclude={"change"})} if reversal else {}),
        **({"saved_document": document.model_dump(mode="json")} if document else {}),
        **({"saved_loose_end": loose_end.model_dump(mode="json")} if loose_end else {}),
        **({"prepared_roster": roster.model_dump(mode="json")} if roster else {}),
        **({"saved_passage": passage.model_dump(mode="json")} if passage else {}),
        **({"user_question": user_question} if user_question else {}),
        **({"previous_question": previous_question} if previous_question else {}),
        "sequence": meta.sequence,
        "revision": meta.revision,
        "status": delivery_status or meta.status,
        "user_text": meta.user_text,
        "assistant_text": turn.assistant_text,
        "failure_code": meta.failure_code,
        "provenance": meta.provenance.model_dump(mode="json"),
        **({"citation_preview": preview} if preview else {}),
        "attachments": attachments,
        "trace_ref": {"turn_id": str(meta.turn_id)},
        "retry_context": retry_context,
        "retry_lineage": retry_lineage,
    }


def plan_reference(action_id, basis, state):
    if state in ("applied", "discarded"):
        return {"plan_review_state":state}
    return {"plan_suggestion_id":str(action_id), "plan_suggestion_basis":basis}


def plan_receipt(conn, turn, *, active):
    from application_state.errors import ApplicationStateIntegrityError
    from application_state.plan_action_dialogue import repository as actions
    from .plan_authoring import validate_stored_authoring_result

    meta, base = turn_parts(turn)
    execution = getattr(base, "graph_context_execution", None)
    selected = next((
        event for event in reversed(execution.events)
        if isinstance(event, types.PlanRequestedWorkSelectedV1)
    ), None) if execution else None
    world = execution and any(getattr(row, "adventure", None) for row in execution.events)
    if meta.status != "completed" or not world and (selected is None or selected.requested_work != "write_current_page"):
        return {}
    action = actions.get_authoring_for_turn(
        conn, world_id=meta.world_id, turn_id=meta.turn_id, attempt=meta.attempt,
    )
    if action is None:
        raise ApplicationStateIntegrityError("Completed Plan writing has no paired Plan proposal")
    proposal = validate_stored_authoring_result(action, turn)
    fields = {"plan_action_id":action.action_id}
    if world and active:
        fields["suggestion"] = plan_reference(action.action_id, proposal.origin.basis.model_dump(mode="json"),
                                              getattr(action.authoring_review, "state", None))
    return fields
