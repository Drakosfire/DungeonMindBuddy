"""Actions available to surface-specific opening intent decisions."""

from collections.abc import Callable
from dataclasses import dataclass
from types import MappingProxyType

from . import connect_objective


# Preserve the distinct owning wire labels for equivalent conversational actions.
UNIVERSAL_OPENING_ACTIONS = MappingProxyType({
    'discuss': MappingProxyType({'build': 'discuss', 'plan': 'discuss', 'play': 'discuss'}),
    'clarify_request': MappingProxyType({'build': 'clarify_request', 'plan': 'clarify', 'play': 'clarify_request'}),
})


_RETAINED_PLAN_DESCRIPTIONS = MappingProxyType({
    UNIVERSAL_OPENING_ACTIONS['discuss']['plan']: 'Answer, explain, critique or discuss in conversation without a requested page edit.',
    UNIVERSAL_OPENING_ACTIONS['clarify_request']['plan']: 'The intended work or content needs an author decision. Missing or ambiguous placement alone is not this intent.',
    'write_current_page': 'Draft, revise or place usable writing on this Plan, even when its destination is missing or ambiguous.',
    'different_destination': 'Edit another existing page/object or create an unsupported object, rather than writing this Plan.',
    'review_connected_page': 'Create a new connected location page through its existing review; further requested edits remain deferred.',
})


_PLAN_DESCRIPTIONS = MappingProxyType({
    **_RETAINED_PLAN_DESCRIPTIONS,
    "discuss": (
        "Answer in chat. Includes reading or summarizing another page, research, tracing past events, "
        "explanations, brainstorming and drafting explicitly for the conversation."
    ),
    "write_current_page": (
        "Write, revise or place content for the current Plan. The user wants a page change, "
        "even if the placement is unclear."
    ),
    "different_destination": (
        "Change a different existing page or object, or create an unsupported object. "
        "Reading a page to answer in chat is discuss."
    ),
})


_PLAY_DESCRIPTIONS = MappingProxyType({
    UNIVERSAL_OPENING_ACTIONS["discuss"]["play"]: (
        "Answer using the conversation or the already loaded current Play scene without a new source lookup. "
        "This includes questions restricted to the saved current scene."
    ),
    UNIVERSAL_OPENING_ACTIONS["clarify_request"]["play"]: "Ask what the user wants when the action or referent remains unclear.",
    "read_source": (
        "Look up a named recap, another saved source, World Graph facts, or Rules. "
        "Choose this for a requested source outside the current scene, even if the reply belongs in chat only "
        "or the user asks to leave the scene unchanged."
    ),
    "play_edit": "Prepare a reviewable change to the current session scene.",
    "different_destination": "The request belongs to another surface or to an explicit operator control.",
})


def plan_work_options(operation, *, write_choices=None, connected_page=True):
    """Project both current and retained authoring menus in their original order."""
    discuss = UNIVERSAL_OPENING_ACTIONS["discuss"]["plan"]
    clarify = UNIVERSAL_OPENING_ACTIONS["clarify_request"]["plan"]
    if operation == "discuss":
        return discuss, clarify
    if write_choices is None:
        local = ("write_current_page", "different_destination")
    else:
        local = ("different_destination", *write_choices)
    if operation == "write_current_page":
        return (clarify, *local)
    if connected_page and operation is None:
        return (discuss, clarify, *local, "review_connected_page")
    return (discuss, clarify, *local)


GRAPH_ADVICE = "how_to_connect"
GRAPH_LOOKUP = "inspect_relationship"
GRAPH_CONNECT = "graph_connect"
CANCEL_CONNECT = "cancel_connection"
_RECORDED_RELATIONSHIPS = MappingProxyType({
    GRAPH_LOOKUP: "Look up an existing connection or check whether a relationship is recorded. Answer from evidence.",
    GRAPH_ADVICE: "Explain how a person could make a connection. The user wants guidance without performing the change.",
    CANCEL_CONNECT: "Withdraw an earlier request to connect existing objects. Buddy was waiting for an identity. Nothing should be saved.",
    GRAPH_CONNECT: (
        "Make a persistent change now. The user directs Buddy to record a relationship between "
        "two existing World objects. They may be named earlier or referred to by pronouns. "
        "Save a fact in the Graph unless another destination is requested. "
        "Introducing a topic or naming people and places for discussion requests no change."
    ),
})

