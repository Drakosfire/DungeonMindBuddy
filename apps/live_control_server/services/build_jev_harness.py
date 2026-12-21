"""Buddy parent-owned Jev Harness: unique reads, one writer, no retry fallback."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
import logging
import sys
import time
from contextlib import ExitStack, contextmanager, nullcontext
from dataclasses import dataclass
from functools import partial
from uuid import UUID, uuid4

from generationengine import GenerationClient, GenerationEngineError, TextCompleted, TextDelta, TextFailed
from generationengine.types import TextResult
from generationengine.types import (
    BinaryDecisionQuestion,
    ChoiceDecisionQuestion,
    DecisionRequest,
)
from generationengine.providers.openai_text import OpenAITextProvider
from generationengine.text_dispatch import TextDispatchGate
from application_state.agent_conversation import types as ledger
from application_state.agent_conversation.native_execution import SurfaceNativeExecutionPolicyV1, BuildPendingExecutionPolicyV1
from application_state.agent_conversation.build_authoring import completion_for_proposal
from application_state.build_proposal.types import BuildProposalOrigin, explicit_build_page_target
from apps.live_control_server.models.build_document_proposal import (
    BuildContextualProposalRequest, BuildDocumentProposalRequest,
)
from .agent_runtime import AgentRuntimeDescriptor
from .plan_jev_dispatch import decision_client, observe_jev_sdk_result
from . import build_document_proposal as proposal_owner
from . import build_jev_dispatch as decision_policy
from . import build_jev_writer as writer_policy
from .build_jev_driver import AcquisitionBinding, canonical, digest, sdk_answers, capture_draft_context
from .build_jev_transitions import (
    FrontierDisposition, FRONTIER_POLICY,
)


@dataclass(frozen=True)
class ProposalWriterProjection:
    expected_json: str
    event_sequence: int
    prior_provider_attempt_id: str | None
    authoring: bool = True
    source_only: bool = False
    source_event_ids: tuple = ()

    def kwargs(self):
        return json.loads(self.expected_json)


# Keep this pool separate from the per-turn event loop, whose shutdown joins
# its default executor. A cancelled turn can discard an in-flight read.
_BUILD_GRAPH_PREPARATION = ThreadPoolExecutor(max_workers=4, thread_name_prefix="build-graph")



class BuildJevHarness:
    idle_jev = None
    descriptor = AgentRuntimeDescriptor(
        "buddy-jev", "generationengine", "jev-one-writer", "graph"
    )

    def __init__(self, *, decision_transport=None, writer_transport=None, accounting=None, rules_capability=None, world_context=False, named_citations=False, related_pages=False):
        self.related_pages = related_pages
        self.output_limit_exceeded = False
        self.world_context = world_context
        self.named_citations = named_citations
        self.accounting = accounting
        self.rules_capability = rules_capability
        self.decision_transport, self.writer_transport = (
            decision_transport,
            writer_transport,
        )

    def run_with_provider_authorization(self, *args, **kwargs):
        raise ValueError("Jev requires the trusted Buddy parent adapter")

    @staticmethod
    def budget(request, *, accounting=None, world_context=False, named_citations=False):
        budget = decision_policy.request_budget()
        cap = request.build_write_capability
        from .build_initial_packet_codec import CODEC
        from .build_jev_compaction import CONTAINED_CODEC
        budget["buildJevActions"] = dict(
            evidence_codec=CONTAINED_CODEC,
            phase_input_policy=decision_policy.PHASE_POLICY,
            frontier_policy=FRONTIER_POLICY,
            initial_packet_codec=CODEC,
            controller_input_policy=decision_policy.CONTINUATION_POLICY,
            driver_schema="dmb_build_jev_actions_v1",
            action_capability_sha256=digest(cap.model_dump(mode="json"))
            if cap
            else None,
            allowed_surface_operations=["answer_from_sources"]
            + (["propose_build_insertion"] if cap else []),
        )
        if accounting is not None:
            # Trusted injection only. Exercise the loaded counter before any SDK send.
            accounting.estimate({"offline_preflight": "🐐 café 中文 123"})
            budget["buildJevActions"].pop("evidence_codec")
            from .build_jev_assessment_codec import CODEC as ASSESSMENT_CODEC
            budget["buildJevActions"]["assessment_codec"] = ASSESSMENT_CODEC
            budget["buildJevActions"]["controller_continuation_accounting"] = accounting.descriptor
            budget["buildJevActions"]["controller_initial_accounting"] = accounting.descriptor
            from .build_jev_transitions import JOINT_SUPPORT_POLICY, READ_BATCH_POLICY
            budget["buildJevActions"]["support_policy"] = JOINT_SUPPORT_POLICY
            budget["buildJevActions"]["writer_context_budget"] = writer_policy.role_budget()
            budget["buildJevActions"]["acquisition_policy"] = READ_BATCH_POLICY
            from application_state.agent_conversation.source_writer_output import POLICY
            budget["buildJevActions"]["source_writer_output_policy"] = POLICY
            from application_state.agent_conversation.writer_evidence_selection import POLICY as SELECTION_POLICY
            budget["buildJevActions"]["writer_selection_policy"] = SELECTION_POLICY
            from application_state.agent_conversation.build_primary_context import POLICY as PRIMARY_POLICY
            budget["buildJevActions"]["primary_work_context_policy"] = PRIMARY_POLICY
            from application_state.agent_conversation.build_primary_context import STATUS_POLICY
            budget["buildJevActions"]["writer_status_policy"] = STATUS_POLICY
        if accounting is not None and cap is not None:
            from application_state.build_proposal.types import ImageDirectionV2
            budget["buildJevActions"]["image_preparation_schema_sha256"] = digest(ImageDirectionV2.model_json_schema())
            from .build_image_writer import POLICY as IMAGE_POLICY
            budget["buildJevActions"]["image_preparation_policy"] = IMAGE_POLICY
            budget["buildJevActions"]["allowed_surface_operations"] = ["answer_from_sources", "prepare_build_image", "propose_build_insertion"]
        if world_context:
            if accounting is None:
                raise ValueError("World context requires the prepared current Build runtime")
            from application_state.agent_conversation.build_world_context import POLICY as WORLD_POLICY
            budget["buildJevActions"]["world_context_policy"] = WORLD_POLICY
        if named_citations:
            if not world_context:
                raise ValueError("Named citations require governed Build World context")
            budget["buildJevActions"]["source_citation_names_policy"] = "build_verified_source_names_v1"
        draft = request.build_draft_context
        if draft is not None:
            if not named_citations:
                raise ValueError("Working draft requires the current named Build context runtime")
            from application_state.agent_conversation.build_draft_context import POLICY as DRAFT_POLICY
            from application_state.agent_conversation.build_primary_context import DRAFT_POLICY as PRIMARY_DRAFT_POLICY
            budget["buildJevActions"]["primary_work_context_policy"] = PRIMARY_DRAFT_POLICY
            budget["buildJevActions"].update(saved_section_read_policy="exact_saved_lines_provider_capacity_v1", working_draft_context_policy=DRAFT_POLICY,
                working_draft_snapshot_sha256=draft.snapshot.snapshot_sha256,
                working_draft_context_sha256=digest(draft.model_dump(mode="json", by_alias=True)))
        return budget

    def configured_budget(self, request, *, defer_related_pages=False):
        result=self.budget(request, accounting=self.accounting, world_context=self.world_context, named_citations=self.named_citations)
        if self.related_pages and request.build_draft_context is not None:
            from .build_related_pages import discover,POLICY
            from application_state.agent_conversation.collaboration import POLICY as COLLABORATION_POLICY, CONNECTED_POLICY
            from application_state.agent_conversation.source_quote_binding import CURRENT_POLICY as QUOTE_POLICY
            result["buildJevActions"].update(related_page_context_policy=POLICY, **({} if defer_related_pages else {"related_page_catalog": discover(request)}), collaboration_output_policy=COLLABORATION_POLICY, connected_page_review_policy=CONNECTED_POLICY, source_quote_binding_policy=QUOTE_POLICY, relationship_review_policy="typed_saved_relationship_review_v1")
        if self.related_pages and request.reviewed_step is None:
            from application_state.agent_conversation.build_intentional_response import budget_fields
            result['buildJevActions'].update(budget_fields(result['buildJevActions']))
        return result

    def execute_response(self, adapter, *, owner, trace):
        from .agent_turn_http_timing import reply_projection_phase
        from .agent_turn_service import (
            AgentTurnServiceError,
            _completed_turn_replay,
            _interrupt_policy_delivery,
        )
        from apps.live_control_server.models.agent_turn import (
            AgentBuildGraphTurnResponseV1, AgentRulesTurnResponseV1,
        )
        from application_state.agent_conversation.rules_authority_reads import MixedCompletedTurnV1

        span = trace.start_phase("runtime_dispatch")
        try:
            completed = self.execute(adapter)
        except Exception as exc:
            if adapter.turn is None and not self.calls:
                logging.getLogger(__name__).exception("Build preparation failed before durable admission or provider dispatch")
            from .build_failure_diagnostic import failure_code
            recorded_failure = (exc.code if isinstance(exc, AgentTurnServiceError)
                                and exc.code == "build_contextual_query_uncertain" else failure_code(exc))
            target_unavailable = recorded_failure == "build_compose_target_unavailable"
            preserve_failure = recorded_failure in {"build_compose_target_unavailable", "build_contextual_query_uncertain"}
            trace.complete_phase(span, status="error")
            try:
                if adapter.turn is not None and not isinstance(adapter.turn, MixedCompletedTurnV1) and adapter.turn.status == "running":
                    _interrupt_policy_delivery(adapter.service, adapter.turn,
                        trace=trace,
                        output_limit_exceeded=self.output_limit_exceeded,
                        failure_code_override=recorded_failure if preserve_failure else None)
            finally:
                trace.finalize_and_log(
                    status="error",
                    model_calls=self.calls,
                    observed_model_call_count=len(self.calls),
                )
            if isinstance(exc, AgentTurnServiceError):
                raise
            if target_unavailable:
                raise AgentTurnServiceError(
                    "Buddy couldn’t identify the passage. Retry or describe which passage to revise.",
                    code="build_compose_target_unavailable", status_code=409,
                ) from exc
            if self.output_limit_exceeded:
                raise AgentTurnServiceError(
                    "Buddy stopped before finishing the reply. Your request and activity are saved.",
                    code="provider_output_limit_exceeded", status_code=503,
                ) from exc
            raise AgentTurnServiceError(
                "The Jev conversation could not complete safely. No request was replayed.",
                code="build_jev_delivery_failure",
                status_code=503,
            ) from exc
        trace.complete_phase(span)
        final_trace = trace.finalize_and_log(
            status="ok",
            model_calls=self.calls,
            observed_model_call_count=len(self.calls),
            hermes_fields={"conversation_context": "structured"},
        )
        with reply_projection_phase("fresh_reply_receipt_projection"):
            response = _completed_turn_replay(adapter.request, owner=owner, turn=completed)
        with reply_projection_phase("fresh_reply_response_dump"):
            payload = response.model_dump(mode="json", by_alias=True)
        payload["primary_work"]["revision_used"] = adapter.work.build_source.revision
        payload["answer"]["trace"] = final_trace
        if isinstance(response, AgentRulesTurnResponseV1):
            base_context = payload["rules_context"]["base_context"]
            if base_context is not None:
                base_context["delivery_replay"] = False
            unclaimed_context = payload["rules_context"]["unclaimed_context"]
            if unclaimed_context is not None:
                unclaimed_context["delivery_replay"] = False
            with reply_projection_phase("fresh_reply_response_validation"):
                return AgentRulesTurnResponseV1.model_validate_json(json.dumps(payload))
        if not isinstance(completed, MixedCompletedTurnV1) and completed.provenance.owner_reply:
            return type(response).model_validate(payload)
        payload["knowledge_context"]["delivery_replay"] = False
        with reply_projection_phase("fresh_reply_response_validation"):
            return AgentBuildGraphTurnResponseV1.model_validate(payload)

    @staticmethod
    def _settled_document(driver, turn):
        from application_state.agent_conversation.collaboration import ProposedQuestions

        completion = turn.completion
        question = (completion.answer_context_status == "clarification_required"
                    or isinstance(getattr(completion, "collaboration", None), ProposedQuestions))
        return driver.document.settle("question" if question else "committed", turn)

    def execute(self, adapter):
        with ExitStack() as stack:
            return self._execute(adapter, stack)

    def _execute(self, adapter, stack):
        self.calls, self.timings, self._inflight = [], [], {}
        self.output_limit_exceeded = False
        self.adapter = adapter
        adapter._build_jev_accounting = self.accounting
        if (self.rules_capability is not None and adapter.native_source_authority is None
                and getattr(adapter, 'pending_build_source_observation', None) is None):
            adapter.enable_rules_lookup(self.rules_capability)
        self.failure_stage = "controller_prepare"
        primary_error = False
        try:
            measure = getattr(getattr(adapter, "trace", None), "phase_before_first_jev", nullcontext)
            with measure("build_first_jev_driver_creation"):
                driver = adapter.create_build_jev_driver(with_actions=True)
            from application_state.agent_conversation.dialogue_projection import expand_dialogue, dialogue_messages
            with measure("build_first_jev_dialogue_expansion"):
                history = expand_dialogue(driver._interaction["history"])
            adapter.build_frozen_history = history
            adapter.build_history_for_inclusion = tuple(
                (UUID(item["turn_id"]), item["assistant"])
                for item in history
            )
            from application_state.agent_conversation.native_writer import recoverable_writer_handoff
            if adapter.turn is not None and recoverable_writer_handoff(adapter.turn):
                from application_state.agent_conversation.build_intentional_response import selected_action

                adapter._claim_initial(None, resume_writer_handoff=True)
                driver.selection = selected_action(adapter._broker_execution())
                driver.operation = driver.selection.operation
                return self._native_completion(adapter, driver, recovering=True)
            from application_state.agent_conversation.writer_evidence_selection import safe_reclaimable_anchored_references
            if adapter.turn is not None and safe_reclaimable_anchored_references(adapter.turn):
                from application_state.agent_conversation.build_source_free import shared_explicit_anchored_work

                adapter._claim_initial(None, resume_anchored_references=True)
                driver.selection = shared_explicit_anchored_work(adapter._broker_execution())
                driver.operation = driver.selection.operation
                adapter.last_provider_attempt_id = driver.selection.controller_attempt_id
                capture_draft_context(adapter)
                return self._native_completion(adapter, driver)
            from .conversation_opening import dispatch as dispatch_capability, registered_actions, selected
            from .pi_world_loop import document_invocation

            dialogue = list(dialogue_messages(history))
            reviewed = driver.reviewed_binding is not None
            admission = driver.selection if reviewed else driver._selection_intent
            menu = [driver.operation] if reviewed else list(next(
                q.options for q in admission.questions if q.name in ("requested_work", "operation")
            ))
            driver.document = stack.enter_context(document_invocation(
                dialogue=dialogue, question=adapter.request.message, menu=menu,
                actions=[] if reviewed else registered_actions(adapter, menu),
                basis=digest(admission.model_dump(mode="json")), trace=getattr(adapter, "trace", None)))
            if reviewed:
                driver.document.select(driver.operation, admission)
            if driver._selection_intent is not None:
                opening = self._opening_decision(adapter, driver)
                if opening is not None:
                    from application_state.agent_conversation.surface_action_catalog import opening_choice

                    def invoke(event, **options):
                        return dispatch_capability(adapter, event, dialogue, self.calls, self.decision_transport, **options)

                    work = opening_choice(opening)
                    return driver.document.select(work, opening, owner=selected(opening, work=work), invoke=invoke)
            if driver.document.binding is None:
                work = getattr(driver.selection, "requested_work", driver.selection.operation)
                driver.document.select(work, driver.selection)
            if adapter.turn is not None and adapter.turn.status == "completed":
                if getattr(driver, "replayed", False):
                    return driver.document.settle("replayed", adapter.turn)
                return self._settled_document(driver, adapter.turn)
            if getattr(driver.selection, "requested_work", None) == "place_generated_image":
                from application_state.errors import ApplicationStateError
                from . import hosted_auth
                from .agent_turn_service import AgentTurnServiceError
                from .hosted_native_graph_access import hosted_world_media_owner

                principal = adapter.native_principal
                access = adapter.build_intent_access
                owner = adapter.build_image_owner
                if principal is None or principal.role != "gm" or not owner or not callable(access):
                    raise AgentTurnServiceError(
                        "Image placement requires current World edit access.",
                        code="build_generated_image_forbidden", status_code=403,
                    )
                turn = adapter.fence.turn
                hosted = hosted_auth.deployment_environment() == hosted_auth.PRODUCTION_ENVIRONMENT
                asset_owner = hosted_world_media_owner(turn.world_id) if hosted else owner

                def admit(conn, locked_turn):
                    if access(conn, locked_turn, None) is not True:
                        raise AgentTurnServiceError(
                            "Current World access no longer permits image placement.",
                            code="build_generated_image_forbidden", status_code=403,
                        )

                try:
                    adapter.turn = adapter.service.complete_build_generated_image_turn(
                        world_id=turn.world_id, conversation_id=turn.conversation_id, turn_id=turn.turn_id,
                        expected_revision=turn.revision, owner=owner, asset_owner=asset_owner, admit=admit,
                    )
                    return self._settled_document(driver, adapter.turn)
                except ApplicationStateError as exc:
                    raise AgentTurnServiceError(
                        str(exc), code="build_generated_image_conflict", status_code=exc.status_code,
                    ) from exc
            if hasattr(driver, "image_move_opening_proof"):
                from application_state.errors import ApplicationStateConflictError
                from .agent_turn_service import AgentTurnServiceError

                principal = adapter.native_principal
                if principal is None or principal.role != "gm":
                    raise AgentTurnServiceError("Image movement requires World edit access.",
                                                code="build_image_move_forbidden", status_code=403)
                turn = adapter.fence.turn
                def admit_image_move(conn, review):
                    if review.placement.basis.world_id != turn.world_id:
                        raise ApplicationStateConflictError("The image move changed the authorized World")
                    access = adapter.pending_build_access
                    if callable(access) and access(conn, turn, None) is not True:
                        raise ApplicationStateConflictError("Current World access no longer permits image review")

                try:
                    adapter.turn = adapter.service.complete_build_image_move_turn(
                        world_id=turn.world_id, conversation_id=turn.conversation_id, turn_id=turn.turn_id,
                        expected_revision=turn.revision, **driver.image_move_opening_proof,
                        admit=admit_image_move,
                    )
                    return self._settled_document(driver, adapter.turn)
                except ApplicationStateConflictError as exc:
                    raise AgentTurnServiceError(str(exc), code="build_image_move_conflict", status_code=409) from exc
            if getattr(driver.selection, "typed_graph_reference", None) == "place_existing_reference":
                from application_state.agent_conversation.jev_retrieval_contract import RetrievalDialogue
                from application_state.errors import ApplicationStateConflictError
                from .agent_turn_service import AgentTurnServiceError
                from .build_graph_reference import BuildGraphReferenceDriver, prepare_build_graph_reference_decision

                try:
                    dialogue = tuple(RetrievalDialogue(**message) for message in dialogue_messages(history))
                    nomination = prepare_build_graph_reference_decision(
                        adapter._broker_execution(), adapter.native_query_context.principal,
                        title=driver._interaction["current_page"]["title"], dialogue=dialogue,
                    )
                    reference_driver = BuildGraphReferenceDriver(adapter, nomination)
                    asyncio.run(self._decide(adapter, reference_driver))
                    return self._settled_document(driver, reference_driver.completed)
                except ApplicationStateConflictError as exc:
                    raise AgentTurnServiceError(str(exc), code="build_graph_reference_conflict", status_code=409) from exc
            capability = adapter.request.build_write_capability
            if capability is not None and capability.reference_image_id is not None and (
                driver.operation != "propose_build_insertion" or adapter.native_source_authority is None
            ):
                raise ValueError("The image reference requires an edit to the selected passage.")
            from application_state.agent_conversation.native_execution import uses_build_source_observation
            if uses_build_source_observation(adapter._broker_execution()):
                return self._native_completion(adapter, driver)
            from application_state.agent_conversation.build_intentional_response import split_build_clarification
            if split_build_clarification(adapter._broker_execution()) is not None:
                return self._native_completion(adapter, driver)
            from application_state.agent_conversation.native_corpus import conversation_route_can_admit, prior_conversation_work
            from application_state.agent_conversation.build_source_free import shared_explicit_anchored_work
            if (adapter.native_source_authority is not None
                    and shared_explicit_anchored_work(adapter._broker_execution()) is None
                    and conversation_route_can_admit(adapter._broker_receipt(), adapter._broker_execution())
                    and prior_conversation_work(adapter._broker_execution().events, allow_discussion=True) is not None):
                adapter.turn, _ = adapter.fence.append(
                    "admit_build_prior_body_evidence", "event_id", uuid4(),
                )
                return self._native_completion(adapter, driver)
            self.failure_stage="context_acquisition"
            if type(adapter.fence.turn.graph_context_receipt) is ledger.SurfaceNativeContextReceiptV1:
                from .native_authored_references import acquire as acquire_authored_references
            else:
                from .build_authored_references import acquire as acquire_authored_references
            acquire_authored_references(adapter)
            from .build_related_pages import acquire_selected_pages
            from application_state.agent_conversation.build_intentional_response import is_anchored_discussion, is_variant_approval
            from application_state.agent_conversation.build_related_pages import (
                is_anchored_conversation_draft, is_anchored_current_page_edit,
            )
            if not (getattr(getattr(adapter._broker_execution().policy, "action", None),
                            "shared_saved_page_ballot", False)
                    or is_anchored_discussion(driver.selection) or is_variant_approval(driver.selection)
                    or is_anchored_current_page_edit(driver.selection)
                    or is_anchored_conversation_draft(adapter._broker_execution(), driver.selection)):
                acquire_selected_pages(adapter)
            capture_draft_context(adapter)
            if adapter.rules_runtime is not None:
                adapter.rules_runtime.lookup_selected()
            if adapter.native_source_authority is not None:
                return self._native_completion(adapter,driver)
            if driver.operation == "prepare_build_image":
                from .build_image_writer import prepare_image
                self.failure_stage = "image_prepare"
                return asyncio.run(driver.document.resume(
                    None, lambda: prepare_image(self, adapter, driver), lambda: None, None))
            if driver.operation == "propose_build_insertion":
                return asyncio.run(driver.document.resume(
                    None, lambda: self._proposal(adapter, driver), lambda: None, None))
            def decide(owner):
                asyncio.run(self._decide(adapter, owner))

            def read(owner):
                self.failure_stage = "context_acquisition"
                self._acquire(adapter, owner)

            terminal = driver.document.serve_catalog(driver, decide, read)
            adapter.build_retrieval_disposition = terminal.writer_summary() if isinstance(terminal, FrontierDisposition) else {
                "status": terminal.status,
                "reason": terminal.reason,
                "relevant_ids": list(terminal.relevant_ids),
            }
            self.failure_stage = "writer_prepare"
            graph, sources, sections = driver._material()
            from application_state.agent_conversation.types import BuildSelectedSourceActionControllerWriterPolicyV1
            if isinstance(adapter._broker_execution().policy, BuildSelectedSourceActionControllerWriterPolicyV1):
                from .build_jev_writer_selection import WriterSelectionDriver
                selector = WriterSelectionDriver(adapter, driver, adapter.build_retrieval_disposition)
                if selector.catalog:
                    selected = driver.document.select_material(selector, decide)
                else:
                    selected = selector.settle_empty()
                graph = ()
                from application_state.agent_conversation.authored_graph_references import source_event_ids as authored_source_ids
                sources = tuple(sorted(str(eid) for eid in set(selected.source_event_ids) | authored_source_ids(adapter._broker_execution())))
                from application_state.agent_conversation.build_primary_context import writer_read_ids
                sections = tuple(sorted(str(rid) for rid in writer_read_ids(adapter._broker_execution())))
                if not selected.expanded_unit_ids:
                    adapter.build_retrieval_disposition = {
                        **adapter.build_retrieval_disposition,
                        "status": "insufficient_evidence", "reason": "writer_selection_no_useful_source_units",
                        "relevant_ids": [],
                    }
            async def deliver():
                from application_state.agent_conversation.types import BuildCitedSourceActionControllerWriterPolicyV1
                if sources or isinstance(adapter._broker_execution().policy, BuildCitedSourceActionControllerWriterPolicyV1):
                    staged = adapter.stage_build_source_writer(
                        graph_payloads=graph,
                        source_read_event_ids=sources,
                        section_read_ids=sections,
                    )
                else:
                    staged = adapter.stage_build_writer(
                        graph_payloads=graph, section_read_ids=sections
                    )
                result = await self._write(adapter, staged)
                self.failure_stage = "writer_validation"
                rejection, rejection_code = None, "build_writer_terminal_check_rejected"
                try:
                    if (terminal.status in {"insufficient_evidence", "unresolved_conflict"}
                            or (isinstance(terminal, FrontierDisposition)
                                and terminal.coverage_status != "catalog_exhausted")):
                        candidate = json.loads(result.text)
                        if candidate.get("schema") == "dmb_rules_mixed_answer_v1":
                            candidate = candidate.get("base_output") or {}
                        if candidate.get("answer_context_status") in {"source_grounded", "graph_grounded"}:
                            rejection_code = "build_writer_strengthened_partial_retrieval"
                            raise ValueError("Writer claimed full support despite unresolved retrieval")
                except Exception as exc:
                    rejection = exc
                if adapter.context_capture:
                    try:
                        if rejection is not None:
                            adapter.context_capture.observe({"kind": "failure", "phase": "delivery", "code": rejection_code})
                        rules = adapter.rules_runtime
                        mixed = rules is not None and rules.record is not None and rules.record.execution.budget_use.calls
                        if rejection is not None or not mixed:
                            adapter.context_capture.answer_draft(result.text,
                                producing_provider_attempt_id=adapter.producing_provider_attempt_id)
                    except Exception as capture_error:
                        if rejection is not None:
                            raise rejection from capture_error
                        raise
                if rejection is not None:
                    raise rejection
                self.failure_stage = "completion_validation"
                return adapter.complete_build_writer(result)

            return asyncio.run(driver.document.resume(None, deliver, lambda: None, None))
        except Exception as exc:
            primary_error = True
            if getattr(exc, "code", None) == "conversation_graph_write_unverified":
                # The Graph owner already closed the claim and recorded the failure.
                raise
            if adapter.request.build_authored_references is not None and adapter.failure is not None:
                # The SDK's gate error must not hide the parent's precise refused read.
                self._capture_failure(adapter, adapter.failure)
                raise adapter.failure from exc
            self._capture_failure(adapter, exc)
            raise
        finally:
            try:
                phase = getattr(getattr(adapter, "trace", None), "phase", nullcontext) if primary_error else nullcontext
                with phase("guarded_claim_shutdown"):
                    adapter.stop()
            except Exception as cleanup_error:
                if not primary_error:
                    self.failure_stage = "claim_cleanup"
                    self._capture_failure(adapter, cleanup_error)
                    raise
                logging.getLogger(__name__).error("Build failure cleanup also failed (%s); original exception preserved", type(cleanup_error).__name__)

    def _capture_failure(self, adapter, exc):
        from .build_failure_diagnostic import store_failure, failure_code
        code = "provider_output_limit_exceeded" if self.output_limit_exceeded else failure_code(exc)
        capacity = code in {"build_writer_context_over_budget", "build_writer_request_over_budget", "build_writer_accounting_unavailable"}
        stage = "writer_context_preparation" if capacity else getattr(self, "failure_stage", "delivery")
        logging.getLogger(__name__).error("Build execution failed at %s (%s)", stage, type(exc).__name__)
        try:
            turn = adapter.turn
            if turn is None:
                return
            trace = getattr(adapter, "trace", None)
            phase = getattr(trace, "phase", nullcontext)
            with phase("build_failure_diagnostic_store"):
                metadata = store_failure(
                    exc, stage=stage, turn_id=turn.turn_id, attempt=turn.attempt,
                    owner=(turn.world_id, turn.conversation_id),
                )
            logging.getLogger(__name__).error("Build failure diagnostic %s", metadata["diagnostic_id"])
            if adapter.context_capture:
                measure = getattr(trace, "measure_app_storage", nullcontext)
                with measure("record_guarded_delivery_failure"):
                    adapter.context_capture.observe({"kind": "failure", "phase": "context_build" if capacity else "provider" if stage == "writer_generation" else "delivery",
                        "code": code, **metadata})
        except Exception as capture_error:
            logging.getLogger(__name__).error("Build failure diagnostic capture failed (%s); original exception preserved", type(capture_error).__name__)
            if adapter.context_capture:
                try:
                    adapter.context_capture.observe({"kind": "failure", "phase": "delivery",
                        "code": "build_failure_diagnostic_unavailable"})
                except Exception as marker_error:
                    logging.getLogger(__name__).error("Build failure marker unavailable (%s)", type(marker_error).__name__)

    def _record_observation(self, observation, elapsed, phase, *, status="ok"):
        self.timings.append(dict(phase=phase, elapsed_ms=elapsed))
        known = all(
            type(observation.get(k)) is int for k in ("input_tokens", "output_tokens")
        )
        usage = {**observation, "status": "reported" if known else "unavailable"}
        if known and usage.get("total_tokens") is None:
            # GE input already includes its cached subset; reasoning is not
            # another billable output bucket. Keep the raw observation intact.
            usage["total_tokens"] = observation["input_tokens"] + observation["output_tokens"]
        call = dict(
            provider=observation.get("provider"),
            requested_model=observation.get("resolved_model"),
            response_model=observation.get("response_model")
            or observation.get("resolved_model"),
            status=status,
            duration_ms=elapsed,
            api_duration=elapsed / 1000,
            usage=usage,
            inference_observation=observation,
        )
        index = self._inflight.pop(phase, None)
        if index is None:
            self.calls.append(call)
        else:
            call["runtime_api_request_id"] = self.calls[index]["runtime_api_request_id"]
            self.calls[index] = call
        if self.adapter.context_capture:
            self.adapter.context_capture.provider_usage([call])

    def _entered(self, event, phase):
        if event.outcome == "response_received":
            self.failure_stage = phase + "_validation"
        if event.outcome == "sending":
            self.failure_stage = phase + "_dispatch"
            # GE's immutable prepared attempt is the request identity. Register
            # only after the parent acknowledged its exact sending lifecycle.
            request_id = f"generationengine:{event.request.attempt_id}"
            if self.adapter.context_capture:
                self.adapter.context_capture.bind_provider_request(request_id, UUID(event.request.attempt_id))
            self._inflight[phase] = len(self.calls)
            self.calls.append(
                dict(
                    provider=event.request.provider,
                    requested_model=event.request.model,
                    runtime_api_request_id=request_id,
                    status="error",
                    usage={"status": "unavailable"},
                    outcome="unknown",
                )
            )

    def _failed(self, exc, started, phase):
        if phase not in self._inflight:
            return  # A pre-dispatch veto is not an entered provider call.
        observation = getattr(exc, "observation", None)
        if observation is not None:
            observation = observation.model_dump(mode="json")
        else:
            row = self.calls[self._inflight[phase]]
            observation = dict(
                provider=row["provider"], resolved_model=row["requested_model"]
            )
        self._record_observation(
            observation, (time.perf_counter() - started) * 1000, phase, status="error"
        )

    def _observe(self, result, started, phase):
        self.failure_stage = phase + "_validation"
        self._record_observation(
            result.observation.model_dump(mode="json"),
            (time.perf_counter() - started) * 1000,
            phase,
        )

    def _native_completion(self, adapter, work_driver, *, recovering=False):
        """Continue real Build work through the shared native read and writer owners."""
        from application_state.agent_conversation.build_intentional_response import placement_question

        question = placement_question(adapter._broker_execution(), work_driver.selection)
        placement = getattr(work_driver.selection, "paragraph_placement", None)
        if (question is None and work_driver.operation == "propose_build_insertion" and placement is not None
                and placement.target is None
                and explicit_build_page_target(adapter.request.build_write_capability, work_driver.selection) is None):
            from .agent_turn_service import AgentTurnServiceError

            guidance = {
                "ambiguous": "That passage appears more than once. Which section should I use?",
                "missing": "I couldn't find that passage in the requested section. Which existing passage should I use?",
                "different_destination": "This request names a different page. Open that page before asking for an edit.",
            }
            raise AgentTurnServiceError(
                guidance.get(placement.disposition, "Which existing paragraph should I use, and should I insert before or after it?"),
                code="build_contextual_placement_unresolved", status_code=409,
            )
        from application_state.agent_conversation.native_execution import uses_build_source_observation
        from .native_retrieval_runtime import prepare_retrieval_start

        needs_retrieval = (not recovering
            and prepare_retrieval_start(adapter, placement_unresolved=question is not None) is None)
        pending = uses_build_source_observation(adapter._broker_execution())
        trace = getattr(adapter, "trace", None)
        with trace.measure_host_work("build_retrieval_setup") if trace is not None else nullcontext():
            from .plan_jev_rules_runtime import PlanRulesRuntime
            from .plan_jev_driver import PlanJevDriver
            from .plan_jev_writer import PlanJevWriter
            rules = PlanRulesRuntime(adapter, self.rules_capability)
            # Use the same frozen pairs as Build work selection and writing. Prior
            # dialogue resolves follow-up references; it is never source evidence.
            from application_state.agent_conversation.dialogue_projection import dialogue_messages
            dialogue = tuple(dialogue_messages(adapter.build_frozen_history))
        retrieval = None
        writer = None
        try:
            proof = {}
            if pending:
                from application_state.agent_conversation.build_intentional_response import uses_anchored_page

                if (uses_anchored_page(work_driver.selection)
                        and adapter.request.build_draft_context is None):
                    proof = {'saved_page_markdown': adapter.work.build_source.markdown}
            if pending or recovering:
                with trace.measure_host_work("pending_rules_restore") if trace is not None else nullcontext():
                    rules.restore_committed_lookup()
            if needs_retrieval:
                retrieval = PlanJevDriver(adapter, dialogue=dialogue, rules=rules, settled_build=pending)
            observe = self._observe_settled_retrieval_round if pending else None
            from .pi_world_loop import run_conversation

            async def write(acquired):
                nonlocal writer
                evidence = proof if acquired is None else acquired
                if work_driver.operation == "propose_build_insertion" and question is None:
                    return await self._proposal(adapter, work_driver, native_rules=rules, native_proof=evidence)
                if work_driver.operation == "prepare_build_image":
                    from .build_image_writer import prepare_image
                    return await prepare_image(self, adapter, work_driver, native_rules=rules, native_proof=evidence)
                self.failure_stage = "writer_prepare"
                writer = PlanJevWriter(adapter, evidence, rules,
                    dialogue=dialogue_messages(adapter.build_frozen_history, writer=True))
                if question is not None:
                    writer.instructions += (
                        "\nPlacement is unresolved. Return only the inline questions review. "
                        "Leave answer_segments empty. Ask one question in collaboration.questions about "
                        "the missing placement detail. Use the current request to preserve any anchor, "
                        "section, or before/after direction the author already supplied. "
                        "Use this guidance only for details that still need clarification: " + question
                    )
                return await writer.deliver(transport=self.writer_transport)

            return asyncio.run(run_conversation(retrieval, adapter=adapter, dialogue=dialogue, write=write,
                                              transport=self.decision_transport, observe_round=observe,
                                              document=getattr(work_driver, "document", None)))
        finally:
            if retrieval is not None and not pending:
                self.calls.extend(retrieval.calls)
            self.calls.extend(getattr(adapter, "revision_calls", ()))
            if writer is not None:
                self.calls.extend(writer.calls)
                self.output_limit_exceeded = writer.output_limit_exceeded
                self.failure_stage = {"prepare":"writer_prepare", "generation":"writer_generation", "capture":"writer_validation"}[writer.failure_stage]
            if adapter.fence is not None:
                adapter.stop()

    def _opening_decision(self, adapter, driver):
        if self.idle_jev is None or self.decision_transport is not None:
            return asyncio.run(self._decide(adapter, driver))
        with self._decision(adapter, driver) as (dispatch, finish):
            result = self.idle_jev.run(dispatch)
            return asyncio.run(finish(result))

    async def _decide(self, adapter, driver):
        with self._decision(adapter, driver) as (dispatch, finish):
            return await finish(await dispatch(self.decision_transport))

    @contextmanager
    def _decision(self, adapter, driver):
        from .build_jev_writer_selection import WriterSelectionDriver

        self.failure_stage = "controller_prepare"
        trace = getattr(adapter, "trace", None)
        measure_storage = getattr(trace, "measure_app_storage", nullcontext)
        measure_opening = getattr(trace, "phase_before_first_jev", nullcontext)
        writer_selection = isinstance(driver, WriterSelectionDriver)
        if writer_selection:
            measure = getattr(trace, "measure_host_work", nullcontext)
            prefix = "build_writer_selection_"
        else:
            measure = measure_opening
            prefix = "build_first_jev_"

        with measure(prefix + "controller_stage"):
            plan, intent = driver.stage(), driver.step
        admission_failure = None
        decision_attempt_id = None
        preparation = ExitStack()

        async def authorize(prepared):
            nonlocal admission_failure
            preparation.close()
            with measure(prefix + "authorization"):
                accepted = driver.authorize(prepared)
                if accepted:
                    # Retain author input after the claim, before a controller failure can lose it.
                    capture_draft_context(adapter)
                if not accepted:
                    admission_failure = (getattr(driver, "admission_failure", None)
                        or getattr(adapter, "decision_admission_failure", None))
                    if admission_failure is not None and adapter.context_capture is not None:
                        adapter.context_capture.observe({"kind": "failure", "phase": "context_build",
                            "code": admission_failure.code})
                return accepted

        async def record(event):
            nonlocal decision_attempt_id
            with (measure(prefix + "sending_acknowledgement")
                  if event.outcome == "sending" else nullcontext()):
                acknowledged = adapter.record_prepared_build_decision(event)
            if acknowledged:
                if event.outcome == "sending":
                    decision_attempt_id = event.request.attempt_id
                self._entered(event, "controller")
            return acknowledged

        async def select_context(prepared):
            from generationengine.decision_dispatch import DecisionContextMode
            accounting = getattr(adapter, "_build_jev_accounting", None)
            if accounting is None:
                return DecisionContextMode.DEFAULT
            body = json.loads(prepared.body)
            return DecisionContextMode(accounting.context_mode(body, host_phase=getattr(plan,"host_phase",None)))

        prepare_deferred_query = (None if getattr(plan, "host_phase", None) in {"graph_reference", "source_scope"}
                                  else getattr(adapter, "prepare_deferred_build_query", None))
        opening_dispatched = False
        wait_for_work = False
        if prepare_deferred_query is not None:
            from application_state.agent_conversation.lore_page_review import explicit_lore_page_witness

            try:
                explicit_lore_page_witness(adapter.request.message)
            except ValueError:
                wait_for_work = getattr(driver, "image_move", None) is not None
            else:
                wait_for_work = any(q.name == "requested_work" for q in intent.questions)
            # The semantic source decision owns whether acquisition is needed.
            # Starting Graph while that decision is in flight violates anchored
            # discussion even when its writer later chooses retained context.
            wait_for_work = wait_for_work or any(q.name == "source_need" for q in intent.questions)
            # Pending intent-only Build cannot start Graph preparation while
            # the opening ballot is still deciding what the user wants.
            if getattr(driver, "split_opening", False):
                wait_for_work = True

        def dispatch_started():
            nonlocal opening_dispatched
            opening_dispatched = True

        from .conversation_opening import Opening

        def claim_opening(prepared):
            preparation.close()
            driver.claim_opening(prepared, plan)

        opening = Opening(adapter, self.calls, claim_opening) if getattr(driver, "split_opening", False) and adapter.fence is None else None

        from .conversation_opening import selected

        async def decide(transport):
            client = decision_client(
                authorize=authorize, record=record, select_context=select_context, opening=opening,
                transport=transport, trace=trace,
                on_dispatch=dispatch_started,
            )
            try:
                result = await client.decide(
                    DecisionRequest(
                        provider=decision_policy.PROVIDER,
                        model=decision_policy.MODEL,
                        state=plan.state(),
                        questions=tuple(
                            BinaryDecisionQuestion(name=q.name, question=q.question)
                            if q.kind == "binary"
                            else ChoiceDecisionQuestion(
                                name=q.name, question=q.question, options=q.options
                            )
                            for q in intent.questions
                        ),
                        max_transport_retries=0,
                    )
                )
                if not selected(result):
                    observe_jev_sdk_result(trace, decision_attempt_id)
                return result
            finally:
                await client.aclose()

        async def finish(result):
            if selected(result):
                return result
            with measure_storage("build_controller_usage"):
                self._observe(result, started, "controller")
            # Retain actual received bytes before a host gate can reject them.
            # This protected, unvalidated Debug channel grants no answer authority.
            if isinstance(adapter._broker_execution().policy, (ledger.BuildSelectedSourceActionControllerWriterPolicyV1, SurfaceNativeExecutionPolicyV1, BuildPendingExecutionPolicyV1)):
                self._capture_controller_decision(adapter, plan, result)
            split_proof = None
            if getattr(driver, "split_opening", False):
                from application_state.agent_conversation.build_intentional_response import UnresolvedDiscussionSource
                from .build_pending_source_scope import PendingBuildSourceScopeDriver

                intent = adapter._broker_execution().events[-1]
                if type(intent) is not ledger.BuildOpeningIntentSelectedV1:
                    raise ValueError("Build source handling requires its saved intent")
                if selected(intent):
                    return intent
                driver.document.select(intent.requested_work, intent)
                from application_state.agent_conversation.revision_replay import recalled
                if recalled(intent):
                    from .revision_selection import complete_replay
                    complete_replay(adapter)
                    driver.replayed = True
                    return
                request = adapter._prepared_build_decision.body.decode()
                split_proof = {"intent": intent.requested_work, "opening_request": request, "scope": "anchored"}
                from .build_contextual_reasoning import resolve_admitted_build_search
                reasoning_started = time.perf_counter()
                observation = await resolve_admitted_build_search(adapter, transport=self.writer_transport)
                if observation is not None:
                    from application_state.agent_conversation.build_contextual_execution import conversation_completion
                    from .agent_turn_service import _require_fresh_execution_append

                    self._record_observation(observation.model_dump(mode="json"),
                                             (time.perf_counter() - reasoning_started) * 1000, "contextual_reasoning")
                    if conversation_completion(adapter._broker_receipt(), adapter._broker_execution()) is not None:
                        adapter.turn = _require_fresh_execution_append(adapter.fence.commit(
                            "complete_build_contextual_reasoning", authorize_current_access=adapter.pending_build_access,
                        ))
                        return
                if intent.discussion_scope == "unresolved":
                    from .agent_turn_service import AgentTurnServiceError

                    raise AgentTurnServiceError(str(UnresolvedDiscussionSource()),
                                                code="build_discussion_source_uncertain", status_code=409)
                if intent.discussion_scope is not None:
                    split_proof["scope"] = intent.discussion_scope
                elif intent.requested_work not in {"clarify_request", "clarify_creation"}:
                    followup = PendingBuildSourceScopeDriver(adapter, request, result.model_dump(mode="json"),
                        image_move=getattr(driver, "image_move", None))
                    await self._decide(adapter, followup)
                    split_proof.update(scope=followup.result, response=followup.response)
                    if followup.image_move is not None and intent.requested_work == "write_current_page":
                        from generationengine.types import DecisionResult
                        from application_state.build_proposal.image_move_decision import admitted_image_move_choice

                        image_answers = followup.image_move.opening_answers(
                            json.loads(followup.prepared.body), DecisionResult.model_validate_json(followup.response),
                        )
                        split_proof["image_move"] = admitted_image_move_choice(image_answers, adapter.request.message)
            if prepare_deferred_query is not None:
                if not opening_dispatched:
                    raise ValueError("Deferred Build query requires witnessed opening transport")
                conversation_only = False
                anchored_reference = False
                if split_proof is not None:
                    from application_state.agent_conversation.native_corpus import is_prior_conversation_work

                    from application_state.agent_conversation.build_intentional_response import resolve_question_retry_work

                    work = resolve_question_retry_work(adapter._broker_execution().policy, split_proof["intent"])
                    anchored_reference = work == "discuss" and split_proof["scope"] == "anchored"
                    conversation_only = (
                        split_proof.get("image_move") in {"move_existing", "unresolved"}
                        or work in {"clarify_request", "clarify_creation", "place_generated_image"}
                        or is_prior_conversation_work(work, split_proof["scope"], allow_discussion=True)
                    )
                elif wait_for_work:
                    from application_state.agent_conversation.build_intentional_response import (
                        UnresolvedDiscussionSource, opening_image_choice, opening_work,
                    )
                    from application_state.agent_conversation.native_corpus import is_prior_conversation_work
                    from application_state.build_proposal.graph_reference_decision import resolve_graph_reference_opening

                    response = result.model_dump(mode="json")
                    request = json.loads(adapter._prepared_build_decision.body)
                    image_opening = (driver.image_move.opening_answers(request, result)
                                     if getattr(driver, "image_move", None) is not None else None)
                    policy = adapter._broker_execution().policy
                    image_choice = opening_image_choice(policy, response, image_opening, adapter.request.message)
                    if image_choice in {"move_existing", "unresolved"}:
                        conversation_only = True
                    elif resolve_graph_reference_opening(request, result) != "place_existing_reference":
                        try:
                            work, scope = opening_work(policy, request, response, image_choice)
                            anchored_reference = work == "discuss" and scope == "anchored"
                            conversation_only = is_prior_conversation_work(
                                work, scope, allow_discussion=True,
                            )
                        except UnresolvedDiscussionSource:
                            # The driver emits the checked clarification without admitting work.
                            conversation_only = True
                anchored_reference = (anchored_reference and getattr(adapter._broker_execution().policy.action,
                                                                    "shared_saved_page_ballot", False))
                from application_state.agent_conversation.build_intentional_response import has_explicit_build_graph_reference

                exact_graph = anchored_reference and has_explicit_build_graph_reference(adapter.request.build_authored_references)
                if not conversation_only or exact_graph:
                    with measure_opening("build_deferred_graph_settlement"):
                        from .build_construction_stream import observe_native_discovery, observe_retrieval

                        observe_retrieval({'stage': 'native_retrieval'})
                        prepared = await asyncio.get_running_loop().run_in_executor(
                            _BUILD_GRAPH_PREPARATION,
                            partial(prepare_deferred_query, authored_only=True) if exact_graph else prepare_deferred_query,
                        )
                        adapter.settle_deferred_build_query(*prepared)
                        observe_native_discovery(prepared[1], context=prepared[0])
                else:
                    adapter.prepare_deferred_build_query = None
            self.failure_stage = "controller_validation"
            try:
                if writer_selection:
                    with measure("build_writer_selection_response_settlement"):
                        driver.accept_response(result)
                else:
                    options = {"split_proof": split_proof} if split_proof is not None else {}
                    driver.accept_decision(decision_policy.MODEL, sdk_answers(result), actual_response=result, **options)
            except Exception:
                if adapter.context_capture:
                    adapter.context_capture.observe({"kind": "failure", "phase": "delivery",
                        "code": "build_controller_decision_rejected"})
                raise

        started = time.perf_counter()
        try:
            self.failure_stage = "controller_dispatch"
            preparation.enter_context(measure(prefix + "request_preparation"))
            yield decide, finish
        except Exception as exc:
            # The APP admission gate refused before a durable turn/provider authorization.
            # Preserve that disposition through the SDK's dispatch-gate wrapper.
            from .agent_turn_service import AgentTurnServiceError
            refusal = getattr(adapter, "failure", None)
            if (adapter.turn is None and isinstance(refusal, AgentTurnServiceError)
                    and refusal.code in {"build_retry_unavailable", "build_choice_unavailable"}
                    and refusal.provider_dispatched is False):
                raise refusal from exc
            self._failed(exc, started, "controller")
            if admission_failure is not None:
                from .agent_turn_service import AgentTurnServiceError
                raise AgentTurnServiceError(str(admission_failure), code="provider_envelope_over_budget",
                    status_code=413, provider_dispatched=bool(self.calls)) from exc
            raise
        finally:
            preparation.__exit__(*sys.exc_info())

    def _observe_settled_retrieval_round(self, dispatch, *, finished):
        if not finished:
            self.failure_stage = 'controller_dispatch'
            return
        if dispatch.call is not None:
            self.calls.append(dispatch.call)
            self.timings.append(dict(phase='controller', elapsed_ms=dispatch.call['duration_ms']))
        if dispatch.response_received:
            self.failure_stage = 'controller_validation'

    @staticmethod
    def _capture_controller_decision(adapter, projection, result):
        from hashlib import sha256
        from uuid import UUID, uuid4
        from application_state.agent_conversation.build_intentional_response import (
            opening_discussion_scope, verify_build_intent_opening,
        )
        from application_state.agent_conversation.native_context import BuildPendingContextReceiptV1, SurfaceNativeContextReceiptV1
        from application_state.agent_conversation.types import BuildOpeningIntentSelectedV1
        from .agent_turn_service import _require_fresh_execution_append

        trace = getattr(adapter, "trace", None)
        measure = getattr(trace, "measure_host_work", nullcontext)
        measure_storage = getattr(trace, "measure_app_storage", nullcontext)
        with measure("build_controller_response_serialization"):
            response = result.model_dump(mode="json")
            raw = canonical(response)
        with measure_storage("build_controller_response_capture"):
            adapter.context_capture.controller_decision_response(
                raw, producing_provider_attempt_id=adapter.last_provider_attempt_id,
            )
        if (projection.host_phase != "select" or set(projection.questions()) - {"revision_reply", "revision_source"} not in (
                {"requested_work"}, {"requested_work", "source_need"})
                or not getattr(getattr(adapter, "_build_jev_driver", None), "split_opening", False)
                or type(adapter._broker_receipt()) not in (BuildPendingContextReceiptV1, SurfaceNativeContextReceiptV1)):
            return
        access = getattr(adapter, "build_intent_access", None) or adapter.pending_build_access
        if not callable(access):
            raise ValueError("Build intent requires its current World access owner")
        prepared = adapter._prepared_build_decision
        execution = adapter._broker_execution()
        request = prepared.body.decode()
        wire = json.loads(request)
        choice = verify_build_intent_opening(wire, response,
            menu_digest=execution.policy.action.requested_work_menu_sha256)
        from application_state.agent_conversation.revision_objective import build_response
        from application_state.agent_conversation.surface_action_catalog import graph_guidance, preview_capability
        revision = build_response(getattr(adapter, "revision_objective", None), wire, response)
        event = BuildOpeningIntentSelectedV1(
            revision_response=revision,
            preview_capability=preview_capability(result.answers["requested_work"].selected, revision),
            graph_guidance=graph_guidance(result.answers["requested_work"].selected, revision),
            kind="build_opening_intent_selected_v1", event_id=uuid4(), sequence=len(execution.events),
            controller_attempt_id=UUID(prepared.attempt_id), controller_envelope_sha256=prepared.body_sha256,
            controller_response_sha256=sha256(raw.encode()).hexdigest(), requested_work=choice,
            discussion_scope=opening_discussion_scope(execution, wire, response, choice),
        )
        from .native_statement_clause_reads import revision_readers
        adapter.turn = _require_fresh_execution_append(adapter.fence.commit(
            "record_pending_build_opening_intent",
            revision_readers=revision_readers(adapter.native_principal),
            decision=event, request_json=request,
            response_json=raw, authorize_current_access=access,
        ))

    @staticmethod
    def _acquire(adapter, driver):
        from .build_jev_transitions import WorldReadAction
        actions = [a for a in driver.step.actions if isinstance(a, WorldReadAction)]
        world_bindings = driver._world.acquire(actions) if actions else {}
        with adapter.build_native_acquisition(driver):
            return BuildJevHarness._acquire_in_wave(adapter, driver, world_bindings)

    @staticmethod
    def _acquire_in_wave(adapter, driver, world_bindings=None):
        from .build_jev_transitions import WorldReadAction
        bindings, graph_reads = dict(world_bindings or {}), {}
        needed = set()
        for action in driver.step.actions:
            if isinstance(action, WorldReadAction):
                continue
            args = driver.action_arguments(action.id)
            if action.kind == "saved_build_section":
                event = json.loads(adapter.read_build_section(**args))
                bindings[action.id] = AcquisitionBinding(
                    section_read_id=event["read_id"]
                )
                continue
            payloads, tokens = [], set()
            while True:
                reply = adapter.broker_graph_operation(
                    {"toolName": "expand_graph_retrieval", "arguments": args}
                )
                if adapter.failure:
                    raise adapter.failure
                raw = json.loads(reply["resultJson"])
                if raw.get("schema") == "dmb_world_graph_retrieval_error_v1":
                    raise ValueError("Native selected observation read was refused")
                payloads.append(reply["resultJson"])
                token = raw.get("detailPageToken") or raw.get("nextPageToken")
                if not token:
                    break
                if token in tokens:
                    raise ValueError("Repeated Graph presentation page")
                tokens.add(token)
                args = {**args, "resultPageToken": token}
            exposures = adapter._tool_presentation().inclusion(
                "expand_graph_retrieval", payloads
            )
            anchors = {
                anchor["anchorId"]
                for exposure in exposures
                for anchor in json.loads(
                    adapter.operation_payloads[exposure.event_id]
                ).get("sourceAnchors", [])
            }
            needed.update(anchors)
            graph_reads[action.id] = tuple(payloads), anchors
        prior = {
            r.anchor_id
            for event in adapter._broker_execution().events
            if isinstance(event, ledger.ValidatedSourceReadEventV2)
            for r in event.receipts
        }
        missing = sorted(needed - prior)
        while missing:
            execution = adapter._broker_execution()
            remaining = execution.policy.max_source_read_chars - ledger.source_read_character_usage(
                execution.policy, execution.events)
            if remaining <= 0:
                raise ValueError("Source character allowance is exhausted")
            max_chars = min(execution.policy.max_chars_per_source_read, remaining)
            count = min(8, len(missing), remaining // max_chars)
            batch, missing = missing[:count], missing[count:]
            reply = adapter.broker_source_read(
                {
                    "toolName": "read_graph_source",
                    "arguments": {
                        "retrievalSessionId": adapter.bootstrap.retrieval_session.id,
                        "anchorIds": batch,
                        "maxChars": max_chars,
                    },
                }
            )
            if adapter.failure:
                raise adapter.failure
            if (
                json.loads(reply["resultJson"]).get("schema")
                == "dmb_world_graph_retrieval_error_v1"
            ):
                raise ValueError("Native source read was refused")
        for aid, (payloads, anchors) in graph_reads.items():
            events = tuple(
                str(e.event_id)
                for e in adapter._broker_execution().events
                if isinstance(e, ledger.ValidatedSourceReadEventV2)
                and any(r.anchor_id in anchors for r in e.receipts)
            )
            bindings[aid] = AcquisitionBinding(
                graph_payloads=payloads, source_event_ids=events
            )
        driver.accept_acquisition(bindings)

    async def _write(self, adapter, staged):
        from .build_authored_references import include_in_projection
        staged = include_in_projection(adapter, staged)
        staged = writer_policy.with_plan_stream(staged, adapter.request)
        adapter._build_writer_projection = staged
        async def authorize(prepared):
            return adapter.authorize_prepared_build_writer(prepared)

        async def record(event):
            acknowledged = adapter.record_prepared_build_writer(event)
            if acknowledged:
                self._entered(event, "writer")
            return acknowledged

        provider = OpenAITextProvider(
            dispatch_gate=TextDispatchGate(authorize, record),
            transport=self.writer_transport,
        )
        client = GenerationClient(text_providers={"openai": provider})
        started = time.perf_counter()
        try:
            self.failure_stage = "writer_dispatch"
            if staged.plan_stream:
                result = await self._stream_plan(adapter, staged, provider)
            else:
                result = await client.generate_text(writer_policy.text_request(staged))
            self._observe(result, started, "writer")
            return result
        except Exception as exc:
            self._failed(exc, started, "writer")
            capacity = getattr(adapter, "writer_admission_failure", None)
            if capacity is not None:
                from .agent_turn_service import AgentTurnServiceError
                raise AgentTurnServiceError(str(capacity), code=capacity.code,
                    status_code=422, provider_dispatched=bool(self.calls)) from capacity
            raise
        finally:
            await client.aclose()

    async def _stream_plan(self, adapter, staged, provider):
        from contextlib import aclosing
        from .build_plan_construction import PlanStepProgress
        from .build_construction_stream import observe

        from application_state.agent_conversation.plan_objective import selection_packet
        selection_required = selection_packet(json.loads(staged.input_json))
        objective_required = 'plan_output_contract' in json.loads(staged.input_json)
        decoder = PlanStepProgress(('base_output', 'collaboration') if staged.rules_projection_json else ('collaboration',), objective_required=objective_required, selection_required=selection_required)
        sequence = 0
        capability = adapter.request.build_write_capability
        snapshot = adapter.request.build_draft_context.snapshot

        def progress(status='building'):
            nonlocal sequence
            prepared = getattr(adapter, '_prepared_build_writer', None)
            if prepared is None:
                return
            sequence += 1
            observe({'schema': 'dmb_build_plan_construction_v3' if selection_required else 'dmb_build_plan_construction_v2' if objective_required else 'dmb_build_plan_construction_v1',
                **({'objective': decoder.objective if decoder.plan else None} if objective_required else {}),
                'placement_id': str(capability.idempotency_key), 'basis': capability.basis.model_dump(mode='json'),
                'world_id': adapter.turn.world_id, 'conversation_id': str(adapter.turn.conversation_id),
                'client_turn_id': str(adapter.request.turn_id), 'durable_turn_id': str(adapter.turn.turn_id),
                'turn_attempt': adapter.turn.attempt, 'working_snapshot_sha256': snapshot.snapshot_sha256,
                'provider_attempt_id': prepared.attempt_id, 'sequence': sequence,
                'status': status, 'steps': decoder.steps})

        class ObservedProvider:
            async def aclose(self):
                pass  # _write owns the actual provider lifetime.

            async def stream(self, call):
                async with aclosing(provider.stream(call)) as events:
                    async for event in events:
                        if isinstance(event, TextDelta):
                            if decoder.feed(event.text):
                                progress('incomplete' if decoder.invalid else 'building')
                        elif isinstance(event, TextCompleted):
                            # Preserve actual bytes before GE schema conformance can reject them.
                            adapter.context_capture.answer_draft(event.final_text,
                                producing_provider_attempt_id=adapter.producing_provider_attempt_id)
                        yield event

        client = GenerationClient(text_providers={'openai': ObservedProvider()})
        try:
            async for event in client.stream_text(writer_policy.text_request(staged)):
                if isinstance(event, TextFailed):
                    raise GenerationEngineError(event.failure, event.observation)
                if isinstance(event, TextCompleted):
                    return TextResult(text=event.final_text, observation=event.observation)
            raise ValueError('Typed plan stream ended without its final response')
        except Exception:
            progress('incomplete')
            raise
        finally:
            await client.aclose()

    async def _proposal(self, adapter, driver, *, native_rules=None, native_proof=None):
        self.failure_stage = "proposal_prepare"
        capability = adapter.request.build_write_capability
        if capability is None:
            raise ValueError(
                "The selected proposal has no valid captured instruction/capability"
            )
        selection = driver.selection
        if (
            digest(capability.model_dump(mode="json")) != selection.capability_sha256
            or digest({"instruction": adapter.request.message})
            != selection.arguments_sha256
        ):
            raise ValueError("Captured capability or selected tool instruction changed")
        origin = BuildProposalOrigin(
            client_turn_id=UUID(adapter.request.turn_id),
            durable_turn_id=adapter.turn.turn_id,
            turn_attempt=adapter.turn.attempt,
            broker_operation_id=selection.broker_operation_id,
            arguments_sha256=selection.arguments_sha256,
        )
        values = capability.model_dump(exclude={"instruction", "origin", "boundary_editor_json"})
        request_type = BuildDocumentProposalRequest
        if capability.boundary_editor_json is not None:
            placement = getattr(selection, "paragraph_placement", None)
            if placement is None or native_rules is None:
                raise ValueError("Contextual Build placement requires an admitted boundary decision")
            if placement.target is not None:
                values.pop("page_body_offer", None)
                values.pop("page_end_offer", None)
                values["prose_target"] = placement.target
                request_type = BuildContextualProposalRequest
            elif explicit_build_page_target(capability, selection) is None:
                raise ValueError("Contextual Build placement requires an admitted boundary decision")
        request = request_type(
            **values,
            instruction=adapter.request.message,
            origin=origin,
        )
        history = adapter.build_frozen_history
        native_context=None
        if native_rules is not None:
            from application_state.agent_conversation.rules_authority_plan_packet import model_rules_frame
            rule_frame=model_rules_frame(native_rules.frame())
            if native_rules.native.record.execution.budget_use.calls or native_rules.native.record.execution.supports:
                raise ValueError('Used Rules requires an explicit creative acceptance contract')
            turn=adapter.fence.turn
            native_context=(turn.graph_context_receipt,turn.graph_context_execution,
                dict(provenance=turn.provenance,idempotency_key=turn.idempotency_key,work_proof=native_proof,
                    world_id=turn.world_id,conversation_id=turn.conversation_id,turn_id=turn.turn_id,attempt=turn.attempt))
            inputs=dict(_native_context=native_context,_native_rules_frame=rule_frame)
        else:
            from application_state.agent_conversation.build_related_pages import project as related_page_project
            from .build_authored_references import writer_material
            inputs=dict(related_authored_pages=related_page_project(adapter._broker_execution()),
                authored_reference_material=writer_material(adapter))
        if request.reference_image_id is not None:
            inputs["_reference_image"] = proposal_owner.load_reference_image(request, adapter.build_image_owner)
        writer_model = adapter._broker_execution().policy.provider_roles.writer.model
        expected = proposal_owner.prepare_writer_request(
            request, writer_model=writer_model, frozen_history=history, **inputs)
        adapter._build_writer_projection = ProposalWriterProjection(
            json.dumps(
                expected, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ),
            len(adapter._broker_execution().events),
            str(adapter.last_provider_attempt_id) if adapter.last_provider_attempt_id is not None else None,
        )

        prepared_native=received_native=reply_native=None
        async def authorize(prepared):
            nonlocal prepared_native
            if native_rules is None:
                return adapter.authorize_prepared_build_writer(prepared)
            from .plan_jev_writer import authorize_native_writer
            from application_state.agent_conversation.native_writer import model_input_frame
            if (prepared_native is not None or adapter.failure is not None
                    or getattr(adapter,'_build_native_acquisition_services',None) is not None
                    or getattr(adapter,'_plan_graph_read_services',None) is not None):
                return False
            authorize_native_writer(adapter,native_rules,native_proof,prepared,expected,
                model_input_frame(native_context[0],native_context[1]))
            prepared_native=prepared
            return True

        async def record(event):
            nonlocal received_native
            if native_rules is None:
                acknowledged=adapter.record_prepared_build_writer(event)
            else:
                if prepared_native is None or event.request!=prepared_native:
                    return False
                if event.outcome=='response_received':
                    if received_native is not None:
                        return False
                    received_native=event
                    return True
                transition={'sending':'sdk_entered','known_not_sent':'known_not_sent','outcome_unknown':'outcome_unknown'}.get(event.outcome)
                acknowledged=transition is not None and adapter.record_lifecycle(dict(transition=transition,
                    statusCode=event.http_status,runtimeApiRequestId=f'generationengine:{prepared_native.attempt_id}'))
            if acknowledged:
                self._entered(event,'writer')
            return acknowledged

        def capture_native(event):
            nonlocal received_native,reply_native
            from .plan_jev_writer import capture_native_reply
            observation=event.observation
            # This raw SDK event precedes GenerationClient's attempt accounting.
            # Its complete counted result is required before the owner proposes.
            if (prepared_native is None or reply_native is not None or observation.state.value!='completed'
                    or observation.retry_count!=0
                    or observation.provider_attempt_count is not None and observation.provider_attempt_count!=1):
                raise ValueError('Native proposal requires its one complete producing SDK response')
            received,received_native=received_native,None
            reply_native=capture_native_reply(adapter,native_rules,prepared_native,received,event.final_text)
            adapter.context_capture.answer_draft(event.final_text,
                producing_provider_attempt_id=UUID(prepared_native.attempt_id))

        started = time.perf_counter()
        self.failure_stage = "proposal_compose"
        try:
            action = await proposal_owner.compose_with_writer(
                request,
                TextDispatchGate(authorize, record),
                writer_model=writer_model,
                transport=self.writer_transport,
                frozen_history=history,
                proposal_authorize_transaction=adapter.service._authorize_transaction,
                proposal_validate_transaction=adapter.service._validate_transaction,
                **inputs,
                **({'_native_output_capture':capture_native} if native_rules is not None else {}),
            )
        except Exception as exc:
            self._failed(exc, started, "writer")
            raise
        self.failure_stage = "proposal_validation"
        if action.state != "proposed":
            raise ValueError("Proposal is unresolved; no regeneration or second writer")
        if (
            adapter.producing_provider_attempt_id
            != action.authorization.provider_attempt_id
        ):
            raise ValueError("Proposal result differs from acknowledged writer")
        if action.observation:
            self._record_observation(
                action.observation, (time.perf_counter() - started) * 1000, "writer"
            )
        self.failure_stage = "proposal_completion"
        completion = completion_for_proposal(action, adapter.turn.graph_context_receipt)
        if adapter.context_capture:
            adapter.context_capture.answer_draft(
                action.raw_response,
                producing_provider_attempt_id=action.authorization.provider_attempt_id,
            )
            adapter.context_capture.answer_context(ledger.BUILD_PROPOSAL_READY_TEXT)
        turn = adapter.stop()
        result=ledger.TurnResult(
                world_id=turn.world_id,
                conversation_id=turn.conversation_id,
                turn_id=turn.turn_id,
                expected_revision=turn.revision,
                assistant_text=ledger.BUILD_PROPOSAL_READY_TEXT,
                completion=completion,
                producing_provider_attempt_id=action.authorization.provider_attempt_id,
                claim_graph_event_ids={},
            )
        if native_rules is None:
            adapter.turn=adapter.service.complete_turn(result)
        else:
            from application_state.agent_conversation.native_rules_output import NativeRulesOutputProofV1
            if reply_native is None or prepared_native is None:
                raise ValueError('Native proposal has no acknowledged selected output')
            proof=NativeRulesOutputProofV1.from_capture(reply_native,
                prepared_request_json=prepared_native.body.decode(),rules_execution_id=native_rules.native.record.execution.scope.execution_id,
                producing_provider_attempt_id=action.authorization.provider_attempt_id)
            from application_state.agent_conversation.native_execution import uses_build_source_observation

            if uses_build_source_observation(adapter.turn.graph_context_execution):
                adapter.turn = adapter.service.complete_pending_native_base_turn(
                    result, output_proof=proof, expected_rules_revision=native_rules.native.record.revision,
                    work_proof=native_proof, authorize_current_access=adapter.pending_build_access,
                )
            else:
                adapter.turn = adapter.service.complete_native_base_turn(
                    result, output_proof=proof, expected_rules_revision=native_rules.native.record.revision,
                    work_proof=native_proof,
                )
        return adapter.turn
