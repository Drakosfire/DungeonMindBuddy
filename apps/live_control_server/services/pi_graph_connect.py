"""Bind a finite Graph offer to the current user's words and the authorized projection."""
import asyncio
from collections.abc import Callable
from dataclasses import dataclass, replace
from itertools import combinations
import re
from time import perf_counter
from uuid import UUID

from application_state.agent_conversation.connect_objective import Continuation, Participant, PendingIdentity

from application_state.agent_conversation.jev_retrieval_contract import MODEL, PROVIDER, validated_choice_answers
from application_state.agent_conversation.surface_action_catalog import validate_opening_action_wire
from apps.live_control_server.models.native_graph_explorer import (
    NativeGraphExplorerConnectRequest, NativeGraphExplorerCreateRequest,
    NativeGraphExplorerCreateAndConnectRequest, NativeGraphExplorerOperationRequest,
)

from . import native_graph_explorer as explorer, pi_world_loop


@dataclass(frozen=True)
class GraphRequest:
    message: str


@dataclass(frozen=True)
class ConnectRequest(GraphRequest):
    dialogue: tuple[dict, ...] = ()
    turn_id: UUID | None = None
    pending: PendingIdentity | None = None
    answer_to: UUID | None = None
    continuation: Continuation | None = None
    tool = "graph_connect"
    kind = "connect"
    step = "connect:1"


@dataclass(frozen=True)
class AddRequest(GraphRequest):
    name: str
    object_kind: str | None
    shared_ending_kinds: tuple[str, ...] = ()
    tool = "graph_add"
    kind = "create_object"
    step = "add:1"


@dataclass(frozen=True)
class ConnectedRequest(GraphRequest):
    name: str
    object_kind: str
    existing: str
    new_object_end: str
    predicate: str
    kinship: bool = False
    link: tuple[str, str] | None = None
    tool = "graph_create_and_connect"
    kind = "create_and_connect"
    step = None  # This single native operation already owns the turn's root key.


def connected_offer(message):
    """Locate user-authored spans for one atomic offer. Only Jev can select it."""
    text = message.strip().removesuffix(".").strip()
    if text.lower().startswith("please "):
        text = text[7:]
    # Keep delimiters within quoted names opaque, including on replay of
    # older requests. Tokens are strictly local and never leave this function.
    if "\x00" in text:
        return None
    quoted = {}

    def protect(match):
        token = f"\x00{len(quoted)}\x00"
        quoted[token] = match[1].strip()
        return token

    text = re.sub(r'"([^"\r\n]{1,120})"', protect, text)
    if "?" in text or '"' in text:
        return None
    link = None
    instructions = re.split(r"\. also (?:link|connect) ", text, flags=re.I)
    if len(instructions) == 2:
        text, dependent = instructions
        effect = re.fullmatch(r"(him|her|them|it) to (.+?) as (.+)", dependent, re.I)
        if not effect:
            return None
        pronoun, target_name, relation = effect.groups()
        relation = re.sub(r"^(?:an? )", "", relation.lower())
        if relation.endswith(" there"):
            relation = relation[:-6] + " at"
        link = (target_name, "_".join(relation.split()))
    elif len(instructions) > 2:
        return None
    verb, _, rest = text.partition(" ")
    if verb.lower() not in {"add", "create"}:
        return None
    spans = re.split(r" and (?:connect|link) ", rest, maxsplit=1, flags=re.I)
    if len(spans) != 2:
        return None
    body, target = spans
    if body.lower().startswith("a "):
        body = body[2:]
    first, _, tail = body.partition(" ")
    kind = first.lower()
    if kind in ("person", "npc", "location"):
        body = tail
        if body.lower().startswith(("named ", "called ")):
            body = body.split(" ", 1)[1]
    else:
        kind = ""
    if kind == "npc":
        kind = "person"
    kinship = body.endswith(",")
    direction = "source"
    if kinship:
        name, _, family = body[:-1].partition(", ")
        relative = re.fullmatch(r"(.+?)['’]s (?:younger |older )?(brother|sister|sibling)", family, re.I)
        if (not relative or kind == "location"
                or not re.fullmatch(r"(him|her|them) to (him|her|them)", target, re.I)):
            return None
        existing, kind, label = relative[1], "person", "sibling_of"
    else:
        if not kind:
            return None
        name = body
        parts = re.split(" as ", target, flags=re.I)
        if len(parts) > 2:
            return None
        label = "_".join(parts[1].lower().split()) if len(parts) == 2 else ""
        ref = parts[0]
        if ref.lower().startswith("from ") and ref.lower().endswith(" to it"):
            direction, existing = "target", ref[5:-6]
        elif ref.lower().startswith(("it to ", "him to ", "her to ", "them to ")):
            existing = ref.split(" ", 2)[2]
        else:
            return None

    def exact(span):
        if span in quoted:
            return quoted[span]
        if re.fullmatch(r"[\w][\w '-]{0,119}", span) and not set(span.lower().split()) & {
            "and", "or", "then", "but", "except", "instead", "unless", "if", "not", "never", "without"
        }:
            return span.strip()
        return ""

    if link:
        new_ref = "it" if direction == "target" else target.split(" ", 1)[0].lower()
        # Keep ambiguous instructions in the clarification path before the first commit.
        unambiguous = pronoun.lower() == new_ref and (not kinship or target.split()[-1].lower() != new_ref)
        link = (exact(link[0]) if unambiguous else "", link[1])
    return ConnectedRequest(message, exact(name), kind, exact(existing), direction, label, kinship, link)


