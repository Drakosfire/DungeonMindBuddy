"""Shared native answer normalization through existing evidence/capture owners.

Producing SDK proof and domain normalization reuse the existing evidence owners.
Actual admission, atomic persistence and retained reads use their APP owners;
ordinary surface caller cutover remains a separate gate.
"""
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID
from types import SimpleNamespace

from pydantic import Field, model_validator

from . import types as t
from .build_draft_answer import DraftDiscussionV1, normalize_native_segment
from .revision_objective import adventure_revision_discussion
from .relationship_review import RelationshipCollaborationV3
from .revision_offer import RevisionOffer, run_discussion
from .lore_page_review import ProposedLorePage
from . import native_corpus as bodies
from . import native_plan_statements as statements
from . import native_plan_assertions as assertions
from .native_writer import verify_input_records
from .native_statement_input import Strict
from .rules_authority_types import canonical_bytes, canonical_sha256
from .source_writer_output import require_captured_answer, strict_json, surface_limitation, project_surface_limitations
from .surface_evidence_answer import (native_fact_segment, status_for,
    authored_block_index, authored_selected_segment, validate_authored_shape)

from .build_saved_statblock import SavedStatblockPdfPin
from .world_session_answers import SessionClaim, claim_projector, validate_claims as check_sessions


class StatblockPdfClaim(Strict):
    kind: Literal['statblock_pdf_claim']
    text: str
    scope: SavedStatblockPdfPin
    assertion_id: str
    evidence_ref_id: str


NativeSegment = Annotated[
    t.SourcePassageClaimV1 | t.NativeAssertionClaimV1 | t.SurfaceAuthoredExcerptV1 | t.SessionSummaryV1
    | t.DraftReferenceClaimV1 | t.RelatedPageClaim | t.SavedSourceClaimV1 | DraftDiscussionV1 | RevisionOffer
    | t.PlanWorldGraphProposalSegmentV1 | t.SurfaceLimitationV1 | StatblockPdfClaim | SessionClaim,
    Field(discriminator='kind'),
]


class SurfaceNativeCompletionV1(Strict):
    schema_: Literal['dmb_surface_native_completion_v1'] = Field(default='dmb_surface_native_completion_v1', alias='schema')
    surface_id: Literal["build", "plan", "play", "workspace", "index"]
    context_receipt_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    producing_provider_attempt_id: UUID
    answer_basis: Literal['mixed_evidence'] = 'mixed_evidence'
    answer_context_status: t.SurfaceEvidenceStatusV1 | Literal['discussion']
    answer_segments: list[NativeSegment] = Field(max_length=128)
    collaboration: RelationshipCollaborationV3 | ProposedLorePage | None
    contextual_choice_requests: tuple[str, ...] | None = Field(default=None, exclude_if=lambda value: value is None)
    saved_source_citations: list[t.BuildSectionSegmentBindingV1] = Field(max_length=128)
    native_body_citations: list[t.NativeBodyExcerptCitationV1] = Field(max_length=t.MAX_CITATION_SOURCE_READ_IDS)
    native_clause_citations: list[t.NativeStatementClauseCitationV1] = Field(max_length=t.MAX_CITATION_SOURCE_READ_IDS)
    native_assertion_citations: list[t.NativeAssertionCitation] = Field(max_length=t.MAX_CITATION_SOURCE_READ_IDS)

    @property
    def revision_offer(self):
        return next((s for s in self.answer_segments if isinstance(s, RevisionOffer)), None)

    @model_validator(mode='after')
    def supported_shape(self):
        validate_authored_shape(self.answer_segments)
        offer = self.revision_offer
        if offer is not None:
            if (self.collaboration is not None
                    or any(s.kind != "limitation" for s in self.answer_segments[self.answer_segments.index(offer)+1:])):
                raise ValueError("Expected one final revision offer")
        if self.contextual_choice_requests is not None:
            from .collaboration import ProposedQuestions

            if (self.surface_id != "build" or type(self.collaboration) is not ProposedQuestions
                    or len(self.collaboration.questions) != 1
                    or len(self.contextual_choice_requests) != len(self.collaboration.questions[0].options or ())
                    or any(not request.strip() or len(request) > 2000 for request in self.contextual_choice_requests)):
                raise ValueError("Contextual choice requests require their exact Build question options")
        build=[s for s in self.answer_segments if isinstance(s,(t.DraftReferenceClaimV1,t.SavedSourceClaimV1,StatblockPdfClaim))]
        if isinstance(self.collaboration, ProposedLorePage) and any(
            segment.kind not in {"source_passage_claim", "limitation"}
            and not (segment.kind == "proposal" and segment.label == "invented_idea")
            for segment in self.answer_segments
        ):
            raise ValueError("Lore draft requires source passages or clearly labeled proposals")
        from .collaboration import ProposedConnectedPage
        if self.collaboration is not None and self.surface_id != 'build' and not (
                self.surface_id=='plan' and isinstance(self.collaboration,ProposedConnectedPage)):
            raise ValueError('This surface does not own the proposed collaboration')
        if build and self.surface_id != 'build':
            raise ValueError('Build work discussion and saved claims require their actual surface owner')
        saved={i:s for i,s in enumerate(self.answer_segments) if isinstance(s,t.SavedSourceClaimV1)}
        indices=[c.segment_index for c in self.saved_source_citations]
        if indices != sorted(saved) or any(c.text_sha256 != sha256(saved[c.segment_index].text.encode()).hexdigest()
                for c in self.saved_source_citations):
            raise ValueError('Saved work claims require one exact text-bound citation mapping')
        authored=[support for segment in self.answer_segments for support in
            (segment.supports if isinstance(segment,t.SessionSummaryV1) else [segment])
            if isinstance(support,t.SurfaceAuthoredQuoteV1)]
        allowed={'plan':{'plan','session'},'play':{'play','session'}}.get(self.surface_id,set())
        if any(s.source_kind not in allowed for s in authored):
            raise ValueError('Shared authored excerpts require their actual surface or session owner')
        if not self.answer_segments and self.collaboration is None:
            raise ValueError('Native completion cannot be empty')
        status=status_for(self.answer_segments) if self.answer_segments else 'discussion'
        if any(not s.text.strip() for s in self.answer_segments) or self.answer_context_status != status:
            raise ValueError('Native completion status differs from its typed segments')
        source = {i for i,s in enumerate(self.answer_segments) if isinstance(s,t.SourcePassageClaimV1)}
        graph = {i for i,s in enumerate(self.answer_segments) if isinstance(s,t.NativeAssertionClaimV1)}
        if source != {c.segment_index for c in [*self.native_body_citations,*self.native_clause_citations]}:
            raise ValueError('Native source claims require their exact source citation family')
        if graph != {c.segment_index for c in self.native_assertion_citations}:
            raise ValueError('Native assertions require their exact assertion citation family')
        keys = []
        for c in self.native_body_citations:
            keys.append(('body',c.segment_index,c.read_event_id,c.section_id))
            if (c.text_sha256 != sha256(self.answer_segments[c.segment_index].text.encode()).hexdigest()
                    or c.line_end < c.line_start):
                raise ValueError('Native body citation changed its segment text or extent')
        keys += [('statement',c.segment_index,c.statement_id) for c in self.native_clause_citations]
        keys += [('assertion',c.segment_index,c.read_event_id,c.assertion_id,c.evidence_ref_id) for c in self.native_assertion_citations]
        if len(keys) != len(set(keys)):
            raise ValueError('Native completion repeats a citation')
        for segment in self.answer_segments:
            if isinstance(segment,t.SurfaceLimitationV1) and segment != surface_limitation(segment.code,segment.question_phrase):
                raise ValueError('Native limitation prose must come from its owner')
        if len(canonical_bytes(self)) > 1_048_576:
            raise ValueError('Native completion exceeds the existing storage budget')
        return self



