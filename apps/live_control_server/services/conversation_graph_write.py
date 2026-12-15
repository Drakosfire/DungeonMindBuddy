"""Execute an explicit, bounded Graph command from the current user message."""

from dataclasses import dataclass
from uuid import NAMESPACE_URL, uuid5

from application_state.agent_conversation.types import ConversationGraphWriteReceipt
from apps.live_control_server.models.native_graph_explorer import (
    NativeGraphExplorerOperationRequest,
)

from . import native_graph_explorer as explorer, pi_graph_connect

command_for_turn = pi_graph_connect.discover


class GraphReceiptUnavailable(RuntimeError):
    """The owner could not finish verification. Keep the same operation for another read."""


class GraphWriteUnverified(RuntimeError):
    """The durable outcome must be checked with the same turn identity."""


@dataclass(frozen=True)
class CommittedGraphWrite:
    text: str
    receipt: ConversationGraphWriteReceipt


def execute(command, *, principal, world_id: str, turn_id: str, **context) -> str | CommittedGraphWrite:
    identity = _identity(world_id, turn_id, step=command.step)
    try:
        return pi_graph_connect.execute(command, identity, principal, **context)
    except explorer.NativeGraphExplorerError as exc:
        pi_graph_connect.record_action(context.get("observe"), identity,
                                       "rejected" if exc.status < 500 else "unknown", tool=command.tool)
        if exc.status < 500:
            return f"The Graph change was rejected. {exc}"
        raise GraphWriteUnverified("I couldn't verify the Graph change. The original operation is saved for verification.") from exc


def _identity(world_id, turn_id, *, step=None):
    if step:
        turn_id = f"{turn_id}:{step}"
    operation_id = str(uuid5(NAMESPACE_URL, f"buddy:conversation-graph:{world_id}:{turn_id}"))
    return NativeGraphExplorerOperationRequest(managed_world_id=world_id, operation_id=operation_id)


def recover_committed(command, *, principal, world_id, turn_id):
    """Only the original Graph owner can attest this commit. Never prepare or confirm here."""
    try:
        identity = _identity(world_id, turn_id, step=command.step)
        result = explorer.operation(identity, principal, receipt_only=True)
    except explorer.NativeGraphExplorerError as exc:
        if exc.status >= 500 or exc.status in (408, 429):
            raise GraphReceiptUnavailable("Graph receipt lookup unavailable") from exc
        raise GraphWriteUnverified("No confirmed Graph receipt") from exc
    if result["status"] != "committed":
        raise GraphWriteUnverified("No confirmed Graph receipt")
    return committed_reply(result, command.tool)


def committed_reply(result, tool):
    if tool == "graph_add":
        node_id = result.get("created_node_id")
        node = next((n for n in result["graph"]["graph"]["nodes"] if n["id"] == node_id), None) if node_id else None
        if not node:
            return "The object was committed. It isn't visible in the current Graph view."
        return CommittedGraphWrite(f'Saved in Graph — {node["name"]}.',
            ConversationGraphWriteReceipt(node_id=node_id, assertion_id=None))
    assertion = result.get("assertion_id")
    atomic = tool == "graph_create_and_connect"
    if atomic and not (assertion and result.get("created_node_id")):
        return "The object and connection were committed. Both records aren't visible together in Graph."
    if assertion:
        graph = result["graph"]["graph"]
        edge = next(e for e in graph["edges"] if e["id"] == assertion)
        names = {node["id"]: node["name"] for node in graph["nodes"]}
        source, target = edge["source_id"], edge["target_id"]
        node_id = result["created_node_id"] if atomic else source
        if node_id not in (source, target):
            raise GraphWriteUnverified("The saved object doesn't match the connection.")
        label = "Saved in one Graph commit" if atomic else "Saved in Graph"
        return CommittedGraphWrite(
            f'{label} — {names[source]} → {edge["predicate"]} → {names[target]}.',
            ConversationGraphWriteReceipt(node_id=node_id, assertion_id=assertion))
    return "The connection was committed. It isn't visible in the current Graph view."