def standalone(message):
    """Offer one exact name. Never extract a partial Add from a compound instruction."""
    text = message.strip().removesuffix(".").strip()
    if text.casefold().startswith("please "):
        text = text[7:]
    text = re.sub(r",? please$", "", text, flags=re.I)
    verb, _, rest = text.partition(" ")
    if verb.casefold() not in {"create", "add"}:
        return None
    suffix = " without any connections"
    explicit = rest.casefold().endswith(suffix)
    if explicit:
        rest = rest[:-len(suffix)]
    prefix = re.fullmatch(
        r"(?:(?:an?|the) )?(?:new )?(person|npc|location|node|graph object)"
        r"(?: (?:called |named )?(.+))?", rest, re.I)
    if prefix:
        rest = prefix[2] or ""
    elif not explicit or rest.casefold().split(" ", 1)[0] in {"a", "an", "the", "new", "place", "character", "object"}:
        return None
    if (not re.fullmatch(r"[^\W\d_][\w'-]*(?: [\w'-]+){0,7}", rest)
            or len(rest.encode()) > explorer.MAX_NAME_BYTES
            or set(rest.casefold().split()) & {
                "and", "then", "or", "but", "with", "connect", "link", "to", "without",
                "if", "instead", "never", "not", "unless", "only", "example", "don't",
                "page", "document", "plan", "in", "on", "as", "for", "named", "called", "please",
            }):
        return None
    kind = prefix[1].casefold() if prefix else None
    return AddRequest(message, rest, {"person": "person", "npc": "person", "location": "location"}.get(kind))


def discover(request):
    """Only explicit, self-contained saves enter the effectful decision."""
    if (request.surface.surface_id not in {"plan", "build", "index"} or request.reviewed_step
            or request.clarification_choice or request.native_statement_selection or request.plan_requested_operation):
        return None
    message = request.message.strip().rstrip(".").strip()
    if len(message) <= 512 and "\n" not in message and "\r" not in message:
        atomic = connected_offer(request.message)
        if atomic:
            return atomic
        add = standalone(request.message)
        if add:
            return add
    return None


@dataclass(frozen=True)
class ConnectionOptions:
    names: tuple[str, ...]
    ids: tuple[str, ...]
    pairs: dict[tuple[str, str], tuple[str, ...]]

    @property
    def aliases(self):
        return tuple(chr(ord("a") + i) for i in range(len(self.ids)))

    @property
    def predicates(self):
        return tuple(sorted({p for labels in self.pairs.values() for p in labels}))


@dataclass(frozen=True)
class IdentityQuestion:
    question: str
    span: tuple[int, int]
    candidates: set[str]


def name_matches(name, text):
    boundary = r"[\w‐‑‒–—﹘﹣－-]"
    return re.finditer(f"(?<!{boundary})" + re.escape(name) + f"(?!{boundary})", text)


def bind(message, graph):
    result = binding_or_question(message, graph)
    return result.question if isinstance(result, IdentityQuestion) else result


def literal_label(label, message):
    literal = "_".join(message.casefold().split())
    return bool(re.search(r"(?<![a-z0-9-])" + re.escape(label) + r"(?![a-z0-9-])", literal))


def binding_or_question(message, graph, *, identities_only=False):
    """Resolve identities without inferring their roles from mention order."""
    if explorer.incomplete_identity_lookup(graph):
        return "The World lookup is incomplete. I couldn't verify both objects. Nothing changed."
    text = message.casefold()
    names = {}
    display = {}
    for node in graph["nodes"]:
        for name in node["presentation"]["recorded_names"]:
            if name.strip():
                names.setdefault(name.casefold(), set()).add(node["id"])
                display[name.casefold()] = name
    mentions = {}
    remaining = list(text)
    occupied = {}
    for name in sorted(names, key=lambda n: (-len(n), n)):
        spans = []
        for match in name_matches(name, text):
            start, end = match.span()
            if any(left <= start and end <= right for left, right in occupied):
                continue
            if any(start < right and end > left for left, right in occupied):
                return "Which two objects do you mean? Their names overlap."
            spans.append((start, end))
        if not spans:
            continue
        candidates = names[name].copy()
        for alias, ids in names.items():
            if alias.startswith(name + " ") or alias == "the " + name or name == "the " + alias:
                candidates.update(ids)
        if len(candidates) != 1:
            return IdentityQuestion(f"Which “{name}” do you mean? I found several objects with that name.",
                                    spans[0], candidates)
        entity = next(iter(candidates))
        mentions.setdefault(entity, name)
        for start, end in spans:
            occupied[start, end] = entity
            remaining[start:end] = "|" * len(name)
    if identities_only:
        return mentions, occupied
    if not 2 <= len(mentions) <= 6:
        for match in re.finditer(r"\w+", "".join(remaining)):
            word = match.group()
            matches = {i for n, ids in names.items() if word in n.split() for i in ids}
            if len(matches) > 1:
                return IdentityQuestion(f"Which “{word}” do you mean? I found several objects. Please use the full name.",
                                        match.span(), matches)
        return "Which two existing objects should I connect? Please give both full names."
    # A recorded name can also describe a role. Mask only the endpoints of
    # each candidate pair, keeping the other terms available as predicates.
    ids = tuple(sorted(mentions, key=mentions.get))
    pairs = {}
    for left, right in combinations(ids, 2):
        remaining = list(text)
        for (start, end), entity in occupied.items():
            if entity in (left, right):
                remaining[start:end] = "|" * (end - start)
        labels = relation_labels("".join(remaining), graph["capabilities"])
        if labels:
            pairs[left, right] = labels
    if not pairs:
        return "Which relationship should I save between those objects?"
    return ConnectionOptions(tuple(display[mentions[i]] for i in ids), ids, pairs)


