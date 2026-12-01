"""Transient exact Rules exposure proof for a future tool-free Plan writer.

This does not authorize a lookup/provider, append a ledger event or accept an
answer. The owning locked Plan append must consume the returned witness and
independently bind its actual provider attempt/outcome before granting authority.
Current native function-call and Build carrier proofs remain separate.
"""
from __future__ import annotations

from hashlib import sha256
import json
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, TypeAdapter, model_validator

from .rules_authority_events import (
    RulesExecutionV1, RulesToolAuthorizedV1, RulesBuildToolAuthorizedV1,
    RulesQueryObservedV1, RulesOutputRefV1,
)
from .rules_authority_packet import RulesPacketV1, RulesBudgetDiagnosticV1, _unique_object, verify_output_proof
from .rules_authority_types import ClosedRulesModel, Digest, Label, RulesSupportRefV1, canonical_bytes

Packet = Annotated[RulesPacketV1 | RulesBudgetDiagnosticV1, Field(discriminator="schema_")]


class PlanRulesLookupV1(ClosedRulesModel):
    lookup: Annotated[int, Field(ge=0)]
    status: Literal["evidence", "no_evidence", "unavailable", "denied", "over_budget"]
    diagnostic: Literal["corpus_unavailable", "unsupported_ruleset", "rules_budget_exhausted"] | None


class PlanRulesEvidenceV1(ClosedRulesModel):
    support_id: UUID
    source_title: Label
    section: Label
    source_uri: str
    printed_page: int | None
    excerpt_text: str


class PlanRulesEvidenceFrameV1(ClosedRulesModel):
    schema_: Literal["dmb_plan_rules_evidence_v1"] = Field(alias="schema")
    ruleset: str
    lookups: tuple[PlanRulesLookupV1, ...]
    supports: tuple[PlanRulesEvidenceV1, ...]

    @model_validator(mode="after")
    def unique_entries(self):
        if len({item.lookup for item in self.lookups}) != len(self.lookups):
            raise ValueError("Plan Rules frame repeats a lookup")
        if len({item.support_id for item in self.supports}) != len(self.supports):
            raise ValueError("Plan Rules frame repeats a support")
        return self


class ModelRulesLookup(ClosedRulesModel):
    lookup: Annotated[int, Field(ge=0)]
    status: Literal["evidence", "no_evidence", "unavailable"]


class ModelRulesEvidence(PlanRulesEvidenceV1):
    support_id: Annotated[str, Field(pattern=r"^rule_(?:[0-9]|1[0-5])$")]


class ModelRulesFrame(ClosedRulesModel):
    """Semantic projection; exact identity and admission stay with sealed Rules."""
    ruleset: str
    lookups: tuple[ModelRulesLookup, ...]
    supports: Annotated[tuple[ModelRulesEvidence, ...], Field(max_length=16)]


def model_rules_frame(frame: PlanRulesEvidenceFrameV1) -> ModelRulesFrame:
    return ModelRulesFrame(ruleset=frame.ruleset,
        lookups=tuple(ModelRulesLookup(lookup=row.lookup,
            status=row.status if row.status in {"evidence", "no_evidence"} else "unavailable")
            for row in frame.lookups),
        supports=tuple(ModelRulesEvidence.model_validate(row.model_dump(mode="json") |
            {"support_id": f"rule_{index}"}) for index, row in
            enumerate(sorted(frame.supports, key=lambda item: str(item.support_id)))))


def render_plan_rules(frame: ModelRulesFrame) -> str:
    parts = ["# Rules evidence"]
    parts.extend(f"Lookup {row.lookup + 1}: {row.status.replace('_', ' ')}" for row in frame.lookups)
    for row in frame.supports:
        parts.append(f"[{row.support_id}] {row.source_title} · {row.section}\n{row.excerpt_text}")
    return "\n\n".join(parts)