def require_object_only_completion(completion):
    """Check the typed zero-text shape, without granting acceptance authority."""
    if type(completion) is not SurfaceNativeCompletionV1:
        raise ValueError('Object-only output requires the exact shared native completion')
    checked = SurfaceNativeCompletionV1.model_validate_json(
        completion.model_dump_json(by_alias=True), strict=True)
    if checked.answer_segments or checked.collaboration is None or checked.answer_context_status != 'discussion':
        raise ValueError('Object-only output requires a typed review without answer text')
    return checked


def _pending_graph_identity(receipt, execution):
    from .native_execution import NativeBuildSourceSettledV1, uses_build_source_observation
    from .native_context import NativePlanGraphQueryPendingV1, NativePlayWorldPendingV1

    if uses_build_source_observation(execution):
        settlement = next((event for event in execution.events if type(event) is NativeBuildSourceSettledV1), None)
        authority = getattr(settlement.native_query, 'authority', None) if settlement is not None else None
        if authority is None:
            raise ValueError('Build native citation has no admitted source identity')
        return authority.managed_world_id, authority.native_world_id, authority.revision_id
    query = receipt.native_query
    if (type(query) is NativePlayWorldPendingV1
            or type(query) is NativePlanGraphQueryPendingV1 and query.authority is None):
        from .native_execution import effective_native_query

        authority = getattr(effective_native_query(receipt, execution), 'authority', None)
        if authority is None:
            raise ValueError('Native citation has no admitted Graph settlement')
        return authority.managed_world_id, authority.native_world_id, authority.revision_id
    return None


def _validate_citations(completion, receipt, execution, auth, evidence):
    if (execution.policy.action.surface_id == "play"
            and any(isinstance(s, DraftDiscussionV1) for s in completion.answer_segments)
            and any(s.kind not in ("discussion", "limitation", "revision_offer") for s in completion.answer_segments)):
        raise ValueError("Play requires its own answer segments")
    if completion.revision_offer is not None:
        action = execution.policy.action
        if ((action.surface_id == "play" and not run_discussion(execution))
                or getattr(getattr(action.intent, "working_text", None), "requested_change", None)
                or completion.revision_offer.author_quote not in action.intent.message):
            raise ValueError("Offered revision does not belong to this World correction")
    if execution.policy.action.surface_id == "world":
        if completion.collaboration is not None or any(not isinstance(segment, (
                t.SourcePassageClaimV1, t.NativeAssertionClaimV1, t.RelatedPageClaim, DraftDiscussionV1, RevisionOffer,
                t.PlanWorldGraphProposalSegmentV1, t.SurfaceLimitationV1, SessionClaim,
        )) for segment in completion.answer_segments):
            raise ValueError("World discussion cannot contain unregistered claims or authoring")
    elif (completion.surface_id in {"plan", "play"} and any(
            isinstance(s, DraftDiscussionV1) for s in completion.answer_segments)
          and not adventure_revision_discussion(execution)):
        digest = getattr(execution.policy.action, "prior_graph_save_sha256", None)
        from .native_plan_opening import anchored_discussion
        if auth.plan_dialogue:
            from .native_plan_opening import opening_dialogue_sha256
            from .revision_offer import plan_dialogue_allowed
            history = getattr(receipt.assembled_input, "dialogue_sha256", None)
            if not plan_dialogue_allowed(execution, has_history=bool(history and history != opening_dialogue_sha256([]))):
                raise ValueError("Plan dialogue lacks admitted history")
        elif (not digest or not anchored_discussion(execution) or len(completion.answer_segments) != 1
                or digest != t.canonical_sha256(completion.answer_segments[0].text)):
            raise ValueError("Adventure discussion needs its verified opening")
    # Evidence is freshly reconstructed by this module's entry point, never an
    # arbitrary caller-supplied list or a second persisted inclusion manifest.
    pending_identity = None
    if completion.native_clause_citations or completion.native_assertion_citations:
        pending_identity = _pending_graph_identity(receipt, execution)
    statements.validate_citation_records(completion, receipt, auth,
        {read.support.statement_id:read for _,_,read in evidence.native_statements},
        pending_identity=pending_identity)
    assertions.validate_citation_records(completion, receipt, auth,
        {(event.event_id,read.assertion.assertion_id):(event,read) for _,event,read in evidence.native_assertions},
        pending_identity=pending_identity)
    bodies.validate_body_support_citations(completion, evidence.body_excerpts,
        producer=auth.provider_attempt_id,envelope_sha256=auth.envelope_sha256,before_sequence=auth.sequence)
    from .build_related_pages import validate_claims as validate_related_claims
    validate_related_claims(completion,execution)
    check_sessions(completion, execution)
    selected={read.event_id:read for read in evidence.saved_sections}
    for citation in completion.saved_source_citations:
        segment=completion.answer_segments[citation.segment_index]
        if any(event_id not in selected or selected[event_id].source_basis.content_sha256 != segment.content_sha256
                for event_id in citation.section_event_ids):
            raise ValueError('Saved work citation differs from its actual included Build read')
    if execution.policy.action.surface_id=='build':
        from .plan_objective import validate_completion as validate_plan_output
        validate_plan_output(completion,execution,auth.provider_attempt_id)
        if isinstance(completion.collaboration, ProposedLorePage):
            reviews = [
                event for event in execution.events
                if isinstance(event, t.BuildRequestedWorkResolutionV1)
                and event.requested_work in ("review_lore_page", "review_lore_page_from_conversation")
                and event.resolution["barrier"] is None
            ]
            if len(reviews) != 1:
                raise ValueError("Lore draft lacks its admitted Build review")
            completion.collaboration.destination.bind(
                execution.policy.action.intent.message,
                conversational=reviews[0].requested_work == "review_lore_page_from_conversation",
                has_body=bool(completion.collaboration.open_questions) or any(
                    segment.kind != "limitation" for segment in completion.answer_segments),
            )
        if completion.collaboration is not None and completion.collaboration.kind=='connected_page':
            from .connected_page_origins import execution_rows
            from .collaboration import saved_excerpt
            saved_excerpt(completion.collaboration,execution_rows(execution,receipt.work_context.source_basis,auth.provider_attempt_id))
    if completion.surface_id=='plan' and completion.collaboration is not None:
        from .plan_jev_decision import connected_page_review_enabled
        from .collaboration import ProposedConnectedPage, saved_excerpt
        from .connected_page_origins import execution_rows
        if not connected_page_review_enabled(execution) or not isinstance(completion.collaboration,ProposedConnectedPage):
            raise ValueError('Plan collaboration lacks its explicit creation-review selection')
        saved_excerpt(completion.collaboration,execution_rows(execution,None,auth.provider_attempt_id))
    bindings = [e for e in execution.events if isinstance(e,t.CompletionBindingEventV1)]
    if bindings and (len(bindings) != 1 or bindings[0].provider_attempt_id != auth.provider_attempt_id
            or bindings[0].completion_sha256 != canonical_sha256(completion) or bindings[0].claim_graph_event_ids):
        raise ValueError('Native completion changed its stored producer binding')


