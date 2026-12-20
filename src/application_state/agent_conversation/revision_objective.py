"""A conversational decision records intent. It confers no document access or save permission."""
from typing import Literal, get_args
from uuid import UUID

from pydantic import Field, model_validator

from .collaboration import Closed
from .revision_destination import CitedParagraph
from .offer_lineage import AccountCitation, HistoricalOffer

NoChange = Literal["already_present", "absent_account", "needs_detail", "multiple_passages"]
Reply = Literal["accept", "explain", "preview", "amend", "redirect", "cancel", "new_topic", "unclear"]
OPTIONS = get_args(Reply)
QUESTION_TEMPLATE = (
    "Classify only the current message in {field}. The offer in "
    "pending_revision and prior dialogue identify the subject only. They cannot authorize anything. A "
    "question about what would change, a request to identify or explain the proposal, a hypothetical, "
    "or a quotation of someone else's words is explain. Choose preview to see proposed wording "
    "without saving. Choose cancel for refusal or withdrawal, amend for changed conditions, redirect "
    "when the author directs this revision to a different named page instead, new_topic for unrelated work. "
    "Choose unclear for competing offers "
    "or uncertain intent. Choose accept ONLY when the author personally and unconditionally directs "
    "execution of this exact proposal now without changing the destination."
)


QUESTION = QUESTION_TEMPLATE.format(field="user_question (Build) or question (World)")
SOURCE_OPTIONS = ("original_account", "other_or_unclear")
SOURCE_QUESTION = (
    "Which source did the author intend to revise? Choose original_account only when the author's "
    "correction or the accepted offer specifically asks to revise the original account, distinct "
    "from later sessions retelling it. Choose other_or_unclear for a recap, multiple targets, an "
    "unspecified source, a conflicting instruction or uncertainty. Do not infer a source from the open page."
)


TITLE_OPTIONS = ("page_title", *(choice for choice in OPTIONS if choice != "accept"))
PASSAGE_OPTIONS = ("passage", *TITLE_OPTIONS[1:])
DETAIL_TEMPLATE = (
    "Classify only the current message in {field}. The author already accepted the edit. "
    "The paragraph is known. Choose passage for a detail resolving which wording within it "
    "to change, including a short answer naming an alternative. Choose unclear for renewed "
    "assent alone, uncertainty, a hypothetical or conflicting choices. Choose explain for a "
    "question, preview to see wording first, cancel for withdrawal, amend for changed instructions, "
    "redirect for a different named page and new_topic for unrelated work."
)
PASSAGE_TEMPLATE = (
    "Classify only the current message in {field}. The author accepted a correction. "
    "Which passage on the known page did they mean? Choose passage for a distinguishing "
    "description or quotation identifying one passage. Choose unclear for a page title alone, "
    "multiple choices, uncertainty or hypothetical statements. Choose explain for a question, "
    "preview for a preview, cancel for withdrawal, amend for changed wording, redirect for a "
    "different named page and new_topic for unrelated work."
)
ACCOUNT_TEMPLATE = (
    'Classify the current message ({field}) as a reply to “Which original account should I revise?” '
    'Choose page_title for a page name or direction naming a page. Choose passage for a description '
    'or quote identifying an existing passage by its contents. The author already requested the '
    'revision. A short answer is sufficient. Choose cancel for refusal, explain for a question, '
    'preview to see wording first, amend for a change to the correction, redirect for a different '
    'task destination, new_topic for unrelated work and unclear for multiple choices, confirmation '
    'without any identifying detail, hypothetical statements or uncertainty. Only classify what the author just said.'
)
TITLE_TEMPLATE = (
    'Classify the current message ({field}) as a reply to “Which '
    'original page should I revise?” Choose page_title for the name of a page, including a bare title, or '
    'a direction naming the page. The author already requested the revision. Do not require a verb or '
    'another confirmation. Choose cancel for refusal, explain for a question about the proposal, preview '
    'for preview only, amend for a change to the correction, redirect for a different task destination, '
    'new_topic for unrelated work and unclear for multiple choices, hypothetical statements or '
    'uncertainty. Only classify what the author just said. '
).strip()


TITLE_QUESTION = TITLE_TEMPLATE.format(field="user_question in Build, question in World")