def _decode_frame(value):
    # The actual producing shape selects a closed historical or current reader.
    codec = PlanRulesEvidenceFrameV1 if isinstance(value, dict) and "schema" in value else ModelRulesFrame
    return codec.model_validate_json(json.dumps(value))


class PlanRulesPacketExposureV1(ClosedRulesModel):
    """Metadata-only proof result, not an admitted event or citation receipt."""
    plan_context_receipt_sha256: Digest
    rules_execution_id: UUID
    request_envelope_sha256: Digest
    matched_outputs: tuple[RulesOutputRefV1, ...]
    support_refs: tuple[RulesSupportRefV1, ...]


def _observed(execution, call_id, *, allow_build=False):
    auths = [e for e in execution.events if isinstance(e, RulesToolAuthorizedV1) and e.call_id == call_id]
    reads = [e for e in execution.events if isinstance(e, RulesQueryObservedV1) and e.call_id == call_id]
    if (len(auths) != 1 or len(reads) != 1 or not allow_build and isinstance(auths[0], RulesBuildToolAuthorizedV1)):
        raise ValueError("Plan packet has no unique non-Build authorized Rules read")
    return auths[0], reads[0]


def _sealed_packets(execution, call_ids, *, allow_build=False):
    from .rules_authority_runtime import _replay
    packets = []
    for call_id in call_ids:
        auth, observed = _observed(execution, call_id, allow_build=allow_build)
        raw = _replay(execution, auth, observed).raw_output
        verify_output_proof(execution.scope, observed, execution.supports, raw)
        packets.append(TypeAdapter(Packet).validate_json(raw))
    return packets


def build_plan_rules_frame(execution: RulesExecutionV1, call_ids: tuple[str, ...], *, allow_build=False) -> PlanRulesEvidenceFrameV1:
    """Project sealed outputs in memory; keep authority bookkeeping outside model text."""
    observed_calls = [event.call_id for event in execution.events if isinstance(event, RulesQueryObservedV1)]
    lookups, supports = [], {}
    for packet in _sealed_packets(execution, call_ids, allow_build=allow_build):
        lookups.append(PlanRulesLookupV1(lookup=observed_calls.index(packet.call_id),
            status=packet.status if isinstance(packet, RulesPacketV1) else "over_budget",
            diagnostic=packet.diagnostic if isinstance(packet, RulesPacketV1) else packet.code))
        if isinstance(packet, RulesPacketV1):
            for capsule in packet.support_capsules:
                support = PlanRulesEvidenceV1(**{name: getattr(capsule, name)
                    for name in PlanRulesEvidenceV1.model_fields})
                if support.support_id in supports and supports[support.support_id] != support:
                    raise ValueError("Conflicting exposed Rules support")
                supports[support.support_id] = support
    return PlanRulesEvidenceFrameV1(schema="dmb_plan_rules_evidence_v1", ruleset=execution.scope.ruleset_id,
        lookups=tuple(lookups), supports=tuple(supports[key] for key in sorted(supports, key=str)))


