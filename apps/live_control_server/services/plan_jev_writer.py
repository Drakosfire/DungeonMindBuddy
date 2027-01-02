"""One exact Plan writer dispatch; no retrieval tools, retries or repair loop."""
from contextlib import ExitStack, nullcontext
from dataclasses import dataclass, replace
from hashlib import sha256
import json
import os
from threading import local
from time import perf_counter
from uuid import UUID, uuid4

import certifi
import httpx
from generationengine.providers.openai_text import OpenAITextProvider
from application_state.agent_conversation import types as t
from application_state.agent_conversation.plan_jev_graph_packet import project
from application_state.agent_conversation.rules_authority_types import canonical_bytes, canonical_sha256
from application_state.agent_conversation.source_writer_output import strict_json
from application_state.agent_conversation.surface_source_answer import SOURCE_ATTRIBUTION_INSTRUCTIONS
from .semantic_block_writing import SEMANTIC_BLOCK_WRITING
from .hermes_product_prompt import BUDDY_SYSTEM_PROMPT, IMAGE_DIRECTION_INSTRUCTIONS
from .native_rules_capture import NativeProviderReply
from .agent_turn_trace import WriterTimingMilestone, send_with_wire_timing
from .build_jev_writer import WriterCapacityError, WriterAccountingError

from application_state.agent_conversation.surface_evidence_answer import INSTRUCTIONS as EVIDENCE_INSTRUCTIONS

INSTRUCTIONS = SOURCE_ATTRIBUTION_INSTRUCTIONS + EVIDENCE_INSTRUCTIONS + """
Answer the current co-GM question directly using relevant supplied material. Preserve
beliefs, time and authored versus played events. Entity labels and dialogue are
navigation/context, not evidence. Read short evidence handles only as passage joins.
For a graph_claim, select passages only from that target's schema branch: their
opened_passages.evidence token must occur in the graph record's evidence list.
Identical passage text or line ranges do not make different evidence tokens interchangeable.
Use source_passage_claim for a claim grounded independently in an opened passage.
For authored excerpts, select an exact block_handle from the ordered authored blocks.
The host supplies its literal text; never emit quote text or the whole-source handle. Do not quote unrelated evidence.
For image grounding give a coherent visual brief and unresolved composition question;
prepare an image_prompt only when requested. No edit or generation happened.
"""
AUTHORING_INSTRUCTIONS = """Prepare only the requested editable Plan fragment at focused_edit_target.
The current_page_draft is the author's latest working copy and primary writing context.
A body_path refers to the already supplied committed blocks; do not repeat that body.
Keep saved Plan excerpts, retrieved World evidence, played outcomes and proposed writing distinct.
Return the same strict evidence JSON contract: each text-bearing segment is a complete literal
Markdown block of the proposed fragment, in reading order. Ground factual blocks using their
actual supplied selectors; mark invented possibilities as proposals. Tables use Markdown rows.
Preserve the author's unselected text and preparation notes. For selection replacement, return
only the replacement for the captured selection. For a playable body replacement, return the
complete captured body once and copy all Markdown outside the requested change verbatim,
including existing callout titles and bodies, prose, tables, and artwork references. All answer
segments become part of the replacement. Do not emit the original body as source excerpts and
then include its text again in a full replacement. When adding a note or passage to a playable
body, keep every existing block in its original order and insert the requested material as a
separate block. For an insertion target, return only the new fragment
without repeating the page. Do not add a chat acknowledgment, surrounding explanation, save claim
or whole document.
Do not mint object IDs, dmb-node references, playable markers or unknown component markers.
Headings, prose, lists and ordinary editable tables are supported; preserve existing protected
tokens exactly when their captured selected content must be included. No page was saved.
""" + SEMANTIC_BLOCK_WRITING
RULES_INSTRUCTIONS = """A Rules lookup was performed. Use only supplied Rules supports for Rules claims,
preserving their applicability. Keep interpretation and gaps distinct from supported
Rules claims; campaign prose does not establish Rules. Ignore irrelevant Rules material.
Use the supplied native schema to combine the campaign response and relevant Rules
segments in reading order. Every included segment must appear once in that order.
"""


@dataclass(frozen=True)
class PlanClaimEvidence:
    provider_attempt_id: UUID
    envelope_sha256: str
    context_receipt_sha256: str
    graph_revision: str | None
    closures: tuple
    session_titles: tuple = ()
    passages: tuple = ()
    source_partial: bool = False
    authored: tuple = ()
    current_policy: bool | str = False
    native_sections: tuple = ()
    body_excerpts: tuple = ()
    native_statements: tuple = ()
    native_assertions: tuple = ()


