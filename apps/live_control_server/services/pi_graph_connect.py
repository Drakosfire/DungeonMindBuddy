"""Bind a finite Graph offer to the current user's words and the authorized projection."""
import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from itertools import combinations
import re
from time import perf_counter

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
    follows_unsaved: Callable[[], bool] | None = None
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
    competing_question: str | None = None
    original_pairs: frozenset[tuple[str, str]] = frozenset()
    revised_labels: tuple[str, ...] = ()
    replacement_pairs: dict[tuple[str, str], tuple[str, ...]] = field(default_factory=dict)

    @property
    def check_mentions(self):
        return len(self.ids) > 2 and not self.original_pairs

    @property
    def identity_question(self):
        return f"I found {', '.join(self.names)}. Which two should I connect in the Graph? Nothing has been saved yet."

    @property
    def aliases(self):
        return tuple(chr(ord("a") + i) for i in range(len(self.ids)))

    @property
    def predicates(self):
        labels = [*self.pairs.values(), *self.replacement_pairs.values(), self.revised_labels]
        return tuple(sorted({p for group in labels for p in group}))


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


def bind_conversation(command, graph, prior):
    current = binding_or_question(command.message, graph)
    if not prior:
        return (current.question if isinstance(current, IdentityQuestion) else current), ()
    original = binding_or_question(prior[-1], graph)
    ambiguous = isinstance(original, IdentityQuestion)
    conflict = isinstance(original, ConnectionOptions) and original.check_mentions
    if isinstance(current, ConnectionOptions):
        # An independent request owns its own names and label spans. Two
        # alternatives for the same unresolved endpoint don't supply a pair.
        addresses_conflict = conflict and len(current.ids) == 2 and set(current.ids) <= set(original.ids)
        addresses_ambiguity = ambiguous and not original.candidates.isdisjoint(current.ids)
        if not (addresses_conflict or addresses_ambiguity):
            return current, ()
    # A discussion followed by a name-free save request needs no history read.
    identities = binding_or_question(command.message, graph, identities_only=True)
    if not isinstance(identities, tuple):
        return (identities.question if isinstance(identities, IdentityQuestion) else identities), ()
    mentions, occupied = identities
    if not ambiguous and mentions == {}:
        return bind(prior[-1] + "\n" + command.message, graph), prior
    pending = len(command.dialogue) == 2 and command.follows_unsaved and command.follows_unsaved()
    if not pending:
        if isinstance(current, ConnectionOptions):
            return current, ()
        if ambiguous:
            return original.question, ()
        return bind(prior[-1] + "\n" + command.message, graph), prior
    if conflict and 1 <= len(mentions) <= 2 and mentions.keys() <= set(original.ids):
        # A reply repeating the conflicting participants must pass the full
        # mention check again. Only a narrower reply can complete this offer.
        pairs = {pair: labels for pair, labels in original.pairs.items()
                 if not mentions.keys().isdisjoint(pair)}
        if not pairs:
            return original.identity_question, ()
        options = replace(original, pairs=pairs, original_pairs=frozenset(pairs),
                          replacement_pairs=current.pairs if isinstance(current, ConnectionOptions) else {},
                          competing_question=original.identity_question)
    elif not ambiguous:
        # The current World may no longer contain the original alternatives.
        return "Which two existing objects should I connect, and how?", ()
    elif 2 <= len(mentions) <= 6 and not original.candidates.isdisjoint(mentions):
        # A contrast need not supply any new relationship words.
        replacement = current if isinstance(current, ConnectionOptions) else ConnectionOptions((), (), {})
        options = competing_pairs(replacement, mentions, graph, prior[-1], original)
    else:
        options = resolve_identity(mentions, graph, prior[-1], original)
    if isinstance(options, ConnectionOptions) and options.original_pairs:
        # Keep the two label sources separate until Jev decides whether the
        # reply changes the role. A name alone contributes no new label.
        endpoints = {entity for pair in options.original_pairs for entity in pair}
        text = list(command.message.casefold())
        for (start, end), entity in occupied.items():
            if entity in endpoints or (ambiguous and entity in original.candidates):
                text[start:end] = "|" * (end - start)
        remaining = "".join(text)
        choices = relation_labels(remaining, graph["capabilities"])
        options = replace(options, revised_labels=tuple(label for label in choices if literal_label(label, remaining)))
    return options, prior