@dataclass(frozen=True)
class AtomicEffect:
    """A domain write and its durable readback share the locked turn transaction."""
    command_type: type
    commit: Callable
    read_receipts: Callable
    receipt_type: type | tuple[type, ...]
    history_field: str

    def accepts(self, value):
        allowed = self.receipt_type
        return type(value) in allowed if isinstance(allowed, tuple) else type(value) is allowed

    def load(self, conn, world, conversation, answers):
        """One batch of authorized turn IDs. The domain verifies each historical binding."""
        from application_state.errors import ApplicationStateIntegrityError
        from .action_change import VerifiedChange

        saved = self.read_receipts(conn, world, conversation, MappingProxyType(answers))
        if not isinstance(saved, dict) or saved.keys() != answers.keys() or any(
            not self.accepts(item) or item.turn_id != key or type(item.change) is not VerifiedChange
            or type(item).model_validate(item.model_dump()) != item
            for key, item in saved.items()
        ):
            raise ApplicationStateIntegrityError("Stored action receipts differ from the admitted turns")
        return saved


@dataclass(frozen=True)
class Capability:
    key: str
    execute: str
    preview: str | None
    tool_description: str
    pending_type: type | None
    reply_type: type | None
    verified_change: Callable | None
    surfaces: tuple[str, ...]
    alternatives: tuple[tuple[str, str], ...] = ()

    proposal_type: type | None = None
    trace_links: frozenset[str] = frozenset()
    atomic: AtomicEffect | None = None

    title_type: type | None = None

    def owns(self, payload):
        return self.pending_type is not None and type(payload) in (self.pending_type, self.proposal_type, self.title_type)

    def restore(self, payload):
        if self.pending_type is None:
            raise ValueError("This operation has no pending question")
        if self.title_type and payload.get("awaiting_title") is True:
            return self.title_type.model_validate(payload)
        if self.proposal_type and payload.get("proposal") is True:
            return self.proposal_type.model_validate(payload)
        return self.pending_type.model_validate(payload)

    @property
    def preview_key(self):
        return f"preview_{self.key}"

    def choices(self):
        choices = {**dict(self.alternatives), self.key: self.execute}
        if self.preview is not None:
            choices[self.preview_key] = self.preview
        return choices


CONNECT = Capability(
    GRAPH_CONNECT, _RECORDED_RELATIONSHIPS[GRAPH_CONNECT],
    "Show the proposed relationship or its effect first. Do not save it.",
    "Save this directed fact.",
    connect_objective.PendingIdentity, connect_objective.Continuation, connect_objective.verified_change,
    ("build", "plan", "index", "workspace"),
    tuple((key, _RECORDED_RELATIONSHIPS[key]) for key in (GRAPH_LOOKUP, GRAPH_ADVICE)),
    proposal_type=connect_objective.ConnectionProposal, trace_links=frozenset({"assertion_id"}),
)
from . import roster_commit
from .roster_question import PendingRoster, SheetReply

PREPARE = Capability(
    roster_commit.KEY,
    "Prepare or update the linked combat roster now, using the opponents and counts in the focused "
    "Adventure card and saved creature sheets. The user requests this actual change. Never start play.",
    "Discuss the fight, propose opponents, preview a roster or explain how to prepare it. No change.",
    "Prepare the linked roster without starting combat.",
    PendingRoster, SheetReply, roster_commit.verified_change,
    ("plan", "build", "play", "workspace"),
    atomic=AtomicEffect(roster_commit.Prepare, roster_commit._commit, roster_commit._read,
                        roster_commit.PreparedRoster, "prepared_roster"),
)
from . import passage_action
from .passage_question import PendingPassage, PassageProposal, PassageReply, PassageTitle

PASSAGE = Capability(
    passage_action.KEY,
    "The author directly instructs Buddy to correct an existing original account in a saved World page now. "
    "Find the original even if another page is open. A question, brainstorming, a chat correction, an "
    "example or a request to draft in the current editor does not request this save.",
    "Show a proposed correction to the original saved account without saving. "
    "The author asks to see the actual revision first.",
    "Replace only the selected original paragraph.",
    PendingPassage, PassageReply, passage_action.verified_change,
    ("workspace", "build", "plan", "play"), proposal_type=PassageProposal, title_type=PassageTitle,
    atomic=AtomicEffect(passage_action.Correct, passage_action.commit, passage_action.read_receipts,
                        passage_action.SavedPassageLink, "saved_passage"),
)