def _complete_page_reads(execution, citations):
    from .native_corpus import NativeBodyReadObservedV1, body_input_partial
    from .native_play_source_settlement import world_page_only

    if not citations or not world_page_only(execution) or body_input_partial(execution):
        return False
    current = {e.event_id for e in execution.events if isinstance(e, NativeBodyReadObservedV1)}
    return all(c.read_event_id in current for c in citations)


def normalize_output(receipt, execution, authorization, *, prepared_request_json, raw_output_json,
                     capture, trace, world_id, conversation_id, turn_id, attempt,
                     provenance, idempotency_key, work_proof, play_context_receipt=None):
    """Reconstruct completion from exact producing input and final captured SDK text.

    The caller supplies its locked Turn identity and protected trace. This helper
    grants no read, write, publication, Rules or authored-work authority.
    """
    evidence = verify_input_records(receipt,execution,authorization,prepared_request_json,
        provenance=provenance,idempotency_key=idempotency_key,work_proof=work_proof,
        world_id=world_id,conversation_id=conversation_id,turn_id=turn_id,attempt=attempt,
        play_context_receipt=play_context_receipt, retained_build_proof=True)
    responses = [e for e in execution.events if isinstance(e,t.ProviderOutcomeEventV1)
        and e.provider_attempt_id == authorization.provider_attempt_id and e.outcome == 'response_received']
    if (len(responses) != 1 or not responses[0].request_id
            or responses[0].request_id != getattr(capture,'api_request_id',None)
            or any(not isinstance(e,t.CompletionBindingEventV1) for e in execution.events if e.sequence > responses[0].sequence)):
        raise ValueError('Native completion requires its final acknowledged SDK response')
    if (getattr(capture,'provider',None),getattr(capture,'model',None),getattr(capture,'api_mode',None)) != (
            authorization.provider,authorization.model,authorization.api_mode):
        raise ValueError('Native completion capture differs from its actual writer')
    if not isinstance(getattr(capture,'authorization_id',None),str) or not capture.authorization_id.strip():
        raise ValueError('Native completion lacks its actual SDK capture identity')
    from .native_rules_output import verify_captured_text
    verify_captured_text(capture,authorization_id=capture.authorization_id,api_request_id=responses[0].request_id,
        request_envelope_sha256=authorization.envelope_sha256,prepared_request_json=prepared_request_json,
        raw_output_json=raw_output_json,raw_output_sha256=sha256(raw_output_json.encode()).hexdigest(),
        raw_output_utf8_bytes=len(raw_output_json.encode()),response_sha256=responses[0].response_sha256)
    require_captured_answer(trace,world_id=world_id,conversation_id=conversation_id,turn_id=turn_id,
        attempt=attempt,provider_attempt_id=authorization.provider_attempt_id,
        context_receipt_sha256=receipt.context_receipt_sha256,raw_output_json=raw_output_json)
    return normalize_candidate(strict_json(raw_output_json),receipt,execution,authorization,evidence)


def normalize_statblock_variant(candidate, work_frame, *, variant_edits=False, variant_witnesses=False,
                                variant_carried_condition=False, variant_passage_review=False,
                                variant_trigger_retention=False, variant_passage_witnesses=False):
    from .native_build_work_view import variant_draft_passages, variant_sources

    proposal = candidate.get("statblock_variant")
    if proposal is None:
        return None
    sources = variant_sources(work_frame)
    keys = {"source", "add_rules", "replace_rules"} if variant_edits else {"source", "definition"}
    if variant_passage_review:
        keys.add("passage_review")
    if not isinstance(proposal, dict) or set(proposal) != keys:
        raise ValueError("Statblock variant does not match its producing format")
    if variant_passage_review:
        review = proposal["passage_review"]
        passages = variant_draft_passages(work_frame)
        dispositions = ("retain", "change", "omit")
        if variant_trigger_retention:
            dispositions += ("retain_trigger",)
        if (not passages or not isinstance(review, dict) or set(review) != set(passages)
                or any(value not in dispositions for value in review.values())):
            raise ValueError("Statblock variant must review every offered draft passage")
        if variant_trigger_retention:
            _validate_retained_trigger_bindings(proposal, passages)
    source = proposal["source"]
    if not isinstance(source, str) or source not in sources:
        raise ValueError("Statblock variant base was not admitted")
    from apps.live_control_server.services.conversation_variant_save import ConversationVariantDraft

    base = sources[source]
    if variant_witnesses:
        markdown = work_frame.get("working_draft_context", {}).get("draft_markdown", "")
        witnessed_passages = None
        if variant_passage_witnesses:
            witnessed_passages = {
                handle for handle in variant_draft_passages(work_frame)
                if proposal["passage_review"][handle] != "omit"
            }
        proposal = {
            field: _unwrap_witnessed_edits(
                proposal[field], markdown, carried_condition=variant_carried_condition,
                witnessed_passages=witnessed_passages,
            )
            for field in ("add_rules", "replace_rules")
        }
    definition = (
        _apply_statblock_rule_edits(base["definition"], proposal)
        if variant_edits else proposal["definition"]
    )
    return ConversationVariantDraft(base_event_id=base["event_id"], definition=definition)


