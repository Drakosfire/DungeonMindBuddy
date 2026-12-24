"""Group references by identity and resolve a complete directed fact before offering a write."""

from dataclasses import dataclass
import re
from unicodedata import category

from application_state.agent_conversation.connect_objective import Participant, PendingIdentity
from . import native_graph_explorer as explorer
from .pi_graph_connect import ask_identity, identity_decision, name_matches, permitted, DirectedFact
from .pi_connect_reasoning import interpret


def search(envelope, world, principal, query):
    from graph_memory.retrieval.models import WorldGraphSearchRequest, RETRIEVAL_SEARCH_REQUEST_SCHEMA
    from .native_graph_inspection import shared_search

    return shared_search(
        WorldGraphSearchRequest(
            schema=RETRIEVAL_SEARCH_REQUEST_SCHEMA,
            worldId=world,
            campaignId="",
            scopeMode="world",
            queryText=query,
            revisionPin=envelope["graph"]["revision_id"],
        ),
        principal,
        expected_native_world_id=envelope["native_world_id"],
        expected_binding_version=envelope["binding_version"],
    )


@dataclass(frozen=True)
class References:
    groups: dict[str, tuple[Participant, ...]]
    labels: dict[str, str]
    explicit: dict[str, set[str]]
    search_alias: str | None
    fragments: tuple[str, ...]
    positions: dict[str, list[tuple[int, int]]]

    @property
    def competing(self):
        if len(self.explicit) == 2 and self.fragments:
            return [*self.explicit, *self.fragments]
        return list(self.explicit)


def references(graph, message, *, context="", hits=None):
    """Keep exact mentions, possible fragments and search alternatives distinct."""
    if explorer.incomplete_identity_lookup(graph):
        return "Graph lookup is incomplete. Nothing changed."
    names, display, words = {}, {}, {}
    for node in graph["nodes"]:
        key = node["id"]
        for name in node["presentation"]["recorded_names"]:
            if name.strip():
                names.setdefault(name.casefold(), {})[key] = name
                display[key] = max(name, display.get(key, ""), key=len)
                for word in name.casefold().split():
                    words.setdefault(word, set()).add(key)
    found, explicit, spans = {}, {}, {}

    def collect(text, current):
        occupied = []
        for name in sorted(names, key=lambda n: (-len(n), n)):
            for match in name_matches(name, text):
                left, right = match.span()
                if any(a <= left and right <= b for a, b in occupied):
                    continue
                if any(left < b and a < right for a, b in occupied):
                    return False
                occupied.append((left, right))
                ids = set(names[name])
                for alias, values in names.items():
                    if alias.startswith(name + " ") or alias == "the " + name or name == "the " + alias:
                        ids.update(values)
                group = frozenset(ids)
                found.setdefault(group, name)
                if current:
                    explicit.setdefault(group, set()).add(name)
                    spans.setdefault(group, []).append((left, right))
        for word, matches in words.items():
            if len(matches) < 2:
                continue
            for m in name_matches(word, text):
                if not any(a <= m.start() and m.end() <= b for a, b in occupied):
                    group = frozenset(matches)
                    found.setdefault(group, word)
                    if current:
                        spans.setdefault(group, []).append(m.span())
        return True

    if not collect(message.casefold(), True) or (len(explicit) < 2 and context and not collect(context.casefold(), False)):
        return "Which two objects do you mean? Their names overlap."
    nominated = None
    if hits is not None:
        # A complete search can still yield multiple plausible answers to one gap.
        # Never discard an unverified hit to manufacture a unique survivor.
        if any(key not in names.get(label.casefold(), {}) or not names[label.casefold()].keys() <= hits.keys()
               for key, label in hits.items()):
            return "I couldn't verify all search matches. Which objects did you mean?"
        nominated = frozenset(hits)
        if not nominated.difference(*found):
            return "The search found no new matches. Which objects did you mean?"
        # A previous mention proves neither preference nor exclusion.
        for group in list(found):
            if group <= nominated and group not in explicit:
                del found[group]
        found[nominated] = " / ".join(sorted(hits[k] for k in nominated)).casefold()
    groups, labels, required = {}, {}, {}
    search_alias = None
    positions = {}
    for i, (keys, label) in enumerate(sorted(found.items(), key=lambda x: x[1])):
        alias = chr(97 + i) if i < 26 else f"item{i}"
        groups[alias] = tuple(Participant(object_id=k, name=names.get(label, {}).get(k, display[k])) for k in sorted(keys))
        labels[alias] = groups[alias][0].name if len(keys) == 1 else label
        if keys in spans:
            positions[alias] = spans[keys]
        if keys in explicit:
            required[alias] = explicit[keys]
        if keys == nominated:
            search_alias = alias
    # A fragment can be part of a longer reference ("the Orchard").
    # Retain it for interpretation but do not require a separate endpoint.
    exact = [span for alias in required for span in positions[alias]]
    fragments = tuple(key for key in positions if key not in required and any(
        not any(message.casefold()[right:left].isspace() for left, _ in exact)
        for _, right in positions[key]))
    return References(groups, labels, required, search_alias, fragments, positions)


