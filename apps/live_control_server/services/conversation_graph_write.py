"""Execute an explicit, bounded Graph command from the current user message."""

import re
from dataclasses import dataclass
from uuid import NAMESPACE_URL, uuid5

from application_state.agent_conversation.types import ConversationGraphWriteReceipt
from apps.live_control_server.models.native_graph_explorer import (
    NativeGraphExplorerCreateAndConnectRequest,
    NativeGraphExplorerGraphRequest,
    NativeGraphExplorerOperationRequest,
)

from . import native_graph_explorer as explorer, pi_graph_connect

# Match the entire user message. Context, quoted examples and model output
# never enter this parser. Double quotes may delimit individual names.
_NAME = r'(?:"[^"\r\n]{1,120}"|[\w][\w\x20\x27-]{0,119}?)'
_COMMAND = re.compile(
    rf"(?:please )?create (?:a )?(?P<kind>person|location) (?:called |named )?"
    rf"(?P<name>{_NAME}) and connect (?:(?P<source>it to) |(?P<reverse>from) )"
    rf"(?P<existing>{_NAME})(?(reverse) to it) as (?P<predicate>[a-z][a-z0-9_ -]*?)\.?$",
    re.IGNORECASE,
)
_INCOMPLETE = re.compile(
    rf"(?:please )?create (?:a )?(?:person|location) (?:called |named )?"
    rf"{_NAME} and connect (?:it to|from) {_NAME}(?: to it)?\.?$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class CreateAndConnectCommand:
    kind: str
    name: str
    existing: str
    new_object_end: str
    predicate: str


def command_for_turn(request):
    # An answer can quote a command or carry a model-proposed continuation.
    # It must reach question admission, never direct Graph execution.
    if request.clarification_choice is not None:
        return None
    if request.world_question or request.surface.surface_id in {"build", "index"}:
        existing = parse_command(request.message)
        if existing is not None:
            return existing
    return pi_graph_connect.discover(request)


def parse_command(message: str) -> CreateAndConnectCommand | str | None:
    text = message.strip()
    match = _COMMAND.fullmatch(text)
    if match is None:
        if _INCOMPLETE.fullmatch(text):
            return "Which relationship should I use? For example, say “connect it to Mirathorn as located in.”"
        return None
    name = match["name"].strip('" ').strip()
    existing = match["existing"].strip('" ').strip()
    if not name or not existing:
        return "What should I name the new object, and which existing object should I connect?"
    return CreateAndConnectCommand(
        kind=match["kind"].lower(),
        name=name,
        existing=existing,
        new_object_end="source" if match["source"] is not None else "target",
        predicate="_".join(match["predicate"].lower().split()),
    )


class GraphReceiptUnavailable(RuntimeError):
    """The owner could not finish verification. Keep the same operation for another read."""


class GraphWriteUnverified(RuntimeError):
    """The durable outcome must be checked with the same turn identity."""


@dataclass(frozen=True)
class CommittedGraphWrite:
    text: str
    receipt: ConversationGraphWriteReceipt


def execute(command, *, principal, world_id: str, turn_id: str, **context) -> str | CommittedGraphWrite:
    try:
        if isinstance(command, pi_graph_connect.GraphRequest):
            return pi_graph_connect.execute(command, _identity(world_id, turn_id, step=command.step), principal, **context)
        return _execute(command, principal=principal, world_id=world_id, turn_id=turn_id)
    except explorer.NativeGraphExplorerError as exc:
        if isinstance(command, pi_graph_connect.GraphRequest):
            pi_graph_connect.record_action(context.get("observe"), _identity(world_id, turn_id, step=command.step),
                                           "rejected" if exc.status < 500 else "unknown", tool=command.tool)
        if exc.status < 500:
            return f"The Graph change was rejected. {exc}"
        raise GraphWriteUnverified("I couldn't verify the Graph change. The original operation is saved for verification.") from exc


def _execute(command: CreateAndConnectCommand, *, principal, world_id: str, turn_id: str) -> str | CommittedGraphWrite:
    """Resolve against the authorized World and reconcile an exact operation ID."""
    identity = _identity(world_id, turn_id)
    result = explorer.operation(identity, principal)
    if result["status"] == "not_found":
        envelope = explorer.graph(NativeGraphExplorerGraphRequest(managed_world_id=world_id), principal)
        graph = envelope["graph"]
        if explorer.incomplete_identity_lookup(graph):
            return "The graph view is incomplete, so I can't identify the existing object safely."
        matches = [
            node for node in graph["nodes"]
            if command.existing.casefold() in {
                name.casefold() for name in (node["name"], *node["presentation"]["recorded_names"])
            }
        ]
        if len(matches) != 1:
            return f"I found {len(matches)} matches for “{command.existing}” in this World. Which existing object should I connect?"
        if command.predicate not in graph["capabilities"]["allowed_predicates"]:
            labels = ", ".join(graph["capabilities"]["allowed_predicates"])
            return f"Which approved relationship should I use? Available labels: {labels}."
        result = explorer.prepare(NativeGraphExplorerCreateAndConnectRequest(
            **identity.model_dump(),
            native_world_id=envelope["native_world_id"],
            binding_version=envelope["binding_version"],
            expected_revision_id=graph["revision_id"],
            kind="create_and_connect", object_kind=command.kind, name=command.name,
            existing_id=matches[0]["id"], new_object_end=command.new_object_end,
            predicate=command.predicate,
        ), principal)
    if result.get("recovery_action") == "retry_prepare":
        result = explorer.retry_prepare(identity, principal, kind="create_and_connect")
    if result["status"] == "prepared":
        result = explorer.confirm(identity, principal)
    if result["status"] == "unknown":
        result = explorer.operation(identity, principal)
    if result["status"] == "committed":
        return _committed_reply(command, result)
    if result["status"] == "rejected":
        return f"The Graph change was rejected. {result.get('error', '')}".strip()
    raise GraphWriteUnverified("I couldn't verify the Graph change. The original operation is saved for verification.")


def _identity(world_id, turn_id, *, step=None):
    if step:
        turn_id = f"{turn_id}:{step}"
    operation_id = str(uuid5(NAMESPACE_URL, f"buddy:conversation-graph:{world_id}:{turn_id}"))
    return NativeGraphExplorerOperationRequest(managed_world_id=world_id, operation_id=operation_id)


def recover_committed(command, *, principal, world_id, turn_id):
    """Only the original Graph owner can attest this commit. Never prepare or confirm here."""
    try:
        named = isinstance(command, pi_graph_connect.GraphRequest)
        identity = _identity(world_id, turn_id, step=command.step) if named else _identity(world_id, turn_id)
        result = explorer.operation(identity, principal, receipt_only=True)
    except explorer.NativeGraphExplorerError as exc:
        if exc.status >= 500 or exc.status in (408, 429):
            raise GraphReceiptUnavailable("Graph receipt lookup unavailable") from exc
        raise GraphWriteUnverified("No confirmed Graph receipt") from exc
    if result["status"] != "committed":
        raise GraphWriteUnverified("No confirmed Graph receipt")
    return committed_reply(result, command.tool) if named else _committed_reply(command, result)


def committed_reply(result, tool):
    if tool == "graph_add":
        node_id = result.get("created_node_id")
        node = next((n for n in result["graph"]["graph"]["nodes"] if n["id"] == node_id), None) if node_id else None
        if not node:
            return "The object was committed. It isn't visible in the current Graph view."
        return CommittedGraphWrite(f'Saved in Graph — {node["name"]}.',
            ConversationGraphWriteReceipt(node_id=node_id, assertion_id=None))
    assertion = result.get("assertion_id")
    if assertion:
        graph = result["graph"]["graph"]
        edge = next(e for e in graph["edges"] if e["id"] == assertion)
        names = {node["id"]: node["name"] for node in graph["nodes"]}
        source, target = edge["source_id"], edge["target_id"]
        return CommittedGraphWrite(
            f'Saved in Graph — {names[source]} → {edge["predicate"]} → {names[target]}.',
            ConversationGraphWriteReceipt(node_id=source, assertion_id=assertion))
    return "The connection was committed. It isn't visible in the current Graph view."


def _committed_reply(command, result):
    reply = f"Created “{command.name}” and connected it to “{command.existing}” in one Graph commit."
    node_id = result.get("created_node_id")
    edge_id = result.get("assertion_id")
    if not node_id or not edge_id:
        return f"{reply} The saved records are unavailable in the current Graph view."
    return CommittedGraphWrite(reply, ConversationGraphWriteReceipt(
        node_id=node_id, assertion_id=edge_id,
    ))