def _frame_in_actual_request(body, *, allow_build=False, prose_rules=None) -> PlanRulesEvidenceFrameV1 | ModelRulesFrame:
    from .build_proposal_input import proposal_packet_text
    build_text = proposal_packet_text(body) if allow_build and isinstance(body, dict) else None
    if build_text is not None:
        from .source_writer_output import strict_json
        packet=strict_json(build_text)
        if (body.get('tools',[])!=[] or 'messages' in body or body.get('tool_choice') not in (None,'none')
                or not isinstance(packet,dict) or not (
                    packet.get('schema') in {'dmb_build_compose_input_v1','dmb_build_image_direction_input_v1'} and 'task' not in packet
                    or packet.get('task') in {'compose_current_page','prepare_image_direction'} and 'schema' not in packet)):
            raise ValueError('Build Rules frame requires its exact tool-free authoring packet')
        return _decode_frame(packet.get('rules_evidence'))

    if (not isinstance(body, dict) or "messages" in body or not isinstance(body.get("input"), list)
            or body.get("tools", []) != [] or body.get("tool_choice") not in (None, "none")):
        raise ValueError("Plan Rules packet proof requires a tool-free Responses request")
    frames = []
    rules_texts = []
    for item in body["input"]:
        # This new text-writer contract accepts messages only, not any of the
        # function/custom/MCP/computer/search tool transcript item families.
        if (not isinstance(item, dict) or set(item) - {"type", "role", "content"}
                or item.get("type") not in (None, "message")
                or item.get("role") not in {"system", "developer", "user", "assistant"}):
            raise ValueError("Plan packet writer accepts text messages, not tool transcripts")
        content = item.get("content")
        if isinstance(content, str):
            texts = [content]
        elif isinstance(content, list):
            if any(not isinstance(part, dict) or set(part) != {"type", "text"}
                   or part.get("type") != "input_text" or not isinstance(part.get("text"), str)
                   for part in content):
                raise ValueError("Plan packet writer accepts input_text content only")
            texts = [part["text"] for part in content]
        else:
            raise ValueError("Malformed Plan writer message content")
        if item["role"] != "user":
            continue
        for text in texts:
            if text.startswith("# Rules evidence\n\n"):
                rules_texts.append(text)
            try:
                candidate = json.loads(text, object_pairs_hook=_unique_object)
            except json.JSONDecodeError:
                continue
            if isinstance(candidate, dict) and (candidate.get("schema") == "dmb_plan_rules_evidence_v1"
                    or set(candidate) == {"ruleset", "lookups", "supports"}):
                frames.append(_decode_frame(candidate))
    if prose_rules is not None:
        expected = [render_plan_rules(prose_rules)] if prose_rules.lookups else []
        if frames or rules_texts != expected:
            raise ValueError("Plan Rules prose differs from sealed outputs")
        return prose_rules
    if len(frames) != 1:
        raise ValueError("Plan writer requires one exact Rules packet frame")
    return frames[0]


def packet_input_records(execution, prepared_request_json, *, expected_envelope_sha256, allow_build=False, graph_execution=None):
    """Prove physically supplied Rules text once; callers own scope and carrier joins."""
    if sha256(prepared_request_json.encode()).hexdigest() != expected_envelope_sha256:
        raise ValueError("Plan Rules envelope differs from the actual request")
    body = json.loads(prepared_request_json, object_pairs_hook=_unique_object,
        parse_constant=lambda _value: (_ for _ in ()).throw(ValueError("Nonfinite Plan request")))
    observed_calls = [event.call_id for event in execution.events if isinstance(event, RulesQueryObservedV1)]
    from .native_evidence_view import PLAN_EVIDENCE_HEADING, WORLD_EVIDENCE_HEADING
    messages = body.get("input")
    last = messages[-1] if isinstance(messages, list) and messages else None
    is_plan_prose = (not allow_build and isinstance(last, dict) and last.get("role") == "user"
        and isinstance(last.get("content"), str) and last["content"].startswith(PLAN_EVIDENCE_HEADING))
    world_message = last
    if graph_execution is not None and isinstance(messages, list) and len(messages) >= 3:
        from .retained_conversation import current_request_message

        current = current_request_message(graph_execution)
        if current is not None and last == current:
            # Only the no-Rules retained layout can use the second host message.
            world_message = messages[1]
    world_without_rules = (not observed_calls and isinstance(world_message, dict)
        and world_message.get("role") == "user" and isinstance(world_message.get("content"), str)
        and world_message["content"].startswith(WORLD_EVIDENCE_HEADING))
    prose_rules = (model_rules_frame(build_plan_rules_frame(execution, tuple(observed_calls), allow_build=allow_build))
                   if is_plan_prose or world_without_rules else None)
    frame = _frame_in_actual_request(body, allow_build=allow_build, prose_rules=prose_rules)
    if any(item.lookup >= len(observed_calls) for item in frame.lookups):
        raise ValueError("Plan Rules frame names an unread lookup")
    call_ids = tuple(observed_calls[item.lookup] for item in frame.lookups)
    expected = build_plan_rules_frame(execution, call_ids, allow_build=allow_build)
    if isinstance(frame, ModelRulesFrame):
        expected = model_rules_frame(expected)
    if canonical_bytes(frame) != canonical_bytes(expected):
        raise ValueError("Plan Rules evidence differs from sealed outputs")
    outputs, supports = [], {}
    for packet in _sealed_packets(execution, call_ids, allow_build=allow_build):
        _auth, observed = _observed(execution, packet.call_id, allow_build=allow_build)
        verify_output_proof(execution.scope, observed, execution.supports, canonical_bytes(packet).decode())
        outputs.append(RulesOutputRefV1(call_id=packet.call_id, packet_sha256=observed.packet_sha256))
        if isinstance(packet, RulesPacketV1):
            # A cached support handle without its capsule in this actual input
            # grants no exposure; only the physically supplied excerpts count.
            refs = {ref.support_id: ref for ref in packet.support_refs}
            for capsule in packet.support_capsules:
                ref = refs[capsule.support_id]
                if capsule.support_id in supports and supports[capsule.support_id] != ref:
                    raise ValueError("Conflicting exposed Rules support")
                supports[capsule.support_id] = ref
    return body, expected, tuple(outputs), tuple(supports[key] for key in sorted(supports, key=str))


