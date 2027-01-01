"""Versioned submenus of an already authorized opening. No effect authority."""
_READ = frozenset("""
    discuss clarify_request different_destination read_source read_saved_work read_saved_work_and_source
    read_current_draft read_draft_and_source inspect_relationship
""".split())
_EXTRA = {
    "remember": "loose_end_opportunities",
    "understand": "how_to_connect",
    "imagine": "editable_chat_drafts loose_end_opportunities",
    "decide": "how_to_connect preview_document loose_end_opportunities",
    "make": """editable_chat_drafts write_document graph_add graph_create_and_connect
               prepare_combat preview_prepare_combat""",
    "change": """editable_chat_drafts play_edit edit_document undo_document preview_document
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
    """Only filter the work ballot. Keep independent scope and revision questions."""
    if domain not in _ALLOWED:
        raise ValueError("Unknown help domain")
    work, = (q for q in action.questions if q.name == "requested_work")
    if set(work.options) != set(work.option_descriptions) or set(work.options) - _KNOWN:
        raise ValueError("Unclassified Action menu")
    options = tuple(k for k in work.options if k in _ALLOWED[domain])
    if not options:
        raise ValueError("Empty Action menu")
    narrow = work.model_copy(update={
        "options": options,
        "option_descriptions": {k: work.option_descriptions[k] for k in options},
    })
    return action.model_copy(update={"questions": tuple(
        narrow if q is work else q for q in action.questions
    )})


def check_segment(parent, link, result, *, captured=None):
    if getattr(parent, "domain_menu", None) is None:
        return
    from .domain_link import DomainLinkV1, prepare_action_v1

    if not isinstance(link, DomainLinkV1):
        raise ValueError("Missing Domain vote")
    offered = prepare_action_v1(parent, link)
    work, = (q for q in offered.questions if q.name == "requested_work")
    from .hybrid_action import FlashResult, eligible
    if type(result) is FlashResult:
        if not eligible(parent, link):
            raise ValueError("Flash requires a fresh Remember opening")
        return result.validate_menu(offered, captured=captured)
    vote = result.answers["requested_work"]
    if vote.selected not in work.options or set(vote.probabilities) != set(work.options):
        raise ValueError("Action result outside the selected domain")
    return offered
