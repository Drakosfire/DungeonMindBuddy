"""Bind a finite Graph offer to the current user's words and the authorized projection."""
import asyncio
from collections.abc import Callable
from dataclasses import dataclass
import re
from time import perf_counter

from application_state.agent_conversation.jev_retrieval_contract import MODEL, PROVIDER, validated_choice_answers
from application_state.agent_conversation.surface_action_catalog import validate_opening_action_wire
from apps.live_control_server.models.native_graph_explorer import (
    NativeGraphExplorerConnectRequest, NativeGraphExplorerGraphRequest, NativeGraphExplorerOperationRequest,
)

from . import native_graph_explorer as explorer, pi_world_loop


@dataclass(frozen=True)
class ConnectRequest:
    message: str


def discover(request):
    """Only explicit, self-contained saves enter the effectful decision."""
    if (request.surface.surface_id not in {"plan", "build", "index"} or request.reviewed_step
            or request.clarification_choice or request.native_statement_selection or request.plan_requested_operation):
        return None
    message = request.message.strip().rstrip(".").strip()
    words = message.casefold().removeprefix("please ")
    if (len(message) > 512 or any(c in message for c in '?!"“”‘’`\n\r;:')
            or re.search(r"\b(if|never|not|don't|without|unless|example|instead|might|would|could|should)\b", words)):
        return None
    if ((words.startswith(("connect ", "link ")) and " to " in words and " as " in words)
            or words.endswith((". save that relationship", ". save this relationship"))):
        return ConnectRequest(request.message)
    return None


def bind(message, graph):
    """A choice may narrow an exact reference. It may never select a namesake."""
    if explorer.incomplete_identity_lookup(graph):
        return "The World lookup is incomplete. I couldn't verify both objects. Nothing changed."
    text = message.strip().rstrip(".").strip().casefold().removeprefix("please ")
    explicit = text.startswith(("connect ", "link "))
    if explicit:
        text, _, label = text.split(" ", 1)[1].rpartition(" as ")
    else:
        text = text.rsplit(". save ", 1)[0]
    names = {}
    for node in graph["nodes"]:
        for name in node["presentation"]["recorded_names"]:
            if name.strip():
                names.setdefault(name.casefold(), set()).add(node["id"])
    left = [n for n in names if text.startswith(n + " ")]
    right = [n for n in names if text.endswith(" " + n)]
    if not left or not right:
        # Partial names can motivate a question but cannot authorize an effect.
        for token in (text.split()[0], text.split()[-1]) if text.split() else ():
            matches = {i for n, ids in names.items() if token in n.split() for i in ids}
            if len(matches) > 1:
                return f"Which “{token}” do you mean? I found several objects. Please use the full name."

        return "Which two existing objects should I connect? Please give both full names."
    source, target = max(left, key=len), max(right, key=len)
    for name in (source, target):
        candidates = names[name].copy()
        for alias, ids in names.items():
            if (alias.startswith(name + " ") or alias == "the " + name
                    or name == "the " + alias):
                candidates.update(ids)
        if len(candidates) != 1:
            return f"Which “{name}” do you mean? I found several objects with that name."
    a, b = next(iter(names[source])), next(iter(names[target]))
    if a == b:
        return "Which two distinct objects should I connect?"
    between = text[len(source):-len(target)].strip().removesuffix(" the")
    if explicit:
        if between != "to":
            return "Which object should the relationship point to?"
    else:
        # A compound span could include part of a different object's name.
        if len(between.split()) != 1:
            return "Which exact objects and label should I use? Say “Connect A to B as label”."
        label = between
    predicate = "_".join(label.split())
    caps = graph["capabilities"]
    if (not caps["connect"] or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", predicate)
            or set(predicate.split("_")) & {"and", "or", "then", "but"}
            or (predicate not in caps["allowed_predicates"] and not caps["allows_custom_predicates"])):
        return "Which single relationship label should I use between those objects?"
    return a, b, predicate


