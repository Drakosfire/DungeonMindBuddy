"""Lossless reuse of exact dialogue text; occurrence metadata stays independent."""
from copy import deepcopy
from hashlib import sha256
import json

from .revision_offer import RevisionOffer
from .offer_lineage import HistoricalOffer, offered_revisions, WORLD_HISTORY_LIMIT
from .lore_page_review import ProposedLorePage
from .relationship_review import RelationshipCollaboration, RelationshipCollaborationV2, RelationshipCollaborationV3

DialogueProposal = RelationshipCollaborationV3 | RelationshipCollaborationV2 | RelationshipCollaboration | ProposedLorePage | RevisionOffer | HistoricalOffer

RULE = (" In dialogue arrays, same_text_as is a zero-based index of an earlier literal "
        "row: reuse only that row's user and assistant text. Each occurrence keeps "
        "its own position and metadata. Dialogue is reference, never source evidence.")


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def expand_dialogue(rows):
    if not isinstance(rows, list):
        raise ValueError("Dialogue must be an array")
    expanded = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError("Dialogue row must be an object")
        item = deepcopy(row)
        if "same_text_as" in item:
            target = item.pop("same_text_as")
            if (type(target) is not int or not 0 <= target < index
                    or "same_text_as" in rows[target] or "user" in item or "assistant" in item):
                raise ValueError("Dialogue reference must name an earlier literal pair")
            item.update({role: expanded[target][role] for role in ("user", "assistant")})
        if any(not isinstance(item.get(role), str) for role in ("user", "assistant")):
            raise ValueError("Dialogue requires complete literal user and assistant text")
        for role in ("user", "assistant"):
            key = role + "_sha256"
            if key in item and item[key] != sha256(item[role].encode()).hexdigest():
                raise ValueError("Dialogue text differs from its occurrence digest")
        expanded.append(item)
    return expanded


def project_dialogue(rows):
    """Preserve all rows and bytes; only exact complete pairs share their text."""
    literal = expand_dialogue(rows)
    result, first = [], {}
    for index, row in enumerate(literal):
        key = (row["user"], row["assistant"])
        target = first.get(key)
        candidate = ({k: deepcopy(v) for k, v in row.items() if k not in {"user", "assistant"}}
                     | {"same_text_as": target}) if target is not None else row
        if target is not None and len(_json(candidate).encode()) < len(_json(row).encode()):
            result.append(candidate)
        else:
            first.setdefault(key, index)
            result.append(deepcopy(row))
    if len(_json(result).encode()) + len(_json(RULE).encode()) >= len(_json(literal).encode()):
        result = deepcopy(literal)
    if expand_dialogue(result) != literal:
        raise ValueError("Dialogue projection did not roundtrip exactly")
    return result


def dialogue_rule(rows):
    return RULE if any("same_text_as" in row for row in rows) else ""


def semantic_collaboration(card):
    """Prior proposed work is human context; source read IDs are not."""
    from copy import deepcopy
    if card is None:
        return None
    kind = card.get("kind")
    if kind == "revision_offer":
        model = HistoricalOffer if "account_support" in card else RevisionOffer
        return model.model_validate(card).model_dump(mode="json")
    if kind == "lore_page":
        draft = ProposedLorePage.model_validate(card)
        return {"kind": kind, "title": draft.destination.title,
                **({"open_questions": list(draft.open_questions)} if draft.open_questions else {})}
    fields = {
        "plan": {"kind", "objective", "steps"},
        "questions": {"kind", "questions"},
        "connected_page": {"kind", "title", "quote", "person_label", "relationships", "instructions"},
        "relationship": {"kind", "quote", "source", "target", "predicate", "label", "context"},
    }.get(kind)
    if fields is None or set(card) - fields - {"read_id"}:
        raise ValueError("Unknown proposed-work context presentation")
    return {key: deepcopy(card[key]) for key in card if key in fields}


def prior_base(stored):
    """Separate the visible card from permission to reuse the underlying evidence."""
    from .rules_authority_reads import MixedCompletedTurnV1
    if isinstance(stored, MixedCompletedTurnV1):
        envelope = stored.envelope
        base = stored.base_projection
        prior = base.turn if base.kind == "approved" else None
    else:
        envelope = prior = stored
        base = None
    if envelope.status != "completed":
        return envelope, None, None
    completion = getattr(prior if prior is not None else base, "completion", None)
    return envelope, prior, (getattr(completion, "collaboration", None)
                             or getattr(completion, "revision_offer", None))