def _validate_retained_trigger_bindings(proposal, passages):
    required = {
        handle: passages[handle] for handle, decision in proposal["passage_review"].items()
        if decision == "retain_trigger"
    }
    covered = set()
    for field in ("add_rules", "replace_rules"):
        edits = proposal[field]
        if not isinstance(edits, list):
            raise ValueError("Statblock rule edits must be arrays")
        for edit in edits:
            if not isinstance(edit, dict):
                raise ValueError("Statblock rule edits must be objects")
            condition = edit.get("carried_condition")
            if condition is None:
                continue
            if not isinstance(condition, str) or not condition.strip():
                raise ValueError("Carried trigger requires exact authored text")
            matches = [handle for handle, passage in required.items() if condition in passage]
            rule = edit.get("rule")
            activation = rule.get("activation") if isinstance(rule, dict) else None
            trigger = activation.get("trigger") if isinstance(activation, dict) else None
            if len(matches) != 1 or not isinstance(trigger, dict):
                raise ValueError("Carried trigger must bind to one retained trigger passage and a typed rule")
            if activation.get("timing_text") is not None or trigger.get("source_element_key") is not None:
                raise ValueError("Carried trigger cannot add timing or a rule dependency")
            covered.add(matches[0])
    if covered != required.keys():
        raise ValueError("Every retained trigger passage requires a carried condition")


def _unique_authored_quote(markdown, quote):
    start = markdown.find(quote) if isinstance(quote, str) and quote.strip() else -1
    return start >= 0 and markdown.find(quote, start + 1) < 0


def _unwrap_witnessed_edits(edits, markdown, *, carried_condition=False, witnessed_passages=None):
    from copy import deepcopy
    if not isinstance(edits, list):
        raise ValueError("Witnessed statblock rule edits must be arrays")
    rules = []
    witness_field = "authored_quotes" if witnessed_passages is None else "authored_passages"
    fields = {witness_field, "rule"}
    if carried_condition:
        fields.add("carried_condition")
    for edit in edits:
        if not isinstance(edit, dict) or set(edit) != fields:
            raise ValueError("Each witnessed edit must contain its quotes and rule")
        witnesses = edit[witness_field]
        if not isinstance(witnesses, list):
            raise ValueError("Authored rule witnesses must be an array")
        if witnessed_passages is None:
            for quote in witnesses:
                if not _unique_authored_quote(markdown, quote):
                    raise ValueError("Statblock rule witness must identify exact authored text")
        else:
            for handle in witnesses:
                if not isinstance(handle, str) or handle not in witnessed_passages:
                    raise ValueError("Statblock rule witness must select an offered, non-omitted passage")
        rule = edit["rule"]
        condition = edit.get("carried_condition")
        if condition is not None:
            if not _unique_authored_quote(markdown, condition):
                raise ValueError("Carried condition must identify exact authored text")
            rule = deepcopy(rule)
            trigger = rule.get("activation", {}).get("trigger")
            if not isinstance(trigger, dict) or not isinstance(rule.get("rules_text"), str):
                raise ValueError("Carried condition requires a typed trigger and rule consequences")
            trigger["condition_text"] = condition
            rule["rules_text"] = condition + "\n\n" + rule["rules_text"]
        rules.append(rule)
    return rules


def _apply_statblock_rule_edits(base, proposal):
    from copy import deepcopy

    from apps.live_control_server.integrations.dungeonmind_statblocks.generated.models import RuleElementInput

    definition = deepcopy(base)
    rules = definition["rule_elements"]
    inherited = {rule["key"]: index for index, rule in enumerate(rules)}
    for field in ("replace_rules", "add_rules"):
        if not isinstance(proposal[field], list):
            raise ValueError("Statblock rule edits must be arrays")
    available_keys = inherited.keys() | {
        raw["key"] for raw in proposal["add_rules"]
        if isinstance(raw, dict) and isinstance(raw.get("key"), str)
    }
    edited = set()
    for field in ("replace_rules", "add_rules"):
        for raw in proposal[field]:
            rule = RuleElementInput.model_validate(raw).model_dump(mode="json")
            # The statblock service uses an empty cost list for a rule with no costs.
            if rule["costs"] is None:
                rule["costs"] = []
            key = rule["key"]
            if key in edited or (key in inherited) != (field == "replace_rules"):
                raise ValueError("Statblock rule edit key conflicts with the saved base")
            edited.add(key)
            if field == "replace_rules":
                original = rules[inherited[key]]
                mechanic = rule["mechanic"]
                if (
                    original["mechanic"]["kind"] == "human_adjudicated"
                    and rule["automation_support"] == "manual"
                    and mechanic["kind"] == "multiattack"
                    and len(mechanic["sequences"]) == 1
                    and mechanic["sequences"][0]["element_key"] not in available_keys
                ):
                    # A summon can name a separate creature in its rules text.
                    # The sequence field can target only local rule elements.
                    rule["mechanic"] = original["mechanic"]
                rules[inherited[key]] = rule
            else:
                mechanic = rule["mechanic"]
                if (rule["automation_support"] == "manual"
                        and mechanic["kind"] == "multiattack"
                        and mechanic["sequences"] == [
                            {"element_key": key, "count": 1, "choice_group": None},
                        ]):
                    # A manual rule pointing only to itself has no executable
                    # attack sequence. Its existing rules text governs play.
                    rule["mechanic"] = {"kind": "human_adjudicated", "adjudication_tags": []}
                rules.append(rule)
    if not edited:
        raise ValueError("Statblock variant must propose at least one rule edit")
    return definition


def _offer_excerpts(evidence):
    """Require a literal match in both the wire view and the exact citable bytes."""
    from .native_corpus import PriorBodyWriterSupport

    presented = {row["excerpt_handle"]: row["text"]
                 for row in evidence.frame["native_body_evidence"]["excerpts"]}
    for item in evidence.body_excerpts:
        original = item.support.passage if isinstance(item, PriorBodyWriterSupport) else item.passage()[1]
        yield item.handle, presented[item.handle], original