def relation_labels(text, caps):
    predicates = set(caps["allowed_predicates"])
    for run in re.findall(r"[a-z][a-z0-9_-]*(?:[ \t]+[a-z][a-z0-9_-]*)*", text):
        words = run.split()
        for i, word in enumerate(words):
            predicates.add(word + "_of")
            for j in range(i + 1, len(words) + 1):
                phrase = "_".join(words[i:j])
                if len(phrase) > 64:
                    break
                predicates.add(phrase)
    return tuple(sorted(p for p in predicates if permitted(caps, p)))


def permitted(caps, predicate):
    return (caps["connect"] and len(predicate) <= 64
            and bool(re.fullmatch(r"[a-z][a-z0-9]*(?:[_-][a-z0-9]+)*", predicate))
            and not set(predicate.split("_")) & {"and", "or", "then", "but", "if", "never", "unless", "not"}
            and (predicate in caps["allowed_predicates"] or caps["allows_custom_predicates"]))


@dataclass
class GraphAction:
    envelope: dict
    binding: ConnectionOptions | NativeGraphExplorerConnectRequest | AddRequest | ConnectedRequest | None
    identity: NativeGraphExplorerOperationRequest
    principal: object
    renew: Callable[[], None]
    trace: object
    calls: list
    transport: object = None
    observe: Callable | None = None
    previous_user_messages: tuple[str, ...] = ()
    question_turn: UUID | None = None

    def arguments(self, choice):
        if choice == self.name:
            return {k: v[0] for k, v in self.offer["choices"].items()}

    async def selection(self, message, answers):
        return self.arguments(answers["action"])

    async def choose(self, question):
        answers = await self.decide(self.decision(question))
        arguments = await self.selection(question, answers)
        if self.observe:
            decline = "discuss" if answers["action"] in {"discuss", "page", "advice"} else "clarify"
            record_action(self.observe, self.identity, "selected" if arguments else decline, tool=self.name)
        return arguments

    async def decide(self, request):
        from .plan_jev_dispatch import decision_client
        admitted = None
        prior_calls = len(self.calls)

        async def authorize(prepared):
            nonlocal admitted
            if admitted is not None:
                return False
            validate_opening_action_wire(request, prepared.body)
            self.renew()
            admitted = prepared
            return True

        async def record(event):
            if admitted is None or event.request != admitted:
                return False
            if event.outcome == "sending":
                self.calls.append(dict(provider=PROVIDER, requested_model=MODEL, status="error",
                    runtime_api_request_id=f"generationengine:{admitted.attempt_id}", usage=dict(status="unavailable")))
            return True

        client = decision_client(authorize=authorize, record=record, transport=self.transport, trace=self.trace)
        start = perf_counter()
        try:
            result = await client.decide(request)
            duration_ms = (perf_counter() - start) * 1000
            observation = result.observation
            self.calls[-1].update(status="ok", duration_ms=duration_ms, response_model=observation.response_model,
                usage=dict(status="reported" if observation.input_tokens is not None else "unavailable",
                           input_tokens=observation.input_tokens, output_tokens=observation.output_tokens))
            answers = validated_choice_answers(result, {q.name for q in request.questions})
            if any(answers[q.name] not in q.options for q in request.questions):
                raise ValueError("Unoffered Graph decision")
            evidence = {}
            if self.question_turn:
                selected = answers["action"]
                probabilities = result.answers["action"].probabilities
                if selected != "new" and (not probabilities or not 0.5 < probabilities.get(selected, 0) <= 1):
                    answers["action"] = "unresolved"
                evidence["connect_choice"] = dict(
                    question_turn=self.question_turn, selected=selected, effective=answers["action"],
                    offered=list(request.questions[0].options))
            if self.observe:
                self.observe(dict(kind="provider_call", **evidence, provider_attempt_id=admitted.attempt_id,
                                  provider=PROVIDER, model=observation.response_model or MODEL,
                                  outcome="response_received", input_tokens=observation.input_tokens,
                                  output_tokens=observation.output_tokens, duration_ms=duration_ms))
            return answers
        finally:
            if len(self.calls) > prior_calls:
                self.calls[-1].setdefault("duration_ms", (perf_counter() - start) * 1000)
                if self.trace:
                    self.trace.capture_accounting(model_calls=self.calls)
            await client.aclose()

    def invoke(self, arguments):
        choices = self.offer["choices"]
        if arguments.keys() != choices.keys() or any(v not in choices[k] for k, v in arguments.items()):
            raise ValueError("Unbound Graph argument")
        request = self.request(arguments, **self.identity.model_dump(),
            native_world_id=self.envelope["native_world_id"], binding_version=self.envelope["binding_version"],
            expected_revision_id=self.envelope["graph"]["revision_id"])
        self.renew()
        record_action(self.observe, self.identity, "invoked", tool=self.name)
        prepared = explorer.prepare(request, self.principal)
        status, reply = finish(prepared, self.identity, self.principal, self.renew, self.observe, self.name)
        record_action(self.observe, self.identity, status, reply, tool=self.name)
        return status, reply