class CompletedRevision(Closed):
    """A historical pointer only. Never grant destination or writer authority."""
    accepting_turn_id: UUID
    document_id: UUID
    title: str
    receipt_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


REPEAT_OPTIONS = ("repeat", "new_topic", "unclear")
REPEAT_QUESTION = (
    "The revision in pending_revision is already saved. Does the current message ({field}) "
    "simply approve or request that same change again? Choose repeat "
    "for renewed assent, including a short instruction to proceed without changing anything else. "
    "Choose new_topic for a question, refusal, quoted words, a new task, a different destination, "
    "a preview, or any change to the instructions. Choose unclear for uncertain intent."
)


def reply_questions(pending, *, adventure=False):
    """Use the same choices for live decisions and verification across surfaces."""
    if isinstance(pending, dict) and pending.get("status") == "saved":
        question = REPEAT_QUESTION.format(field="user_utterance" if adventure else "user_question in Build or question in World")
        return (("revision_reply", question, REPEAT_OPTIONS),)
    if isinstance(pending, dict) and pending.get("awaiting") in ("original_passage", "wording_detail"):
        field = "user_utterance" if adventure else "user_question in Build, question in World"
        template = DETAIL_TEMPLATE if pending["awaiting"] == "wording_detail" else PASSAGE_TEMPLATE
        return (("revision_reply", template.format(field=field), PASSAGE_OPTIONS),)
    if isinstance(pending, dict) and pending.get("awaiting") == "original_page_or_passage":
        field = "user_utterance" if adventure else "user_question in Build, question in World"
        return (("revision_reply", ACCOUNT_TEMPLATE.format(field=field), ("passage", *TITLE_OPTIONS)),)
    if isinstance(pending, dict) and pending.get("awaiting") == "original_page_title":
        return (("revision_reply", TITLE_TEMPLATE.format(field="user_utterance") if adventure else TITLE_QUESTION, TITLE_OPTIONS),)
    questions = (("revision_reply", QUESTION_TEMPLATE.format(field="user_utterance") if adventure else QUESTION, OPTIONS),)
    if isinstance(pending, dict):
        questions += (("revision_source", SOURCE_QUESTION, SOURCE_OPTIONS),)
    return questions


def with_revision_questions(decision, objective):
    """Prep and Run identify the reply in the same opening vote."""
    from generationengine.types import ChoiceDecisionQuestion
    if objective is None:
        return decision
    pending = objective.pending_prompt()
    extra = tuple(ChoiceDecisionQuestion(name=name, options=options, question=question,
                                         option_descriptions={key: key for key in options})
                  for name, question, options in reply_questions(pending, adventure=True))
    return decision.model_copy(update={
        "state": dict(decision.state, pending_revision=pending),
        "questions": (*decision.questions, *extra),
    })