from . import document_journal
from .document_question import DocumentQuestion, DocumentReply
from .document_edit_question import EditTitleQuestion, EditTitleReply


DOCUMENT = Capability(
    document_journal.WRITE,
    "Save a new standalone Build document or recap now, including saving supplied or earlier writing "
    "as a new page. A discussion, chat draft, hypothetical, quotation, preview, correction to an existing "
    "page or request for a Graph object does not request creation.",
    None, "Save one new standalone document in this World.", DocumentQuestion, DocumentReply, document_journal.verified_change,
    ("workspace", "build", "plan", "play"),
    atomic=AtomicEffect(document_journal.Write, document_journal.commit, document_journal.read_receipts,
                        (document_journal.SavedDocument, document_journal.SavedDraftEdit, document_journal.SavedPlayEdit, document_journal.SavedCombatEdit), "saved_document"),
)

EDIT_DOCUMENT = Capability(
    document_journal.EDIT,
    "Save changes now to an existing Build document or recap identified by title or a previous saved "
    "document in this conversation. Includes correcting, adding or revising its contents. Do not "
    "choose for conversation-only corrections, examples, questions, a preview, creating a new page, "
    "editing an Adventure card or finding an unspecified original passage.",
    None, "Update the identified document without changing its properties.", EditTitleQuestion, EditTitleReply,
    document_journal.verified_edit, DOCUMENT.surfaces, atomic=DOCUMENT.atomic,
)

# These existing operations have receipt links but no proposal, question or inverse.
ADD = Capability(
    "graph_add",
    "Save one named person or location as a standalone World Graph object now. "
    "Inventing or describing a character, place or story idea in chat requests no save.",
    None, "Create one standalone Graph object.", None, None, None,
    ("build", "plan", "index", "workspace"), trace_links=frozenset({"node_id"}),
)
CREATE_CONNECTED = Capability(
    "graph_create_and_connect",
    "Save a new named object and its directed connection to an existing World Graph object now. "
    "Discussing possible relationships or drafting a story requests no save.",
    None, "Create a new object and connect it to one existing object in one Graph commit.",
    None, None, None, ("build", "plan", "index", "workspace"), trace_links=frozenset({"node_id", "assertion_id"}),
)
from . import document_undo

UNDO_DOCUMENT = Capability(
    document_undo.KEY,
    "Undo the last document creation or edit in this conversation now. Exclude discussion, questions, "
    "hypotheticals, chat corrections, previews and requests to make a new edit.",
    None, "Reverse the latest document change.", None, None, None, DOCUMENT.surfaces,
    atomic=AtomicEffect(document_undo.Reverse, document_undo.commit, document_undo.read_receipts,
                        document_undo.Receipt, "document_reversal"),
)

from . import loose_end_action as loose_end_choices
from .action_change import SavedLooseEnd

LOOSE_END_OPPORTUNITIES = Capability(
    loose_end_choices.KEY,
    "Find opportunities for this Adventure or saved scene using previous events or private loose ends. "
    "Choose for a requested shortlist of callbacks, unfinished business, or opportunities to use old details now. "
    "Do not choose for an ordinary lore question, a recap summary, planning prose alone, or a request to change canon.",
    None, "Find evidence-backed prep opportunities and offer private pin or track actions.",
    loose_end_choices.PendingOpportunity, loose_end_choices.OpportunityReply, loose_end_choices.verified_change,
    ("workspace", "plan", "play"),
    atomic=AtomicEffect(loose_end_choices.ApplyOpportunity, loose_end_choices.commit, loose_end_choices.read_receipts,
                        SavedLooseEnd, "saved_loose_end"),
)

PRE_DOCUMENT = (CONNECT, PREPARE, PASSAGE, ADD, CREATE_CONNECTED, LOOSE_END_OPPORTUNITIES)
CAPABILITIES = MappingProxyType({item.key: item for item in (*PRE_DOCUMENT, DOCUMENT, EDIT_DOCUMENT, UNDO_DOCUMENT)})