class GraphConnect(GraphAction):
    name = "graph_connect"
    description = "Save one directed relationship between two existing objects."
    declined = "Which relationship should I save, and in which direction? Nothing changed."

    @property
    def offer(self):
        return dict(name=self.name, description=self.description,
                    choices=dict(source=list(self.binding.aliases), target=list(self.binding.aliases),
                                 predicate=list(self.binding.predicates)))

    def question(self, message, options, instructions):
        from generationengine.types import DecisionRequest, ChoiceDecisionQuestion
        state = dict(objects=dict(zip(self.binding.aliases, self.binding.names, strict=True)),
                     previous_user_messages=list(self.previous_user_messages), request=message)
        return DecisionRequest(provider=PROVIDER, model=MODEL, max_transport_retries=0, state=state,
            questions=(ChoiceDecisionQuestion(name="action", options=tuple(options),
                option_descriptions=options, question=instructions),))

    def endpoint_choices(self):
        aliases = dict(zip(self.binding.ids, self.binding.aliases, strict=True))
        return {aliases[left] + aliases[right]: (left, right)
                for left, right in self.binding.pairs}

    def decision(self, message):
        from generationengine.types import ChoiceDecisionQuestion
        actions = dict(
            connect="The current request authorizes recording a relationship in the World Graph.",
            discuss="Discussion, quoted instructions, explanation, hypothetical, declined or uncertain.",
            page="Writing or editing a document, even when the text describes a relationship.",
            advice="Show or explain how to make a change. The user wants guidance without performing it.",
        )
        opening = self.question(message, actions, "What work is authorized now?")
        names = dict(zip(self.binding.ids, self.binding.names, strict=True))
        options = {"missing": "At least one requested object is missing, ambiguous, or only a role is named."}
        for key, (left, right) in self.endpoint_choices().items():
            both = f"{names[left]} and {names[right]}"
            options[key] = f"The two requested objects are {both}."
        pair = ChoiceDecisionQuestion(name="endpoints", options=tuple(options), option_descriptions=options,
            question="Which two existing objects are being connected? Exclude the relationship label, even if it matches an object name. Choose missing when either endpoint is absent.")
        wording = ChoiceDecisionQuestion(name="wording", options=("literal", "describe"),
            option_descriptions={
                "literal": "The user supplies a label, role or verb phrase of any length, without stating a full fact.",
                "describe": "A sentence supplies a fact to translate, even within an instruction to link the objects.",
            }, question="Does the request include a statement of fact to translate or just a label?")
        questions = (*opening.questions, pair, wording)
        return opening.model_copy(update={"questions": questions})

    async def selection(self, message, answers):
        if answers["action"] != "connect":
            return None
        pair = answers["endpoints"]
        if pair == "missing":
            self.declined = "Which two existing objects should I connect? I couldn't match both names. Nothing changed."
            return None
        endpoints = self.endpoint_choices()[pair]
        names = dict(zip(self.binding.aliases, self.binding.names, strict=True))
        facts = {}
        options = {"none": "None of these precisely expresses the authorized fact."}
        a, b = pair
        labels = self.binding.pairs[endpoints]
        directions = ((a, b), (b, a))
        literal = answers["wording"] == "literal"
        for label in labels:
            if literal and not literal_label(label, message):
                continue
            for subject, target in directions:
                key = f"{subject}{len(facts) // len(directions)}" if literal else f"{subject}_{label}"
                options[key] = f"{names[subject]} → {label.replace('_', ' ')} → {names[target]}"
                facts[key] = dict(source=subject, target=target, predicate=label)
        if not facts or len(facts) > len(directions) * 96:
            return None
        decision = self.question(message, options,
            "Which single directed relationship should be recorded? " + (
                "Choose the standalone role title or verb phrase. Omit any preposition introducing the label. "
                "Preserve all modifiers and any trailing preposition that belongs to the relationship. "
                "Keep the direction requested by the user."
                if literal else
                "Exclude instructions, articles and object names from the label. Use a minimal verb phrase or a role with _of."),
        )
        return facts.get((await self.decide(decision))["action"])

    def request(self, arguments, **common):
        ids = dict(zip(self.binding.aliases, self.binding.ids, strict=True))
        source, target = ids[arguments["source"]], ids[arguments["target"]]
        pairs = self.binding.pairs
        if arguments["predicate"] not in pairs.get((source, target), pairs.get((target, source), ())):
            raise ValueError("Unbound directed relationship")
        return NativeGraphExplorerConnectRequest(**common, kind="connect",
            source_id=source, target_id=target, predicate=arguments["predicate"])


@dataclass(frozen=True)
class Clarification:
    text: str
    pending: PendingIdentity | None


def ask_identity(pending):
    options = " or ".join(person.name for person in pending.alternatives)
    left, right = ("…", pending.fixed.name) if pending.missing == "source" else (pending.fixed.name, "…")
    return Clarification(f"Did you mean {options}?\n\n{left} → {pending.predicate.replace('_', ' ')} → {right}",
                         pending)


async def identity_decision(action, state, options, instruction):
    from generationengine.types import DecisionRequest, ChoiceDecisionQuestion
    request = DecisionRequest(provider=PROVIDER, model=MODEL, max_transport_retries=0, state=state,
        questions=(ChoiceDecisionQuestion(name="action", options=tuple(options),
            option_descriptions=options, question=instruction),))
    return (await action.decide(request))["action"]