def separate_setting(message, refs, setting, decision):
    """Check a separate quoted context and a contiguous witness for the relationship."""
    phrase = decision.get("context_phrase", "").casefold().strip()
    text = message.casefold()
    if not phrase or text.count(phrase) != 1:
        return False
    first = text.index(phrase)
    last = first + len(phrase)
    spans = refs.positions[setting]
    if not all(first <= left and right <= last for left, right in spans):
        return False
    # An isolated name cannot also serve as its own contextual evidence.
    if not any(c.isalnum() for i, c in enumerate(phrase, first) if not any(a <= i < b for a, b in spans)):
        return False
    # A quoted heading or aside must stand apart from the assertion. This
    # only verifies the boundary of supplied evidence, never selects a role.
    def detached(side, edge):
        adjacent = side.lstrip(" \t")
        return not adjacent or adjacent[0] in "\r\n" or any(
            category(c).startswith("P") for c in (edge, adjacent[0]))

    if not (detached(text[:first][::-1], phrase[0]) and detached(text[last:], phrase[-1])):
        return False
    predicate = decision["predicate"]
    participants = [span for alias in (decision["source"], decision["target"]) for span in refs.positions[alias]]
    start = min(left for left, _ in participants)
    end = max(right for _, right in participants)
    for label in (predicate, predicate.removesuffix("_of")):
        for form in (label, label.replace("_", " ")):
            for match in name_matches(form, message.casefold()):
                left, right = min(start, match.start()), max(end, match.end())
                if last <= left or right <= first:
                    return True
    return False


def supported_role_target(message, refs, predicate, targets):
    """A derived role_of cannot contradict its own possessive evidence.

    Check the exact spans already bound for this proposal. Never infer a
    predicate, swap a pair or use the order of mentions as direction.
    """
    if not predicate.endswith("_of"):
        return True
    text = message.casefold()

    def occurrences(term):
        return {match.start() for form in {term, term.replace("_", " ")}
                for match in name_matches(form, text)}

    starts = occurrences(predicate.removesuffix("_of"))
    possessive = re.compile(r"['’]s?\s+")
    contradictions = {
        end for alias, spans in refs.positions.items() if alias not in targets for _, end in spans
        if (suffix := possessive.match(text, end)) and suffix.end() in starts
    }
    if not contradictions:
        return True
    # A separate background reference to just one participant is not
    # evidence about this pair. A label never resolves conflicting facts.
    literals = occurrences(predicate)
    if not literals or len(refs.explicit) != 2:
        return False
    independent = False
    for statement in re.finditer(r"[^.!?\n]+", text):
        def contains(offset):
            return statement.start() <= offset < statement.end()

        if not all(any(contains(start) for start, _ in refs.positions[key]) for key in refs.explicit):
            continue
        if any(map(contains, contradictions)):
            return False
        independent |= any(map(contains, literals))
    return independent