def normalize_candidate(candidate, receipt, execution, authorization, evidence):
    """Normalize the actual parsed partition after its producer/input proof.

    Mixed Rules responses have one captured outer body. Their base partition
    uses this same algorithm without manufacturing a second provider response.
    """
    from .plan_contextual_targets import is_question
    if getattr(evidence, "creative_selection", False) and isinstance(candidate, dict):
        from .creative_writer import FORMAT, split
        candidate, _ = split(candidate, format_name=FORMAT, messages=evidence.output_work_frame["dialogue_reference"])
    if getattr(evidence, "revision_input", None) is not None:
        from .revision_output import completion_for
        return completion_for(candidate, receipt, execution, authorization, evidence.revision_input)
    if is_question(execution):
        from .plan_contextual_questions import decode_question
        text = decode_question(candidate, execution)
        segment = t.PlanWorldGraphProposalSegmentV1(kind='proposal', label='invented_idea', text=text)
        completion = SurfaceNativeCompletionV1(surface_id='plan',
            context_receipt_sha256=receipt.context_receipt_sha256,
            producing_provider_attempt_id=authorization.provider_attempt_id,
            answer_context_status=status_for([segment]), answer_segments=[segment], collaboration=None,
            saved_source_citations=[], native_body_citations=[], native_clause_citations=[], native_assertion_citations=[])
        _validate_citations(completion, receipt, execution, authorization, evidence)
        from .surface_evidence_answer import validate_authored_owners
        validate_authored_owners(completion, receipt)
        return completion
    from .build_intentional_response import native_review_enabled, normalize_native_review
    from .plan_jev_decision import connected_page_review_enabled
    plan_review=connected_page_review_enabled(execution)
    review_enabled=plan_review or execution.policy.action.surface_id=='build' and native_review_enabled(evidence.work_frame)
    keys={'schema','answer_segments','limitations','requested_detail_gaps'} | ({'collaboration'} if review_enabled else set())
    if evidence.variant_format:
        keys.add("statblock_variant")
    if (not isinstance(candidate,dict) or set(candidate) != keys
            or candidate['schema'] != evidence.frame['answer_policy'] or not isinstance(candidate['answer_segments'],list)):
        raise ValueError('Native completion requires its exact producing answer policy')
    if evidence.variant_visible_reply and not candidate['answer_segments']:
        raise ValueError('Native variant completion requires a visible reply')
    if evidence.variant_format:
        normalize_statblock_variant(candidate, evidence.work_frame, variant_edits=evidence.variant_edits,
            variant_witnesses=evidence.variant_witnesses,
            variant_carried_condition=evidence.variant_carried_condition,
            variant_passage_review=evidence.variant_passage_review,
            variant_trigger_retention=evidence.variant_trigger_retention,
            variant_passage_witnesses=evidence.variant_passage_witnesses)
    rows = candidate['answer_segments']
    review = candidate.get('collaboration')
    # Preserve the completion's limit on the raw provider response too: a
    # large run of redundant rows must not become valid merely by filtering.
    if len(rows) > 128:
        raise ValueError('Native completion exceeds the answer segment limit')
    # Filter before constructing citations so their segment indexes still
    # refer to the final answer. Only an exact plain-discussion duplicate is
    # redundant; source and other evidence-bearing rows remain untouched.
    if review_enabled and not plan_review and isinstance(review, dict) and review.get('kind') == 'questions':
        from .collaboration import ProposedQuestions
        questions = ProposedQuestions.model_validate(review)
        question_texts = {question.text.strip() for question in questions.questions}
        rows = [row for row in rows if not (
            isinstance(row, dict) and set(row) == {'kind', 'text'}
            and row.get('kind') == 'discussion' and isinstance(row.get('text'), str)
            and row['text'].strip() in question_texts
        )]
    segments, body_cites, statement_cites, assertion_cites,saved_cites = [], [], [], [],[]
    blocks,selectors=authored_block_index(evidence.authored,str(evidence.idempotency_key),local=evidence.authored_local)
    selected_blocks=set()
    pending_identity = None
    offer = None
    session_claim = None
    for row in rows:
        if row == {"kind": "prior_graph_save"}:
            from .native_plan_opening import graph_save_readback
            text = graph_save_readback(execution, evidence.output_work_frame)
            if (not text or len(rows) != 1 or review or candidate["limitations"] or candidate["requested_detail_gaps"]):
                raise ValueError("Prior Graph result requires one verified historical reply")
            segments.append(DraftDiscussionV1(kind="discussion", text=text))
            continue
        if (not isinstance(row,dict) or row.get('kind') not in {'authored_excerpt', 'statblock_pdf_claim'}
                and (not isinstance(row.get('text'),str) or not row['text'].strip())):
            raise ValueError('Native completion contains an invalid segment')
        if offer is not None:
            raise ValueError("A revision offer must end the visible answer")
        if row.get("kind") == "revision_offer":
            if not evidence.revision_offers:
                raise ValueError("This writer cannot propose a source revision")
            offer = RevisionOffer.model_validate(row)
            cited = {c.segment_index for c in (*body_cites, *statement_cites, *assertion_cites, *saved_cites)}
            quote = offer.bind(instruction=execution.policy.action.intent.message,
                dialogue=evidence.output_work_frame.get("dialogue_reference", evidence.offer_dialogue),
                supported=(text for i, s in enumerate(segments)
                           if i in cited or isinstance(s, t.RelatedPageClaim)
                           for text in (s.account_texts(offer) if isinstance(s, t.RelatedPageClaim) else (s.text,))),
                excerpts=_offer_excerpts(evidence))
            if quote is not None:
                segment, body, _, _ = native_fact_segment(quote, policy=candidate["schema"],
                    receipt=receipt, auth=authorization, support=evidence, index=len(segments))
                segments.append(segment)
                body_cites.extend(body)
            segments.append(offer)
        elif row.get("kind") == "session_record_claim":
            if session_claim is None:
                session_claim = claim_projector(execution)
            from .evidence_selection import bind_session, selected_sessions
            if selected_sessions(evidence.output_work_frame):
                row = bind_session(row, evidence.work_frame)
            segments.append(session_claim(row))
        elif row.get("kind") == "discussion" and (execution.policy.action.surface_id == "world"
                or authorization.plan_dialogue or adventure_revision_discussion(execution)):
            segments.append(DraftDiscussionV1.model_validate(row))
        elif row.get('kind') in {'draft_reference_claim','related_page_claim','saved_source_claim','discussion'}:
            from .evidence_selection import bind_native_page, bind_page, indexed, indexed_build
            passage = None
            selected_build = evidence.build_local and indexed_build(evidence.output_work_frame)
            if row.get("kind") == "related_page_claim" and (selected_build or (
                    execution.policy.action.surface_id == "plan" and indexed(evidence.output_work_frame))):
                row, passage = bind_native_page(row, evidence.work_frame, evidence.output_work_frame)
            elif row.get("kind") == "related_page_claim" and indexed(evidence.output_work_frame):
                row, passage = bind_page(row, evidence.work_frame)
            if execution.policy.action.surface_id != 'build':
                from .build_related_pages import discussion_page_read_enabled
                from .native_execution import FocusedRecapRead
                if row.get("kind") != "related_page_claim":
                    raise ValueError('Build work output cannot borrow another surface')
                row = dict(row)
                from .native_plan_work_view import resolve_related_read_alias
                row['read_id'] = resolve_related_read_alias(row.get('read_id'),evidence.related_pages)
                focused = execution.policy.action.surface_id == "world" and any(
                    isinstance(read, FocusedRecapRead) and str(read.read_id) == row["read_id"]
                    for read in evidence.related_pages)
                if not focused and not discussion_page_read_enabled(execution):
                    raise ValueError("Build work output cannot borrow another surface")
            if evidence.build_local:
                from .native_build_work_view import resolve_selectors
                row=resolve_selectors(row,evidence.work_frame)
                if selected_build and row["kind"] == "saved_source_claim":
                    if set(row) != {"kind", "text", "section_read_ids"}:
                        raise ValueError("Saved claims require section selections only")
                    by_id = {str(read.read_id): read.text for read in evidence.saved_sections}
                    if any(key not in by_id for key in row["section_read_ids"]):
                        raise ValueError("Unadmitted section selection")
                    row["supporting_quotes"] = [by_id[key] for key in row["section_read_ids"]]
            segment,citation=normalize_native_segment(row,draft_record=evidence.draft_record,
                passage=passage, projected_pages=passage is not None or execution.policy.action.surface_id == 'world',
                saved_sections=evidence.saved_sections,related_pages=evidence.related_pages,source_basis=getattr(receipt.work_context,'source_basis',None),index=len(segments))
            segments.append(segment)
            if citation is not None:
                saved_cites.append(citation)
        elif row.get('kind') == 'statblock_pdf_claim':
            from .native_build_work_view import resolve_statblock_pdf_quote
            from .evidence_selection import indexed_build, bind_pdf
            if evidence.build_local and indexed_build(evidence.output_work_frame):
                row = bind_pdf(row, evidence.work_frame)

            if (execution.policy.action.surface_id != 'build' or not evidence.build_local
                    or set(row) != {'kind', 'source', 'quote'}):
                raise ValueError('PDF claim requires the producing Build work frame')
            scope, assertion_id, evidence_ref_id = resolve_statblock_pdf_quote(
                evidence.work_frame, row['source'], row['quote'])
            segments.append(StatblockPdfClaim(kind='statblock_pdf_claim', text=row['quote'],
                scope=scope, assertion_id=assertion_id, evidence_ref_id=evidence_ref_id))
        elif row.get('kind') in {'authored_excerpt','session_summary'}:
            segments.append(authored_selected_segment(row,blocks=blocks,selectors=selectors,selected_blocks=selected_blocks))
        elif row.get('kind') == 'proposal':
            segments.append(t.PlanWorldGraphProposalSegmentV1.model_validate(row))
        else:
            if pending_identity is None and row.get('kind') in {'native_assertion_claim', 'native_statement_report'}:
                pending_identity = _pending_graph_identity(receipt, execution)
            segment, body, statement, assertion = native_fact_segment(row,policy=candidate['schema'],
                receipt=receipt,auth=authorization,support=evidence,index=len(segments),
                pending_identity=pending_identity)
            segments.append(segment)
            body_cites.extend(body)
            statement_cites.extend(statement)
            assertion_cites.extend(assertion)
    from .evidence_selection import bind_review
    review = bind_review(review, evidence.output_work_frame)
    if review_enabled and evidence.build_local and review is not None:
        from .native_build_work_view import resolve_selectors
        review=resolve_selectors(review,evidence.work_frame)
    if plan_review and review is not None:
        from .collaboration import ProposedConnectedPage, saved_excerpt
        from .native_plan_work_view import resolve_related_read_alias
        from .connected_page_origins import execution_rows
        if not isinstance(review,dict):
            raise ValueError('Plan creation review requires its typed proposal')
        review=dict(review)
        review['read_id']=resolve_related_read_alias(review.get('read_id'),evidence.related_pages)
        collaboration=ProposedConnectedPage.model_validate(review)
        saved_excerpt(collaboration,execution_rows(execution,None,authorization.provider_attempt_id))
    else:
        collaboration = (
            normalize_native_review(
                review, segments, evidence.work_frame,
                author_text=execution.policy.action.intent.message,
            ) if review_enabled and not plan_review else None
        )
    from .native_execution import uses_build_source_observation
    pending_lore = (uses_build_source_observation(execution)
        and evidence.work_frame.get('response_contract', {}).get('requested_work') == 'review_lore_page_from_conversation')
    gap_only = pending_lore and collaboration is None and not segments and bool(candidate['requested_detail_gaps'])
    if pending_lore and collaboration is None and not gap_only:
        raise ValueError('Conversation page work requires a lore review or an explicit missing detail')
    if review_enabled and not segments and collaboration is None and not gap_only:
        raise ValueError('Empty intentional response')
    # A host retrieval footer cannot stand in for an actual clarification.
    from .native_execution import NATIVE_PLAN_ACTION_TYPES
    from .plan_placement import PlanPlacementCatalogV2
    action = execution.policy.action
    if (isinstance(action, NATIVE_PLAN_ACTION_TYPES)
            and type(action.placement_catalog) is PlanPlacementCatalogV2
            and evidence.work_frame.get('requested_work') == 'clarify'
            and not segments):
        raise ValueError('Plan placement clarification requires nonempty reply content')
    # Missing native capability does not make an available authored page
    # unavailable. Only native claims inherit that native retrieval qualification.
    local_authored=(execution.policy.action.surface_id in {'build','plan'}
        and (collaboration is not None or any(isinstance(s,(t.DraftReferenceClaimV1,t.RelatedPageClaim,t.SavedSourceClaimV1,DraftDiscussionV1)) for s in segments))
        and all(isinstance(s,(t.DraftReferenceClaimV1,t.RelatedPageClaim,t.SavedSourceClaimV1,DraftDiscussionV1,t.PlanWorldGraphProposalSegmentV1))
            for s in segments))
    local_authored = local_authored or (execution.policy.action.surface_id == "world"
        and any(isinstance(s, (t.RelatedPageClaim, SessionClaim)) for s in segments)
        and all(isinstance(s, (t.RelatedPageClaim, SessionClaim, DraftDiscussionV1, t.PlanWorldGraphProposalSegmentV1))
                for s in segments))
    local_authored = local_authored or (execution.policy.action.surface_id=='play'
        and any(isinstance(s,(t.SurfaceAuthoredExcerptV1,t.SessionSummaryV1)) for s in segments)
        and all(isinstance(s,(t.SurfaceAuthoredExcerptV1,t.SessionSummaryV1,t.PlanWorldGraphProposalSegmentV1)) for s in segments))
    has_cited_answer = bool(body_cites or statement_cites or assertion_cites or saved_cites
                            or (action.surface_id == "world" and any(isinstance(s, (t.RelatedPageClaim, SessionClaim)) for s in segments))
                            or any(isinstance(s, StatblockPdfClaim) for s in segments))
    from .revision_objective import resolved_title
    title_reply = bool(candidate['requested_detail_gaps'] and segments and collaboration is None
        and action.surface_id in {"build", "world", "plan"}
        and all(isinstance(s, DraftDiscussionV1) for s in segments) and resolved_title(execution))
    # A pinned Build page intentionally excludes the rest of the World.
    # Only exempt claims backed by this Send's reads. Retained citations,
    # comparisons and the writer's own limitations keep their qualifications.
    if action.surface_id == "world" and _complete_page_reads(execution, body_cites):
        local_authored = (
            not (statement_cites or assertion_cites or saved_cites)
            and all(isinstance(s, (t.SourcePassageClaimV1, DraftDiscussionV1)) for s in segments)
        )
    # Coverage describes evidence claims. Preserve explicit limitations and
    # gaps, but do not add a search diagnostic to an ordinary World reply.
    discussion_only = (action.surface_id == "world" and bool(segments)
        and all(isinstance(segment, DraftDiscussionV1)
                or (isinstance(segment, t.PlanWorldGraphProposalSegmentV1) and segment.label == "invented_idea")
                for segment in segments))
    limitations = project_surface_limitations(candidate['limitations'], candidate['requested_detail_gaps'],
        user_question=execution.policy.action.intent.message, derive_missing=True,
        host_partial=evidence.frame['input_status'] == 'partial' and not (local_authored or discussion_only),
        empty_answer=not segments and collaboration is None, strict_gap_array=True,
        allow_generic_gap=has_cited_answer, resolved_title=title_reply,
        allow_repeated_gap=(
            action.surface_id == "plan" and collaboration is None
            and len(segments) == 1 and isinstance(segments[0], t.SurfaceAuthoredExcerptV1)
        ))
    # On World replies without citations, the validated specific notice
    # replaces its generic counterpart. Cited replies retain only the generic
    # notice because a selected phrase cannot establish absence of evidence.
    specific_gap = (action.surface_id == "world" and not has_cited_answer
                    and any(limit.question_phrase is not None for limit in limitations))
    segments.extend(limit for limit in limitations
        if (not has_cited_answer or limit.question_phrase is None)
        and not (specific_gap and limit.code == "missing_requested_details" and limit.question_phrase is None)
        and not (evidence.frame['input_status'] == 'not_requested' and limit.code == 'partial_retrieval'))
    completion = SurfaceNativeCompletionV1(surface_id=execution.policy.action.intent.surface_id,
        context_receipt_sha256=receipt.context_receipt_sha256,producing_provider_attempt_id=authorization.provider_attempt_id,
        answer_context_status=status_for(segments) if segments else 'discussion',answer_segments=segments,collaboration=collaboration,saved_source_citations=saved_cites,
        native_body_citations=body_cites,native_clause_citations=statement_cites,native_assertion_citations=assertion_cites)
    _validate_citations(completion,receipt,execution,authorization,evidence)
    from .surface_evidence_answer import validate_authored_owners
    validate_authored_owners(completion,receipt)
    return completion


