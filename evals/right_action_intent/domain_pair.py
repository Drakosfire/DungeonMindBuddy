"""Offline construction of matched Right Action requests. No credentials or dispatch."""
from copy import deepcopy
from math import isfinite

DEFINITIONS = {
    "remember": "Recover existing information, facts, events or material.",
    "understand": "Explain meaning, relationships, causes or implications.",
    "imagine": "Explore possibilities, generate ideas or develop concepts.",
    "decide": "Evaluate alternatives, critique or recommend a course of action.",
    "make": "Produce a new artifact or piece of content.",
    "change": "Modify something that already exists.",
    "run": "Perform an operation or advance an activity.",
}
BOUNDARIES = {
    "remember": "Report what is recorded. Explaining why it matters belongs to Understand.",
    "understand": "Explain how or why. A recommendation belongs to Decide.",
    "imagine": "Open possibilities. Choosing among them belongs to Decide and drafting a deliverable to Make.",
    "decide": "Narrow possibilities or elicit a preference. Generating possibilities alone belongs to Imagine.",
    "make": "Deliver new content. Exploring the concept belongs to Imagine and revising existing content to Change.",
    "change": "Revise existing content. Operating the game or interface belongs to Run.",
    "run": "Operate the game or interface. Editing authored content belongs to Change.",
}

# Group labels describe immediate paths. Preserve the original menu order at Action.
PATHS = (
    ("Talk or clarify", tuple(DEFINITIONS), "discuss clarify_request needs_context_to_choose"),
    ("Consult evidence", tuple(DEFINITIONS),
     "read_source read_rules read_current_draft read_draft_and_source read_saved_work read_saved_work_and_source inspect_relationship"),
    ("Explain an operation", ("understand", "decide", "run"), "how_to_connect"),
    ("Draft in chat", ("make", "change", "imagine"), "editable_chat_drafts draft_in_conversation"),
    ("Create material", ("make", "change"), "plan plan_cards review_lore_page review_connected_page write_document graph_add graph_create_and_connect"),
    ("Edit or propose content", ("make", "change"),
     "write_current_page choice_option change_mechanics play_edit edit_document revise_passage preview_revise_passage propose_adventure_edit propose_adventure_edit_with_source propose_build_edit propose_build_edit_with_source"),
    ("Link or place material", ("make", "change", "run"),
     "graph_connect preview_graph_connect review_relationship link_statblock place_image place_map_coordinates"),
    ("Review or correct records", ("remember", "change", "run"), "name_correction identity_review"),
    ("Prepare combat", ("make", "change", "run"), "prepare_combat build_encounter"),
    ("Review art", ("remember", "make", "change", "run"), "prepare_image npc_art"),
    ("Render art", ("make", "change", "run"), "generate_image"),
    ("Summarize recorded play", ("remember", "understand", "make", "change"), "played_recap"),
    ("Inspect or edit references", ("remember", "change", "run"), "reference_object"),
    ("Open or inspect", ("remember", "understand", "run"),
     "preview_encounter map_navigation open_table operator_handoff recover_request"),
    ("Advance play", ("run", "change"), "start_combat update_combat play_dispatch record_roll record_session_note"),
    ("Manage saved state", ("run", "change"),
     "save_page publish_relationships review_variant_approval save_image publish_extraction undo_document"),
    ("Operate workspace", ("run", "change"), "preview_sky_accent preview_theme_accent continue_work_plan"),
)
INDEX = {key: (label, domains) for label, domains, names in PATHS for key in names.split()}


def _menu(packet):
    questions = packet["questions"]
    if packet["model"] != "jev-1.14.0" or not packet["state"]["user_utterance"].strip():
        raise ValueError("Expected a Jev opening")
    name = next(iter(questions))
    if name not in ("intent", "requested_work") or set(questions) - {name, "source_scope", "requested_result"}:
        raise ValueError("Unknown opening shape")
    menu = questions[name]["criteria"]
    if not menu or set(menu) - INDEX.keys():
        raise ValueError("Unmapped action")
    return name, menu


def available(packet, domain):
    if domain not in DEFINITIONS:
        raise ValueError("Unknown domain")
    _, menu = _menu(packet)
    subset = {k: v for k, v in menu.items() if domain in INDEX[k][1]}
    if not subset:
        raise ValueError("Empty action ballot")
    return subset


def first(packet, variant):
    _menu(packet)
    if variant == "control":
        return deepcopy(packet)
    if variant not in ("A", "B", "C", "D"):
        raise ValueError("Unknown variant")
    criteria = {}
    for key, definition in DEFINITIONS.items():
        choices = available(packet, key)
        text = f"Help me {key.title()}. {definition}"
        if variant == "B":
            text += " Next steps: " + ", ".join(dict.fromkeys(INDEX[k][0] for k in choices)) + "."
        elif variant == "C":
            text += " Available functions: " + "\n".join(f"{k}: {v}" for k, v in choices.items())
        elif variant == "D":
            text += " " + BOUNDARIES[key]
        criteria[key] = text
    return {"model": packet["model"], "state": deepcopy(packet["state"]), "questions": {
        "domain": {"type": "choice", "instructions": "What kind of help is the user asking for right now?",
                   "criteria": criteria}}}


def second(packet, vote):
    """Consume the actual Jev answer, never a reference label."""
    selected = vote["selected"]
    weights = vote["probabilities"]
    if (set(weights) != set(DEFINITIONS) or selected not in weights
            or any(type(p) not in (int, float) or not isfinite(p) or not 0 <= p <= 1 for p in weights.values())
            or not weights[selected] or weights[selected] != max(weights.values())
            or sum(p == weights[selected] for p in weights.values()) != 1):
        raise ValueError("Invalid domain vote")
    name, _ = _menu(packet)
    result = deepcopy(packet)
    work = result["questions"][name]
    work["criteria"] = available(packet, selected)
    work["instructions"] = f"Requested help: {selected.title()}. " + work["instructions"]
    return result