def directed(command, envelope, refs, decision):
    predicate = decision["predicate"]
    if not permitted(envelope["graph"]["capabilities"], predicate):
        return "Which relationship should I use? Nothing changed."
    if decision["action"] == "identify":
        aliases = decision["alternatives"]
        common = decision["common"]
        if common in aliases:
            raise ValueError("Fixed object cannot be an alternative")
        options = tuple({p.object_id: p for key in aliases for p in refs.groups[key]}.values())
        fixed = refs.groups[common]
        missing = decision["missing"]
        used = {*aliases, common}
        targets = set(aliases) if missing == "target" else {common}
    else:
        left, right = decision["source"], decision["target"]
        used = {left, right}
        targets = {right}
        if left == right:
            raise ValueError("Same endpoint")
        source, target = refs.groups[left], refs.groups[right]
        options, fixed, missing = (source, target, "source") if len(source) > 1 else (target, source, "target")
    # Never drop a third participant. A named object can also be the supplied role.
    if refs.search_alias and refs.search_alias not in used:
        return "Which search match did you mean? Nothing changed."
    omitted = set(refs.competing) - used
    if "setting" in decision:
        # An incidental name may narrow a question, never authorize a write.
        context = decision["setting"]
        if (decision["action"] != "resolve" or omitted != {context} or context not in refs.explicit
                or not used <= refs.positions.keys()
                or len(options) < 2 or len(fixed) != 1 or len(refs.fragments) != 1
                or not separate_setting(command.message, refs, context, decision)
                or {p.object_id for p in refs.groups[context]} & {p.object_id for p in (*options, *fixed)}):
            return "Which names belong in the relationship? Nothing changed."
        omitted = set()
    if decision["action"] == "named_role" and omitted != {decision["role_alias"]}:
        return "Which object names refer to the role? Nothing changed."
    for alias in omitted:
        if not any(any(name_matches(name, predicate.replace("_", " "))) for name in refs.explicit.get(alias, ())):
            return "Which names belong in the relationship? Nothing changed."
    if not supported_role_target(command.message, refs, predicate, targets):
        return "I couldn’t verify the direction of that relationship. Nothing changed."
    if len(fixed) == 1 and len(options) > 1:
        options = tuple(p for p in options if p.object_id != fixed[0].object_id)
        if len(options) < 2:
            return "Which two distinct objects do you mean?"
    if len(fixed) != 1 or {p.object_id for p in fixed} & {p.object_id for p in options}:
        return "Which two distinct objects do you mean?"
    if len(options) == 1:
        return DirectedFact(source[0], predicate, target[0])
    if not command.turn_id:
        return "I found several matching objects. Which one did you mean?"
    nodes = {node["id"]: node for node in envelope["graph"]["nodes"]}
    options = tuple(p.model_copy(update=dict(kind=nodes[p.object_id].get("kind", "object"),
        detail=nodes[p.object_id]["presentation"].get("detail", ""))) for p in options)
    return ask_identity(PendingIdentity(origin_turn=command.turn_id, question_turn=command.turn_id,
        missing=missing, fixed=fixed[0], predicate=predicate, alternatives=options,
        native_world_id=envelope["native_world_id"], binding_version=envelope["binding_version"],
        revision_id=envelope["graph"]["revision_id"]))


async def resolve(action, command, hits=None):
    graph = action.envelope["graph"]
    history = action.previous_user_messages
    refs = references(graph, command.message, context="\n".join(history), hits=hits)
    if isinstance(refs, str):
        return refs
    if not command.turn_id and any(len(g) > 1 for g in refs.groups.values()):
        return "I found several matching objects. Which one did you mean?"
    state = dict(request=command.message, objects=refs.labels)
    if command.dialogue:
        state["dialogue"] = list(command.dialogue)
    else:
        state["previous_user_messages"] = list(history)
    if hits is not None:
        state["search_matches"] = [refs.search_alias]
    decisions = {}
    if len(refs.groups) == 2:
        for label in graph["capabilities"]["allowed_predicates"]:
            if permitted(graph["capabilities"], label) and any(name_matches(label.replace("_", " "), command.message.casefold())):
                for source, target in (("a", "b"), ("b", "a")):
                    decisions[f"fact_{len(decisions)}"] = dict(action="connect", source=source, target=target, predicate=label)
    if decisions:
        options = {k: f"{refs.labels[v['source']]} → {v['predicate'].replace('_',' ')} → {refs.labels[v['target']]}"
                   for k, v in decisions.items()}
        options.update(interpret="The requested fact is not listed or needs context.", unknown="Role or direction is unspecified.")
        choice = await identity_decision(action, state, options,
            "Which entire directed relationship is specified? Keep role modifiers. Preserve unresolved names as groups.")
        if choice in decisions:
            return directed(command, action.envelope, refs, decisions[choice])
        if choice == "unknown":
            return action.declined
    actions = ["missing_relationship"]
    if hits is None:
        actions.append("search")
    if len(refs.groups) == 2:
        actions.append("connect")
    elif len(refs.groups) > 2:
        actions.append("identify")
        if len(refs.competing) > 2:
            state["competing_aliases"] = refs.competing
            # The labels alone lose repeated references across clauses. Preserve
            # their order without exposing offsets or deciding which name wins.
            state["mentions"] = [alias for _, alias in sorted(
                (span, alias) for alias in refs.competing for span in refs.positions[alias]
            )]
            if len(refs.explicit) == 2 and len(refs.fragments) == 1:
                state["possible_settings"] = list(refs.explicit)
                actions.append("resolve")
            if len(refs.explicit) > 2:
                actions.append("named_role")
        else:
            # Optional fragments and contextual references need not participate.
            actions.append("resolve")
    if len(actions) == 1:
        return "Which existing objects should I use? Nothing changed."
    decision = await interpret(action, dict(state, actions=actions))
    if decision["action"] == "missing_relationship":
        return action.declined
    if decision["action"] == "search":
        return Search(decision["query"])
    return directed(command, action.envelope, refs, decision)


@dataclass(frozen=True)
class Search:
    query: str
