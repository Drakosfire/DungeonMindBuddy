"""Versioned first Jev decision for an admitted World opening. No execution authority."""
from math import isfinite

from generationengine.types import ChoiceDecisionQuestion, DecisionRequest, DecisionResult

from .jev_retrieval_contract import MODEL, PROVIDER, validated_choice_answers


def _domains_v1():
    return {
        "remember": "Help me Remember. Recover existing information, facts, events or material. "
                    "Report what is recorded. Explaining why it matters belongs to Understand.",
        "understand": "Help me Understand. Explain meaning, relationships, causes or implications. "
                      "Explain how or why. A recommendation belongs to Decide.",
        "imagine": "Help me Imagine. Explore possibilities, generate ideas or develop concepts. "
                   "Open possibilities. Choosing among them belongs to Decide and drafting a deliverable to Make.",
        "decide": "Help me Decide. Evaluate alternatives, critique or recommend a course of action. "
                  "Narrow possibilities or elicit a preference. Generating possibilities alone belongs to Imagine.",
        "make": "Help me Make. Produce a new artifact or piece of content. "
                "Deliver new content. Exploring the concept belongs to Imagine and revising existing content to Change.",
        "change": "Help me Change. Modify something that already exists. "
                  "Revise existing content. Operating the game or interface belongs to Run.",
        "run": "Help me Run. Perform an operation or advance an activity. "
               "Operate the game or interface. Editing authored content belongs to Change.",
    }


def prepare_domain_v1(
    opening: DecisionRequest, *, menu: str | None = None,
    graph_creation: bool = False, catalog_lookup: bool = False,
) -> DecisionRequest:
    """Reuse the compiled conversation exactly. Do not reveal the downstream menu."""
    if (opening.provider != PROVIDER or opening.model != MODEL or opening.max_transport_retries != 0
            or opening.state.get("surface") not in ("world", "play")
            or not any(q.name == "requested_work" for q in opening.questions)):
        raise ValueError("Expected a World or Play work opening")
    domains = _domains_v1()
    if menu in ("document_v4", "placement_v5", "caret_v6"):
        domains["make"] = (
            "Help me Make. Produce a new artifact or piece of content. Creating a new document "
            "from existing conversation or draft text belongs here, even if the text stays unchanged. "
            "Exploring a concept belongs to Imagine and editing an existing document to Change."
        )
        domains["run"] = (
            "Help me Run. Operate the game or interface, or advance an activity. "
            "Saving content as a new document belongs to Make. Editing existing content belongs to Change."
        )
    if menu in ("placement_v5", "caret_v6"):
        domains["change"] = (
            "Help me Change. Modify something that already exists. Inserting new material "
            "into the open page, at the cursor or in place of a selection changes that page. "
            "Creating a separate document belongs to Make."
        )
    if graph_creation:
        domains["make"] += (
            " Creating a new person or place in the World Graph belongs here, alone or with a relationship."
        )
        domains["change"] += " Adding a new person or place to an existing Graph belongs to Make."
        domains["run"] += (
            " Linking existing people or places is an operation. Creating a new one belongs to Make,"
            " even when the user mentions connections."
        )
    if catalog_lookup:
        domains["remember"] = (
            "Help me Remember. Find or look up existing material. Locate a saved page or statblock,"
            " list matches, count them, or report recorded facts and events. A command to find something"
            " asks for information even when phrased as an instruction. Explaining why belongs to Understand."
        )
        domains["run"] += (
            " Choose Run when the requested outcome is a game or interface action such as navigating"
            " to a screen. Requests to find, search or list existing material belong to Remember."
        )
    question = ChoiceDecisionQuestion(
        name="domain", question="What kind of help is the user asking for right now?",
        options=tuple(domains), option_descriptions=domains,
    )
    return opening.model_copy(deep=True, update={"questions": (question,)})


def selected_domain_v1(result: DecisionResult) -> str:
    """Read the primary vote. The full original result remains the trace and replay input."""
    primary = validated_choice_answers(result, {"domain"})["domain"]
    weights = result.answers["domain"].probabilities
    if (not weights or weights.keys() != _domains_v1().keys() or primary not in weights
            or any(not isfinite(p) or not 0 <= p <= 1 for p in weights.values())
            or not weights[primary] or weights[primary] != max(weights.values())):
        raise ValueError("Expected a top-ranked primary and all seven domain weights")
    # Jev may report equal rounded weights with an explicit primary. Keep
    # existing unique-winner receipts readable and never union tied menus.
    if (sum(p == weights[primary] for p in weights.values()) > 1
            and abs(sum(weights.values()) - 1) > 0.02):
        raise ValueError("Invalid tied domain distribution")
    return primary