def literal_label(label, message):
    literal = "_".join(message.casefold().split())
    return bool(re.search(r"(?<![a-z0-9-])" + re.escape(label) + r"(?![a-z0-9-])", literal))


def competing_pairs(current, mentions, graph, prior, original):
    """Offer each valid completion alongside the independent replacement."""
    names = dict(zip(current.ids, current.names, strict=True))
    completions = {}
    for entity, alias in mentions.items():
        option = resolve_identity({entity: alias}, graph, prior, original)
        if isinstance(option, ConnectionOptions):
            names.update(zip(option.ids, option.names, strict=True))
            completions.update(option.pairs)
    if not current.pairs and not completions:
        return original.question
    # Repeating the fixed endpoint still completes the original pair, even
    # under a different alias. A changed role comes from revised_labels.
    completed = {frozenset(pair) for pair in completions}
    replacements = {pair: labels for pair, labels in current.pairs.items() if frozenset(pair) not in completed}
    return ConnectionOptions(tuple(names.values()), tuple(names), replacements | completions,
                             competing_question=original.question, original_pairs=frozenset(completions))


def resolve_identity(mentions, graph, prior, original):
    if not isinstance(mentions, dict) or len(mentions) != 1:
        return original.question
    (entity, alias), = mentions.items()
    if entity not in original.candidates:
        return original.question
    start, end = original.span
    text = prior.casefold()
    resolved = bind(text[:start] + alias + text[end:], graph)
    if isinstance(resolved, ConnectionOptions) and len(resolved.ids) == 2 and entity in resolved.ids:
        return replace(resolved, original_pairs=frozenset(resolved.pairs))
    return original.question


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
    binding: ConnectionOptions | NativeGraphExplorerConnectRequest | AddRequest | ConnectedRequest
    identity: NativeGraphExplorerOperationRequest
    principal: object
    renew: Callable[[], None]
    trace: object
    calls: list
    transport: object = None
    observe: Callable | None = None
    previous_user_messages: tuple[str, ...] = ()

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
            if self.observe:
                self.observe(dict(kind="provider_call", provider_attempt_id=admitted.attempt_id,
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

    def question(self, message, options, instructions, *, selected_pair=None, revised=False, clarification=None):
        from generationengine.types import DecisionRequest, ChoiceDecisionQuestion
        state = dict(objects=dict(zip(self.binding.aliases, self.binding.names, strict=True)),
                     previous_user_messages=list(self.previous_user_messages), request=message)
        if clarification:
            state["clarification"] = clarification
            instructions += " Apply the user's clarification, including any explicit reversal of direction."
        if selected_pair:
            state["objects"] = {alias: state["objects"][alias] for alias in selected_pair}
            if not revised:
                state["previous_user_messages"] = []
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
        if self.binding.competing_question:
            actions["connect"] = "Chooses one object for the outstanding request, or explicitly asks to connect the alternatives to each other."
            actions["clarify"] = "Still undecided, or no single choice is clear."
        opening = self.question(message, actions, "What work is authorized now?")
        names = dict(zip(self.binding.ids, self.binding.names, strict=True))
        options = {"missing": "At least one requested object is missing, ambiguous, or only a role is named."}
        for key, (left, right) in self.endpoint_choices().items():
            both = f"{names[left]} and {names[right]}"
            if (left, right) in self.binding.original_pairs:
                options[key] = f"Complete the earlier request with {both}. Keep the original relationship label even when reversing direction."
                if (left, right) in self.binding.replacement_pairs:
                    options[f"replace_{key}"] = f"New independent instruction connecting {both} to each other with a new relationship."
                if self.binding.revised_labels:
                    options[f"revise_{key}"] = f"Keep {both} but use a new role or relationship label explicitly supplied in the reply."
            elif self.binding.competing_question:
                options[key] = f"Replace the earlier request with a new relationship between {both} themselves."
            else:
                options[key] = f"The two requested objects are {both}."
        pair = ChoiceDecisionQuestion(name="endpoints", options=tuple(options), option_descriptions=options,
            question=(
                "Which pair does the user want now? The previous message supplied one fixed endpoint. "
                "Keep that object when the reply resolves the other name or changes a role. "
                "Exclude a name used only as a role. Replace the pair only on an independent instruction."
                if self.binding.original_pairs else
                "Which two existing objects are being connected? Exclude the relationship label, even if it matches an object name. Choose missing when either endpoint is absent."
            ))
        wording = ChoiceDecisionQuestion(name="wording", options=("literal", "describe"),
            option_descriptions={
                "literal": "The user supplies a label, role or verb phrase of any length, without stating a full fact.",
                "describe": "A sentence supplies a fact to translate, even within an instruction to link the objects.",
            }, question=(
                "Classify the original relationship in the previous user message, ignoring the name clarification. "
                "Does that earlier message state a fact to translate or supply just a label?"
                if self.binding.original_pairs else
                "Does the request include a statement of fact to translate or just a label?"
            ))
        questions = (*opening.questions, pair, wording)
        if self.binding.original_pairs and (self.binding.replacement_pairs or
                self.binding.pairs.keys() - self.binding.original_pairs):
            questions += (wording.model_copy(update=dict(name="replacement_wording",
                question="Classify the current reply alone. Does it state a fact or supply a literal relationship label?")),)
        if self.binding.check_mentions:
            for alias, name in zip(self.binding.aliases, self.binding.names, strict=True):
                questions += (ChoiceDecisionQuestion(name=f"mention_{alias}",
                    options=("object", "label", "excluded"),
                    option_descriptions={
                        "object": "A named participant in either the instruction or the fact it states.",
                        "label": "Only wording of the relationship itself, such as a title.",
                        "excluded": "Explicitly excluded by the user or solely unrelated background.",
                    }, question=f"How is {name} used? Count this exact name separately from similar spellings."),)
        if self.binding.revised_labels:
            # Decide the source alongside identity, before showing any candidate labels.
            sources = {alias: name for alias, name in zip(self.binding.aliases, self.binding.names, strict=True)}
            sources["unclear"] = "No single source is established."
            questions += (ChoiceDecisionQuestion(name="source", options=tuple(sources), option_descriptions=sources,
                question="Which object starts the directed connection? Resolve the earlier request using the reply. "
                         "A replacement label keeps the original direction unless the user explicitly reverses it."),)
        return opening.model_copy(update={"questions": questions})

    async def selection(self, message, answers):
        if answers["action"] == "clarify" and self.binding.competing_question:
            self.declined = self.binding.competing_question
        if answers["action"] != "connect":
            return None
        choice = answers["endpoints"]
        replacement = choice.startswith("replace_")
        revised = choice.startswith("revise_")
        pair = choice.removeprefix("revise_").removeprefix("replace_")
        if pair == "missing":
            self.declined = self.binding.competing_question or "Which two existing objects should I connect? I couldn't match both names. Nothing changed."
            return None
        # Only the selected pair and the request supplying its relationship
        # belong in the label decision once Jev has resolved alternatives.
        endpoints = self.endpoint_choices()[pair]
        if replacement:
            if endpoints not in self.binding.replacement_pairs:
                return None
            self.binding = replace(self.binding, pairs={endpoints: self.binding.replacement_pairs[endpoints]},
                                   replacement_pairs={})
        completing = not replacement and endpoints in self.binding.original_pairs
        names = dict(zip(self.binding.aliases, self.binding.names, strict=True))
        if self.binding.check_mentions:
            participants = {alias for alias in names if answers[f"mention_{alias}"] == "object"}
            if participants != set(pair):
                self.declined = self.binding.identity_question
                return None
        facts = {}
        options = {"none": "None of these precisely expresses the authorized fact."}
        a, b = pair
        if revised and (not completing or not self.binding.revised_labels):
            self.declined = self.binding.competing_question or self.declined
            return None
        label_request = self.previous_user_messages[-1] if completing and not revised else message
        labels = self.binding.revised_labels if revised else self.binding.pairs[endpoints]
        directions = ((a, b), (b, a))
        wording_key = "replacement_wording" if self.binding.original_pairs and not completing else "wording"
        literal = revised or answers[wording_key] == "literal"
        # A role label needs the supplied direction. For a stated fact
        # direction depends on the predicate, so offer both together after
        # resolving the names instead of pinning a subject before translation.
        if completing and literal and self.binding.revised_labels:
            directions = tuple(d for d in directions if d[0] == answers["source"])
            if not directions:
                return None
        for label in labels:
            if literal and not literal_label(label, label_request):
                continue
            for subject, target in directions:
                key = f"{subject}{len(facts) // len(directions)}" if literal else f"{subject}_{label}"
                options[key] = f"{names[subject]} → {label.replace('_', ' ')} → {names[target]}"
                facts[key] = dict(source=subject, target=target, predicate=label)
        if not facts or len(facts) > len(directions) * 96:
            return None
        decision = self.question(label_request, options,
            "Which single directed relationship should be recorded? " + (
                "Choose only the corrected role noun or verb phrase. Omit the preposition introducing a role "
                "and adverbs signaling a correction. Preserve meaningful modifiers and trailing prepositions."
                if revised else
                "Choose the standalone role title or verb phrase. Omit any preposition introducing the label. "
                "Preserve all modifiers and any trailing preposition that belongs to the relationship. "
                "Keep the direction requested by the user."
                if literal else
                "Exclude instructions, articles and object names from the label. Use a minimal verb phrase or a role with _of."),
            selected_pair=pair if completing or self.binding.competing_question else None, revised=revised,
            clarification=message if completing and not literal else None)
        selected = facts.get((await self.decide(decision))["action"])
        if revised and selected:
            self.binding = replace(self.binding, pairs={endpoints: (selected["predicate"],)})
        return selected

    def request(self, arguments, **common):
        ids = dict(zip(self.binding.aliases, self.binding.ids, strict=True))
        source, target = ids[arguments["source"]], ids[arguments["target"]]
        pairs = self.binding.pairs
        if arguments["predicate"] not in pairs.get((source, target), pairs.get((target, source), ())):
            raise ValueError("Unbound directed relationship")
        return NativeGraphExplorerConnectRequest(**common, kind="connect",
            source_id=source, target_id=target, predicate=arguments["predicate"])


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
        prior = tuple(row["content"] for row in getattr(command, "dialogue", ()) if row["role"] == "user")
        mentions = "\n".join((*prior, command.message))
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
            binding, prior = bind_conversation(command, graph, prior)
        if isinstance(binding, str):
            record_action(observe, identity, "unbound", tool=command.tool)
            return binding
        action = action_type(envelope, binding, identity, *context, previous_user_messages=prior)
    try:
        return asyncio.run(pi_world_loop.run_loop(dialogue=getattr(command, "dialogue", ()), question=command.message, rounds=None,
                                                 write=None, trace=trace, action=action))
    except (GenerationEngineError, OSError, ValueError, pi_world_loop.PiUnavailable) as exc:
        raise GraphWriteUnverified("I couldn't verify the Graph change. Retry this request to check it.") from exc