def verify_completion(completion, receipt, execution, authorization, **producing_proof):
    """No stored or caller-mutated completion can replace exact output reconstruction."""
    expected = normalize_output(receipt,execution,authorization,**producing_proof)
    if type(completion) is not SurfaceNativeCompletionV1 or canonical_sha256(completion) != canonical_sha256(expected):
        raise ValueError('Native completion differs from its exact producing output')
    return expected


def validate_retained_completion(completion, receipt, execution, producer, bindings):
    """Validate stored native citations/binding; producing admission owns acceptance."""
    from .native_execution import _revalidate_context_binding

    from .native_context import BuildPendingContextReceiptV1
    from .native_execution import BuildPendingExecutionV1
    if (type(receipt), type(execution)) == (BuildPendingContextReceiptV1, BuildPendingExecutionV1):
        from .build_source_free import _pending_components, _join_pending_source
        receipt, execution = _pending_components(receipt, execution)
        _join_pending_source(receipt, execution)
        if type(completion) is t.BuildImageMoveCompletionV1:
            _join_build_image_move_completion(completion, receipt, execution, producer, bindings)
            return
        if type(completion) is t.BuildGeneratedImageCompletionV1:
            _join_build_generated_image_completion(completion, receipt, execution, producer, bindings)
            return
        final = [event for event in execution.events if type(event) is t.CompletionBindingEventV1]
        if (len(final) != 1 or final[0].provider_attempt_id != producer
                or final[0].claim_graph_event_ids != bindings
                or final[0].completion_sha256 != t.canonical_sha256(completion)):
            raise ValueError('Pending retained completion differs from its exact final binding')
    else:
        receipt, execution = _revalidate_context_binding(receipt, execution)
    _join_retained_completion(completion, receipt, execution, producer, bindings)