def unavailable_reply(capability, *, preview):
    """Use only the verified claim. A failed recheck does not establish why access changed."""
    task = {
        CONNECT.key: "Saving a Graph connection",
        ADD.key: "Adding a Graph object",
        CREATE_CONNECTED.key: "Creating and connecting a Graph object",
        PREPARE.key: "Combat preparation",
        PASSAGE.key: "Correcting the original passage",
        DOCUMENT.key: "Document creation",
        EDIT_DOCUMENT.key: "Document editing",
        UNDO_DOCUMENT.key: "Undoing a document change",
        LOOSE_END_OPPORTUNITIES.key: "Finding Loose Ends opportunities",
    }[capability.key]
    if preview:
        task = {
            CONNECT.key: "Previewing the Graph connection",
            PREPARE.key: "Previewing the combat roster",
            PASSAGE.key: "Previewing the passage correction",
        }[capability.key]
    return f"{task} is unavailable right now. I left your World unchanged."


SAVED_BUILD_OFFER = (CONNECT.key, ADD.key, CREATE_CONNECTED.key)
PRIOR_BUILD_OFFER = (CONNECT.key, PREPARE.key, PASSAGE.key)


def verified_change(turn):
    """Read only the loaded turn. Never rerun discovery or fetch a current destination."""
    found = None
    for capability in CAPABILITIES.values():
        if capability.verified_change is None:
            continue
        change = capability.verified_change(turn)
        if change is not None:
            if found is not None:
                raise ValueError("Multiple verified effects for one action")
            found = change
    return found


def capability_choices(keys):
    """Reconstruct the exact authorized subset for a captured opening."""
    if keys is True:
        return _RECORDED_RELATIONSHIPS
    if keys == "scoped":
        return {k: v for k, v in _RECORDED_RELATIONSHIPS.items() if k != CANCEL_CONNECT}
    if tuple(k for k in CAPABILITIES if k in keys) != keys:
        raise ValueError("Invalid capability offer")
    return {label: text for key in keys for label, text in CAPABILITIES[key].choices().items()}


def preview_capability(choice, revision):
    """Retain preview separately from the read-only discussion used to deliver it."""
    if revision is not None and revision.relation != "new_topic":
        return None
    return next((c.key for c in CAPABILITIES.values() if c.preview is not None and choice == c.preview_key), None)


def graph_guidance(choice, revision):
    """Retain the admitted discussion topic separately from effect authority."""
    if choice == GRAPH_ADVICE and (revision is None or revision.relation == "new_topic"):
        return True
    return None


def has_graph_guidance(execution):
    from .native_plan_opening import NativePlanAuthorScopeObservedV1
    from .native_retrieval import NativeRetrievalSelectedV1
    from .types import BuildOpeningIntentSelectedV1

    for event in execution.events:
        if type(event) is NativePlanAuthorScopeObservedV1:
            event = event.scope_observation
        elif type(event) not in (BuildOpeningIntentSelectedV1, NativeRetrievalSelectedV1):
            continue
        if event.graph_guidance:
            return True
    return False


def below_action_threshold(choice, probabilities, *, edit_vote=None):
    """Shared reason for narrowing a raw Action vote in dispatch and trace."""
    if choice == "edit_document" and edit_vote == "unique_40_v1":
        share = (probabilities or {}).get(choice, 0)
        return not (0.40 <= share <= 1 and all(
            value < share for key, value in probabilities.items() if key != choice))
    gated = (choice in CAPABILITIES or choice in WORLD_SUGGESTIONS or choice in ACCENT_PREVIEWS
             or choice in (CANCEL_CONNECT, EDITABLE_CHAT))
    return gated and (not probabilities or not 0.5 < probabilities.get(choice, 0) <= 1)


def conversation_work(choice, probabilities, *, edit_vote=None):
    """Apply the recorded Action rule without substituting a different effect.

    Unmarked openings keep the strict majority used when they were saved.
    Only a marked document edit can advance on a unique 40% plurality.
    """
    if choice in (GRAPH_ADVICE, GRAPH_LOOKUP) or preview_capability(choice, None):
        return "discuss"
    if below_action_threshold(choice, probabilities, edit_vote=edit_vote):
        return "discuss"
    return choice


_DRAFT_LABELS = {"build": "page", "plan": "adventure plan", "play": "scene", "workspace": "document"}
DOCUMENT_PREVIEW = "preview_document"
SAVED_ONLY = "read_saved_work"
SAVED_WITH_SOURCE = "read_saved_work_and_source"
DRAFT_ONLY = "read_current_draft"
DRAFT_WITH_SOURCE = "read_draft_and_source"