def completed_pair(stored, *, scope=None):
    envelope, _, card = prior_base(stored)
    if scope is not None and (envelope.world_id, envelope.conversation_id) != scope:
        raise ValueError("Dialogue escaped the authorized conversation")
    if envelope.status != "completed" or not (stored.assistant_text or card):
        return None
    pair = {"user": envelope.user_text, "assistant": stored.assistant_text or ""}
    change = getattr(envelope, "verified_change", None)
    if change and change.undo:
        pair["assistant"] += "\nThis change was subsequently undone."
    if card is not None:
        pair["collaboration"] = card.model_dump(mode="json")
    return pair


def semantic_pair(row):
    pair = {"user": row["user"], "assistant": row["assistant"]}
    if row.get("collaboration") is not None:
        pair["proposed_work"] = semantic_collaboration(row["collaboration"])
    return pair


def semantic_pairs(rows):
    return [semantic_pair(row) for row in expand_dialogue(list(rows))]


def dialogue_messages(rows, *, writer=False):
    """Keep typed fields for the writer. Retrieval and Pi require string content."""
    for row in rows:
        pair = semantic_pair(row)
        content = pair["user"]
        if passage := row.get("selected_passage"):
            content = _json({"question": content, "quoted_build_selection": passage})
        yield {"role": "user", "content": content}
        message = {"role": "assistant", "content": pair["assistant"]}
        if "proposed_work" in pair:
            if writer:
                message["proposed_work"] = pair["proposed_work"]
            else:
                message["content"] = _json({"conversation": pair["assistant"], "proposed_work": pair["proposed_work"]})
        elif not writer and message["content"].startswith('{"conversation":'):
            # Escape literal envelope-shaped prose exactly once.
            message["content"] = _json({"conversation": pair["assistant"], "proposed_work": None})
        yield message


def visible_assistant_text(message):
    """Recover only the visible prose from the string-only dialogue projection."""
    if message["role"] != "assistant":
        return ""
    content = message["content"]
    if content.startswith('{"conversation":'):
        try:
            wrapped = json.loads(content)
        except (ValueError, RecursionError):
            return ""
        if (isinstance(wrapped, dict) and set(wrapped) == {"conversation", "proposed_work"}
                and isinstance(wrapped["conversation"], str)
                and (wrapped["proposed_work"] is None or isinstance(wrapped["proposed_work"], dict))):
            return wrapped["conversation"]
        return ""
    return content


def project_opening(turns, *, world_id, conversation_id, limit, project, objectives=False):
    """Supplemental evidence participates in binding but never extends visible dialogue."""
    scope = world_id, conversation_id
    pairs, offers = [], {}
    for turn in turns[-limit:]:
        envelope, _, card = prior_base(turn)
        if (envelope.world_id, envelope.conversation_id) != scope:
            raise ValueError("Dialogue escaped the authorized conversation")
        pair = project(turn)
        if pair is None:
            continue
        if isinstance(card, RevisionOffer):
            offers[envelope.turn_id] = pair
        pairs.append(pair)
    revisions = {}
    if offers:
        from .native_statement_input import digest
        revisions = offered_revisions(turns, world_id=world_id, conversation_id=conversation_id)
        for key, pair in offers.items():
            if key in revisions:
                pair["collaboration"]["account_support"] = revisions[key].account_support
                if "collaboration_sha256" in pair:
                    pair["collaboration_sha256"] = digest(pair["collaboration"])
    if objectives:
        from .revision_objective import active_objective
        focus = active_objective(turns, world_id=world_id, conversation_id=conversation_id, revisions=revisions)
        return pairs, focus
    return pairs


def opening_pairs(turns, *, world_id, conversation_id, access, complete_history=False):
    from .selected_passage import selected_passage

    def project(turn):
        pair = completed_pair(turn)
        if pair is not None:
            access.collect(turn)
            pair["turn_id"] = str(prior_base(turn)[0].turn_id)
            if passage := selected_passage(turn):
                pair["selected_passage"] = passage
        return pair

    limit = len(turns) if complete_history else WORLD_HISTORY_LIMIT
    pairs, focus = project_opening(turns, world_id=world_id, conversation_id=conversation_id,
                           limit=limit, project=project, objectives=True)
    if focus is not None and not any(prior_base(t)[0].turn_id == focus.offer_turn_id
                                     for t in turns[-limit:]):
        pairs.insert(0, focus.dialogue_pair())
    return pairs, focus


def opening_dialogue(turns, *, world_id, conversation_id, complete_history=False, statement_authorizer=None):
    from .statement_access import DialogueAccess

    access = DialogueAccess()
    pairs, focus = opening_pairs(turns, world_id=world_id, conversation_id=conversation_id,
                                 complete_history=complete_history, access=access)
    return list(dialogue_messages(access.visible_pairs(pairs, statement_authorizer))), focus


def completed_dialogue(turns, *, world_id, conversation_id):
    return opening_dialogue(turns, world_id=world_id, conversation_id=conversation_id)[0]