async def begin_identity(command, action, ambiguity):
    """Settle one directed fact with a hole. There is no executable tool at this point."""
    graph = action.envelope["graph"]
    names = {node["id"]: node["presentation"]["recorded_names"] for node in graph["nodes"]}
    word = command.message.casefold()[slice(*ambiguity.span)]
    # Preserve longer, independently named endpoints that share the ambiguous word.
    others = [dict(id=node["id"], presentation=dict(recorded_names=[
        name for name in node["presentation"]["recorded_names"] if name.casefold() != word
    ])) for node in graph["nodes"]]
    identities = binding_or_question(command.message, dict(graph, nodes=others), identities_only=True)
    if not isinstance(identities, tuple) or len(identities[0]) != 1:
        return ambiguity.question
    mentions, occupied = identities
    fixed_id, = mentions
    candidates = ambiguity.candidates - {fixed_id}
    if len(candidates) < 2:
        return ambiguity.question
    # A name shared by multiple people occupies a single semantic position.
    # Never offer a real participant as a stand-in for the unresolved name.
    remaining = name_matches(word, command.message.casefold())
    text = list(command.message.casefold())
    for match in remaining:
        text[match.start():match.end()] = "|" * len(word)
    for start, end in occupied:
        text[start:end] = "|" * (end - start)
    fixed = Participant(object_id=fixed_id, name=next(n for n in names[fixed_id] if n.casefold() == mentions[fixed_id]))
    alternatives = tuple(Participant(object_id=i, name=max(names[i], key=len)) for i in sorted(candidates))
    if len({item.name.casefold() for item in alternatives}) != len(alternatives):
        return ambiguity.question
    choices = {}
    facts = {}
    for label in relation_labels("".join(text), graph["capabilities"]):
        for missing, left, right in (("source", word, fixed.name), ("target", fixed.name, word)):
            key = f"fact_{len(facts)}"
            choices[key] = f"{left} → {label.replace('_', ' ')} → {right}"
            facts[key] = missing, label
    if not 0 < len(facts) <= 192:
        return ambiguity.question
    choices["unknown"] = "The direction or relationship is unspecified."
    key = await identity_decision(action, dict(request=command.message), choices,
        "Which directed fact does the user specify? Leave the ambiguous name unresolved. "
        "For a possessive role, use the role holder as source and the role with _of as predicate. "
        "For a supplied label, preserve its wording.")
    if key == "unknown":
        return "Which relationship and direction should I use?"
    missing, predicate = facts[key]
    return ask_identity(PendingIdentity(origin_turn=command.turn_id, question_turn=command.turn_id,
        missing=missing, fixed=fixed, predicate=predicate, alternatives=alternatives,
        native_world_id=action.envelope["native_world_id"], binding_version=action.envelope["binding_version"],
        revision_id=graph["revision_id"]))


async def classify_continuation(action, pending, turn_id, message):
    choices = {"unresolved": "Still deciding, unclear answer or only the fixed object was named.",
               "cancel": "The user cancels the outstanding request.",
               "new": ("A different task, a fact dropping the fixed object, or discussion. "
                       "Includes connecting two alternatives to each other instead of choosing one.")}
    selections = {}
    for number, item in enumerate(pending.alternatives):
        source, target = (item.name, pending.fixed.name) if pending.missing == "source" else (pending.fixed.name, item.name)
        for change, label in (("select", f"Choose {item.name}"),
                              ("reverse", f"Explicit reversal to {target} → {pending.predicate.replace('_', ' ')} → {source}"),
                              ("role", f"Choose {item.name} with a different relationship, same direction")):
            key = f"{change}_{number}"
            choices[key] = label
            selections[key] = item, change
    key = await identity_decision(action, dict(request=message, fixed_object=pending.fixed.name,
        missing=pending.missing, relationship=pending.predicate), choices,
        "How does the user reply to the pending relationship? A selection keeps the fixed object. "
        "Contrasting names resolves identity. Reverse or change a role only when explicitly requested. "
        "An instruction giving the opposite directed fact is a reversal. Choose new for a different pair or topic.")
    if key == "new":
        return None
    item, change = selections.get(key, (None, key))
    return Continuation(question_turn=pending.question_turn, turn_id=turn_id,
                        change=change, participant=item.object_id if item else None)


async def answer_identity(command, action):
    pending = command.pending
    decision = command.continuation
    decision.validate_for(pending, command.turn_id)
    change = decision.change
    if change == "unresolved":
        return ask_identity(pending.model_copy(update={"question_turn": command.turn_id}))
    item = next(p for p in pending.alternatives if p.object_id == decision.participant)
    graph = action.envelope["graph"]
    names = {node["id"]: node["presentation"]["recorded_names"] for node in graph["nodes"]}
    if (explorer.incomplete_identity_lookup(graph)
            or action.envelope["native_world_id"] != pending.native_world_id
            or action.envelope["binding_version"] != pending.binding_version
            or any(person.name not in names.get(person.object_id, ()) for person in (item, pending.fixed))
            or not permitted(graph["capabilities"], pending.predicate)):
        return "The Graph changed and I couldn't verify the original choices. Nothing changed."
    source, predicate, target = pending.resolve(question_turn=command.answer_to, object_id=item.object_id)
    if change == "reverse":
        source, target = target, source
    if change == "role":
        text = list(command.message.casefold())
        for participant in (*pending.alternatives, pending.fixed):
            for match in name_matches(participant.name.casefold(), command.message.casefold()):
                text[match.start():match.end()] = "|" * len(participant.name)
        remaining = "".join(text)
        labels = {label: label.replace("_", " ") for label in relation_labels(remaining, graph["capabilities"])
                  if literal_label(label, remaining)}
        if not labels:
            return "Which relationship should I use? Nothing changed."
        predicate = await identity_decision(action, dict(request=command.message), labels,
            "Which new role did the user explicitly supply? Exclude introductory prepositions and correction markers.")
    return ConnectionOptions((names[source][0], names[target][0]), (source, target), {(source, target): (predicate,)})