class RevisionObjective(Closed):
    target: CitedParagraph | None = Field(default=None, exclude_if=lambda value: value is None)
    detail_replies: tuple[str, ...] = Field(default=(), exclude_if=lambda value: not value)
    world_id: str
    conversation_id: UUID
    offer_turn_id: UUID
    offer_sequence: int = Field(strict=True, ge=1)
    correction: str
    proposal: HistoricalOffer
    citations: tuple[AccountCitation, ...]
    completed: CompletedRevision | None = Field(default=None, exclude_if=lambda value: value is None)
    passage_document_id: UUID | None = Field(default=None, exclude_if=lambda value: value is None)
    awaiting_passage: bool = Field(default=False, exclude_if=lambda value: not value)
    search_title: str | None = Field(default=None, exclude_if=lambda value: value is None)
    awaiting_source: str | None = Field(default=None, pattern=r"^(cited|search|[a-f0-9]{64})$",
                                        exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def witnesses(self):
        if self.awaiting_source == "search" or self.search_title is not None:
            if self.citations or (self.search_title is not None and not self.awaiting_passage):
                raise ValueError("Only an uncited search may narrow to a new page")
        if self.detail_replies and not self.target:
            raise ValueError("A wording reply requires a pinned paragraph")
        if self.target and (self.completed or self.awaiting_source):
            raise ValueError("A wording question requires a single unresolved paragraph")
        if self.passage_document_id and not self.awaiting_passage:
            raise ValueError("Only a pending passage can narrow the candidate set")
        if self.awaiting_passage and self.awaiting_source in (None, "cited", "search"):
            raise ValueError("A passage question requires pinned candidates")
        if self.completed and self.awaiting_source:
            raise ValueError("A saved revision cannot await a source")
        if self.proposal.author_quote not in self.correction:
            raise ValueError("Revision lost the original author decision")
        from .offer_lineage import support_summary
        if self.proposal.account_support != support_summary(self.citations):
            raise ValueError("Revision support summary changed")
        return self

    def require_scope(self, world_id, conversation_id, sequence):
        if (world_id, conversation_id) != (self.world_id, self.conversation_id) or self.offer_sequence >= sequence:
            raise ValueError("Revision objective escaped its authorized history")

    @property
    def multiple_sources(self):
        return self.proposal.account_support == "multiple cited source revisions"

    def pending_prompt(self):
        if self.completed:
            return {"status": "saved", "offer": self.proposal.text, "correction": self.correction}
        if self.detail_replies:
            return {"correction": self.correction, "offer": self.proposal.text, "awaiting": "wording_detail",
                    "prior_author_replies": list(self.detail_replies)}
        if self.awaiting_source:
            return {"correction": self.correction, "offer": self.proposal.text,
                    "awaiting": ("original_passage" if self.awaiting_passage else
                                 "original_page_title" if self.awaiting_source in ("cited", "search") else "original_page_or_passage")}
        if self.multiple_sources:
            return {"correction": self.correction, "offer": self.proposal.text}
        return self.proposal.text

    def dialogue_pair(self):
        return {"user": self.correction, "assistant": self.proposal.text,
                "collaboration": self.proposal.model_dump(mode="json")}


class RevisionResponse(Closed):
    objective: RevisionObjective
    relation: Reply | Literal["page_title", "passage", "repeat"]
    original_account: Literal[True] | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def source_selection(self):
        if self.objective.completed:
            if self.relation not in REPEAT_OPTIONS or self.original_account:
                raise ValueError("A saved revision cannot authorize another edit")
        elif self.relation == "repeat":
            raise ValueError("Only a saved revision can be recalled")
        if self.objective.detail_replies and self.relation not in PASSAGE_OPTIONS:
            raise ValueError("A wording question requires a detail reply")
        if self.relation == "passage" and not self.objective.detail_replies and self.objective.awaiting_source in (None, "cited", "search"):
            raise ValueError("A passage answer requires a pending passage question")
        if self.relation == "page_title" and (not self.objective.awaiting_source or self.objective.awaiting_passage):
            raise ValueError("A title answer requires a previously accepted unresolved revision")
        if self.original_account and (self.relation != "accept" or not self.objective.multiple_sources):
            raise ValueError("Source selection requires acceptance of a multi-source offer")
        return self

    @property
    def pending(self):
        return self.objective if self.relation in {"explain", "preview", "unclear"} else None


def requires_destination(response):
    """An uncertain answer can only be checked against an already requested title."""
    return response is not None and (
        response.relation in ("accept", "page_title", "passage", "redirect")
        or (response.relation == "unclear" and bool(response.objective.awaiting_source)
            and not response.objective.awaiting_passage)
    )


def adventure_revision_discussion(execution):
    """Only a verified response to a pending correction permits plain Adventure discussion."""
    from .native_plan_opening import anchored_discussion
    from .native_retrieval import NativePlayIntentSelectedV1

    if execution is None:
        return False
    if execution.policy.action.surface_id == "plan":
        opening = anchored_discussion(execution)
    elif execution.policy.action.surface_id == "play":
        opening = next((e for e in execution.events if type(e) is NativePlayIntentSelectedV1), None)
        if not opening or opening.requested_work != "discuss":
            return False
    else:
        return False
    decision = getattr(opening, "revision_response", None)
    return bool(decision and decision.relation not in ("new_topic", "repeat"))


def recorded_response(execution):
    decisions = [e.revision_response for e in getattr(execution, "events", ())
                 if getattr(e, "revision_response", None) is not None]
    if len(decisions) > 1:
        raise ValueError("Multiple replies to a revision in one turn")
    return decisions[0] if decisions else None


def settled_destination(execution):
    """A comparison or invalidation supersedes its opening leads on both surfaces."""
    from .revision_selection import RevisionInvalidated, RevisionSelection
    for event in reversed(execution.events):
        if type(event) in (RevisionInvalidated, RevisionSelection):
            return event.destination
        if getattr(event, "revision_response", None) is not None:
            return getattr(event, "revision_destination", None)
    return None


def names_source(response):
    return bool(response.objective.detail_replies or response.objective.awaiting_source or response.relation == "redirect")


def resolved_title(execution):
    """A reply that actually selected a paragraph has answered the destination question."""
    decision = recorded_response(execution)
    return bool(requires_destination(decision) and names_source(decision)
                and isinstance(settled_destination(execution), CitedParagraph))


def competing_passages(opening):
    if not opening:
        return False
    refs = opening.revision_destination.passages
    return len(refs) > 1 and len({ref.document_id for ref in refs}) == 1


def clarified_page(execution, response):
    from .revision_selection import RevisionSelection
    if response.relation == "passage" and response.objective.awaiting_passage:
        return response.objective.passage_document_id
    return next((e.passage_document_id for e in execution.events if type(e) is RevisionSelection), None)


def needs_search_title(response, destination):
    return (destination == "discovery_limit" and response.relation == "accept"
            and not response.objective.citations and not response.objective.awaiting_source
            and not response.objective.target)


def active_objective(turns, *, world_id, conversation_id, revisions):
    """Only the last completed owner may carry a proposal. Never search back past a new topic."""
    from .dialogue_projection import prior_base

    if not turns:
        return None
    stored = turns[-1]
    envelope, prior, _ = prior_base(stored)
    if envelope.status != "completed":
        return None
    if prior is None or (envelope.world_id, envelope.conversation_id) != (world_id, conversation_id):
        return None
    revision = revisions.get(envelope.turn_id)
    if revision is not None:
        decision = recorded_response(getattr(prior, "graph_context_execution", None))
        # An amended offer still needs acceptance, but cannot drift back to earlier citations.
        target = decision.objective.target if decision and decision.relation == "amend" else None
        return RevisionObjective(target=target, world_id=world_id, conversation_id=conversation_id,
            offer_turn_id=revision.turn_id, offer_sequence=envelope.sequence, correction=revision.correction,
            proposal=HistoricalOffer(**revision.offer.model_dump(), account_support=revision.account_support),
            citations=revision.evidence)
    execution = getattr(prior, "graph_context_execution", None)
    response = recorded_response(execution)
    if response is None:
        return None
    response.objective.require_scope(world_id, conversation_id, envelope.sequence)
    if response.objective.completed:
        return response.objective if response.relation in ("repeat", "unclear") else None
    from .revision_commit import receipt
    binding = execution.events[-1]
    reason = getattr(binding, "revision_no_change", None)
    saved = receipt(prior) if reason or getattr(binding, "revision_receipt", None) else None
    if reason in ("needs_detail", "echoed_offer"):
        return response.objective.model_copy(update={
            "awaiting_source": None, "search_title": None, "awaiting_passage": False, "passage_document_id": None,
            "target": settled_destination(execution),
            "detail_replies": (*response.objective.detail_replies, envelope.user_text),
        })
    if saved:
        return response.objective.model_copy(update={
            "awaiting_source": None, "search_title": None, "awaiting_passage": False, "passage_document_id": None,
            "target": None, "detail_replies": (),
            "completed": CompletedRevision(accepting_turn_id=saved.accepting_turn_id,
                document_id=saved.after.document_id, title=saved.document_title,
                receipt_sha256=saved.receipt_sha256),
        })
    if not requires_destination(response) or response.relation == "redirect":
        return response.pending
    destination = settled_destination(execution)
    if needs_search_title(response, destination):
        return response.objective.model_copy(update={"awaiting_source": "search"})
    if destination == "competing":
        from .revision_selection import accepted
        opening = accepted(execution.events)
        if response.objective.awaiting_source == "search":
            if not opening:
                return response.objective
            if not competing_passages(opening):
                return None
            return response.objective.model_copy(update={
                "awaiting_source": opening.revision_destination.candidate_digest(),
                "search_title": envelope.user_text, "awaiting_passage": True,
            })
        # Cited identities are already pinned on the offer. Search results need their own pin.
        pin = ("cited" if not opening or response.objective.awaiting_source == "cited"
               else opening.revision_destination.candidate_digest())
        document = clarified_page(execution, response) if pin != "cited" else None
        return response.objective.model_copy(update={
            "awaiting_source": pin, "passage_document_id": document,
            "awaiting_passage": bool(document) or (competing_passages(opening) and pin != "cited"),
        })
    # Older unclear replies with no attempted resolution still await a source.
    return response.pending if destination is None else None


def retry_offer(turns, retry_id, *, world_id, conversation_id):
    """An explicit retry may re-present one unanswered amendment for a fresh vote."""
    from .dialogue_projection import prior_base
    from .offer_lineage import offered_revisions

    if len(turns) < 3:
        return None
    offered, accepted, failed = turns[-3:]
    last = prior_base(failed)[0]
    owner, completed, _ = prior_base(accepted)
    amendment, original, card = prior_base(offered)
    if (last.turn_id != retry_id or last.status != "interrupted"
            or last.failure_code != "build_compose_target_unavailable"
            or completed is None or original is None or card is None
            or owner.sequence + 1 != last.sequence or amendment.sequence + 1 != owner.sequence
            or any((row.world_id, row.conversation_id) != (world_id, conversation_id)
                   for row in (amendment, owner, last))):
        return None
    execution = completed.graph_context_execution
    decision = recorded_response(execution)
    if (decision is None or decision.relation != "accept" or decision.objective.citations
            or decision.objective.completed or decision.objective.awaiting_source
            or settled_destination(execution) != "discovery_limit"
            or any(getattr(e, "revision_receipt", None) for e in execution.events)):
        return None
    old = decision.objective
    old.require_scope(world_id, conversation_id, owner.sequence)
    if (old.offer_turn_id != amendment.turn_id or old.offer_sequence != amendment.sequence
            or old.correction != amendment.user_text or old.proposal.text != card.text
            or old.proposal.basis_quote != getattr(card, "basis_quote", None)):
        return None
    scope = dict(world_id=world_id, conversation_id=conversation_id)
    # Use only the authenticated amendment lineage. Never search back through topics.
    revisions = offered_revisions([offered], **scope)
    recovered = active_objective([offered], **scope, revisions=revisions)
    if recovered and recovered.citations and not recovered.multiple_sources:
        return recovered
    return None


def prose_retry_action(turn):
    from .build_draft_context import native_build_action
    execution = getattr(turn, "graph_context_execution", None)
    action = native_build_action(execution) if getattr(execution, "policy", None) else None
    if action and action.intent.retry_of and action.write_capability and action.write_capability.boundary_editor_json:
        return action
    return None


def verify_focus_locked(conn, turn, objective):
    """Reopen the producing row plus only its matching claims under the owner lock."""
    from .repository import list_turn_page
    from .offer_lineage import offered_revisions

    scope = dict(world_id=turn.world_id, conversation_id=turn.conversation_id)
    action = prose_retry_action(turn)
    retry = action.intent.retry_of if action else None
    prior, _ = list_turn_page(conn, **scope, limit=3 if retry else 1, before_sequence=turn.sequence,
                              lookahead=False, opening=True)
    current = (retry_offer(prior, retry.turn_id, **scope) if retry else
               active_objective(prior, **scope, revisions=offered_revisions(prior, **scope)))
    if current != objective:
        raise ValueError("Revision differs from the saved offer or supporting claims")
    return prior


def build_response(objective, wire, response):
    """The pending proposal is conversational context. Its identities remain on the host."""
    from generationengine.types import DecisionResult
    pending = wire["state"]["interaction"].get("pending_revision")
    if objective is None:
        if pending is not None or "revision_reply" in response["answers"]:
            raise ValueError("Build revision requires a saved offer")
        return None
    if pending != objective.pending_prompt():
        raise ValueError("Build revision changed the pending offer")
    return decide_response(objective, DecisionResult.model_validate(response))


def decide_response(objective, result):
    """Interpret the same acknowledged revision votes on every surface."""
    from .build_intentional_response import _selected_choice
    def vote(name, options, fallback):
        answer = result.answers[name]
        return _selected_choice(dict(selected=answer.selected, probabilities=dict(answer.probabilities)),
                                options, top_tie_fallback=fallback)
    if objective.completed:
        return RevisionResponse(objective=objective, relation=vote("revision_reply", REPEAT_OPTIONS, "unclear"))
    (_, _, options), *_ = reply_questions(objective.pending_prompt())
    relation = vote("revision_reply", options, "unclear")
    if objective.multiple_sources and not objective.awaiting_source and not objective.detail_replies:
        source = vote("revision_source", SOURCE_OPTIONS, "other_or_unclear")
        if relation == "accept" and source == "original_account":
            return RevisionResponse(objective=objective, relation=relation, original_account=True)
    return RevisionResponse(objective=objective, relation=relation)


def response_guidance(execution):
    """Use the acknowledged choice for wording only. No information about host identifiers."""
    decision = recorded_response(execution)
    if decision is None:
        return None
    if requires_destination(decision):
        destination = settled_destination(execution)
        if resolved_title(execution):
            return ("The original passage was identified from the author’s answer. "
                    "Acknowledge the selected page and exact correction. Nothing was saved. "
                    "This is not a missing fact. Leave limitations and requested_detail_gaps empty.")
        if decision.relation == "redirect":
            return ("The new destination or its passage could not be verified. Nothing was saved. "
                    "Explain that a new request should include the exact title and desired correction. "
                    "Do not ask a follow-up or return to the old destination.")
        if destination in ("stale", "dirty", "unavailable"):
            return ("The original changed or is no longer available. Nothing was saved. "
                    "Explain that the source must be checked again before editing.")
        from .revision_selection import accepted
        if needs_search_title(decision, destination) or (
                decision.objective.awaiting_source == "search" and destination == "competing"
                and not accepted(execution.events)):
            return ("Too many passages matched. Return only one short question asking for the exact "
                    "title of the original page. Keep the accepted correction. Do not request a "
                    "selection, another confirmation or a restatement. Nothing was saved.")
        if destination == "competing":
            if decision.objective.awaiting_source == "search" and not competing_passages(accepted(execution.events)):
                return "The passage could not be verified on that page. Nothing was saved. Do not claim a save."
            if (decision.objective.awaiting_source != "cited"
                    and (clarified_page(execution, decision) or competing_passages(accepted(execution.events)))):
                return ("The page is known but more than one passage could fit. Ask for one distinguishing "
                        "detail or a short quote. Do not request the page title, a selection or another "
                        "confirmation. Nothing was saved.")
            if decision.objective.awaiting_source != "cited" and accepted(execution.events):
                return ("Ask one short question for a distinguishing detail, quotation or page title. "
                        "Do not require a title, selection or further confirmation. Nothing was saved.")
            return ("The intended source is ambiguous. Ask one short question for the exact title "
                    "of the original page to revise. Do not guess titles, draft the revision, "
                    "ask for confirmation again or imply a save.")
        if decision.objective.awaiting_source:
            return ("Explain that the passage could not be verified. Nothing was saved. "
                    "Do not ask for the same title again or claim selection.")
    if decision.relation == "unclear":
        if decision.objective.completed:
            scope = "Ask which saved change the author means. Keep the earlier choice closed."
        elif decision.objective.detail_replies:
            scope = "The passage is known. Ask which wording to change within it."
        else:
            scope = "Name the alternatives from the offer when available."
        return ("Return only one short question resolving the ambiguity. " + scope +
                " Never infer acceptance. "
                "Omit capability claims, save status and instructions to select text or switch pages.")
    return {
        "explain": "Explain the proposed change from dialogue. Preserve all qualifications.",
        "preview": "Show only a preview of the proposed wording. Leave the decision open.",
        "accept": "Use the author's correction over any paraphrase in the offer. Keep identities, memberships "
                  "and qualifications exact. The offered change was requested. Describe the specific unresolved step and what remains unsaved. Never infer a general inability to edit.",
        "cancel": "Acknowledge the cancellation. Do not repeat or revive the offer.",
        "amend": "Use the new correction. Preserve earlier details the author did not change.",
        "new_topic": "Follow the new topic. Leave the earlier revision closed.",
    }[decision.relation]
