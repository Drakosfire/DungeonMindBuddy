"""Group references by identity and resolve a complete directed fact before offering a write."""

from dataclasses import dataclass

from application_state.agent_conversation.connect_objective import Participant, PendingIdentity
from . import native_graph_explorer as explorer
from .pi_graph_connect import ask_identity, identity_decision, name_matches, permitted, DirectedFact
from .pi_connect_reasoning import gm_messages, interpret, predicate_supported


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


def setting_aliases(graph, refs):
    """Only a known location may narrow a question about an ambiguous name."""
    if len(refs.explicit) != 2 or len(refs.fragments) != 1:
        return []
    locations = {node["id"] for node in graph["nodes"] if node.get("kind") == "location"}
    return [key for key in refs.explicit if len(refs.groups[key]) == 1
            and refs.groups[key][0].object_id in locations]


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
        counterpart = "alternatives" if missing == "target" else common
    else:
        left, right = decision["source"], decision["target"]
        used = {left, right}
        counterpart = right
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
                or context not in setting_aliases(envelope["graph"], refs)
                or {p.object_id for p in refs.groups[context]} & {p.object_id for p in (*options, *fixed)}):
            return "Which names belong in the relationship? Nothing changed."
        omitted = set()
    if decision["action"] == "named_role" and omitted != {decision["role_alias"]}:
        return "Which object names refer to the role? Nothing changed."
    for alias in omitted:
        if not any(any(name_matches(name, predicate.replace("_", " "))) for name in refs.explicit.get(alias, ())):
            return "Which names belong in the relationship? Nothing changed."
    if decision.get("counterpart") != counterpart:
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


# Alternate literal witnesses for a fact already selected by catalog ID.
# They cannot select a predicate, change direction or authorize a custom fact.
_CATALOG_WITNESSES = {"allied_with": ("ally", "allies")}


def grounded_pair(graph, refs, state, decision, *, catalog=False):
    """Check the selected GM wording and the identities it can support."""
    messages = gm_messages(state)
    key = decision.get("role_source", "request")
    if key not in messages:
        return False
    witness = {"request": messages[key]}
    predicate = decision["predicate"]
    if not predicate_supported(predicate, witness):
        forms = _CATALOG_WITNESSES.get(predicate, ()) if catalog else ()
        if not forms:
            return False
        # Remove all names in the selected GM turn, including earlier aliases.
        mentions = references(graph, messages[key])
        if not isinstance(mentions, References):
            return False
        text = list(messages[key].casefold())
        for spans in mentions.positions.values():
            for start, end in spans:
                text[start:end] = " " * (end - start)
        remaining = {"request": "".join(text)}
        if not any(predicate_supported(form, remaining) for form in forms):
            return False
    if key == "request":
        return True
    pair = {frozenset(p.object_id for p in refs.groups[decision[k]]) for k in ("source", "target")}
    # A correction can refer to earlier names. Never cross a different named group
    # to find a convenient match. Do not use assistant prose as a witness.
    seen = set()
    keys = list(messages)
    for prior in reversed(keys[:keys.index(key) + 1]):
        witness = references(graph, messages[prior])
        if not isinstance(witness, References):
            return False
        aliases = witness.competing if len(witness.competing) >= 2 else witness.groups
        seen.update(frozenset(p.object_id for p in witness.groups[k]) for k in aliases)
        if not seen <= pair:
            return False
        if seen == pair:
            return True
    return False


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
            if permitted(graph["capabilities"], label):
                for source, target in (("a", "b"), ("b", "a")):
                    decisions[f"fact_{len(decisions)}"] = dict(action="connect", source=source, target=target, predicate=label)
    if decisions:
        options = {k: f"{refs.labels[v['source']]} → {v['predicate'].replace('_',' ')} → {refs.labels[v['target']]}"
                   for k, v in decisions.items()}
        options.update(interpret="The requested fact is not listed or needs context.", unknown="Role or direction is unspecified.")
        choice, counterpart, role_source = await identity_decision(action, state, options,
            "Which entire directed relationship has the GM specified? Resolve references from dialogue. "
            "Honor corrections. Assistant suggestions alone cannot establish a fact. "
            "Keep modifiers and unresolved groups. Choose interpret for an unlisted relationship, "
            "never its nearest match. Choose unknown for missing direction or role.",
            counterparts=refs.labels)
        if choice in decisions:
            if not grounded_pair(graph, refs, state, dict(decisions[choice], role_source=role_source), catalog=True):
                return action.declined
            return directed(command, action.envelope, refs, dict(decisions[choice], counterpart=counterpart))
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
            if settings := setting_aliases(graph, refs):
                state["possible_settings"] = settings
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
    if decision["action"] in {"connect", "resolve"} and "setting" not in decision and not grounded_pair(
            graph, refs, state, decision):
        return action.declined
    return directed(command, action.envelope, refs, decision)


@dataclass(frozen=True)
class Search:
    query: str