class ResolvedConnect(GraphConnect):
    @property
    def offer(self):
        return dict(name=self.name, description=self.description,
                    choices=dict(source=["a"], target=["b"], predicate=list(self.binding.predicates)))

    async def choose(self, question):
        record_action(self.observe, self.identity, "selected", tool=self.name)
        return self.arguments(self.name)


def bind_add(command, graph):

    caps = graph["capabilities"]
    if not caps["create"] or (command.object_kind and command.object_kind not in caps["object_kinds"]):
        return "This World does not support that kind of Graph object."
    if explorer.incomplete_identity_lookup(graph):
        return "The World lookup is incomplete. I couldn't check for an existing object."
    # A shared family name can help distinguish a character from a place.
    # Only carry kinds, never unrelated names or identities, into the decision.
    wanted = command.name.casefold()
    ending = " " + wanted.split()[-1]
    kinds = set()
    for node in graph["nodes"]:
        for alias in node["presentation"]["recorded_names"]:
            name = alias.strip().casefold()
            if name == wanted:
                return f"An object named “{command.name}” already exists. Nothing changed."
            if not command.object_kind and " " in wanted and name.endswith(ending):
                kinds.add(node["kind"])
    return command if command.object_kind else replace(command, shared_ending_kinds=tuple(sorted(kinds)))


class GraphAdd(GraphAction):
    name = "graph_add"
    declined = "Should I add a person or a location to Graph? Nothing changed."

    @property
    def offer(self):
        kinds = self.envelope["graph"]["capabilities"]["object_kinds"]
        return dict(name=self.name, description="Create one standalone Graph object.",
                    choices=dict(name=["requested"], kind=[self.binding.object_kind] if self.binding.object_kind else kinds))

    def decision(self, message):
        from generationengine.types import DecisionRequest, ChoiceDecisionQuestion
        descriptions = {
            "person": "Create one character. A given name followed by a surname is a person, even if the surname is also a geographic word.",
            "location": "Create one named place or landmark when the name or request indicates a place.",
        }
        options = {f"add_{kind}": descriptions[kind] for kind in self.offer["choices"]["kind"]}
        state = {"request": message, "name": self.binding.name}
        if self.binding.shared_ending_kinds:
            state["existing_kinds_sharing_last_word"] = list(self.binding.shared_ending_kinds)
        options.update(clarify="Unclear type, name, or multiple actions. Ask first.",
                       discuss="No direct instruction to save, quoted, hypothetical, negated or unrelated.")
        return DecisionRequest(provider=PROVIDER, model=MODEL, max_transport_retries=0,
            state=state,
            questions=(ChoiceDecisionQuestion(name="action", options=tuple(options), option_descriptions=options,
                question="Which single object does the user ask to add now? A last word shared with another character can be a family name. Never infer a connection."),))

    def arguments(self, choice):
        if choice.startswith("add_"):
            return dict(name="requested", kind=choice.removeprefix("add_"))

    def request(self, arguments, **common):
        return NativeGraphExplorerCreateRequest(**common, kind="create_object",
            object_kind=arguments["kind"], name=self.binding.name)


def bind_connected(command, graph):
    if not command.name or not command.existing or len(command.name.encode()) > explorer.MAX_NAME_BYTES:
        return "What should I name the new object, and which existing object should I connect?"
    if not permitted(graph["capabilities"], command.predicate):
        return "Which relationship should I use? Nothing changed."
    checked = bind_add(command, graph)
    if isinstance(checked, str):
        return checked
    wanted = command.existing.casefold()
    matches = [node for node in graph["nodes"] if any(
        alias.casefold() == wanted or alias.casefold().startswith(wanted + " ")
        for alias in node["presentation"]["recorded_names"])]
    if len(matches) != 1 or (command.kinship and matches[0]["kind"] != "person") or (
        not command.kinship and wanted not in {alias.casefold() for alias in matches[0]["presentation"]["recorded_names"]}
    ):
        return f"Which existing object do you mean by “{command.existing}”? Please give its full name."
    if command.link:
        reference, label = command.link
        if (not reference or not permitted(graph["capabilities"], label)
                or set(label.split("_")) & {"without", "instead", "unless", "maybe", "later", "example"}):
            return "Which additional object and relationship should I use? Nothing changed."
        wanted = reference.casefold().removeprefix("the ")
        targets = {}
        for node in graph["nodes"]:
            names = {value.casefold().removeprefix("the ") for value in node["presentation"]["recorded_names"]}
            if wanted in names or any(name.startswith(wanted + " ") for name in names):
                targets[node["id"]] = wanted in names
        if len(targets) != 1 or not all(targets.values()):
            return f"Which additional object do you mean by “{reference}”? Nothing changed."
        target = next(iter(targets))
        if target == matches[0]["id"] and command.new_object_end == "source" and label == command.predicate:
            return "Both connections look identical. Which other relationship should I use?"
        command = replace(command, link=(target, label))
    return replace(command, existing=matches[0]["id"])