@dataclass
class GraphConnect:
    envelope: dict
    binding: tuple[str, str, str]
    identity: NativeGraphExplorerOperationRequest
    principal: object
    renew: Callable[[], None]
    trace: object
    calls: list
    transport: object = None
    observe: Callable | None = None

    name = "graph_connect"
    description = "Save one directed relationship from the first named existing object to the second."
    declined = "Which relationship should I save, and in which direction? Nothing changed."

    @property
    def offer(self):
        return dict(name=self.name, description=self.description,
                    choices=dict(source=["first"], target=["second"], predicate=["relationship"]))

    def decision(self, message):
        from generationengine.types import DecisionRequest, ChoiceDecisionQuestion
        options = {self.name: self.description,
                   "clarify": "Unclear names, label or direction. Ask before making any change.",
                   "discuss": "No instruction to save now, or hypothetical, quoted, negated or unrelated."}
        return DecisionRequest(provider=PROVIDER, model=MODEL, max_transport_retries=0,
            state={"request": message, "relationship": self.binding[2].replace("_", " ")},
            questions=(ChoiceDecisionQuestion(name="action", options=tuple(options), option_descriptions=options,
                question="Does the user explicitly ask to save exactly this relationship in this direction now?"),))

    async def choose(self, question):
        from .plan_jev_dispatch import decision_client
        request = self.decision(question)
        admitted = None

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
            choice = validated_choice_answers(result, {"action"})["action"]
            if choice not in request.questions[0].options:
                raise ValueError("Unoffered Graph decision")
            if self.observe:
                self.observe(dict(kind="provider_call", provider=PROVIDER, model=observation.response_model or MODEL,
                                  outcome="response_received", input_tokens=observation.input_tokens,
                                  output_tokens=observation.output_tokens, duration_ms=duration_ms))
                record_action(self.observe, self.identity, "selected" if choice == self.name else choice)
            if choice == self.name:
                return {k: v[0] for k, v in self.offer["choices"].items()}
        finally:
            if self.calls:
                self.calls[-1].setdefault("duration_ms", (perf_counter() - start) * 1000)
                if self.trace:
                    self.trace.capture_accounting(model_calls=self.calls)
            await client.aclose()

    def invoke(self, arguments):
        if arguments != {k: v[0] for k, v in self.offer["choices"].items()}:
            raise ValueError("Unbound Graph argument")
        source, target, predicate = self.binding
        request = NativeGraphExplorerConnectRequest(**self.identity.model_dump(), kind="connect",
            native_world_id=self.envelope["native_world_id"], binding_version=self.envelope["binding_version"],
            expected_revision_id=self.envelope["graph"]["revision_id"],
            source_id=source, target_id=target, predicate=predicate)
        self.renew()
        record_action(self.observe, self.identity, "invoked")
        prepared = explorer.prepare(request, self.principal)
        status, reply = finish(prepared, self.identity, self.principal, self.renew, self.observe)
        record_action(self.observe, self.identity, status, reply)
        return status, reply


def record_action(observe, identity, stage, reply=None):
    if observe:
        receipt = getattr(reply, "receipt", None)
        if stage in {"committed", "recovered"} and receipt is None:
            stage = "committed_hidden"
        observe(dict(kind="pi_action", tool=GraphConnect.name, operation_id=identity.operation_id,
                     stage=stage, assertion_id=receipt.assertion_id if receipt else None))


def finish(result, identity, principal, renew, observe=None):
    from .conversation_graph_write import GraphWriteUnverified, connected_reply
    if result["status"] == "prepared":
        renew()
        result = explorer.confirm(identity, principal)
    if result["status"] == "unknown":
        result = explorer.operation(identity, principal)
    status = result["status"]
    if status == "committed":
        return status, connected_reply(result)
    if status == "already_exists":
        return status, "That directed relationship already exists. I left it unchanged."
    if status == "rejected":
        return status, "The Graph rejected that connection. Nothing was saved."
    record_action(observe, identity, "unknown")
    raise GraphWriteUnverified("The Graph hasn't confirmed this connection yet.")


def execute(command, identity, principal, *, renew, trace, calls, transport, observe=None):
    from generationengine import GenerationEngineError
    from .conversation_graph_write import GraphWriteUnverified
    result = explorer.operation(identity, principal)
    if result.get("recovery_action") == "retry_prepare":
        renew()
        result = explorer.retry_relationship_prepare(identity, principal, kind="connect")
    if result["status"] != "not_found":
        status, reply = finish(result, identity, principal, renew, observe)
        record_action(observe, identity, "recovered" if result["status"] == "committed" else status, reply)
        return reply
    envelope = explorer.graph(NativeGraphExplorerGraphRequest(managed_world_id=identity.managed_world_id), principal)
    binding = bind(command.message, envelope["graph"])
    if isinstance(binding, str):
        record_action(observe, identity, "unbound")
        return binding
    action = GraphConnect(envelope, binding, identity, principal, renew, trace, calls, transport, observe)
    try:
        return asyncio.run(pi_world_loop.run_loop(dialogue=[], question=command.message, rounds=None,
                                                 write=None, trace=trace, action=action))
    except (GenerationEngineError, OSError, ValueError, pi_world_loop.PiUnavailable) as exc:
        raise GraphWriteUnverified("I couldn't verify the connection. Retry this request to check it.") from exc