# A reviewable suggestion uses the current writer. It cannot transfer an effect
# claim, save an edit or accept an earlier suggestion.
EDITABLE_CHAT = "editable_chat_drafts"

# The opening offers a view only. No browser setting is read or saved by a turn.
ACCENT_PREVIEWS = MappingProxyType({
    "preview_sky_accent": "sky",
    "preview_theme_accent": "preset",
})


def requested_accent(execution):
    from .native_execution import NativeWorldActionV1
    from .native_retrieval import NativeRetrievalSelectedV1

    if type(getattr(getattr(execution, "policy", None), "action", None)) is NativeWorldActionV1:
        opening = next((e for e in execution.events if type(e) is NativeRetrievalSelectedV1), None)
        if opening:
            return ACCENT_PREVIEWS.get(opening.world_action)
    return None


ADVENTURE_EDIT = "propose_adventure_edit"
ADVENTURE_EDIT_WITH_SOURCE = "propose_adventure_edit_with_source"
ADVENTURE_SUGGESTIONS = MappingProxyType({
    ADVENTURE_EDIT: (
        "The GM wants a specific change to the current Adventure document or card for review. "
        "Use the conversation and editor. Ideas, questions and writing just for chat stay in discussion."
    ),
    ADVENTURE_EDIT_WITH_SOURCE: (
        "The GM wants a change to the current Adventure document or card for review "
        "that also requires independent World records or rules."
    ),
})

BUILD_EDIT = "propose_build_edit"
BUILD_EDIT_WITH_SOURCE = "propose_build_edit_with_source"
BUILD_SUGGESTIONS = MappingProxyType({
    BUILD_EDIT: (
        "The current user_utterance explicitly requests a change to this Build page. "
        "Prior dialogue can identify text but never grants permission. "
        "Creative follow-ups about the idea itself use discuss with dialogue alone."
    ),
    BUILD_EDIT_WITH_SOURCE: (
        "The current user_utterance explicitly requests a change to this Build page AND grounding "
        "in independent World facts or rules. A prior edit request never carries forward."
    ),
})
SUGGESTIONS_BY_ORIGIN = MappingProxyType({"plan": ADVENTURE_SUGGESTIONS, "build": BUILD_SUGGESTIONS})
WORLD_SUGGESTIONS = frozenset(ADVENTURE_SUGGESTIONS) | frozenset(BUILD_SUGGESTIONS)
SUGGESTIONS_WITH_SOURCE = frozenset((ADVENTURE_EDIT_WITH_SOURCE, BUILD_EDIT_WITH_SOURCE))