def verify_plan_rules_packet_input(execution: RulesExecutionV1, turn, prepared_request_json: str, *,
                                   expected_envelope_sha256: str) -> PlanRulesPacketExposureV1:
    """Join actual input bytes to sealed Rules sources and the current Plan owner.

    Caller supplies its locked, owner-loaded Turn, not a model/HTTP substitute.
    Nothing returned by this pure verifier is itself permission to dispatch/cite.
    """
    from .types import Turn, PlanWorldGraphContextReceiptV1, PlanSourceContextReceiptV1
    if not isinstance(turn, Turn) or not isinstance(turn.graph_context_receipt,
            (PlanWorldGraphContextReceiptV1, PlanSourceContextReceiptV1)):
        raise ValueError("Rules packet requires an actual Plan receipt")
    receipt = type(turn.graph_context_receipt).model_validate_json(turn.graph_context_receipt.model_dump_json(by_alias=True))
    if isinstance(receipt, PlanSourceContextReceiptV1):
        from .plan_source_context import validate_source_execution_binding
        validate_source_execution_binding(receipt, turn.graph_context_execution)
    execution = RulesExecutionV1.model_validate_json(execution.model_dump_json(by_alias=True))
    scope = execution.scope
    if (turn.status != "running" or turn.provenance.surface_id != "plan" or execution.state != "active"
            or (scope.world_id, scope.conversation_id, scope.turn_id, scope.product_attempt)
            != (turn.world_id, turn.conversation_id, turn.turn_id, turn.attempt)
            or receipt.plan_basis.world_id != scope.world_id):
        raise ValueError("Rules packet differs from the current Plan turn scope")
    from .rules_authority_policy import (
        capability_for_policy_sha256, rules_capability, rules_submission_authorization_id,
    )
    capability = capability_for_policy_sha256(scope.capability_policy_sha256)
    fingerprints = [value for value in (turn.submitted_intent_fingerprint_v1,
                    turn.submitted_intent_fingerprint_v2) if value is not None]
    if (capability is None or capability != rules_capability(graph=True)
            or scope.corpus_sha256 != capability.corpus_sha256 or scope.ruleset_id != capability.ruleset_id
            or len(fingerprints) != 1 or turn.provenance.surface_resolution != "resolved"
            or scope.authorization_id != rules_submission_authorization_id(
                world_id=turn.world_id, conversation_id=turn.conversation_id,
                idempotency_key=turn.idempotency_key, submitted_intent_sha256=fingerprints[0],
                capability=capability)):
        raise ValueError("Rules packet lacks the current Plan submission capability/authorization")
    body, expected, outputs, supports = packet_input_records(execution, prepared_request_json,
        expected_envelope_sha256=expected_envelope_sha256)
    from .plan_jev_graph_packet import frame_in_request
    from .plan_writer_output_schema import verify_format
    verify_format(body, frame_in_request(prepared_request_json), expected)
    return PlanRulesPacketExposureV1(
        plan_context_receipt_sha256=receipt.context_receipt_sha256,
        rules_execution_id=scope.execution_id, request_envelope_sha256=expected_envelope_sha256,
        matched_outputs=outputs, support_refs=supports,
    )