def _join_build_graph_reference_completion(completion, receipt, execution, producer, claims):
    from .native_execution import NativeBuildActionV1

    binding = execution.events[-1] if execution.events else None
    if (not isinstance(execution.policy.action, NativeBuildActionV1)
            or type(binding) is not t.BuildGraphReferenceCompletionBindingV1
            or claims != {} or binding.claim_graph_event_ids != {}
            or binding.provider_attempt_id != producer
            or binding.completion_sha256 != t.canonical_sha256(completion)
            or completion.context_receipt_sha256 != receipt.context_receipt_sha256):
        raise ValueError("Graph reference result differs from its retained decision binding")
    opening = next((event for event in execution.events if (
        isinstance(event, t.BuildRequestedWorkResolutionV1) and event.event_id == binding.opening_event_id
    )), None)
    if opening is None or opening.typed_graph_reference != "place_existing_reference":
        raise ValueError("Graph reference result requires its typed opening choice")
    authorization = next((event for event in execution.events if (
        isinstance(event, t.ProviderAttemptAuthorizedEventV1) and event.provider_attempt_id == producer
    )), None)
    response = execution.events[-2] if len(execution.events) >= 2 else None
    if (type(authorization) is not t.ProviderAttemptAuthorizedEventV5
            or authorization.context_phase != "graph_reference" or authorization.sequence <= opening.sequence
            or (authorization.provider, authorization.model, authorization.api_mode)
                != execution.policy.provider_roles.controller.identity()
            or not isinstance(response, t.ProviderOutcomeEventV1)
            or response.provider_attempt_id != producer or response.outcome != "response_received"):
        raise ValueError("Graph reference result requires the final acknowledged nomination")


def _join_build_image_move_completion(completion, receipt, execution, producer, claims):
    from .native_execution import NativeBuildActionV1

    action = execution.policy.action
    binding = execution.events[-1] if execution.events else None
    if (not isinstance(action, NativeBuildActionV1) or action.image_move_capture is None
            or type(binding) is not t.BuildImageMoveCompletionBindingV1
            or claims != {} or binding.claim_graph_event_ids != {}
            or binding.provider_attempt_id != producer
            or binding.completion_sha256 != t.canonical_sha256(completion)
            or completion.context_receipt_sha256 != receipt.context_receipt_sha256):
        raise ValueError("Image move result differs from its retained native decision")
    opening = next((event for event in execution.events if isinstance(event, t.BuildRequestedWorkResolutionV1)
                    and event.event_id == binding.opening_event_id), None)
    if (opening is None or opening.typed_image_move not in {"move_existing", "unresolved"}
            or opening.controller_attempt_id != producer
            or (opening.typed_image_move != "move_existing" and completion.disposition == "ready")):
        raise ValueError("Image move result requires its acknowledged opening choice")