def opening_action_menu(surface, *, plan_operation=None, capabilities=(), draft_origin=None, saved_origin=None,
                        suggestion_origin=None, editable_chat=False, accent_previews=False, document_read=None):
    """Project the offered intent labels and definitions from the owning contract."""
    if draft_origin is not None and (surface != "world" or draft_origin not in _DRAFT_LABELS):
        raise ValueError("Draft context belongs to a World opening")
    if suggestion_origin is not None and (
            surface != "world" or suggestion_origin not in SUGGESTIONS_BY_ORIGIN
            or saved_origin != suggestion_origin or draft_origin != suggestion_origin):
        raise ValueError("Suggestions require the saved document and its editor registration")
    if surface == "build":
        from .build_intentional_response import build_menu, _menu_work, question

        return question(work_options=_menu_work(build_menu(capabilities)[0]))["criteria"]
    if surface == "play":
        menu = dict(_PLAY_DESCRIPTIONS)
    elif surface in ("plan", "world"):
        menu = ({
            "discuss": "Discuss, clarify, draft or rewrite without looking anything up. Respect requests to avoid lookup.",
            "read_source": "The user needs World evidence about lore, people, events, sources, rules or their connections.",
        } if surface == "world" else {
            name: _PLAN_DESCRIPTIONS[name] for name in plan_work_options(plan_operation)
        })
    else:
        raise ValueError(f"No opening action catalog registered for {surface!r}")
    if saved_origin:
        if surface != "world" or saved_origin not in ("build", "plan", "play"):
            raise ValueError("Saved context requires a World opening with an original target")
        subject = _DRAFT_LABELS[saved_origin]
        menu[SAVED_ONLY] = (
            f"Use the saved {subject} in focus when the user asked. This covers questions about "
            "what is here or about this content. General advice and new ideas need no read."
        )
        menu[SAVED_WITH_SOURCE] = (
            f"Use both the focused saved {subject} and other World evidence, such as a comparison. "
            "A saved passage alone cannot prove what the group played."
        )
    if draft_origin:
        subject = _DRAFT_LABELS[draft_origin]
        menu[DRAFT_ONLY] = (
            f"The reply depends on the current {subject}'s unsaved text or selection. "
            "Read it for context only. General advice and new writing in chat need no draft."
        )
        menu[DRAFT_WITH_SOURCE] = (
            f"The reply needs both the current {subject}'s unsaved text and independent World evidence. "
            "Neither read authorizes an edit."
        )
    if editable_chat:
        if surface != "world":
            raise ValueError("Editable chat drafts belong to the World conversation")
        menu[EDITABLE_CHAT] = (
            "The GM explicitly wants one or more editable drafts kept in chat for review. "
            "Use dialogue alone. No page change, research or statblock operation."
        )
    if accent_previews:
        if surface != "world":
            raise ValueError("Browser previews belong to the World conversation")
        for key, accent in ACCENT_PREVIEWS.items():
            name = "Sky blue" if accent == "sky" else "the theme default"
            menu[key] = (
                f"The GM wants to preview or change Buddy’s interface accent to {name}. "
                "Exclude quotes, negation, fictional colors and page content."
            )
    if suggestion_origin:
        menu.update(SUGGESTIONS_BY_ORIGIN[suggestion_origin])
    if capabilities and plan_operation is None:
        menu.update(capability_choices(capabilities))
    if document_read == "named_v2":
        if surface != "world" or EDIT_DOCUMENT.key not in menu or PASSAGE.key not in menu:
            raise ValueError("Document preview requires both World edit destinations")
        menu[DOCUMENT_PREVIEW] = (
            "Show how a saved document would look with a proposed change, without saving. "
            "Read the document named by the author or identified in dialogue and show the revised text in chat."
        )
    return menu


# Only a second answer in the same opening. It cannot request a read or confer authority.
WORLD_RESULTS = MappingProxyType({
    "develop_in_chat": "Develop, correct or continue an idea, invent a possibility, draft prose or recommend a choice in conversation.",
    "answer_in_chat": "Answer, explain, recall, check facts or acknowledge in conversation.",
    "use_action": "The GM requests an actual operation, a dedicated preview, a change for review or an editable draft now.",
})


