"""Resolve authorized names, expose complete facts, and keep model-facing references local."""

from itertools import combinations
import re

from . import native_graph_explorer as explorer
from .pi_graph_connect import ConnectionOptions, name_matches, relation_labels

class LookupFailure(str):
    """Inspection stopped without an outstanding user question."""


UNRESOLVED = "I couldn't verify both objects. Which two existing objects should I connect?"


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


def inspect_candidates(command, identity, principal, previous, query):
    world = identity.managed_world_id
    prior = [m["content"] for m in command.dialogue if m["role"] == "user"]
    depth = command.pending_depth() if prior and command.pending_depth else 0
    pending = depth > 0
    history = prior[-depth:] if pending else prior[-1:]
    request = "\n".join([*history, command.message])
    evidence = {}
    if query:
        result = search(previous, world, principal, query)
        if result.outcome != "enough":
            return previous, UNRESOLVED, {}
        evidence = {n.node_id: n.label for n in result.nodes if n.node_id in result.matched_node_ids}
        if not evidence:
            return previous, UNRESOLVED, {}
    envelope = explorer.action_candidates(world, principal, "\n".join([request, *evidence.values()]))
    graph = envelope["graph"]
    if previous and (
        graph["revision_id"] != previous["graph"]["revision_id"]
        or any(envelope[k] != previous[k] for k in ("native_world_id", "binding_version"))
    ):
        return envelope, LookupFailure("The Graph changed during lookup. Nothing was saved."), {}
    options = candidates(graph, command.message, history, pending, evidence)
    if isinstance(options, str):
        return envelope, options, {}
    objects = dict(zip(options.aliases, options.names, strict=True))
    standalone = (
        not pending
        and len(options.ids) == 2
        and all(any(name_matches(label.casefold(), command.message.casefold())) for label in options.names)
    )
    state = dict(
        objects=objects, previous_user_messages=[] if standalone else history, request=command.message
    )
    if pending:
        state["pending_clarification"] = command.dialogue[-1]["content"]
    if query:
        state["search_matches"] = [
            alias for alias, key in zip(options.aliases, options.ids) if key in evidence
        ]
        summaries = {n.node_id: n.summary for n in result.nodes if getattr(n, "summary", None)}
        state["descriptions"] = {
            alias: summaries[key][:512] for alias, key in zip(options.aliases, options.ids)
            if key in evidence and key in summaries
        }
    return envelope, options, state


def candidates(graph, message, history=(), pending=False, evidence=None):
    if explorer.incomplete_identity_lookup(graph):
        return LookupFailure("The World lookup is incomplete. I couldn't verify both objects. Nothing changed.")
    names = {}
    display = {}
    for node in graph["nodes"]:
        for label in node["presentation"]["recorded_names"]:
            if label.strip():
                names.setdefault(label.casefold(), set()).add(node["id"])
                display[label.casefold()] = label

    def mentions(text, *, unresolved=False):
        occupied, matched = {}, {}
        for name in sorted(names, key=lambda n: (-len(n), n)):
            for match in name_matches(name, text):
                start, end = match.span()
                if any(left <= start and end <= right for left, right in occupied):
                    continue
                if any(start < right and end > left for left, right in occupied):
                    return "Which two objects do you mean? Their names overlap."
                alternatives = {
                    n
                    for n in names
                    if n == name
                    or n.startswith(name + " ")
                    or n.removeprefix("the ") == name.removeprefix("the ")
                }
                if len(set().union(*(names[n] for n in alternatives))) != 1:
                    if unresolved:
                        occupied[start, end] = None
                        continue
                    return distinguish(name, alternatives)
                entity = next(iter(names[name]))
                occupied[start, end] = entity
                matched.setdefault(entity, display[name])
        return matched, occupied

    def distinguish(name, alternatives):
        choices = ", ".join(sorted(display[n] for n in alternatives)[:6])
        return f"Which “{name}” do you mean? I found several matches. {choices}."

    text = message.casefold()
    current = mentions(text)
    if isinstance(current, str):
        return current
    matched, occupied = current
    if pending or len(matched) < 2:
        for earlier in reversed(history):
            offset = len(text) + 1
            earlier = earlier.casefold()
            text += "\n" + earlier
            original = mentions(earlier, unresolved=pending)
            if isinstance(original, str):
                if not pending:
                    return original
                continue
            for key, label in original[0].items():
                matched.setdefault(key, label)
            occupied.update({(l + offset, r + offset): key for (l, r), key in original[1].items()})
    if pending or len(matched) < 2:
        remaining = list(text)
        for start, end in occupied:
            remaining[start:end] = "|" * (end - start)
        for token in re.finditer(r"\w+", "".join(remaining)):
            word = token.group()
            alternatives = {n for n in names if word in n.split()}
            if len(set().union(*(names[n] for n in alternatives))) > 1:
                if len(matched) < 2:
                    return distinguish(word, alternatives)
                # A partial reference in the old request remains a name after resolution.
                if token.start() > len(message.casefold()):
                    occupied[token.span()] = None
    for key, label in (evidence or {}).items():
        # Search hits nominate candidates only. Recheck the uncapped owner index.
        if names.get(label.casefold()) == {key}:
            matched.setdefault(key, label)
    if len(matched) > 6 or len(text) > 4096:
        return UNRESOLVED
    ids = tuple(sorted(matched, key=lambda k: matched[k].casefold()))
    pairs = {}
    for left, right in combinations(ids, 2):
        remaining = list(text)
        for (start, end), entity in occupied.items():
            if entity in (None, left, right):
                remaining[start:end] = "|" * (end - start)
        labels = relation_labels("".join(remaining), graph["capabilities"])
        if len(labels) > 256:
            return "Which short relationship label should I use?"
        if labels:
            pairs[left, right] = labels
    return ConnectionOptions(tuple(matched[k] for k in ids), ids, pairs)


