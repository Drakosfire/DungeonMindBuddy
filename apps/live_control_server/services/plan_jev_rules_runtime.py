"""Lazy Plan Rules binding: actual selected question, no invented tool call."""
from contextlib import ExitStack, contextmanager, nullcontext

from application_state.agent_conversation.plan_jev_rules_lookup import prepare_authorization
from application_state.agent_conversation.plan_jev_decision import _owner
from application_state.agent_conversation.rules_authority_plan_packet import build_plan_rules_frame
from application_state.agent_conversation.rules_authority_policy import rules_capability, RulesCapabilityV1
from .native_rules_runtime import NativeRulesRuntime
from . import rules_lookup_broker as broker


@contextmanager
def _writer_rules_claim_lock(lock, measure):
    with ExitStack() as acquired:
        with measure("writer_rules_claim_lock_wait"):
            acquired.enter_context(lock)
        yield


class PlanRulesRuntime:
    def __init__(self, adapter, capability):
        self.capability = RulesCapabilityV1.model_validate(capability)
        from .agent_turn_service import _governed_graph_turn
        if adapter.request.surface.surface_id=='play' and (not _governed_graph_turn(adapter.request)
                or adapter.request.primary_work is None or adapter.request.primary_work.kind!='run'):
            raise ValueError('Play Rules requires the exact current Graph capability and Run')
        if (adapter.request.surface.surface_id not in {"plan", "build", "play"} or self.capability != rules_capability(graph=True)
                or adapter.rules_runtime is not None):
            raise ValueError("Plan Rules requires the exact current Graph capability")
        self.adapter, self.native = adapter, None
        self.selected = False
        self.call_ids = ()
        self.authoring = None

    def _initialize(self):
        # The first Jev call establishes the actual Plan claim. No Rules ledger,
        # conversation lookup, corpus read or provider call is needed to offer it.
        if self.native is None:
            if self.adapter.fence is None:
                raise ValueError("Plan Rules must wait for its actual Plan claim")
            from application_state.agent_conversation.native_context import SurfaceNativeContextReceiptV1
            from application_state.agent_conversation.native_execution import uses_build_source_observation
            if uses_build_source_observation(self.adapter.fence.turn.graph_context_execution):
                from application_state.agent_conversation.build_source_free import pending_turn_owner
                pending_turn_owner(self.adapter.fence.turn)
            elif type(self.adapter.fence.turn.graph_context_receipt) is SurfaceNativeContextReceiptV1:
                from application_state.agent_conversation.native_retrieval import owner
                owner(self.adapter.fence.turn)
            else:
                _owner(self.adapter.fence.turn)
            self.native = NativeRulesRuntime(self.adapter, self.capability)
            self.adapter.rules_runtime = self
        return self.native

    def restore_pending(self):
        """Reuse completed pending Rules work; never resend an unresolved lookup."""
        from application_state.agent_conversation.native_execution import uses_build_source_observation
        from application_state.agent_conversation.rules_authority_events import RulesToolAuthorizedV1, RulesQueryObservedV1
        if not uses_build_source_observation(self.adapter.fence.turn.graph_context_execution):
            return
        native = self._initialize()
        def restore():
            native._bind()
            events = native.record.execution.events
            calls = tuple(e.call_id for e in events if isinstance(e, RulesToolAuthorizedV1))
            settled = {e.call_id for e in events if type(e) is RulesQueryObservedV1}
            if any(call not in settled for call in calls):
                raise ValueError('Pending Rules recovery cannot resend an unresolved lookup')
            self.selected, self.call_ids = bool(calls), calls
        self.adapter.fence.rules_checkpoint(restore, lambda: native.record)

    def lookup_selected(self, parent_request_json):
        if self.selected:
            raise ValueError("Plan Rules cannot repeat the same selected question")
        native = self._initialize()
        a = self.adapter
        def lookup():
            turn = native._bind()
            event = prepare_authorization(native.record.execution, turn, parent_request_json)
            native.record = a.service.authorize_plan_jev_rules_lookup(native.record.execution.scope,
                expected_turn_revision=turn.revision, expected_ledger_revision=native.record.revision,
                event=event, parent_request_json=parent_request_json)
            self.selected = True  # a failed/unknown read is not automatically repeated
            delivery = a.service.execute_rules_lookup(native.record.execution.scope,
                expected_turn_revision=turn.revision, call_id=event.call_id,
                local_reader=lambda current: broker.prepare_plan_lookup(current, event.call_id, turn.user_text))
            native.record = delivery.record
            self.call_ids = (event.call_id,)
            return delivery
        return a.fence.rules_checkpoint(lookup, lambda: native.record)

    def frame(self):
        native = self._initialize()
        def materialize():
            native._bind()
            return build_plan_rules_frame(native.record.execution, self.call_ids)
        return self.adapter.fence.rules_checkpoint(materialize, lambda: native.record)

    def outcome(self, transition):
        if self.native is not None: self.native.outcome(transition)

    def adopt_writer_admission(self, view, record):
        """Publish the exact Rules row returned by the atomic App writer admission."""
        from application_state.agent_conversation.rules_authority_events import (
            RulesProviderAuthorizedV1, RulesProviderIncludedV1,
        )
        from application_state.agent_conversation.rules_authority_store import RulesLedgerRecordV1

        a = self.adapter
        measure = getattr(getattr(a, "trace", None), "measure_host_work", nullcontext)
        native = self._initialize()
        with _writer_rules_claim_lock(a.fence.renewer._lock, measure), measure("writer_rules_committed_admission"):
            previous = native.record
            turn = a.fence.renewer._turn
            if (type(record) is not RulesLedgerRecordV1 or previous is None
                    or record.revision != previous.revision + 1
                    or record.execution.scope != previous.execution.scope
                    or record.execution.state != 'active'):
                raise ValueError('Shared writer Rules acknowledgement differs from its admitted ledger')
            scope = record.execution.scope
            events = record.execution.events
            if ((scope.world_id, scope.conversation_id, scope.turn_id, scope.product_attempt)
                    != (turn.world_id, turn.conversation_id, turn.turn_id, turn.attempt)
                    or len(events) != len(previous.execution.events) + 2
                    or events[:-2] != previous.execution.events
                    or type(events[-2]) is not RulesProviderAuthorizedV1
                    or type(events[-1]) is not RulesProviderIncludedV1
                    or any((event.provider_attempt_id, event.request_envelope_sha256)
                           != (a.last_provider_attempt_id, view['payloadSha256']) for event in events[-2:])):
                raise ValueError('Shared writer Rules acknowledgement differs from its admitted input')
            native.record = record
            native.last_provider = {**view, 'providerAttemptId': str(a.last_provider_attempt_id)}
            native.last_prepared_json, native.last_reply = view['payloadJson'], None

    def authorize(self, view):
        from uuid import uuid4
        from application_state.agent_conversation.rules_authority_plan_packet import verify_plan_rules_packet_input
        from application_state.agent_conversation.rules_authority_events import (
            RulesPlanPacketProviderAuthorizedV1, RulesPlanPacketProviderIncludedV1)
        a = self.adapter
        measure = getattr(getattr(a, "trace", None), "measure_host_work", nullcontext)
        native = self._initialize()
        with _writer_rules_claim_lock(a.fence.renewer._lock, measure):
            with measure("writer_rules_owner_binding"):
                turn = native._bind()
            from application_state.agent_conversation.native_context import SurfaceNativeContextReceiptV1, BuildPendingContextReceiptV1
            if type(turn.graph_context_receipt) in (SurfaceNativeContextReceiptV1, BuildPendingContextReceiptV1):
                raise ValueError('Shared writer requires its atomic Rules acknowledgement')
            exposure = verify_plan_rules_packet_input(native.record.execution, turn, view["payloadJson"],
                expected_envelope_sha256=view["payloadSha256"])
            execution = native.record.execution
            common = dict(execution_id=execution.scope.execution_id, provider_attempt_id=a.last_provider_attempt_id,
                request_envelope_sha256=view["payloadSha256"], plan_context_receipt_sha256=exposure.plan_context_receipt_sha256,
                matched_outputs=exposure.matched_outputs)
            authorized = RulesPlanPacketProviderAuthorizedV1(kind="plan_packet_provider_authorized", event_id=uuid4(),
                sequence=len(execution.events), declared_support_refs=exposure.support_refs, **common)
            native.record = a.service.append_rules_provider_event(execution.scope, expected_turn_revision=turn.revision,
                expected_ledger_revision=native.record.revision, event=authorized, prepared_request_json=view["payloadJson"])
            included = RulesPlanPacketProviderIncludedV1(kind="plan_packet_provider_included", event_id=uuid4(),
                sequence=len(native.record.execution.events), support_refs=exposure.support_refs, **common)
            native.record = a.service.append_rules_provider_event(execution.scope, expected_turn_revision=turn.revision,
                expected_ledger_revision=native.record.revision, event=included, prepared_request_json=view["payloadJson"])
            native.last_provider = {**view, "providerAttemptId": str(a.last_provider_attempt_id)}
            native.last_prepared_json, native.last_reply = view["payloadJson"], None
        return True

    def capture_reply(self, reply):
        return self._initialize().capture_reply(reply)

    def complete(self, turn, reply, *, work_proof=None):
        measure = getattr(getattr(self.adapter, 'trace', None), 'measure_host_work', nullcontext)
        if self.authoring is None:
            return self._initialize().complete(turn, reply, work_proof=work_proof, measure=measure)
        from application_state.agent_conversation.plan_authoring import prepare_authoring_proposal
        action,capture=self.authoring
        def accept_base(result,proof,rules_revision):
            proposal=prepare_authoring_proposal(action,capture,turn,result,proof)
            return self.adapter.service.complete_plan_authoring_turn(result,proposal=proposal,
                output_proof=proof,expected_rules_revision=rules_revision,**({'work_proof':work_proof} if work_proof is not None else {}))
        def accept_mixed(result):
            proposal=prepare_authoring_proposal(action,capture,turn,result,result.output_proof)
            return self.adapter.service.complete_plan_authoring_mixed_turn(result,proposal=proposal,**({'work_proof':work_proof} if work_proof is not None else {}))
        return self._initialize().complete(turn, reply, accept_base=accept_base, accept_mixed=accept_mixed,
                                           work_proof=work_proof, measure=measure)