def prepare_opening_intent(surface, state, *, plan_operation=None, retained_plan_menu=False,
                           capabilities=(), draft_origin=None, saved_origin=None, world_opening_version=None,
                           suggestion_origin=None, result_format=None, source_scope=None, authoring_intent=False,
                           focus_scope=None, document_read=None):
    """Ask about the requested work and, when offering a proposal, its intended result together."""
    from generationengine.types import ChoiceDecisionQuestion, DecisionRequest
    from .jev_retrieval_contract import MODEL, PROVIDER

    menu = opening_action_menu(surface, plan_operation=plan_operation, capabilities=capabilities,
                               draft_origin=draft_origin, saved_origin=saved_origin, suggestion_origin=suggestion_origin,
                               editable_chat=world_opening_version in ("v3", "v4"),
                               accent_previews=world_opening_version == "v4", document_read=document_read)
    # V2 changes only the meaning presented to Jev. The same optional reads
    # and actions are admitted and decoded for both versions.
    if world_opening_version in ("v2", "v3", "v4"):
        if surface != "world":
            raise ValueError("World opening criteria require World discussion")
        menu["discuss"] = (
            "Brainstorm possible complications, choices or outcomes, develop an idea, give advice, "
            "clarify or write in chat. Use conversation alone for invention and requests to avoid lookup."
        )
        menu["read_source"] = (
            "Answer from World records or rules. Identify people, check established facts, recall "
            "what actually happened in play or ground a new idea in specific existing material."
        )
    if focus_scope is not None:
        if focus_scope != "reference_v1" or not saved_origin or world_opening_version != "v4":
            raise ValueError("Unknown focused document scope")
        subject = _DRAFT_LABELS[saved_origin]
        menu["read_source"] += (
            " Find a saved document identified by title, topic or session in World records. "
            "A name alone does not identify the open document."
        )
        menu[SAVED_ONLY] = (
            f"Read only the current saved {subject} when the user refers to what is open, here or "
            "in this document. A request for a named record alone belongs to World search."
        )
        menu[SAVED_WITH_SOURCE] = (
            f"The user needs both this open {subject} and separate World records, for example "
            "to compare this text with an earlier session. Opening a document does not date it."
        )
    if authoring_intent and EDIT_DOCUMENT.key in menu:
        menu["discuss"] += (
            " Keep corrections and preferences in conversation when the author defers saving. "
            "A note for later is discussion even when it describes a specific change."
        )
        menu[EDIT_DOCUMENT.key] = (
            "Apply a change now to a known saved document or recap. The author can name it or refer "
            "to a previous save. Use this for any part of that document, including headings and prose, "
            "even when the change was described earlier. No change for advice, preview or deferred work."
        )
        if authoring_intent == "request_v2":
            from .change_action import DRAFT_DESCRIPTION
            menu[EDIT_DOCUMENT.key] += DRAFT_DESCRIPTION
            if EDITABLE_CHAT in menu:
                menu[EDITABLE_CHAT] += " Create new alternatives only. Updating an existing draft uses edit_document."
        if PASSAGE.key in menu:
            menu[PASSAGE.key] = (
                "The author asks to find and correct the original source of a fact now. "
                "The source must be discovered from the account. If the destination is already "
                "identified by name or by a previous save, use edit_document instead."
            )
        if PASSAGE.preview_key in menu:
            menu[PASSAGE.preview_key] = (
                "The author explicitly requests a preview of a proposed source correction before saving. "
                "Deferring a change or discussing it does not request a preview."
            )
    if document_read == "named_v1":
        menu["read_source"] += (
            " Read a named saved document for advice on its actual wording or to show a proposed "
            "rewrite in chat without saving. Discussing a change can still require reading the text."
        )
        menu["discuss"] += (
            " Use conversation alone when the material is supplied or lookup is forbidden. "
            "For advice or a preview needing text from a named page choose read_source."
        )
        menu[PASSAGE.preview_key] = (
            "Preview a correction to an original account that must first be discovered. "
            "For a preview of wording in a document identified by title, choose read_source."
        )
    elif document_read == "named_v2":
        menu["read_source"] += " Read a named saved document for advice or critique about its actual wording."
        menu["discuss"] += (
            " Use conversation alone when the material is supplied or lookup is forbidden. "
            "For advice needing text from a named page choose read_source."
        )
        menu[PASSAGE.preview_key] = (
            "Find which original account recorded a fact and preview correcting that source. "
            "For a known document or a wording change use preview_document."
        )
    if surface == "world" and state.get("attached_references"):
        menu["read_source"] += (
            " Use this for questions or creative work that depend on the attached references."
            " The attachments alone do not request lookup or changes."
        )
    if retained_plan_menu and surface == "plan":
        menu = {name: _RETAINED_PLAN_DESCRIPTIONS[name] for name in menu}
    if state.get("surface") != surface:
        raise ValueError("Intent state requires its active surface")
    question = ("Identify the user’s intent now. Use dialogue to resolve omitted references. "
                "Choose one action family. Target binding and execution are downstream.")
    if surface == "world" and "completed_exchanges" in state:
        question = (
            "Choose the work requested by user_utterance. Earlier exchanges supply context and resolve references. "
            "Past requests give no permission to repeat an action. Continue creative ideas in discussion. "
            "Use records for actual events. Choose editing or editable drafts only when requested now."
        )
        if authoring_intent in ("request_v1", "request_v2") and DOCUMENT.key in menu:
            question = (
                "Choose the user's requested action, not the kind of content they supplied. "
                "The help category does not request a save. If the user is providing information without an instruction, "
                "choose discuss unless it fulfills an outstanding request from the user. Check earlier_request for "
                "what they asked Buddy to do. A completed request or an assistant suggestion does not count. "
                "Follow new instructions, corrections and cancellations. Use records for factual lookups."
            )
    questions = [ChoiceDecisionQuestion(
        name="requested_work", options=tuple(menu), option_descriptions=menu, question=question,
    )]
    if source_scope is not None:
        if surface != "world" or source_scope != "optional_v1" or world_opening_version != "v4":
            raise ValueError("Unknown optional research contract")
        questions.append(ChoiceDecisionQuestion(
            name="source_scope", options=("include", "exclude"),
            question="May the answer consult saved World records if a campaign fact is missing? "
                     "Respect the user's source restrictions independently of the reply destination.",
            option_descriptions={
                "include": "World records are in scope if needed. This does not request a lookup.",
                "exclude": "Avoid lookup, use only specified material, or stay within the conversation.",
            },
        ))
    if result_format is not None:
        if not suggestion_origin or result_format != "proposal_v1":
            raise ValueError("Result checks require a registered suggestion")
        questions.append(ChoiceDecisionQuestion(
            name="requested_result", options=tuple(WORLD_RESULTS), option_descriptions=dict(WORLD_RESULTS),
            question="What result does the current user want? Reading for context still gives a chat reply. "
                     "A change to an imagined idea alone stays in chat.",
        ))
    return DecisionRequest(provider=PROVIDER, model=MODEL, state=state,
                           questions=tuple(questions), max_transport_retries=0)