def identity_question(binding, decision):
    first, second, common = (decision[k] for k in ("first", "second", "common"))
    predicate = decision["predicate"]
    ids = dict(zip(binding.aliases, binding.ids, strict=True))
    if len({first, second, common}) != 3 or any(
        not binding.supports(ids[alias], ids[common], predicate)
        for alias in (first, second)
    ):
        raise ValueError("Invalid identity alternatives")
    names = dict(zip(binding.aliases, binding.names, strict=True))
    options = f"{names[first]} or {names[second]}"
    ends = (options, names[common]) if decision["missing"] == "source" else (names[common], options)
    return f"Which connection should I save in the Graph? {ends[0]} → {predicate} → {ends[1]}"


async def choose_fact(action):
    from generationengine.types import DecisionRequest, ChoiceDecisionQuestion
    from application_state.agent_conversation.jev_retrieval_contract import MODEL, PROVIDER

    binding = action.binding
    state = action.observation
    # Jev already chose Connect. Without a finite directed offer, a second
    # objective vote cannot settle a correction or conflicting participants.
    if "pending_clarification" in state or len(binding.ids) > 2 or len(binding.predicates) > 96:
        return await interpret_gap(action, allow_connect=True)
    facts = {}
    options = {
        "discuss": "No authorized change. Includes cancellation, uncertainty, quotations and hypotheticals.",
        "page": "Edit a document only.",
        "advice": "Explain how to make the change without executing it.",
        "none": "The GM must clarify which relationship to save.",
        "interpret": "Resolve an implicit reference, complex statement, conflicting participants or correction.",
    }
    if not action.searched:
        options["lookup"] = "An object or evidence is missing. Search the World."
    if len(binding.ids) == 2:
        for predicate in binding.predicates:
            for a, b in (("a", "b"), ("b", "a")):
                key = f"{a}_{predicate}"
                options[key] = (
                    f"{state['objects'][a]} → {predicate.replace('_', ' ')} → {state['objects'][b]}"
                )
                facts[key] = dict(action="connect", source=a, target=b, predicate=predicate)
    decision = DecisionRequest(
        provider=PROVIDER,
        model=MODEL,
        max_transport_retries=0,
        state=state,
        questions=(
            ChoiceDecisionQuestion(
                name="action",
                options=tuple(options),
                option_descriptions=options,
                question=(
                    "Which whole directed fact is the user requesting to save now? Preserve literal labels, "
                    "modifiers and trailing prepositions. For a sentence choose a minimal verb phrase or role "
                    "with _of. The label must stand alone without the target's article or name. Remove any trailing article. Exclude instructions. Use interpret for corrections and when a "
                    "supported fact is not listed. Use lookup only for missing evidence."
                ),
            ),
        ),
    )
    choice = (await action.decide(decision))["action"]
    if choice in facts:
        return facts[choice]
    if choice in {"page", "discuss", "advice"}:
        return dict(action="decline")
    if choice == "none":
        return dict(action="missing_relationship")
    return await interpret_gap(action, allow_connect=choice == "interpret")


async def interpret_gap(action, *, allow_connect):
    from .pi_connect_reasoning import interpret

    binding = action.binding
    state = action.observation
    actions = ["missing_relationship", "decline"]
    if len(binding.ids) >= 3 and binding.pairs:
        actions.append("identify")
    if allow_connect and binding.pairs:
        actions.append("connect")
    if not action.searched:
        actions.append("search")
    # Keep the user's answer last and separate from the question it resolves.
    context = {k: v for k, v in state.items() if k != "request"}
    return await interpret(action, dict(context, actions=actions, latest_user_request=state["request"]), binding.predicates)