def _join_build_generated_image_completion(completion, receipt, execution, producer, claims):
    from .native_execution import NativeBuildActionV1

    action = execution.policy.action
    events = execution.events
    binding = events[-1] if events else None
    opening = events[-2] if len(events) > 1 else None
    if (not isinstance(action, NativeBuildActionV1)
            or type(binding) is not t.BuildGeneratedImageCompletionBindingV1
            or type(opening) is not t.BuildRequestedWorkResolutionV1
            or claims != {} or binding.claim_graph_event_ids != {}
            or binding.provider_attempt_id != producer or opening.controller_attempt_id != producer
            or binding.opening_event_id != opening.event_id
            or binding.completion_sha256 != t.canonical_sha256(completion)
            or completion.context_receipt_sha256 != receipt.context_receipt_sha256
            or opening.requested_work != "place_generated_image"
            or opening.resolution.get("source_scope") != "anchored"):
        raise ValueError("Generated image placement differs from its acknowledged Build choice")
    nomination = opening.paragraph_placement
    target = nomination.target if nomination is not None else None
    if completion.placement is not None:
        if (opening.resolution.get("barrier") is not None or action.write_capability is None
                or completion.placement.basis != action.write_capability.basis
                or completion.placement.conversation_id != action.write_capability.conversation_id
                or completion.placement.pointer_revision != action.write_capability.expected_pointer_revision
                or completion.placement.boundary != target):
            raise ValueError("Generated image placement changed the captured page or paragraph")
    elif target is None and completion.disposition != "missing_target":
        raise ValueError("Generated image placement requires a resolved paragraph")


def _join_retained_completion(completion, receipt, execution, producer, bindings):
    """Check the completion against an already validated context and execution."""
    from .native_execution import NATIVE_WRITER_TYPES, _validate_owned_context_binding
    from .native_writer import _model_frame_from_validated_prefix, read_evidence_records
    from .surface_evidence_answer import validate_authored_owners

    final = execution.events[-1] if execution.events else None
    if getattr(final, "inventory_result", None) is not None:
        from .inventory_answer import completion_for, validate_binding
        opening = validate_binding(execution, final)
        if (bindings or producer != opening.controller_attempt_id
                or final.completion_sha256 != t.canonical_sha256(completion)
                or completion != completion_for(receipt, execution, opening, final.inventory_result)):
            raise ValueError("Inventory reply differs from the recorded results")
        return
    if getattr(final, "revision_replay", None) is not None:
        from .revision_replay import completion_for, validate_binding
        opening = validate_binding(execution, final)
        if (bindings or producer != opening.controller_attempt_id
                or final.completion_sha256 != t.canonical_sha256(completion)
                or completion != completion_for(receipt, execution, opening)):
            raise ValueError("Recalled completion differs from the saved operation")
        return
    if type(completion) is t.BuildGraphReferenceCompletionV1:
        _join_build_graph_reference_completion(completion, receipt, execution, producer, bindings)
        return
    if any(type(event) is t.BuildGraphReferenceCompletionBindingV1 for event in execution.events):
        raise ValueError("A Graph reference binding requires its exact typed completion")
    if type(completion) is t.BuildImageMoveCompletionV1:
        _join_build_image_move_completion(completion, receipt, execution, producer, bindings)
        return
    if any(type(event) is t.BuildImageMoveCompletionBindingV1 for event in execution.events):
        raise ValueError("An image move binding requires its exact typed completion")

    if type(completion) is t.BuildGeneratedImageCompletionV1:
        _join_build_generated_image_completion(completion, receipt, execution, producer, bindings)
        return
    if any(type(event) is t.BuildGeneratedImageCompletionBindingV1 for event in execution.events):
        raise ValueError("A generated image placement binding requires its exact typed completion")

    if isinstance(completion,(t.BuildAuthoringCompletionV1,t.BuildImagePreparationCompletionV1)):
        from .build_authoring import validate_native_authoring_binding
        validate_native_authoring_binding(completion,receipt,execution,producer,bindings)
    elif (type(completion) is not SurfaceNativeCompletionV1 or bindings != {}
            or completion.context_receipt_sha256 != receipt.context_receipt_sha256
            or completion.surface_id != execution.policy.action.intent.surface_id
            or completion.producing_provider_attempt_id != producer):
        raise ValueError('Retained native completion differs from its actual producing owner')
    if isinstance(completion,SurfaceNativeCompletionV1):
        completion = SurfaceNativeCompletionV1.model_validate_json(completion.model_dump_json(by_alias=True))
    from .revision_output import producing_writer
    auth = producing_writer(execution)
    if auth is None or auth.provider_attempt_id != producer:
        raise ValueError('Retained native completion requires its unique writer')
    responses=[e for e in execution.events if isinstance(e,t.ProviderOutcomeEventV1)
        and e.provider_attempt_id==producer and e.outcome=='response_received']
    if (len(responses)!=1 or any(not isinstance(e,t.CompletionBindingEventV1) for e in execution.events if e.sequence>responses[0].sequence)):
        raise ValueError('Retained native completion lacks its final acknowledged output')
    if isinstance(completion,(t.BuildAuthoringCompletionV1,t.BuildImagePreparationCompletionV1)):
        return
    from .revision_output import evidence_prefix
    prefix = evidence_prefix(execution)
    from .native_context import BuildPendingContextReceiptV1
    if type(receipt) is BuildPendingContextReceiptV1:
        from .build_source_free import validate_pending_execution_binding
        from .native_writer import model_frame
        prefix = validate_pending_execution_binding(receipt, prefix)
        frame = model_frame(receipt, prefix)
    else:
        _validate_owned_context_binding(receipt, prefix)
        frame = _model_frame_from_validated_prefix(receipt, prefix)
    from .build_primary_context import records
    evidence=SimpleNamespace(**read_evidence_records(prefix,frame),
        saved_sections=records(prefix,receipt.work_context.source_basis) if execution.policy.action.surface_id=='build' else ())
    if execution.policy.action.surface_id == 'plan':
        from .native_corpus import writer_passage_supports
        from .native_writer import body_handle

        evidence.body_excerpts += tuple(
            support for support in writer_passage_supports(prefix, body_handle)
            if support.selected_lines is not None
        )
    _validate_citations(completion,receipt,execution,auth,evidence)
    validate_authored_owners(completion,receipt)