class GraphCreateConnected(GraphAction):
    name = ConnectedRequest.tool
    description = "Create a new object and connect it to one existing object in one Graph commit."
    declined = "Which new object and relationship should I save together? Nothing changed."

    @property
    def offer(self):
        return dict(name=self.name, description=self.description,
                    choices=dict(name=["requested"], kind=[self.binding.object_kind], existing=["existing"],
                                 new_object_end=[self.binding.new_object_end], predicate=["relationship"]))

    def decision(self, message):
        from generationengine.types import DecisionRequest, ChoiceDecisionQuestion
        options = {self.name: self.description,
                   "clarify": "Ambiguous name, meaning, direction or additional instruction.",
                   "discuss": "Hypothetical, quoted, negated or no instruction to save now."}
        state = dict(request=message, new_name=self.binding.name, new_kind=self.binding.object_kind,
                     relationship=self.binding.predicate.replace("_", " "), new_object_end=self.binding.new_object_end)
        question = "Does the user ask to create this object and save this relationship together now?"
        if self.binding.link:
            state["additional_relationship_from_new_object"] = self.binding.link[1].replace("_", " ")
            options[self.name] += " Then link that same new object to the second named target."
            options["clarify"] = "Either relationship or its intended direction is unclear."
            question = "Does the user explicitly ask for the creation and both of these connections now?"
        return DecisionRequest(provider=PROVIDER, model=MODEL, max_transport_retries=0, state=state,
            questions=(ChoiceDecisionQuestion(name="action", options=tuple(options), option_descriptions=options,
                question=question),))

    @property
    def next_offer(self):
        return dependent_offer() if self.binding.link else None

    @staticmethod
    def incomplete(reply):
        return f"{reply} I couldn't verify the additional connection."

    def following(self, reply):
        return following(self.identity, self.principal, reply, self.renew, self.trace, self.calls,
                         self.transport, self.observe)

    def request(self, arguments, **common):
        model = NativeGraphExplorerCreateAndConnectRequest
        if self.binding.link:
            model = explorer.ChainedCreation
            target, label = self.binding.link
            common.update(next_operation_id=dependent_id(self.identity), next_target_id=target, next_predicate=label)
        return model(**common, kind=self.binding.kind,
            object_kind=self.binding.object_kind, name=self.binding.name, existing_id=self.binding.existing,
            new_object_end=self.binding.new_object_end, predicate=self.binding.predicate)


def dependent_id(identity):
    from uuid import UUID, uuid5
    return str(uuid5(UUID(identity.operation_id), "connect:2"))


def dependent_offer():
    return dict(name=GraphConnect.name, description="Connect the just-created object to the additional target.",
                choices=dict(source=["created"], target=["additional"], predicate=["additional_relationship"]))


def partial(first, explanation):
    return replace(first, text=f"{first.text} {explanation}")


@dataclass(kw_only=True)
class DependentConnection(GraphAction):
    """Use the pair already chosen by Jev. No new model call or name lookup."""
    name = GraphConnect.name
    first: object

    @property
    def offer(self):
        return dependent_offer()

    async def choose(self, question):
        record_action(self.observe, self.identity, "selected", tool=self.name)
        return self.arguments(self.name)

    def request(self, arguments, **common):
        return self.binding

    def invoke(self, arguments):
        try:
            status, reply = super().invoke(arguments)
        except explorer.NativeGraphExplorerError as exc:
            if exc.status >= 500 or exc.status in (408, 429):
                from .conversation_graph_write import GraphWriteUnverified
                record_action(self.observe, self.identity, "unknown", tool=self.name)
                raise GraphWriteUnverified("The additional connection needs verification.") from exc
            status, reply = "rejected", None
            record_action(self.observe, self.identity, status, tool=self.name)
        return status, self.combine(status, reply)

    def combine(self, status, reply):
        from .conversation_graph_write import CommittedGraphWrite, GraphWriteUnverified
        first = self.first
        if status != "committed":
            return partial(first, "The additional connection already exists." if status == "already_exists"
                           else "I couldn't save the additional connection. Check the current Graph.")
        if not isinstance(reply, CommittedGraphWrite):
            return partial(first, "The additional connection was committed but isn't visible in Graph.")
        if reply.receipt.node_id != first.receipt.node_id:
            raise GraphWriteUnverified("The additional connection did not match the original person.")
        receipt = type(first.receipt)(**first.receipt.model_dump(),
                                      additional_assertion_id=reply.receipt.assertion_id)
        return CommittedGraphWrite(f"{first.text} {reply.text}", receipt)


def following(identity, principal, reply, renew, trace, calls, transport, observe):
    from .conversation_graph_write import CommittedGraphWrite, GraphWriteUnverified
    if not isinstance(reply, CommittedGraphWrite):
        return None
    try:
        request = explorer.connection_from_receipt(identity, principal, created=reply.receipt.node_id,
                                                   assertion=reply.receipt.assertion_id)
    except (ValueError, explorer.NativeGraphExplorerError) as exc:
        raise GraphWriteUnverified("I couldn't verify the saved instruction for the additional connection.") from exc
    if request.operation_id != dependent_id(identity):
        raise GraphWriteUnverified("The dependent operation changed.")
    action = DependentConnection(
        dict(native_world_id=request.native_world_id, binding_version=request.binding_version,
             graph=dict(revision_id=request.expected_revision_id)),
        request,
        identity.model_copy(update=dict(operation_id=request.operation_id)),
        principal, renew, trace, calls, transport, observe, first=reply)
    return action


