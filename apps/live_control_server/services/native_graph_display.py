"""Short-lived evidence for advancing a compact World display by one verified edit."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, replace
from secrets import token_hex
from threading import Lock

from .agent_graph_auth import NativeGraphPrincipal


@dataclass(frozen=True)
class DisplayEdit:
    epoch: int
    domain: object
    profile: object
    node: dict | None
    edge: dict | None


@dataclass(frozen=True)
class DisplayBase:
    principal: NativeGraphPrincipal
    world: str
    native: str
    version: int
    revision: str
    epoch: int
    domain: object
    profile: object
    support: object


_lock = Lock()
_bases: OrderedDict[str, DisplayBase] = OrderedDict()


def _remember(base):
    token = token_hex(32)
    with _lock:
        _bases[token] = base
        if len(_bases) > 64:
            _bases.popitem(last=False)
    return token


def _support(world, native, version):
    # A missing generation or unavailable optional read can only disable
    # display reuse. The operation's own admission and readback still apply.
    try:
        from application_state.graph_support import graph_support_generation

        return graph_support_generation(world, native, version)
    except Exception:
        return None


def begin(principal, pin, access):
    if (
        principal.role != "gm"
        or principal.auth_method == "hosted_guest"
        or pin.scope_mode != "world"
        or pin.campaign_id is not None
    ):
        return None
    support = _support(pin.managed_world_id, pin.native_world_id, pin.binding_version)
    if support is None:
        return None
    return DisplayBase(
        principal, pin.managed_world_id, pin.native_world_id, pin.binding_version,
        pin.revision_id, access.source_view.epoch, access.parsed.domain_contract_ref,
        access.parsed.semantic_profile_ref, support,
    )


def finish(base):
    if base is not None and _support(base.world, base.native, base.version) == base.support:
        return _remember(base)
    return None


def advance(token, principal, receipt, pins):
    if not token or len(token) != 64 or pins is None or pins.display is None:
        return None
    with _lock:
        base = _bases.get(token)
    edit = pins.display
    # Core verifies the exact parent -> source -> recorded change chain.
    # Its source admission advances the global source epoch exactly once.
    # Any other source change (including Undo) requires a new full read.
    if (
        base is None
        or principal != base.principal
        or receipt["managed_world_id"] != base.world
        or receipt["native_world_id"] != base.native
        or receipt["binding_version"] != base.version
        or pins.expected_revision_id != base.revision
        or pins.verified_revision_id != pins.committed_revision_id
        or edit.domain != base.domain
        or edit.profile != base.profile
        or edit.epoch != base.epoch + 1
    ):
        return None
    following = finish(replace(base, revision=pins.committed_revision_id, epoch=edit.epoch))
    if following is None:
        return None
    return {"token": following, "node": edit.node, "edge": edit.edge}
