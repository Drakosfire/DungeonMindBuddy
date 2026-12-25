"""Right Action, World segment experiment. Operate on already authorized menus only."""
from .domain_pair import DEFINITIONS

_READ = frozenset("""
    discuss read_source read_saved_work read_saved_work_and_source
    read_current_draft read_draft_and_source inspect_relationship
""".split())
_EXTRA = {
    "remember": "",
    "understand": "how_to_connect",
    "imagine": "editable_chat_drafts",
    "decide": "how_to_connect preview_document",
    "make": """editable_chat_drafts write_document graph_add graph_create_and_connect
               prepare_combat preview_prepare_combat""",
    "change": """editable_chat_drafts edit_document undo_document preview_document
                 revise_passage preview_revise_passage propose_build_edit
                 propose_build_edit_with_source propose_adventure_edit
                 propose_adventure_edit_with_source graph_connect preview_graph_connect
                 preview_sky_accent preview_theme_accent""",
    "run": """how_to_connect graph_connect preview_graph_connect prepare_combat
              preview_prepare_combat undo_document preview_sky_accent preview_theme_accent""",
}
_ALLOWED = {key: _READ.union(value.split()) for key, value in _EXTRA.items()}
_KNOWN = frozenset().union(*_ALLOWED.values())


def segment_action(action, domain):
    """Narrow a linked World Action decision. Preserve order and independent questions."""
    if domain not in DEFINITIONS or action.state.get("surface") != "world":
        raise ValueError("Expected a World domain")
    work, *rest = action.questions
    if (work.name != "requested_work" or not work.question.startswith(f"Requested help: {domain.title()}. ")
            or any(q.name not in ("source_scope", "requested_result") for q in rest)
            or set(work.options) != set(work.option_descriptions)
            or set(work.options) - _KNOWN):
        raise ValueError("Unexpected Action menu or domain")
    options = tuple(k for k in work.options if k in _ALLOWED[domain])
    if not options:
        raise ValueError("Empty Action menu")
    narrow = work.model_copy(update={
        "options": options,
        "option_descriptions": {k: work.option_descriptions[k] for k in options},
    })
    return action.model_copy(update={"questions": (narrow, *rest)})