def record_action(observe, identity, stage, reply=None, *, tool="graph_connect"):
    if observe:
        receipt = getattr(reply, "receipt", None)
        if stage in {"committed", "recovered"} and receipt is None:
            stage = "committed_hidden"
        observe(dict(kind="pi_action", tool=tool, operation_id=identity.operation_id,
                     stage=stage, assertion_id=receipt.assertion_id if receipt else None,
                     **({"node_id": receipt.node_id} if receipt and tool != "graph_connect" else {})))


def finish(result, identity, principal, renew, observe, tool):
    from .conversation_graph_write import GraphWriteUnverified, committed_reply
    if result["status"] == "prepared" or result.get("recovery_action") == "retry_confirm":
        renew()
        result = explorer.confirm(identity, principal)
    if result["status"] == "unknown":
        result = explorer.operation(identity, principal)
    status = result["status"]
    if status == "committed":
        return status, committed_reply(result, tool)
    if status == "already_exists":
        if tool != "graph_connect":
            return status, "That object already exists. I left it unchanged."
        return status, "That directed relationship already exists. I left it unchanged."
    if status == "rejected":
        return status, "The Graph rejected that change. Nothing was saved."
    record_action(observe, identity, "unknown", tool=tool)
    raise GraphWriteUnverified("The Graph hasn't confirmed this change yet.")


def reconcile(identity, principal, kind, tool, renew, observe, **checks):
    """Every step resumes from its own journal. Only a missing step may start."""
    result = explorer.operation(identity, principal, resume=True, **checks)
    if result.get("recovery_action") == "retry_prepare":
        renew()
        result = explorer.retry_prepare(identity, principal, kind=kind)
    if result["status"] == "not_found":
        return None
    status, reply = finish(result, identity, principal, renew, observe, tool)
    record_action(observe, identity, "recovered" if result["status"] == "committed" else status, reply, tool=tool)
    return status, reply


def execute(command, identity, principal, *, renew, trace, calls, transport, observe=None, verified=None):
    from generationengine import GenerationEngineError
    from .conversation_graph_write import GraphWriteUnverified
    context = principal, renew, trace, calls, transport, observe
    if verified is None:
        recovered = reconcile(identity, principal, command.kind, command.tool, renew, observe)
        if recovered is not None:
            _, verified = recovered
    if verified is not None:
        if not isinstance(command, ConnectedRequest) or not command.link:
            return verified
        action = following(identity, principal, verified, renew, trace, calls, transport, observe)
        if action is None:
            return GraphCreateConnected.incomplete(verified)
        try:
            recovered = reconcile(action.identity, principal, "connect", action.name, renew, observe,
                                  expected_request=action.binding)
            if recovered is not None:
                return action.combine(*recovered)
        except explorer.NativeGraphExplorerError as exc:
            raise GraphWriteUnverified("The additional connection needs verification.") from exc
    else:
        prior = tuple(row["content"] for row in getattr(command, "dialogue", ()) if row["role"] == "user")[-1:]
        pending = getattr(command, "pending", None)
        participants = (*pending.alternatives, pending.fixed) if pending else ()
        mentions = "\n".join((*prior, command.message, *(item.name for item in participants)))
        envelope = explorer.action_candidates(identity.managed_world_id, principal, mentions)
        graph = envelope["graph"]
        if isinstance(command, ConnectedRequest):
            action_type = GraphCreateConnected
            binding = bind_connected(command, graph)
        elif isinstance(command, AddRequest):
            action_type = GraphAdd
            binding = bind_add(command, graph)
        else:
            action_type = GraphConnect
            resolver = GraphAction(envelope, None, identity, *context)
            try:
                binding = asyncio.run(answer_identity(command, resolver)) if command.continuation else None
                if isinstance(binding, ConnectionOptions):
                    action_type = ResolvedConnect
                if binding is None:
                    binding = binding_or_question(command.message, graph)
                    if isinstance(binding, IdentityQuestion):
                        binding = (asyncio.run(begin_identity(command, resolver, binding))
                                   if command.turn_id else binding.question)
                    elif isinstance(binding, str) and prior and not pending:
                        binding = bind(prior[-1] + "\n" + command.message, graph)
                    else:
                        prior = ()
                if isinstance(binding, Clarification):
                    record_action(observe, identity, "clarify", tool=command.tool)
                    return binding
            except (GenerationEngineError, OSError, ValueError) as exc:
                raise GraphWriteUnverified("I couldn't verify the Graph request.") from exc
        if isinstance(binding, str):
            record_action(observe, identity, "unbound", tool=command.tool)
            return binding
        action = action_type(envelope, binding, identity, *context, previous_user_messages=prior)
    try:
        return asyncio.run(pi_world_loop.run_loop(dialogue=getattr(command, "dialogue", ()), question=command.message, rounds=None,
                                                 write=None, trace=trace, action=action))
    except (GenerationEngineError, OSError, ValueError, pi_world_loop.PiUnavailable) as exc:
        raise GraphWriteUnverified("I couldn't verify the Graph change. Retry this request to check it.") from exc