def validate_opening_action_wire(expected, raw: bytes) -> None:
    """Validate the provider envelope against the owning choice projection."""
    from .source_writer_output import strict_json

    actual = strict_json(raw.decode("utf-8"))
    questions = {
        q.name: {
            "type": "choice",
            "instructions": q.question,
            "criteria": {option: (q.option_descriptions or {}).get(option) for option in q.options},
        }
        for q in expected.questions
    }
    if actual != {"model": expected.model, "state": expected.state, "questions": questions}:
        raise ValueError("Opening action wire differs from its offered semantic choices")


def opening_choice(event):
    """Project the same retained choice at dispatch and claim time."""
    from .native_plan_opening import NativePlanAuthorScopeObservedV1
    from .native_retrieval import NativePlayIntentSelectedV1, NativeRetrievalSelectedV1
    from .types import BuildOpeningIntentSelectedV1

    if type(event) is NativePlanAuthorScopeObservedV1:
        key = event.scope_observation.requested_work
    elif type(event) is NativeRetrievalSelectedV1:
        key = event.world_action or "discuss"
    elif type(event) in (BuildOpeningIntentSelectedV1, NativePlayIntentSelectedV1):
        key = event.requested_work
    else:
        return None
    preview = getattr(getattr(event, "scope_observation", event), "preview_capability", None)
    if preview is None:
        return key
    owner = CAPABILITIES.get(preview)
    return owner.preview_key if key == "discuss" and owner and owner.proposal_type else None


def require_selection(turn, observation_id, capability):
    """Only the admitted opening of this claim may transfer to the World writer."""
    from application_state.errors import ApplicationStateValidationError
    from .build_intentional_response import menu_offered
    from .native_context import NativePlanSourcePendingV1, NativePlayWorldPendingV1
    from .native_retrieval import NativePlayIntentSelectedV1, NativeRetrievalSelectedV1
    from .native_execution import NativePlayActionV1, NativeWorldActionV1
    from .native_plan_graph_need import validate_graph_need_intent_prefix
    from .types import BuildOpeningIntentSelectedV1

    execution = turn.graph_context_execution
    receipt = turn.graph_context_receipt
    events = getattr(execution, "events", ())
    if (turn.provenance.direct_graph_write or not events or events[-1].event_id != observation_id):
        raise ApplicationStateValidationError("The current opening decision is required")
    action = execution.policy.action
    decision = events[-1]
    if ((type(decision), type(action)) in (
            (NativeRetrievalSelectedV1, NativeWorldActionV1),
            (NativePlayIntentSelectedV1, NativePlayActionV1))
            and type(receipt.native_query) is NativePlayWorldPendingV1):
        valid = decision.operation == "finish_retrieval"
    elif type(decision) is BuildOpeningIntentSelectedV1:
        valid = menu_offered(action.requested_work_menu_sha256, capability.key)
    elif (isinstance(getattr(receipt, "source_authority", None), NativePlanSourcePendingV1)
          and len(events) == 4 and getattr(action.intent, "plan_requested_operation", None) is None):
        observed = validate_graph_need_intent_prefix(execution, events, require_source_use=False)
        valid = observed == decision
    else:
        valid = False
    choice = opening_choice(decision)
    if not valid or not (choice == capability.key or (capability.proposal_type and choice == capability.preview_key)):
        raise ApplicationStateValidationError("The opening did not select the requested capability")
    return choice