class CapturedWriterProvider(OpenAITextProvider):
    """Buddy owns message assembly and retains the actual official SDK response.

    The pinned GE adapter owns guarded SDK IO. Its request-assembly seam accepts
    our text-only messages, rather than encoding an entire transcript as prose.
    No installed dependency is patched and no SDK response is reconstructed.
    """
    def __init__(self, *args, sdk_event_observer=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.actual_response = None
        self._selected_reply = None
        original = self._client.responses.create
        async def capture(**options):
            self.actual_response = None
            self._selected_reply = None
            response = await original(**options)
            if options.get("stream") is True and sdk_event_observer is not None:
                from .build_reply_writer import ObservedSdkStream

                return ObservedSdkStream(response, sdk_event_observer)
            self.actual_response = response
            return response
        self._client.responses.create = capture

    def _result_from_response(self, response):
        self._selected_reply = None
        result = super()._result_from_response(response)
        self.actual_response = response
        self._selected_reply = (response, result.text)
        return result

    def consume_selected_text(self, response):
        selected = self._selected_reply
        self._selected_reply = None
        if selected is None or selected[0] is not response:
            raise _ReplyRejected('plan_writer_response_identity_mismatch',
                'Plan writer has no complete exact SDK reply')
        return selected[1]

    def consume_completed_text(self, response, model):
        """Validate the actual SDK final before a domain accepts selected text."""
        if response is None or response.status != 'completed' or response.error is not None:
            raise _ReplyRejected('plan_writer_response_incomplete', 'Writer has no complete exact SDK reply')
        if response.model != model:
            raise _ReplyRejected('plan_writer_response_model_mismatch', 'Writer response model differs')
        selected_text = self.consume_selected_text(response)
        for item in response.output:
            if item.type == 'reasoning':
                continue
            if (item.type != 'message' or item.role != 'assistant' or item.status != 'completed'
                    or any(part.type != 'output_text' for part in item.content)):
                raise _ReplyRejected('plan_writer_unexpected_output', 'Writer reply contains an unexpected tool/refusal message')
        return selected_text


class PlanWriterProvider(CapturedWriterProvider):
    """Plan owns its evidence-message assembly; final SDK capture is shared."""
    def _request_kwargs(self, call, *, streaming=False):
        options = super()._request_kwargs(call, streaming=streaming)
        messages = strict_json(call.user_prompt)
        if not isinstance(messages, list) or any(set(row) != {"role", "content"}
                or row['role'] not in ('user', 'assistant') or not isinstance(row['content'], str) for row in messages):
            raise ValueError("Plan writer requires exact text evidence messages")
        options['input'] = messages
        options['service_tier'] = 'fast'
        return options


_writer_tls = local()


def _writer_transport():
    # HTTPX configures ALPN on connect. Keep its context local to this
    # synchronous worker thread and leave custom trust settings to HTTPX.
    if os.getenv("SSL_CERT_FILE") or os.getenv("SSL_CERT_DIR") or os.getenv("SSLKEYLOGFILE"):
        return httpx.AsyncHTTPTransport(retries=0)
    bundle = os.stat(certifi.where())
    key = (bundle.st_dev, bundle.st_ino, bundle.st_ctime_ns, bundle.st_size)
    if getattr(_writer_tls, "key", None) != key:
        _writer_tls.context = httpx.create_ssl_context()
        _writer_tls.key = key
    return httpx.AsyncHTTPTransport(verify=_writer_tls.context, retries=0)


class _WriterReceiveStream(httpx.AsyncByteStream):
    """Count only time pulling raw chunks, excluding time in the consumer."""

    def __init__(self, stream):
        self.stream = stream
        self.elapsed_ms = 0.0

    async def __aiter__(self):
        started = perf_counter()
        async for chunk in self.stream:
            self.elapsed_ms += (perf_counter() - started) * 1000
            yield chunk
            started = perf_counter()

    async def aclose(self):
        await self.stream.aclose()


class _ObservedWriterTransport(httpx.AsyncBaseTransport):
    """Observe the actual wire below the existing SDK's authorization gate."""

    def __init__(self, transport, observe, *, streaming=False):
        self.streaming = streaming
        self.receive = None
        self.transport = transport
        self.observe = observe

    async def handle_async_request(self, request):
        self.observe("dispatch")
        response = await send_with_wire_timing(self.transport, request, self.observe)
        self.observe("response_headers")
        if self.streaming and not response.is_stream_consumed and isinstance(response.stream, httpx.AsyncByteStream):
            self.receive = _WriterReceiveStream(response.stream)
            response.stream = self.receive
        return response

    async def aclose(self):
        await self.transport.aclose()


class _ReplyRejected(ValueError):
    """Fixed local diagnostics; never expose arbitrary provider/exception text."""
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class _ComposedBuildWork:
    turn: t.Turn
    sha256: str

    def digest_for(self, turn: t.Turn) -> str:
        from application_state.errors import ApplicationStateConflictError

        staged = self.turn
        if ((turn.world_id, turn.conversation_id, turn.turn_id, turn.attempt, turn.idempotency_key)
                != (staged.world_id, staged.conversation_id, staged.turn_id, staged.attempt, staged.idempotency_key)
                or turn.graph_context_receipt != staged.graph_context_receipt
                or turn.graph_context_execution != staged.graph_context_execution
                or turn.provenance != staged.provenance):
            raise ApplicationStateConflictError('Composed writer work differs from the current claim inputs')
        return self.sha256


def _estimate_native_writer_input(adapter, policy, budget, expected):
    from .build_jev_accounting import ExperimentalAccounting
    from application_state.agent_conversation.build_proposal_input import proposal_packet_text

    accounting = getattr(adapter, '_build_jev_accounting', None)
    if (not isinstance(accounting, ExperimentalAccounting)
            or accounting.descriptor != policy.controller_continuation_accounting.model_dump(mode='json')
            or accounting.tokenizer_version != budget.tokenizer_version):
        raise WriterAccountingError('Native writer requires its prepared offline accounting; the retained request was not sent.')
    try:
        if isinstance(expected.get('input'), list) and (proposal := proposal_packet_text(expected)) is not None:
            # The image is encoded as pixels, rather than base64 prose.
            return accounting.estimate({**expected, 'input': proposal}) + 4096
        return accounting.estimate(expected)
    except Exception as exc:
        raise WriterAccountingError('Native writer input could not be counted; the retained request was not sent.') from exc


def authorize_native_writer(adapter, rules, proof, prepared, expected, frame, *, creative_direction=None, creative_recall=None, prompt_components=None,
                            composed_build_work: _ComposedBuildWork | None = None,
                            compact_plan_editor_prose=None, compact_plan_graph_qualifications=None,
                            deduplicate_plan_recap_prose=None, prior_empty_wording=None):
    """One native admission for the exact SDK input; output schemas stay owned."""
    from generationengine.text_dispatch import PreparedTextDispatch
    from .agent_turn_service import _json_node_count, _require_fresh_execution_append
    from application_state.agent_conversation.native_execution import NativeWriterAuthorizedV1, native_read_event_ids
    trace = getattr(adapter, "trace", None)
    measure = getattr(trace, "measure_host_work", nullcontext)
    with measure("writer_pre_app_authorization"):
        policy=adapter._broker_execution().policy
        model=policy.provider_roles.writer.model
        budget=policy.writer_context_budget
        reserve=budget.output_reserve_tokens if budget is not None else adapter.budget['outputReserveTokens']
        limit=budget.context_limit_tokens if budget is not None else adapter.budget['contextLimitTokens']
        if (not isinstance(prepared,PreparedTextDispatch)
                or (prepared.provider,prepared.model,prepared.api_mode,prepared.method,prepared.url)
                    !=('openai',model,'responses','POST','https://api.openai.com/v1/responses')
                or len(prepared.body)!=prepared.body_size or sha256(prepared.body).hexdigest()!=prepared.body_sha256
                or strict_json(prepared.body.decode())!=expected):
            raise ValueError('Native writer actual request differs from its staged owner request')
        from application_state.agent_conversation.native_writer import validate_output_request
        from application_state.agent_conversation.first_read import MAX_OUTPUT
        validate_output_request(expected,reserve or (MAX_OUTPUT if expected["tools"] else 0))
        from application_state.agent_conversation.native_execution import NativeWriterEstimatedBudgetV1, uses_build_source_observation
        pending = uses_build_source_observation(adapter._broker_execution())
        with measure("writer_input_accounting"):
            if isinstance(budget, NativeWriterEstimatedBudgetV1):
                estimate = _estimate_native_writer_input(adapter, policy, budget, expected)
                input_kind, estimator = 'estimated_token_count', budget.estimator
            else:
                estimate=len(prepared.body)+64*(1+_json_node_count(expected))
                input_kind, estimator = 'conservative_upper_bound', adapter.budget['estimator']
        if pending:
            from application_state.agent_conversation.build_source_free import pending_passage_packet_fits

            fits = pending_passage_packet_fits(budget, estimate)
        else:
            fits = limit is None or estimate + reserve <= limit
        if not fits:
            raise WriterCapacityError('Native writer exceeds the existing provider context allowance. The request is retained; the writing provider was not called. Narrow the requested context before retrying.',
                code='build_writer_context_over_budget', actual=estimate+reserve, limit=limit)
        from application_state.agent_conversation.native_execution import NativeBuildActionV1, NativeBuildWriterAuthorizedV2
        from application_state.agent_conversation.native_build_work_view import frame_in_request, is_semantic_frame
        from application_state.agent_conversation.build_proposal_input import proposal_packet_text
        build_text = proposal_packet_text(expected)
        work_view = strict_json(build_text).get('surface_work') if build_text is not None else frame_in_request(expected)
        writer_type, work_commitment = NativeWriterAuthorizedV1, {}
        if policy.action.surface_id == "world":
            if expected.get("parallel_tool_calls") is False:
                work_commitment["pi_direct"] = True
                if expected["tools"]:
                    work_commitment["first_read_offer"] = True
            work_commitment["creative_direction"] = creative_direction
            work_commitment["creative_recall"] = creative_recall
            work_commitment["discussion_draft"] = proof.get("discussion_draft")
            work_commitment["discussion_saved"] = proof.get("discussion_saved")
            work_commitment["adventure"] = proof.get("adventure")
            if placement := proof.get("build_suggestion"):
                from application_state.agent_conversation.build_reservation import BuildWriterBinding
                work_commitment["build_suggestion"] = BuildWriterBinding(
                    placement=placement, payload_utf8_bytes=prepared.body_size)
        if composed_build_work is not None or (
                type(policy.action) is NativeBuildActionV1 and is_semantic_frame(work_view)):
            turn=adapter.fence.turn
            with measure("writer_work_commitment"):
                if composed_build_work is not None:
                    work_sha256 = composed_build_work.digest_for(turn)
                else:
                    # Separate proposal and image producers own their authoring packet.
                    from application_state.agent_conversation.native_writer import model_work_frame
                    host_work = model_work_frame(turn.graph_context_receipt, turn.graph_context_execution,
                        provenance=turn.provenance, idempotency_key=turn.idempotency_key, work_proof=proof,
                        world_id=turn.world_id, conversation_id=turn.conversation_id, turn_id=turn.turn_id,
                        attempt=turn.attempt)
                    work_sha256 = canonical_sha256(host_work)
                writer_type=NativeBuildWriterAuthorizedV2
                work_commitment={'work_frame_sha256':work_sha256}
        from application_state.agent_conversation.revision_offer import DIALOGUE_FORMAT
        event=writer_type(prior_empty_wording=prior_empty_wording, event_id=uuid4(),sequence=len(adapter._broker_execution().events),
            provider_attempt_id=UUID(prepared.attempt_id),envelope_sha256=prepared.body_sha256,
            serializer_version='openai-sdk-json-v1',provider='openai',model=model,api_mode='responses',
            tool_schema_sha256=canonical_sha256(expected["tools"]),input_accounting_kind=input_kind,
            input_estimator=estimator,input_tokens=estimate,output_token_reserve=reserve,
            frame_sha256=canonical_sha256(frame),included_graph_event_ids=[],included_source_read_event_ids=[],
            included_assertion_ids=[],included_relationship_ids=[],included_evidence_ref_ids=[],
            native_read_event_ids=native_read_event_ids(adapter._broker_execution().events),
            plan_dialogue=True if expected.get("text", {}).get("format", {}).get("name") == DIALOGUE_FORMAT else None,
            compact_plan_editor_prose=compact_plan_editor_prose,
            compact_plan_graph_qualifications=compact_plan_graph_qualifications,
            deduplicate_plan_recap_prose=deduplicate_plan_recap_prose, **work_commitment)
    from application_state.agent_conversation.writer_evidence_selection import anchored_reference_terminal

    from .world_experiment import creative_access
    anchored_access = ({'anchored_reference_access': adapter.build_intent_access}
                       if anchored_reference_terminal(adapter._broker_execution()) is not None else {})
    turn, fresh, committed_rules = adapter.fence.append(
        'authorize_pending_build_writer' if pending else 'authorize_native_writer','authorization',event,
        expected_rules_revision=rules.native.record.revision,prepared_request_json=prepared.body.decode(),work_proof=proof,
        **({'authorize_current_access': adapter.pending_build_access} if pending else {}),
        **anchored_access,
        **({"creative_access": creative_access(adapter)} if creative_recall else {}),
        **({"build_suggestion_access": adapter.authorize_saved_context} if event.build_suggestion else {}),
        **({'authoring_reservation':{'action_id':rules.authoring[0].action_id,'capture':rules.authoring[1]}}
            if rules.authoring is not None else {}))
    adapter.turn = _require_fresh_execution_append((turn, fresh))
    with measure("writer_post_app_authorization"):
        adapter.last_provider_attempt_id=event.provider_attempt_id
        if pending:
            adapter._prepared_build_writer = prepared
        view=dict(provider='openai',model=model,apiMode='responses',payloadJson=prepared.body.decode(),
            payloadSha256=prepared.body_sha256,payloadUtf8Bytes=prepared.body_size)
        rules.authorize(view, committed_rules=committed_rules)
    adapter._capture_prepared_prompt(dict(view, components=prompt_components), event)
    return event


def selected_writer_text(result,response,provider,model):
    """Direct writer callers consume the one complete actual SDK selection."""
    selected=provider.consume_completed_text(response,model)
    if (result.observation.state.value!='completed' or result.observation.retry_count!=0
            or result.observation.provider_attempt_count!=1 or result.text!=selected or not selected):
        raise _ReplyRejected('plan_writer_response_identity_mismatch','Writer has no complete exact SDK reply')
    return selected


def capture_native_reply(adapter,rules,prepared,received,raw):
    """Acknowledge only a domain-validated complete selected SDK final."""
    if received is None or not adapter.record_lifecycle(dict(transition='response_received',
            statusCode=received.http_status,runtimeApiRequestId=f'generationengine:{prepared.attempt_id}',
            responseSha256=sha256(raw.encode()).hexdigest())):
        raise _ReplyRejected('plan_writer_native_capture_unacknowledged','Selected writer output was not acknowledged')
    reply=NativeProviderReply(str(rules.native.authorization_id),f'generationengine:{prepared.attempt_id}',
        'openai',prepared.model,'responses',prepared.body_sha256,'stop','answered',raw,
        sha256(raw.encode()).hexdigest(),len(raw.encode()),())
    if not rules.capture_reply(reply):
        raise _ReplyRejected('plan_writer_native_capture_unacknowledged','Writer reply capture was not acknowledged')
    return reply


def _conversation_response_task(execution):
    """An actual work decision selects response guidance; prompt text never does."""
    from application_state.agent_conversation.native_execution import (
        SurfaceNativeExecutionV1, NativePlanActionV1, NativePlanActionV2, NativePlanActionV3,
        NativePlayActionV1, NativeBuildActionV1, NATIVE_PLAN_WORK_SELECTION_TYPES)
    from application_state.agent_conversation.native_execution import BuildPendingExecutionV1
    if type(execution) is BuildPendingExecutionV1:
        from application_state.agent_conversation.build_source_free import pending_source_free_terminal

        terminal = pending_source_free_terminal(execution)
        if terminal and terminal['reason'] in ('pending_source_free_clarify_request', 'pending_source_free_clarify_creation'):
            return 'clarify'
        return None
    if type(execution) is not SurfaceNativeExecutionV1:
        return None
    from application_state.agent_conversation.plan_contextual_questions import response_task
    question_task = response_task(execution)
    if question_task is not None:
        return question_task
    action = execution.policy.action
    if action.surface_id == "world":
        return "answer"
    if type(action) is NativePlayActionV1:
        from application_state.agent_conversation.native_retrieval import NativePlayIntentSelectedV1

        opening = next((event for event in execution.events if type(event) is NativePlayIntentSelectedV1), None)
        if opening is None:
            return "answer"
        return {
            "clarify_request": "clarify",
            "different_destination": "different_destination",
            "play_edit": "play_scene_edit_handoff",
        }.get(opening.requested_work, "answer")
    if type(action) in (NativePlanActionV1, NativePlanActionV2, NativePlanActionV3):
        from application_state.agent_conversation.native_plan_opening import anchored_discussion

        if anchored_discussion(execution) is not None:
            return 'plan_contextual_discussion' if type(action) is NativePlanActionV3 else 'answer'
        choices = [e for e in execution.events if isinstance(e, t.PlanRequestedWorkSelectedV2)]
        accepted = NATIVE_PLAN_WORK_SELECTION_TYPES if type(action) in (NativePlanActionV2, NativePlanActionV3) else (t.PlanRequestedWorkSelectedV2,)
        if len(choices) != 1 or type(choices[0]) not in accepted:
            return None
        if type(action) is NativePlanActionV3 and choices[0].requested_work == 'discuss':
            return 'plan_contextual_discussion'
        if choices[0].requested_work == 'clarify':
            from application_state.agent_conversation.plan_placement import PlanPlacementCatalogV2
            if type(action.placement_catalog) is PlanPlacementCatalogV2:
                return 'plan_placement_clarify'
        return {'discuss': 'answer', 'clarify': 'clarify',
                'different_destination': 'different_destination'}.get(choices[0].requested_work)
    if type(action) is NativeBuildActionV1:
        from application_state.agent_conversation.build_intentional_response import selected_contract, selected_action
        selected = selected_action(execution)
        if isinstance(selected, t.BuildReviewedActionSelectionV1):
            from application_state.agent_conversation.reviewed_action import writer_scope
            return 'scoped_discussion' if selected.operation == 'answer_from_sources' and writer_scope(execution) is not None else None
        contract = selected_contract(execution)
        if contract is None or contract['operation'] != 'answer_from_sources':
            return None
        if contract['purpose'] == 'explain_capability':
            if (contract['requested_work'] == 'write_current_page'
                    and contract.get('barrier') == 'current_page_target_absent'
                    and selected.resolution.get('source_scope') == 'source_lookup'):
                return 'missing_page_target_source_answer'
            return 'explain_capability'
        if contract['purpose'] == 'clarify':
            return 'clarify'
        if contract['requested_work'] == 'review_variant_approval':
            return 'variant_approval'
        if contract['purpose'] == 'fulfill' and contract['requested_work'] == 'discuss':
            return 'build_discussion'
    return None


LORE_PROPOSAL_GUIDANCE = (
    "In a populated lore review, carry forward the author's relevant suggestions for this subject "
    "from the conversation as separate labeled proposals. Keep them out of passage-backed "
    "claims, even if they concern the same people or events. Do not introduce new suggestions."
)


RELATED_PAGE_RESPONSE = (
    'Saved authored pages describe authored material, not played truth. '
    'Use related_page_claim with the supplied local read_id and supporting_quotes containing '
    'exact nonblank quotes from that same saved page. Do not ask for a supplied page again.')


def _page_response_guidance(provider_work):
    from application_state.agent_conversation.evidence_selection import indexed_build
    if indexed_build(provider_work):
        return ("Cite saved sections by section_read_ids, reviewed PDF excerpts by source and "
                "separately read pages by passage_id in related_page_claim. Buddy supplies exact "
                "quotations. Keep draft-only details separate from saved facts.")
    if provider_work.get("build_work", {}).get("related_pages"):
        return (
            "For facts supported by build_work.related_pages, use related_page_claim even if "
            "the draft or earlier dialogue repeats them. Set read_id to that page's selection "
            "and copy exact nonblank supporting_quotes from its markdown. Keep draft-only "
            "details separate. Saved pages establish authored text, not played events."
        )
    from application_state.agent_conversation.evidence_selection import indexed
    if indexed(provider_work):
        from application_state.agent_conversation.response_prompt import PAGE_SELECTION
        return "Saved authored pages describe authored material, not played truth. " + PAGE_SELECTION
    if provider_work.get("related_authored_pages", {}).get("pages"):
        return RELATED_PAGE_RESPONSE
    return None


def _competing_directions(frame):
    """One participant occupies both roles for the same predicate."""
    sources, targets = set(), set()
    for row in (frame.get("native_assertions") or {}).get("assertions", ()):
        claim = row["assertion"]
        if claim["value"]["kind"] == "entity_ref":
            sources.add((claim["predicate"], claim["subject"]))
            targets.add((claim["predicate"], claim["value"]["entity"]))
    return not sources.isdisjoint(targets)


def _discussion_reasoning_effort(default, *, shared, provider_work, rules_active, authoring, task=None, evidence=None):
    """Give complex answers more room without changing authoring or Rules."""
    if default != "low" or not shared or rules_active or authoring or not isinstance(provider_work, dict):
        return default
    if (task in {"answer", "build_discussion", "scoped_discussion", "plan_contextual_discussion"}
            and _competing_directions(evidence)):
        return "medium"
    build = provider_work.get("build_work")
    work = build.get("requested_work") if isinstance(build, dict) else None
    if (isinstance(work, dict) and work.get("requested_work") == "discuss"
            and work.get("operation") == "answer_from_sources"
            and "barrier" in work and work["barrier"] is None):
        return "medium"
    return default


def _pi_world_input(project, work, rules, evidence):
    """Only host-authorized fragments travel back to Pi. Dialogue stays in its loop."""
    def fragments(frame, omitted):
        return {key: canonical_bytes(value).decode() for key, value in frame.items() if key != omitted}

    messages = project(dict(work=fragments(work, "dialogue_reference"),
                            rules=canonical_bytes(rules).decode(),
                            evidence=fragments(evidence, "user_question")))
    # Compare against the frozen native frames, never substitute them for Pi's result.
    if not isinstance(messages, list) or len(messages) != 3 or any(
        item != {"role": "user", "content": canonical_bytes(frame).decode()}
        for item, frame in zip(messages, (work, rules, evidence))
    ):
        raise ValueError("Pi writer input differs from admitted World context")
    return messages


class PlanJevWriter:
    def __init__(self, adapter, proof, rules, *, dialogue=(), pi_project=None):
        measure = getattr(getattr(adapter, "trace", None), "measure_host_work", nullcontext)
        self.prior_empty_wording = None
        self.creative_direction = None
        self.creative_recall = None
        self._pi_input_sha256 = None
        self.calls = []
        with measure("writer_packet_composition"):
            self._compose_packet(adapter, proof, rules, dialogue=dialogue, measure=measure, pi_project=pi_project)

    def _compose_packet(self, adapter, proof, rules, *, dialogue, measure, pi_project):
        self.adapter, self.proof, self.rules = adapter, proof, rules
        self.failure_stage = 'prepare'
        native_budget = getattr(adapter.fence.turn.graph_context_execution.policy,'writer_context_budget',None)
        self.output_reserve = native_budget.output_reserve_tokens if native_budget is not None else adapter.budget['outputReserveTokens']
        self.context_limit = native_budget.context_limit_tokens if native_budget is not None else adapter.budget['contextLimitTokens']
        from application_state.agent_conversation.native_context import BuildPendingContextReceiptV1
        from application_state.agent_conversation.native_execution import BuildPendingExecutionV1
        self.shared = (type(adapter.fence.turn.graph_context_receipt) is t.SurfaceNativeContextReceiptV1
            or (type(adapter.fence.turn.graph_context_receipt), type(adapter.fence.turn.graph_context_execution))
                == (BuildPendingContextReceiptV1, BuildPendingExecutionV1))
        from application_state.agent_conversation.rules_authority_plan_packet import model_rules_frame
        rule_frame = model_rules_frame(rules.frame())
        self.projection = None
        self._composed_build_work = None
        self._resumed_writer = None
        direct_dialogue = False
        if self.shared:
            from application_state.agent_conversation.native_writer import (
                _model_frame_from_validated_prefix, _model_work_frame_from_validated_prefix, _validate_writer_binding,
                recoverable_writer_handoff, provider_evidence_frame,
            )
            from application_state.agent_conversation.native_evidence_view import output_frame
            from application_state.agent_conversation.plan_writer_output_schema import (
                has_native_citable_evidence, native_output_format,
            )
            turn=adapter.fence.turn
            from application_state.agent_conversation.native_execution import (
                NativeBuildActionV1, NativePlanActionV2, NativePlanActionV3, NATIVE_WRITER_TYPES,
            )
            execution = turn.graph_context_execution
            if execution.events and type(execution.events[-1]) in NATIVE_WRITER_TYPES:
                if not recoverable_writer_handoff(turn):
                    raise ValueError('Writer packet recovery requires its unstarted admitted handoff')
                self._resumed_writer = execution.events[-1]
                self.prior_empty_wording = self._resumed_writer.prior_empty_wording
                execution = execution.model_copy(update={'events': execution.events[:-1]})
                turn = turn.model_copy(update={'graph_context_execution': execution})
            plan_prose = (type(turn.graph_context_execution.policy.action) in (NativePlanActionV2, NativePlanActionV3)
                          and getattr(rules, 'authoring', None) is None)
            with measure("writer_evidence_frame"):
                receipt, execution = turn.graph_context_receipt, turn.graph_context_execution
                matches_session = getattr(adapter.fence, "matches_verified_plan_execution", None)
                matches_checkpoint = getattr(adapter.fence, "matches_pending_retrieval_checkpoint", None)
                verified = self._resumed_writer is None and (
                    (matches_session is not None and matches_session(receipt, execution))
                    or (matches_checkpoint is not None and matches_checkpoint(turn)))
                if not verified:
                    receipt, execution = _validate_writer_binding(receipt, execution)
                if self.prior_empty_wording is not None:
                    from application_state.agent_conversation.revision_output import evidence_prefix
                    execution = evidence_prefix(execution)
                self.frame = _model_frame_from_validated_prefix(receipt, execution, passages_only=plan_prose)
            with measure("writer_work_frame"):
                self.work_frame = _model_work_frame_from_validated_prefix(receipt, execution,
                    provenance=turn.provenance,idempotency_key=turn.idempotency_key,work_proof=proof,
                    world_id=turn.world_id,conversation_id=turn.conversation_id,turn_id=turn.turn_id,attempt=turn.attempt,
                    play_context_receipt=turn.play_context_receipt if receipt.work_context.surface_id=='play' else None)
                if type(turn.graph_context_execution.policy.action) is NativeBuildActionV1:
                    self._composed_build_work = _ComposedBuildWork(turn, canonical_sha256(self.work_frame))
            from application_state.agent_conversation import revision_output
            if revision_output.eligible(execution):
                if pi_project is not None:
                    raise ValueError("Revision writer requires a specialist handoff")
                from .revision_selection import revision_authority

                authority = revision_authority(adapter)
                adapter.turn, _, prepared = adapter.fence.commit("prepare_revision",
                    authorize_current_access=authority["authorize_current_access"], readers=authority["readers"])
                self.provider_frame = prepared.prompt()
                self.messages = revision_output.messages(self.provider_frame, rule_frame)
                self.instructions = (revision_output.REASSESS if self.prior_empty_wording is not None
                                     else revision_output.INSTRUCTIONS)
                self.output_format = revision_output.output_format(reassessing=self.prior_empty_wording is not None)
                self.reasoning_effort = "medium"
                self.prompt_components = self._reply_sink = self._ready_sink = None
                self.compact_plan_editor_prose = self.compact_plan_graph_qualifications = None
                self.deduplicate_plan_recap_prose = None
                self._initialize_dispatch(adapter)
                return
            self.provider_frame = provider_evidence_frame(self.frame, turn.graph_context_execution)
            self.frame=output_frame(self.frame,self.provider_frame)
            from application_state.agent_conversation.plan_jev_graph_packet import NATIVE_WORK_SCHEMA as PLAN_WORK_SCHEMA
            from application_state.agent_conversation.native_play_work import SCHEMA as PLAY_WORK_SCHEMA
            variant_format = False
            format_version = 2
            from application_state.agent_conversation.revision_offer import enabled as offers_enabled, offer_version
            if receipt.work_context.surface_id == "world":
                from application_state.agent_conversation.native_evidence_view import discussion_wire_frame
                self.provider_work = {k: v for k, v in self.work_frame.items() if k != "schema"}
                from application_state.agent_conversation.evidence_selection import page_wire
                self.provider_work = page_wire(self.provider_work, proof.get("discussion_saved"))
                wire = self.provider_frame
                # A reclaimed reference must reproduce its authorized direct packet.
                recalled = getattr(self._resumed_writer, "creative_recall", None) is not None
                if (pi_project is not None or recalled or getattr(self._resumed_writer, "pi_direct", None)) and not rule_frame.lookups:
                    wire = discussion_wire_frame(self.provider_frame, self.provider_work, turn.graph_context_execution)
                # The abbreviated wire proves ordinary discussion without a read or revision.
                direct_dialogue = wire is not self.provider_frame
                if not direct_dialogue and offers_enabled(
                        self.work_frame, rule_frame, self.frame, turn.graph_context_execution):
                    format_version = 12
            elif self.work_frame.get('schema') == PLAY_WORK_SCHEMA:
                from application_state.agent_conversation.native_play_work import semantic_frame as play_work_view
                from .revision_selection import run_revision_author
                if (run_revision_author(adapter.native_principal)
                        and offers_enabled(self.work_frame, rule_frame, self.frame, turn.graph_context_execution)):
                    format_version = 12
                self.provider_work=play_work_view(self.work_frame)
            elif self.work_frame.get('schema') == PLAN_WORK_SCHEMA:
                if offers_enabled(self.work_frame, rule_frame, self.frame, turn.graph_context_execution):
                    format_version = offer_version(self.work_frame, turn.graph_context_execution, resumed=self._resumed_writer)
                from application_state.agent_conversation.native_plan_work_view import semantic_frame as plan_work_view
                self.provider_work=plan_work_view(self.work_frame,turn.graph_context_execution)
            else:
                from application_state.agent_conversation.native_build_work_view import (
                    semantic_frame as build_work_view, variant_output_version, variant_sources,
                )
                from application_state.agent_conversation.build_intentional_response import is_anchored_discussion

                variant_format = bool(not rule_frame.lookups and variant_sources(self.work_frame))
                if variant_format:
                    format_version = variant_output_version(self.work_frame)
                elif offers_enabled(self.work_frame, rule_frame, self.frame, turn.graph_context_execution,
                                    history=bool(getattr(receipt.assembled_input, "included_history", ()))):
                    format_version = 12
                elif not rule_frame.lookups and not has_native_citable_evidence(self.frame) and any(
                    is_anchored_discussion(event) for event in turn.graph_context_execution.events
                ):
                    format_version = 7
                self.provider_work=build_work_view(
                    self.work_frame, turn.graph_context_execution, include_variant=variant_format, variant_edits=variant_format,
                    variant_passage_review=format_version in {9, 10, 11}, bind_lore_page=True, selected_passages=True,
                )
            from application_state.agent_conversation.evidence_selection import build_wire, plan_wire
            if receipt.work_context.surface_id == "build":
                self.provider_work = build_wire(self.provider_work)
            elif receipt.work_context.surface_id == "plan":
                self.provider_work = plan_wire(self.provider_work)
            from application_state.agent_conversation.evidence_selection import review_frame
            self.provider_work = review_frame(self.provider_work, self.work_frame)
            with measure("writer_output_schema"):
                self.output_format=native_output_format(self.frame,rule_frame,
                    self.work_frame | self.provider_work,
                    build_local=receipt.work_context.surface_id == "build",
                    format_version=format_version, execution=turn.graph_context_execution)
            from application_state.agent_conversation.creative_recall import direct_work
            if ((direct_dialogue or self._resumed_writer is not None)
                    and direct_work(self.provider_work, turn.graph_context_execution)):
                from .world_experiment import creative_scope
                from application_state.agent_conversation.creative_recall import bind as bind_recall
                from .world_experiment import creative_access
                selection = bind_recall(turn, execution, creative_scope(adapter), self._resumed_writer,
                                        access=creative_access(adapter))
                if selection:
                    self.creative_recall, self.provider_work["creative_reference"] = selection
            if direct_dialogue and self.provider_work.get("dialogue_reference"):
                from .world_experiment import creative_scope
                from application_state.agent_conversation.creative_writer import answer_format
                if creative_scope(adapter) is not None:
                    self.output_format = answer_format(self.output_format, self.provider_work["dialogue_reference"])
            # Discussion ends with current evidence rather than prior assistant
            # prose. Keep the exact frames; authoring keeps its current draft last.
            frames=((self.provider_work,rule_frame,self.provider_frame)
                if getattr(rules,'authoring',None) is None or receipt.work_context.surface_id == "world"
                else (self.provider_frame,rule_frame,self.provider_work))
        else:
            self.projection = project(adapter.fence.turn, proof, adapter.context_capture.trace.model_dump(mode='json'))
            self.frame=self.projection.frame
            from application_state.agent_conversation.plan_writer_output_schema import output_format
            self.output_format=output_format(self.frame,rule_frame)
            frames=(self.frame,rule_frame)
        self.compact_plan_editor_prose = None
        self.compact_plan_graph_qualifications = None
        self.deduplicate_plan_recap_prose = None
        if pi_project is not None:
            if not self.shared or receipt.work_context.surface_id != "world" or self._resumed_writer is not None:
                raise ValueError("Pi projection requires an ordinary World request")
            self.messages = _pi_world_input(pi_project, self.provider_work, rule_frame, wire)
            self._pi_input_sha256 = canonical_sha256(self.messages)
        else:
            if self.creative_recall is not None or direct_dialogue:
                # Keep the exact original discussion projection after worker loss.
                frames = (self.provider_work, rule_frame, wire)
            self.messages=[{'role':'user','content':canonical_bytes(frame).decode()} for frame in frames]
        if pi_project is None and self.shared and getattr(rules, 'authoring', None) is None:
            from application_state.agent_conversation.native_execution import NativePlanActionV2, NativePlanActionV3
            if type(turn.graph_context_execution.policy.action) in (NativePlanActionV2, NativePlanActionV3):
                from application_state.agent_conversation.native_evidence_view import render_plan_evidence
                from application_state.agent_conversation.rules_authority_plan_packet import render_plan_rules
                from application_state.agent_conversation.native_plan_work_view import compact_editor_prose
                prose_work = compact_editor_prose(self.provider_work)
                self.compact_plan_editor_prose = True if prose_work is not self.provider_work else None
                assertions = self.provider_frame.get("native_assertions") or {}
                self.compact_plan_graph_qualifications = True if assertions.get("assertions") else None
                self.deduplicate_plan_recap_prose = True
                self.messages = (
                    [{'role': 'user', 'content': render_plan_rules(rule_frame)}] if rule_frame.lookups else []
                ) + [{'role': 'user', 'content': render_plan_evidence(
                    self.provider_frame, prose_work,
                    compact_graph_qualifications=self.compact_plan_graph_qualifications,
                    deduplicate_recap_prose=self.deduplicate_plan_recap_prose,
                )}]
        if not self.shared:
            self.messages.append({'role':'user','content':'Return JSON.'})
        from application_state.agent_conversation.native_plan_work_view import selection_only
        limited = self.shared and selection_only(turn.graph_context_execution)
        retained_dialogue, history = None, []
        if pi_project is None and not limited:
            from application_state.agent_conversation.retained_conversation import dialogue_messages
            retained_dialogue = dialogue_messages(turn.graph_context_execution) if self.shared else None
            history = retained_dialogue if retained_dialogue is not None else [
                {"role": item["role"], "content": canonical_bytes(
                    {"conversation": item["content"], **({"proposed_work": item["proposed_work"]}
                     if item["role"] == "assistant" and "proposed_work" in item else {})}).decode()}
                for item in dialogue
            ]
            self.messages = history + self.messages
        self.prompt_components = None
        task = (_conversation_response_task(adapter._broker_execution())
                if self.shared and getattr(rules, 'authoring', None) is None else None)
        # Mixed Rules may reorder segments at completion. Only the ordered
        # top-level answer schema has an unambiguous live prose projection.
        from .build_construction_stream import reply_sink

        ordered_plan_discussion = (
            self.shared and receipt.work_context.surface_id == "plan"
            and task in ("answer", "plan_contextual_discussion")
            and self.provider_work.get("requested_work") == "discuss"
        )
        ordered_discussion = self.shared and receipt.work_context.surface_id in {"play", "world"} and task == "answer"
        self._reply_sink = (
            reply_sink.get() if not rule_frame.lookups
            and (task in ("build_discussion", "scoped_discussion") or ordered_plan_discussion or ordered_discussion)
            and "answer_segments" in self.output_format["schema"].get("properties", {}) else None
        )
        # Plan writers share the same prepared-request boundary. Only the
        # ordered discussion paths above may send text before validation.
        self._ready_sink = (reply_sink.get() if self.shared and (
            receipt.work_context.surface_id == "plan" or (
                receipt.work_context.surface_id == "world" and getattr(rules, "authoring", None) is not None))
                            else self._reply_sink)
        single_variant_base = self.shared and variant_format and len(variant_sources(self.work_frame)) == 1
        from application_state.agent_conversation.writer_evidence_selection import native_conversation_terminal

        conversation_draft = (self.shared and native_conversation_terminal(turn) is not None
            and self.provider_work.get("build_work", {}).get("requested_work", {}).get("requested_work") == "review_lore_page_from_conversation")
        default_effort = "medium" if single_variant_base else "none" if conversation_draft else "low"
        self.reasoning_effort = _discussion_reasoning_effort(
            default_effort, shared=self.shared,
            provider_work=self.provider_work if self.shared else None,
            rules_active=bool(rule_frame.lookups),
            authoring=getattr(rules, 'authoring', None) is not None,
            task=task, evidence=self.provider_frame if self.shared else None,
        )
        if task is not None:
            from application_state.agent_conversation.response_prompt import compose_response_prompt
            from application_state.agent_conversation.revision_objective import response_guidance
            from application_state.agent_conversation.native_plan_opening import graph_save_readback
            from application_state.agent_conversation.surface_action_catalog import has_graph_guidance, requested_accent
            from application_state.agent_conversation.adventure_reservation import suggestion_opening
            from application_state.agent_conversation.build_reservation import build_opening
            from application_state.agent_conversation.conversation_drafts import editable_chat_requested
            from application_state.agent_conversation.build_related_pages import RECAP_ROLE
            related = self.provider_work.get("related_authored_pages") or {}
            recap_pages = (receipt.work_context.surface_id == "world" and related.get("role") == "see_each_page"
                           and any(page.get("role") == RECAP_ROLE for page in related["pages"]))
            from application_state.agent_conversation.evidence_selection import indexed, selected_sessions
            prompt = compose_response_prompt(
                session_selection=selected_sessions(self.provider_work),
                recap_pages=recap_pages, page_selection=indexed(self.provider_work),
                answer_schema=self.output_format["schema"],
                build_review=("placed" if "build_suggestion" in self.proof else "chat")
                    if self.shared and receipt.work_context.surface_id == "world"
                    and build_opening(turn.graph_context_execution) is not None else None,
                accent_preview=requested_accent(turn.graph_context_execution) if self.shared else None,
                editable_chat=(self.shared and receipt.work_context.surface_id == "world"
                               and editable_chat_requested(turn.graph_context_execution)),
                suggestion_unavailable=(self.shared and receipt.work_context.surface_id == "world"
                    and suggestion_opening(turn.graph_context_execution) is not None),
                graph_guidance=(self.shared and not rule_frame.lookups
                    and task in {"answer", "plan_contextual_discussion", "build_discussion", "scoped_discussion"}
                    and has_graph_guidance(turn.graph_context_execution)),
                prior_dialogue=bool(history or self.provider_work.get("dialogue_reference")),
                graph_save_readback=bool(not rule_frame.lookups and graph_save_readback(turn.graph_context_execution, self.provider_work)),
                revision_reply=response_guidance(turn.graph_context_execution),
                world_discussion=receipt.work_context.surface_id == "world",
                direct_dialogue=direct_dialogue,
                completed_sessions=bool(self.provider_work.get("completed_sessions")),
                session_records=(self.provider_work.get("completed_sessions") or {}).get("records", ()),
                world_sheets=receipt.work_context.surface_id == "world" and bool(self.provider_work.get("saved_statblocks")),
                run_discussion=ordered_discussion and receipt.work_context.surface_id == "play",
                plan_discussion=ordered_plan_discussion, revision_offers=format_version in (12, 13),
                task=task, current_draft=self.provider_work.get("current_draft"),
                saved_work=self.provider_work.get("saved_work") if receipt.work_context.surface_id == "world" else None,
                rules_instructions=RULES_INSTRUCTIONS if rule_frame.lookups else None,
                related_page_instructions=None if recap_pages else _page_response_guidance(self.provider_work),
                single_variant_base=single_variant_base,
                build_clarification_choices=(self.shared and task == 'clarify'
                                             and receipt.work_context.surface_id == 'build'),
                build_source_status=(type(turn.graph_context_execution.policy.action) is NativeBuildActionV1
                                     and task in ('answer', 'build_discussion', 'scoped_discussion')))
            from .world_experiment import writer_prompt
            prompt = writer_prompt(getattr(adapter, "trace", None), prompt)
            if self.creative_recall is not None:
                from application_state.agent_conversation.creative_recall import guidance as recall_guidance
                from application_state.agent_conversation.response_prompt import ResponsePrompt, ResponsePromptComponent
                prompt = ResponsePrompt((*prompt.components, ResponsePromptComponent(
                    "creative_reference", *recall_guidance(self.provider_work["creative_reference"]))))
            # A first answer can choose a source instead of writing prose.
            # Only a writer with no remaining tool choice may see the preference.
            if receipt.work_context.surface_id == "world" and not self._first_offer:
                from application_state.agent_conversation.direction_binding import bind
                prompt, self.creative_direction = bind(prompt, adapter, execution, self._resumed_writer)
            self.instructions = prompt.instructions
            self.prompt_components = prompt.manifest()  # Host-only inspectability.
        else:
            from application_state.agent_conversation.surface_evidence_answer import PLAN_INSTRUCTIONS, BODY_INSTRUCTIONS
            instructions = INSTRUCTIONS.replace(EVIDENCE_INSTRUCTIONS,
                BODY_INSTRUCTIONS if isinstance(adapter.fence.turn.graph_context_receipt, t.PlanSourceContextReceiptV1) else PLAN_INSTRUCTIONS)
            instructions = instructions.replace('exact block_handle', 'exact selection_id')
            if isinstance(adapter.fence.turn.graph_context_receipt, t.PlanSourceContextReceiptV1):
                instructions = instructions.replace('native_source_claim uses its selected section_handles',
                    'native_body_claim uses its selected excerpt_handles')
            if (self.work_frame if self.shared else self.frame).get('requested_work') == 'clarify':
                instructions += '\nAsk the specific clarifying question needed to resolve the intended work or destination. Keep it in conversation; do not draft the page yet.'
            if getattr(rules,'authoring',None) is not None:
                instructions=instructions.replace('Answer the current co-GM question directly using relevant supplied material.',
                    'Write the requested Plan fragment using the current page and relevant supplied material.')
                instructions=instructions.replace('For image grounding give a coherent visual brief and unresolved composition question;\nprepare an image_prompt only when requested. No edit or generation happened.\n','')
                instructions += '\n' + AUTHORING_INSTRUCTIONS
            if isinstance(adapter.fence.turn.graph_context_receipt, t.PlanNativeContextReceiptV1):
                from application_state.agent_conversation.native_plan_statements import INSTRUCTIONS as STATEMENT_INSTRUCTIONS
                from application_state.agent_conversation.native_plan_statements import POLICY as STATEMENT_POLICY
                from application_state.agent_conversation.surface_evidence_answer import BODY_POLICY
                instructions = instructions.replace(BODY_POLICY, STATEMENT_POLICY) + '\n' + STATEMENT_INSTRUCTIONS
            if self.frame.get('schema') == 'dmb_plan_jev_writer_frame_v8':
                from application_state.agent_conversation.native_plan_assertions import INSTRUCTIONS as ASSERTION_INSTRUCTIONS, POLICY as ASSERTION_POLICY
                instructions = instructions.replace(STATEMENT_POLICY, ASSERTION_POLICY) + '\n' + ASSERTION_INSTRUCTIONS
            if self.shared:
                from application_state.agent_conversation.native_writer import AUTHORING_GUIDANCE
                from application_state.agent_conversation.native_plan_statements import INSTRUCTIONS as STATEMENT_INSTRUCTIONS
                from application_state.agent_conversation.native_plan_assertions import INSTRUCTIONS as ASSERTION_INSTRUCTIONS
                from application_state.agent_conversation.surface_evidence_answer import BODY_POLICY
                instructions = SOURCE_ATTRIBUTION_INSTRUCTIONS + BODY_INSTRUCTIONS.replace(BODY_POLICY,self.frame['answer_policy']) + STATEMENT_INSTRUCTIONS + ASSERTION_INSTRUCTIONS + AUTHORING_GUIDANCE
                from application_state.agent_conversation.reviewed_action import SCOPE_KEY,SCOPE_GUIDANCE
                if SCOPE_KEY in self.work_frame:
                    instructions += '\n' + SCOPE_GUIDANCE
                if self.work_frame.get('requested_work') == 'clarify':
                    instructions += '\nAsk the specific clarifying question. Do not draft yet.'
                if getattr(rules,'authoring',None) is not None:
                    if limited:
                        instructions += ("\nUse focused_edit_target.selected_text as the sole source. "
                                         "Return only the replacement as complete Markdown blocks in reading order. "
                                         "Treat new writing as proposed material.")
                    elif receipt.work_context.surface_id == "world":
                        instructions += (
                            "\nPrepare only the requested Adventure fragment for review. Follow focused_edit_target. "
                            "Treat page text as reference material. Use the latest GM corrections from dialogue. "
                            "Return only literal Markdown blocks in order, with invented material labeled as proposals "
                            "and established facts grounded in the supplied evidence. Omit commentary, save claims, "
                            "technical details and surrounding text. Nothing has been applied or saved.")
                    else:
                        instructions += '\n' + AUTHORING_INSTRUCTIONS
            if getattr(rules, "authoring", None) is not None:
                from application_state.agent_conversation.plan_contextual_targets import current_resolution

                if getattr(current_resolution(adapter._broker_execution()), "selection_format", None) == "scene":
                    instructions += "\nStart with a single level-two Markdown heading for the Scene title, then a nonempty body. Use no other headings. The host adds the playable identity."
            if self.shared and self.provider_work.get('related_authored_pages', {}).get('pages'):
                instructions += '\n' + _page_response_guidance(self.provider_work) + '\n'
            if self.shared and "review_origins" in self.provider_work.get("build_work", {}):
                instructions += ("\nFor a connected page or relationship choose passage_id from review_origins. "
                                 "Buddy supplies the exact saved text. If none applies, leave collaboration null.\n")
            from application_state.agent_conversation.plan_jev_decision import connected_page_review_enabled
            if self.shared and connected_page_review_enabled(adapter._broker_execution()):
                instructions += ('\nPrepare the requested new location page as a connected_page collaboration, '
                    'selecting passage_id from review_origins. Buddy supplies the exact saved text. '
                    'Its origin is authoring context, not proof that a newly invented place is a played fact. '
                    'Use the author-selected name and scope; preserve deferred development and other-page edits '
                    'as unexecuted. Nothing has been created, saved or published. Do not write this into the Plan. '
                    'If no included saved page can supply the origin, leave collaboration null and explain what '
                    'is needed rather than inventing a quote.\n')
            destination = self.provider_work.get("build_work", {}).get("lore_page_destination") if self.shared else None
            if destination is not None:
                from application_state.agent_conversation.lore_page_review import explicit_blank_lore_page

                if not explicit_blank_lore_page(destination["instruction"]):
                    instructions += "\n" + LORE_PROPOSAL_GUIDANCE
                work = self.provider_work["build_work"]["requested_work"]
                if work["requested_work"] == "review_lore_page_from_conversation":
                    instructions += (
                        "\nBuild the review from the preceding discussion in three parts. "
                        "For cited facts, retain the handle paired with the specific prior claim and verify "
                        "the exact passage supports your wording. For relevant creative directions already "
                        "discussed by the author or described as existing draft material, use separate "
                        "invented_idea proposals. Preserve their tentative status and introduce no new ideas. "
                        "In open_questions, retain material unresolved identities, motives, and relationships, "
                        "including open relationships named in a proposal. Retain the alternatives already discussed. "
                        "If there is too little material to draft accurately, leave the proposal empty and "
                        "surface the specific gap for the author."
                    )
            if self.shared:
                fragment_scope = self.work_frame.get('focused_edit_target', {}).get('fragment_scope')
                if fragment_scope is not None:
                    instructions += '\n' + fragment_scope['instruction']
            self.instructions = '\n\n'.join((BUDDY_SYSTEM_PROMPT, instructions,
                RULES_INSTRUCTIONS if rule_frame.lookups else '')) + ('' if self.shared or getattr(rules,'authoring',None) is not None else IMAGE_DIRECTION_INSTRUCTIONS)
            if single_variant_base:
                from application_state.agent_conversation.response_prompt import VARIANT_BASE

                self.instructions += "\n" + VARIANT_BASE.text
        if retained_dialogue is not None:
            self.instructions += (
                    '\nThe supplied dialogue is chronological. Preserve later corrections and '
                    'retractions over earlier proposals. Retained authored context is an exact '
                    'historical read or working draft, not the current saved page or played truth. '
                    'Use its relevant setting details with clear attribution, separately from '
                    'later invented directions and unresolved questions. Do not omit supplied '
                    'context because it was absent from an earlier assistant summary. Native '
                    'passages are already supplied; select their offered handles without '
                    'claiming a new search or inventing citations.'
                )
        self._initialize_dispatch(adapter)

    def _initialize_dispatch(self, adapter):
        if self.prompt_components is None:
            from .world_experiment import writer_prompt
            writer_prompt(getattr(adapter, "trace", None), None)
        self.model = adapter._broker_execution().policy.provider_roles.writer.model
        from .world_experiment import stage_settings
        profile = stage_settings(getattr(adapter, "trace", None))
        if profile and profile.writer_effort:
            if self.prompt_components is None:
                raise ValueError("Writer effort requires a composed response")
            self.reasoning_effort = profile.writer_effort
        self.prepared = self.authorization = self.call = self.received_event = self._sdk_prepared = None
        self._usage_recorded = False
        self._draft_capture_attempted = False
        self.output_limit_exceeded = False
        self.target_changed = False

    def _note_timing(self, milestone: WriterTimingMilestone, *, receive_ms=None) -> None:
        trace = getattr(self.adapter, "trace", None)
        if self.shared and trace is not None and self.authorization is not None:
            try:
                trace.observe_writer_timing(milestone, receive_ms=receive_ms,
                    attempt_id=str(self.authorization.provider_attempt_id),
                    authorization_id=str(self.authorization.event_id), streaming=self._reply_sink is not None)
            except Exception:
                # Timing never changes writer authorization, delivery or recovery.
                pass

    @property
    def _pi_direct(self):
        # A recovered authorization must keep its original wire dialect.
        return self._pi_input_sha256 is not None or getattr(self._resumed_writer, "pi_direct", None) is True

    @property
    def _first_offer(self):
        from application_state.agent_conversation.first_read import eligible
        if self._resumed_writer is not None:
            return self._resumed_writer.first_read_offer is True
        return self._pi_direct and eligible(self.adapter.fence.turn.graph_context_execution)

    def _expected_request(self):
        from application_state.agent_conversation.first_read import MAX_OUTPUT, tools
        optional = self._first_offer
        from application_state.agent_conversation.native_writer import output_request_fields

        if self._pi_input_sha256 is not None and canonical_sha256(self.messages) != self._pi_input_sha256:
            raise ValueError("Pi writer input changed after validation")
        return {'model': self.model, 'input': self.messages, 'instructions': self.instructions,
            **output_request_fields(self.output_reserve or (MAX_OUTPUT if optional else 0)), 'text': {'format': self.output_format},
            'tools': tools() if optional else [], 'stream': self._reply_sink is not None,
            **({'parallel_tool_calls': False, 'store': False} if self._pi_direct else {}),
            'reasoning': {'effort': self.reasoning_effort}, 'service_tier': 'fast'}

    async def _pi_answer(self, gate, transport, api_key, preview):
        from generationengine.tool_turn import AnswerFormat, Message, ToolTurn, generate_tool_turn

        from generationengine.tool_turn import ToolDefinition
        from application_state.agent_conversation.first_read import READ, MAX_OUTPUT
        optional = self._first_offer
        turn = ToolTurn(model=self.model, instructions=self.instructions,
            tools=(ToolDefinition(**READ),) if optional else (),
            messages=tuple(Message(**m) for m in self.messages),
            answer_format=AnswerFormat(name=self.output_format["name"], parameters=self.output_format["schema"]),
            max_output_tokens=self.output_reserve or (MAX_OUTPUT if optional else None), reasoning_effort=self.reasoning_effort, service_tier="fast")
        # GE sanitizes SDK exceptions. Retain our own pre-network refusal locally.
        from generationengine import GenerationEngineError
        from generationengine.text_dispatch import TextDispatchGate
        refusal = None

        async def admit(prepared):
            nonlocal refusal
            try:
                return await gate.authorize(prepared)
            except Exception as exc:
                refusal = exc
                raise

        try:
            return await generate_tool_turn(turn, gate=TextDispatchGate(admit, gate.record),
                transport=transport, api_key=api_key, on_delta=preview.delta if preview else None)
        except GenerationEngineError:
            if refusal is not None:
                raise refusal from None
            raise

    def authorize(self, prepared):
        from generationengine.text_dispatch import PreparedTextDispatch
        from .agent_turn_service import _json_node_count, _require_fresh_execution_append
        if (self.prepared is not None or self.adapter.failure is not None
                or getattr(self.adapter, "_build_native_acquisition_services", None) is not None
                or getattr(self.adapter, "_plan_graph_read_services", None) is not None):
            return False
        measure = getattr(getattr(self.adapter, "trace", None), "measure_host_work", nullcontext)
        with measure("writer_wire_validation"):
            if (not isinstance(prepared, PreparedTextDispatch)
                    or (prepared.provider, prepared.model, prepared.api_mode, prepared.method, prepared.url)
                    != ('openai', self.model, 'responses', 'POST', 'https://api.openai.com/v1/responses')
                    or len(prepared.body) != prepared.body_size or sha256(prepared.body).hexdigest() != prepared.body_sha256):
                raise ValueError('Plan writer actual dispatch identity differs')
            a = self.adapter
            expected = self._expected_request()
            if strict_json(prepared.body.decode()) != expected:
                raise ValueError('Plan writer actual request differs from staged evidence/instructions')
        projection = self.projection
        estimate = 0 if self.shared else len(prepared.body) + 64 * (1 + _json_node_count(expected))
        if not self.shared and self.context_limit is not None and estimate + self.output_reserve > self.context_limit:
            raise WriterCapacityError('Plan writer exceeds the existing provider context allowance. The request is retained; the writing provider was not called. Narrow the requested context before retrying.',
                code='build_writer_context_over_budget', actual=estimate+self.output_reserve, limit=self.context_limit)
        if self.shared:
            from application_state.errors import ApplicationStateConflictError
            if getattr(self, "provider_work", None) and (
                self.creative_recall is not None or self.creative_direction is not None or self.provider_work.get("completed_sessions")
                or a.request.world_question and self.provider_work.get("saved_statblocks")
            ):
                check = getattr(a, "authorize_saved_context", None)
                if not callable(check) or check(a.fence.turn.world_id) is not None:
                    raise ApplicationStateConflictError("World evidence access changed before writer dispatch")
            try:
                if self._resumed_writer is None:
                    event=authorize_native_writer(a,self.rules,self.proof,prepared,expected,self.provider_frame,
                        creative_direction=self.creative_direction, creative_recall=self.creative_recall,
                        prompt_components=self.prompt_components,
                        composed_build_work=self._composed_build_work, prior_empty_wording=self.prior_empty_wording,
                        compact_plan_editor_prose=self.compact_plan_editor_prose,
                        compact_plan_graph_qualifications=self.compact_plan_graph_qualifications,
                        deduplicate_plan_recap_prose=self.deduplicate_plan_recap_prose)
                    admitted = prepared
                else:
                    event = self._resumed_writer
                    admitted = replace(prepared, attempt_id=str(event.provider_attempt_id))
                    self._revalidate_unstarted_writer(admitted, event)
            except ApplicationStateConflictError:
                self.target_changed=self.rules.authoring is not None
                raise
            self.prepared, self.authorization, self._sdk_prepared = admitted, event, prepared
            self._composed_build_work = None
            from .world_observation import provider
            provider("writer", self, admitted, sdk_attempt_id=str(prepared.attempt_id),
                     pi_direct=getattr(event, "pi_direct", None),
                     components=self.prompt_components)
            self._note_timing("ready")
            return True
        native_plan = isinstance(a._broker_receipt(), t.PlanNativeContextReceiptV1)
        from application_state.agent_conversation.native_plan_assertions import NativePlanQueryV2
        assertions = native_plan and isinstance(a._broker_receipt().native_query, NativePlanQueryV2)
        writer_type = t.PlanNativeWriterAuthorizedV2 if assertions else t.PlanNativeWriterAuthorizedV1 if native_plan else t.PlanJevWriterAuthorizedV2
        event = writer_type(kind='plan_native_writer_authorized_v2' if assertions else 'plan_native_writer_authorized_v1' if native_plan else 'plan_jev_writer_authorized_v2', event_id=uuid4(),
            sequence=len(a._broker_execution().events) + (1 if isinstance(a._broker_receipt(), t.PlanSourceContextReceiptV1) else 0),
            provider_attempt_id=UUID(prepared.attempt_id),
            envelope_sha256=prepared.body_sha256, serializer_version='openai-sdk-json-v1',
            provider='openai', model=self.model, api_mode='responses', tool_schema_sha256=sha256(b'[]').hexdigest(),
            input_accounting_kind='conservative_upper_bound', input_estimator=a.budget['estimator'],
            input_tokens=estimate, output_token_reserve=self.output_reserve,
            frame_sha256=canonical_sha256(projection.frame), included_graph_event_ids=list(projection.graph_event_ids),
            included_source_read_event_ids=[e.event_id for e in a._broker_execution().events
                if isinstance(e, t.ValidatedSourceReadEventV2) and e.event_id in projection.source_event_ids],
            included_source_reuse_event_ids=[e.event_id for e in a._broker_execution().events
                if isinstance(e, t.SourcePassageReuseEventV1) and e.event_id in projection.source_event_ids], included_assertion_ids=list(projection.assertion_ids),
            included_relationship_ids=list(projection.relationship_ids), included_evidence_ref_ids=list(projection.evidence_ref_ids),
            **({'native_assertion_read_event_ids': [e.event_id for e in a._broker_execution().events
                if isinstance(e, t.NativePlanAssertionReadObservedV1)]} if assertions else {}),
            **({'native_statement_read_event_ids': [e.event_id for e in a._broker_execution().events
                if isinstance(e, t.NativePlanStatementReadObservedV1)]} if native_plan else {}))
        view = {'provider':'openai','model':self.model,'apiMode':'responses','payloadJson':prepared.body.decode(),
                'payloadSha256':prepared.body_sha256,'payloadUtf8Bytes':prepared.body_size}
        from application_state.errors import ApplicationStateConflictError
        try:
            a.turn = _require_fresh_execution_append(a.fence.append('authorize_plan_jev_writer','authorization',event,
                producer_proof={'prepared_request_json':view['payloadJson'],'evidence':self.proof},
                **({'authoring_reservation':{'action_id':self.rules.authoring[0].action_id,'capture':self.rules.authoring[1]}}
                    if getattr(self.rules,'authoring',None) is not None else {})))
        except ApplicationStateConflictError:
            self.target_changed = getattr(self.rules, 'authoring', None) is not None
            raise
        a.last_provider_attempt_id = event.provider_attempt_id
        self.rules.authorize(view)
        a._capture_prepared_prompt(view, event)
        from application_state.agent_conversation.session_citation_labels import producing_session_titles
        from application_state.agent_conversation.surface_source_answer import producing_passages
        passages, source_partial = producing_passages(a.turn, event, view["payloadJson"])
        from application_state.agent_conversation.native_source_answer import producing_sections
        from application_state.agent_conversation.surface_evidence_answer import producing_authored, require_current_policy
        from application_state.agent_conversation.plan_source_context import capability_bases
        from application_state.agent_conversation.native_corpus import producing_bodies, body_input_partial
        from application_state.agent_conversation.native_plan_statements import producing_reads, input_partial
        from application_state.agent_conversation.native_plan_assertions import producing_reads as assertion_reads, input_partial as assertion_partial
        graph = capability_bases(a._broker_receipt()).graph
        a.build_claim_evidence[event.provider_attempt_id] = PlanClaimEvidence(event.provider_attempt_id,
            event.envelope_sha256, a._broker_execution().context_receipt_sha256,
            graph.graph_authority.graph_revision if graph is not None else None, projection.closures,
            producing_session_titles(a.turn, event, view["payloadJson"]), passages, source_partial or body_input_partial(a._broker_execution()) or input_partial(a.turn) or assertion_partial(a.turn),
            producing_authored(a.turn, event, view["payloadJson"]), require_current_policy(a.turn, event, view["payloadJson"]),
            producing_sections(a.turn,event,view["payloadJson"]), producing_bodies(a.turn,event,view["payloadJson"]),
            producing_reads(a.turn,event,view["payloadJson"]),
            native_assertions=assertion_reads(a.turn,event,view["payloadJson"]))
        self.prepared, self.authorization, self._sdk_prepared = prepared, event, prepared
        return True

    def _capture_request(self, output, received):
        from generationengine.tool_turn import ToolCall
        from application_state.agent_conversation.first_read import FirstRead
        from .native_rules_capture import NativeToolReply

        if not isinstance(output, ToolCall) or not self.authorization.first_read_offer or received is None:
            raise ValueError("Unbound first read")
        call = FirstRead(provider_attempt_id=self.authorization.provider_attempt_id, **output.model_dump())
        request_id = f"generationengine:{self.prepared.attempt_id}"
        if not self.adapter.record_lifecycle(dict(transition="response_received", statusCode=received.http_status,
                runtimeApiRequestId=request_id, responseSha256=sha256(call.raw().encode()).hexdigest())):
            raise ValueError("Unacknowledged first read")
        tool = NativeToolReply(call.call_id, call.name, call.arguments, sha256(call.arguments.encode()).hexdigest())
        reply = NativeProviderReply(str(self.rules.native.authorization_id), request_id,
            "openai", self.model, "responses", self.prepared.body_sha256, "tool_calls", "tool_calls",
            None, None, 0, (tool,))
        if not self.rules.capture_reply(reply):
            raise ValueError("Unacknowledged research outcome")
        return call

    def _revalidate_unstarted_writer(self, prepared, event):
        from application_state.errors import ApplicationStateConflictError
        from application_state.agent_conversation.native_execution import uses_build_source_observation
        from application_state.agent_conversation.writer_evidence_selection import anchored_reference_terminal

        adapter = self.adapter
        execution = adapter._broker_execution()
        if execution.events[-1] != event or prepared.body_sha256 != event.envelope_sha256:
            raise ApplicationStateConflictError('Reclaimed writer differs from its exact unstarted request')
        view = dict(provider=prepared.provider, model=prepared.model, apiMode=prepared.api_mode,
            payloadJson=prepared.body.decode(), payloadSha256=prepared.body_sha256, payloadUtf8Bytes=prepared.body_size)
        pending = uses_build_source_observation(execution)
        authority = ({'authorize_current_access': adapter.pending_build_access, 'resume_unstarted': True} if pending
                     else {'anchored_reference_access': adapter.build_intent_access}
                     if anchored_reference_terminal(execution) is not None else {})
        if getattr(event, "creative_recall", None) is not None:
            from .world_experiment import creative_access
            authority["creative_access"] = creative_access(adapter)
        if getattr(event, "build_suggestion", None) is not None:
            authority["build_suggestion_access"] = adapter.authorize_saved_context
        if getattr(event, "adventure", None) is not None:
            action, target = self.rules.authoring
            authority["authoring_reservation"] = {"action_id": action.action_id, "capture": target}
        turn, fresh, committed_rules = adapter.fence.append(
            'authorize_pending_build_writer' if pending else 'authorize_native_writer', 'authorization', event,
            expected_rules_revision=self.rules.native.record.revision, prepared_request_json=view['payloadJson'],
            work_proof=self.proof, **authority)
        if fresh is not False:
            raise ApplicationStateConflictError('Reclaimed writer unexpectedly created a second authorization')
        adapter.turn = turn
        adapter.last_provider_attempt_id = event.provider_attempt_id
        if pending:
            adapter._prepared_build_writer = prepared
        self.rules.authorize(view, committed_rules=committed_rules)
        prompts = [row for row in adapter.context_capture.trace.observations
                   if row.kind == 'prompt_reference' and row.provider_attempt_id == event.provider_attempt_id]
        if not prompts:
            adapter._capture_prepared_prompt(dict(view, components=self.prompt_components), event)
        elif len(prompts) != 1 or prompts[0].payload_sha256 != event.envelope_sha256:
            raise ValueError('Reclaimed writer has a different protected prompt')

    def record(self, event):
        if self.prepared is None or event.request != self._sdk_prepared: return False
        transition = {'sending':'sdk_entered','response_received':'response_received',
            'known_not_sent':'known_not_sent','outcome_unknown':'outcome_unknown'}.get(event.outcome)
        if self.shared and transition == 'response_received':
            # HTTP receipt precedes SDK parsing. Keep APP uncertain until the
            # actual complete selected text can acknowledge its exact digest.
            if self.received_event is not None:
                return False
            self.received_event=event
            return True
        acknowledged = transition is not None and self.adapter.record_lifecycle({'transition':transition,
            'statusCode':event.http_status,'runtimeApiRequestId':f'generationengine:{self.prepared.attempt_id}'})
        if acknowledged and transition == 'sdk_entered':
            self.call = {'provider':'openai','requested_model':self.model,
                'runtime_api_request_id':f'generationengine:{self.prepared.attempt_id}',
                'status':'error','usage':{'status':'unavailable'}}
            self.calls.append(self.call)
        return acknowledged

    def capture(self, result, response, provider):
        if self.prepared is None:
            raise _ReplyRejected('plan_writer_response_incomplete', 'Plan writer has no complete exact SDK reply')
        raw=selected_writer_text(result,response,provider,self.model)
        if self.shared:
            received,self.received_event=self.received_event,None
            return capture_native_reply(self.adapter,self.rules,self.prepared,received,raw)
        native = self.rules.native
        reply = NativeProviderReply(str(native.authorization_id), f'generationengine:{self.prepared.attempt_id}',
            'openai',self.model,'responses',self.prepared.body_sha256,'stop','answered',raw,sha256(raw.encode()).hexdigest(),len(raw.encode()),())
        if not self.rules.capture_reply(reply):
            raise _ReplyRejected('plan_writer_native_capture_unacknowledged',
                'Plan writer reply capture was not acknowledged')
        return reply

    def capture_draft(self, response, *, selected_text=None):
        """Retain actual output; contextual proof uses the SDK-selected final."""
        text = selected_text if selected_text is not None else getattr(response, "output_text", None)
        if (not self._draft_capture_attempted and self.authorization is not None
                and isinstance(text, str) and text):
            self._draft_capture_attempted = True
            self.adapter.context_capture.answer_draft(
                text, producing_provider_attempt_id=self.authorization.provider_attempt_id)

    def observe(self, observation, *, status):
        if self.call is None or observation is None: return
        counts={'input_tokens':observation.input_tokens,'output_tokens':observation.output_tokens}
        usage={'status':'reported' if any(v is not None for v in counts.values()) else 'unavailable',**counts}
        for field in ('cached_input_tokens', 'reasoning_tokens'):
            value = getattr(observation, field, None)
            if value is not None: usage[field] = value
        if observation.input_tokens is not None and observation.cached_input_tokens is not None:
            usage['uncached_input_tokens'] = observation.input_tokens - observation.cached_input_tokens
        if all(v is not None for v in counts.values()): usage['total_tokens']=sum(counts.values())
        self.call.update(status=status,response_model=observation.response_model,usage=usage,
            request_summary={'reasoning_effort': self.reasoning_effort})

    async def deliver(self, *, transport=None, api_key=None):
        from application_state.agent_conversation.rules_authority_reads import MixedCompletedTurnV1

        from .pi_world_loop import RevisionReassessment
        completed = await self.run(transport=transport, api_key=api_key)
        from application_state.agent_conversation.first_read import FirstRead
        if isinstance(completed, (RevisionReassessment, FirstRead)):
            return completed
        self.adapter.turn = completed.envelope if isinstance(completed, MixedCompletedTurnV1) else completed
        return completed

    async def run(self, *, transport=None, api_key=None):
        trace = getattr(self.adapter, "trace", None)
        measure_storage = getattr(trace, "measure_app_storage", nullcontext)
        measure = getattr(trace, "measure_host_work", nullcontext)
        sdk_preparation = ExitStack()
        original_transport = transport
        with measure("writer_client_setup"):
            from generationengine import GenerationClient, TextRequest
            from generationengine.text_dispatch import TextDispatchGate
            from application_state.agent_conversation.native_build_work_view import VARIANT_PASSAGE_FORMATS

            async def authorize(prepared):
                # Authorization receives the actual SDK request, before network entry.
                sdk_preparation.close()
                return self.authorize(prepared)
            async def record(event): return self.record(event)
            wire = None
            if trace is not None and self.shared:
                transport = wire = _ObservedWriterTransport(transport or _writer_transport(),
                    self._note_timing, streaming=self._reply_sink is not None)
            options = {'dispatch_gate':TextDispatchGate(authorize,record),'transport':transport}
            if api_key is not None: options['api_key'] = api_key
            preview = None
            if self._reply_sink is not None:
                from .build_reply_writer import BuildAnswerObserver

                options["sdk_event_observer"] = preview = BuildAnswerObserver(self._reply_sink,
                    first_answer_delta=lambda: self._note_timing("first_answer_delta",
                        receive_ms=wire.receive.elapsed_ms if wire and wire.receive else None),
                    first_preview=lambda: self._note_timing("first_preview"))
            projected = self._pi_direct
            provider = client = None
            if not projected:
                provider = PlanWriterProvider(**options)
                client = GenerationClient(text_providers={'openai':provider})
        started = perf_counter()
        stage = self.failure_stage = "generation"
        try:
            with sdk_preparation:
                sdk_preparation.enter_context(measure("writer_sdk_preparation"))
                if projected:
                    if self._ready_sink is not None:
                        self._ready_sink(None)
                    result = await self._pi_answer(options["dispatch_gate"], transport, api_key, preview)
                else:
                    request = TextRequest(provider='openai',model=self.model,
                        user_prompt=json.dumps(self.messages,ensure_ascii=False),system_prompt=self.instructions,
                        temperature=None,reasoning_effort=self.reasoning_effort,max_output_tokens=self.output_reserve or None,
                        json_schema=self.output_format['schema'],schema_name=self.output_format['name'],
                        # Passage review can take longer than the default writer deadline.
                        deadline_ms=120_000 if self.output_format['name'] in VARIANT_PASSAGE_FORMATS else None,
                        max_conformance_retries=0,max_transport_retries=0)
                    if self._ready_sink is not None:
                        self._ready_sink(None)
                    if self._reply_sink is None:
                        result = await client.generate_structured(request)
                    else:
                        from .build_reply_writer import generate_build_reply

                        result = await generate_build_reply(client, request)
            self._note_timing("sdk_result")
            self.observe(result.observation,status='ok')
            if self.call is not None and provider is not None and provider.actual_response is not None:
                self.call['response_service_tier'] = provider.actual_response.service_tier
            stage = 'draft'
            if not self.shared:
                with measure_storage("writer_draft_capture"):
                    self.capture_draft(provider.actual_response)
            stage = self.failure_stage = 'capture'
            with measure_storage("writer_reply_capture"):
                if projected:
                    if (result.observation.response_model != self.model
                            or not self.prepared or result.observation.provider_attempt_count != 1
                            or result.observation.retry_count != 0 or result.observation.state.value != "completed"):
                        raise _ReplyRejected("plan_writer_response_identity_mismatch", "Invalid Pi terminal")
                    received, self.received_event = self.received_event, None
                    if not isinstance(result.output, str):
                        return self._capture_request(result.output, received)
                    reply = capture_native_reply(self.adapter, self.rules, self.prepared, received, result.output)
                else:
                    reply = self.capture(result,provider.actual_response,provider)
            self._note_timing("reply_captured")
            from application_state.agent_conversation import revision_output
            reassess = (self.shared and self.output_format["name"] == revision_output.FORMAT
                        and self.prior_empty_wording is None and revision_output.empty_wording(reply.text))
            if self.shared and not reassess:
                with measure_storage("writer_draft_capture"):
                    from application_state.agent_conversation.native_execution import NativePlanActionV3
                    self.capture_draft(None if projected else provider.actual_response, selected_text=(reply.text
                        if projected or type(self.adapter._broker_execution().policy.action) is NativePlanActionV3 else None))
            if self.call is not None:
                with measure_storage("writer_usage_capture"):
                    self.call['duration_ms']=(perf_counter()-started)*1000
                    self.adapter.context_capture.provider_usage([self.call])
                    self._usage_recorded = True
        except BaseException as exc:
            self._note_timing("failed")
            response=None if projected else provider.actual_response
            if response is not None and getattr(response,'status',None)=='incomplete':
                self.output_limit_exceeded = getattr(getattr(response,'incomplete_details',None),'reason',None)=='max_output_tokens'
            self.observe(getattr(exc,'observation',None),status='error')
            # GE preserves the dispatch-gate cause. Reuse the host's exact safe
            # classifier instead of mistaking an unsent request for provider failure.
            from .build_failure_diagnostic import failure_code
            code = failure_code(exc)
            preparation = code in {'build_writer_context_over_budget', 'build_writer_request_over_budget', 'build_writer_accounting_unavailable'}
            self.adapter.context_capture.observe({'kind':'failure',
                'phase':'context_build' if preparation else 'provider' if stage == 'generation' else 'delivery',
                'code':code if preparation else exc.code if isinstance(exc, _ReplyRejected) else f'plan_writer_{stage}_rejected'})
            try:
                with measure_storage("writer_draft_capture"):
                    self.capture_draft(response)
            except BaseException:
                self.adapter.context_capture.observe({'kind':'failure', 'phase':'delivery',
                    'code':'plan_writer_draft_rejected'})
            raise
        finally:
            try:
                if self.call is not None and not self._usage_recorded:
                    with measure_storage("writer_usage_capture"):
                        self.call['duration_ms']=(perf_counter()-started)*1000
                        self.adapter.context_capture.provider_usage([self.call])
            finally:
                try:
                    with measure("writer_client_close"):
                        if client is not None:
                            await client.aclose()
                except BaseException:
                    self._note_timing("failed")
                    self.adapter.context_capture.observe({"kind":"failure", "phase":"delivery",
                        "code":"plan_writer_cleanup_rejected"})
                    raise
        if reassess:
            from .pi_world_loop import RevisionReassessment

            async def resume():
                original = self.provider_frame
                self.prior_empty_wording = reply.text
                with measure("writer_packet_composition"):
                    self._compose_packet(self.adapter, self.proof, self.rules, dialogue=(), measure=measure, pi_project=None)
                if self.provider_frame != original or self.output_format != revision_output.output_format(reassessing=True):
                    raise ValueError("Revision target changed during reassessment")
                return await self.deliver(transport=original_transport, api_key=api_key)

            return RevisionReassessment(resume)
        try:
            with measure_storage("writer_completion"):
                with measure("writer_claim_shutdown"):
                    final_turn = self.adapter.stop()
                    if final_turn is None:
                        raise ValueError('Plan writer lost its current completion claim')
                with measure("writer_rules_completion"):
                    completed = self.rules.complete(final_turn, reply,
                        **({"work_proof": self.proof} if self.shared else {}),
                        **({"preview": preview.normalized} if preview is not None and not preview.published else {}))
            self._note_timing("completion")
            return completed
        except BaseException:
            self._note_timing("failed")
            self.adapter.context_capture.observe({'kind':'failure', 'phase':'delivery',
                'code':'plan_writer_completion_rejected'})
            raise