def verify_native_rules_packet_input(execution, receipt, graph_execution, prepared_request_json, *,
                                     provider_attempt_id, expected_envelope_sha256, idempotency_key,
                                     submitted_intent_fingerprint, world_id, conversation_id, turn_id, attempt,
                                     provenance, work_proof, play_context_receipt=None, allow_retained_format=False):
    """Shared record proof; actual locked consumer identity remains mandatory.

    No synthetic Turn and no new Rules event family. The generic Rules ledger
    owns admitted capsules and selected output; native reads remain separately owned.
    """
    from . import types as t
    from .native_execution import NativeWriterAuthorizedV1, NativeBuildActionV1, NATIVE_WRITER_TYPES
    from .native_writer import verify_input_records
    from .rules_authority_events import validate_native_packet_writer
    from .rules_authority_policy import rules_capability, rules_submission_authorization_id
    from .rules_authority_events import ref_map
    from .plan_writer_output_schema import has_native_citable_evidence, native_output_format
    execution = RulesExecutionV1.model_validate_json(execution.model_dump_json(by_alias=True))
    writers = [e for e in graph_execution.events if type(e) in NATIVE_WRITER_TYPES
        and e.provider_attempt_id == provider_attempt_id]
    if len(writers) != 1:
        raise ValueError('Shared Rules input requires its exact native writer')
    writer = writers[0]
    evidence = verify_input_records(receipt,graph_execution,writer,prepared_request_json,
        provenance=provenance,idempotency_key=idempotency_key,work_proof=work_proof,
        world_id=world_id,conversation_id=conversation_id,turn_id=turn_id,attempt=attempt,
        play_context_receipt=play_context_receipt, retained_build_proof=allow_retained_format)
    scope, action = execution.scope, graph_execution.policy.action
    capability = rules_capability(graph=True)
    if (execution.state != 'active'
            or t.submitted_turn_intent_fingerprint_v2(action.intent) != submitted_intent_fingerprint
            or (scope.world_id,scope.conversation_id,scope.turn_id,scope.product_attempt) !=
                (world_id,conversation_id,turn_id,attempt)
            or scope.capability_policy_sha256 != capability.policy_sha256
            or scope.corpus_sha256 != capability.corpus_sha256 or scope.ruleset_id != capability.ruleset_id
            or scope.authorization_id != rules_submission_authorization_id(world_id=world_id,
                conversation_id=conversation_id,idempotency_key=idempotency_key,
                submitted_intent_sha256=submitted_intent_fingerprint,capability=capability)
            or expected_envelope_sha256 != writer.envelope_sha256):
        raise ValueError('Shared Rules scope differs from its actual native submission')
    auth, included = validate_native_packet_writer(execution,provider_attempt_id)
    body, frame, outputs, supports = packet_input_records(execution,prepared_request_json,
        expected_envelope_sha256=expected_envelope_sha256,allow_build=isinstance(action,NativeBuildActionV1),
        graph_execution=graph_execution)
    from .build_intentional_response import placement_question, selected_action
    selected=selected_action(graph_execution) if isinstance(action,NativeBuildActionV1) else None
    operation=selected.operation if selected is not None else None
    creative = (operation in {'propose_build_insertion', 'prepare_build_image'}
                and placement_question(graph_execution, selected) is None)
    if creative:
        from application_state.build_proposal.types import BuildComposeOutput, BuildProseBoundaryOutput, ImageDirectionV2
        if execution.budget_use.calls or execution.supports or frame.lookups:
            raise ValueError('Used Rules cannot be silently omitted from Build authoring')
        placement = getattr(selected, "paragraph_placement", None)
        schema = ImageDirectionV2 if operation == "prepare_build_image" else BuildComposeOutput
        if operation == "propose_build_insertion" and placement is not None and placement.target is not None:
            schema = BuildProseBoundaryOutput
        output_schema = schema.model_json_schema()
        name = 'build_image_direction' if operation == 'prepare_build_image' else 'build_document_proposal'
        if operation == 'propose_build_insertion':
            from application_state.build_proposal.citations import RECAP_PROPOSAL_FORMAT, offer_citations, recap_excerpt_rows
            from .build_proposal_input import proposal_packet_text
            from .source_writer_output import strict_json

            retained_format = body.get('text', {}).get('format', {})
            retained_properties = retained_format.get('schema', {}).get('properties', {})
            packet = strict_json(proposal_packet_text(body))
            include_recaps = bool(recap_excerpt_rows(packet)) and (
                not allow_retained_format or retained_format.get('name') == RECAP_PROPOSAL_FORMAT)
            if include_recaps:
                name = RECAP_PROPOSAL_FORMAT
            offer_citations(output_schema, packet, include_recaps=include_recaps,
                enabled=not allow_retained_format or 'citations' in retained_properties)
        output_format=dict(type='json_schema',name=name,
            schema=output_schema,strict=True)
    else:
        from .plan_contextual_targets import is_question
        if not allow_retained_format:
            if not evidence.semantic_evidence or not (evidence.build_local or evidence.authored_local):
                raise ValueError('Current native replies require semantic evidence and work')
            if not is_question(graph_execution) and not evidence.generic_limitations:
                raise ValueError('Current native replies require generic limitation codes')
        # Historical grammar is read-only: fresh admission never opts into it.
        retained = (allow_retained_format and body.get('text', {}).get('format', {}).get('name')
            == 'surface_native_evidence_selectors_v1')
        from .native_build_work_view import VARIANT_CARRIED_CONDITION_FORMAT, VARIANT_EDITS_FORMAT, VARIANT_VISIBLE_REPLY_FORMAT, VARIANT_WITNESS_FORMAT, VARIANT_WRITER_FORMAT, VARIANT_PASSAGE_REVIEW_FORMAT, VARIANT_TRIGGER_RETENTION_FORMAT, VARIANT_PASSAGE_WITNESS_FORMAT, variant_output_version, variant_sources

        actual_format = body.get("text", {}).get("format", {}).get("name")
        needs_variant_format = evidence.build_local and not frame.lookups and variant_sources(evidence.work_frame)
        version = 1 if retained else 2
        if needs_variant_format:
            if not allow_retained_format:
                version = variant_output_version(evidence.work_frame)
            elif actual_format == VARIANT_PASSAGE_WITNESS_FORMAT:
                version = 11
            elif actual_format == VARIANT_TRIGGER_RETENTION_FORMAT:
                version = 10
            elif actual_format == VARIANT_PASSAGE_REVIEW_FORMAT:
                version = 9
            elif actual_format == VARIANT_CARRIED_CONDITION_FORMAT:
                version = 8
            elif actual_format == VARIANT_WITNESS_FORMAT:
                version = 6
            elif actual_format == VARIANT_VISIBLE_REPLY_FORMAT:
                version = 5
            elif actual_format == VARIANT_EDITS_FORMAT:
                version = 4
            elif actual_format == VARIANT_WRITER_FORMAT:
                version = 3
        elif evidence.build_local and not frame.lookups:
            from .build_intentional_response import is_anchored_discussion

            from .types import BuildPriorBodyEvidenceAdmittedV3
            retained_discussion = any(isinstance(event, BuildPriorBodyEvidenceAdmittedV3)
                                      for event in graph_execution.events)
            if ((allow_retained_format and actual_format == "surface_native_evidence_selectors_v7")
                    or (not allow_retained_format and not retained_discussion
                        and not has_native_citable_evidence(evidence.frame))) and any(
                is_anchored_discussion(event) for event in graph_execution.events):
                version = 7
        if isinstance(action, NativeBuildActionV1) and not allow_retained_format and not evidence.supplied_source_references:
            raise ValueError('Current Build dispatch requires supplied source references')
        from .native_build_work_view import source_backed_discussion, lore_page_reply
        if (isinstance(action, NativeBuildActionV1) and not allow_retained_format
                and source_backed_discussion(evidence.work_frame, graph_execution)
                and not evidence.typed_source_answer):
            raise ValueError('Current factual Build discussion requires typed source claims')
        if (isinstance(action, NativeBuildActionV1) and not allow_retained_format
                and lore_page_reply(evidence.work_frame, graph_execution)
                and not evidence.lore_page_limitations):
            raise ValueError('Current lore review requires its limitation policy')
        from .native_build_work_view import lore_request_reference_eligible
        if (isinstance(action, NativeBuildActionV1) and not allow_retained_format
                and lore_request_reference_eligible(evidence.work_frame, graph_execution)
                and not evidence.lore_request_reference):
            raise ValueError('Current lore review requires its captured-request reference')
        from .native_build_work_view import lore_outcome_eligible
        if (isinstance(action, NativeBuildActionV1) and not allow_retained_format
                and lore_outcome_eligible(evidence.work_frame, graph_execution)
                and not evidence.lore_outcome):
            raise ValueError('Current populated lore review requires a meaningful outcome')
        from .native_build_work_view import semantic_reply_eligible
        if (not allow_retained_format and not frame.lookups
                and semantic_reply_eligible(evidence.work_frame, graph_execution)
                and not evidence.semantic_reply):
            raise ValueError('Current ordinary Build dispatch requires a semantic reply')
        from .native_execution import NativePlanActionV2, NativePlanActionV3
        if (type(action) in (NativePlanActionV2, NativePlanActionV3) and evidence.related_pages
                and not allow_retained_format and not evidence.supplied_source_references):
            raise ValueError('Current Plan saved-page dispatch requires supplied source references')
        output_format=native_output_format(evidence.frame,frame,evidence.output_work_frame,
            build_local=evidence.build_local,format_version=version,execution=graph_execution,
            generic_reply_limits=evidence.generic_limitations, lore_outcome=evidence.lore_outcome,
            semantic_reply=evidence.semantic_reply)
        # Semantic v2 and v7 share a name. Accept an old v7 only when its
        # complete sealed schema matches, never by the shared name alone.
        if (allow_retained_format and evidence.semantic_reply and version == 2
                and evidence.build_local and not frame.lookups):
            from .build_intentional_response import is_anchored_discussion
        if (allow_retained_format and evidence.semantic_reply and version == 2
                and evidence.build_local and not frame.lookups
                and canonical_bytes(body.get('text',{}).get('format')) != canonical_bytes(output_format)
                and any(is_anchored_discussion(event) for event in graph_execution.events)):
            old_format = native_output_format(evidence.frame,frame,evidence.output_work_frame,
                build_local=True,format_version=7,execution=graph_execution,
                generic_reply_limits=evidence.generic_limitations, lore_outcome=evidence.lore_outcome,
                semantic_reply=True)
            if canonical_bytes(body.get('text',{}).get('format')) == canonical_bytes(old_format):
                output_format = old_format
    if (auth.request_envelope_sha256 != expected_envelope_sha256
            or included.request_envelope_sha256 != expected_envelope_sha256
            or auth.matched_outputs != outputs or included.matched_outputs != outputs
            or ref_map(auth.declared_support_refs) != ref_map(supports) or ref_map(included.support_refs) != ref_map(supports)
            or canonical_bytes(body.get('text',{}).get('format')) != canonical_bytes(output_format)):
        raise ValueError('Shared Rules declarations differ from actual sealed writer input')
    return evidence, frame
