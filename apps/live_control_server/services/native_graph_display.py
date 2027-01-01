"""Validate a compact World display before applying one already admitted edit."""

from __future__ import annotations

from dataclasses import dataclass, replace

from dungeonmind.domain.canonical import canonical_sha256
from fastapi.encoders import jsonable_encoder

from application_state.graph_support import GraphSupportGeneration, graph_support_generation

from .agent_graph_auth import NativeGraphPrincipal


# Bump both validators when the compact representation changes incompatibly.
_COMPACT_DISPLAY_VERSION = 1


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
    support: GraphSupportGeneration


def _validator(base: DisplayBase) -> str:
    # Cache equality only. The receipt path independently authorizes and admits
    # the edit.
    return canonical_sha256([f"dmb-compact-graph-display-v{_COMPACT_DISPLAY_VERSION}", jsonable_encoder(base)])


def projection_proof(base: DisplayBase, digest: str, *, current: bool = False) -> str:
    """Bind the byte-derived projection validator to its admitted display base."""
    version = f"dmb-compact-graph-revalidation-v{_COMPACT_DISPLAY_VERSION}"
    return canonical_sha256([version + ("-current" if current else ""), jsonable_encoder(base), digest])


def current_base(principal, bound, head, support):
    if support is None:
        return None
    return DisplayBase(
        principal, bound["managed_world_id"], bound["native_world_id"], bound["binding_version"],
        head.revision_id, head.source_epoch, head.domain_contract_ref, head.semantic_profile_ref, support,
    )


def _support(world, native, version):
    # A missing or unavailable generation disables display reuse.
    try:
        return graph_support_generation(world, native, version)
    except Exception:
        return None


def begin(principal, pin, access, support):
    if (
        principal.role != "gm"
        or principal.auth_method == "hosted_guest"
        or pin.scope_mode != "world"
        or pin.campaign_id is not None
    ):
        return None
    binding = (pin.managed_world_id, pin.native_world_id, pin.binding_version)
    if support is None or binding != (support.world_id, support.native_world_id, support.binding_version):
        return None
    return DisplayBase(
        principal, *binding,
        pin.revision_id, access.source_view.epoch, access.parsed.domain_contract_ref,
        access.parsed.semantic_profile_ref, support,
    )


def finish(base, support):
    if base is not None and support == base.support:
        return _validator(base)
    return None


def advance(token, principal, receipt, pins):
    if (
        not token
        or len(token) != 64
        or principal.role != "gm"
        or principal.auth_method == "hosted_guest"
        or pins is None
        or pins.display is None
        or pins.verified_revision_id != pins.committed_revision_id
    ):
        return None
    world, native, version = (
        receipt["managed_world_id"], receipt["native_world_id"], receipt["binding_version"]
    )
    support = _support(world, native, version)
    if support is None:
        return None
    edit = pins.display
    # Core verifies the exact parent -> source -> recorded change chain. Only
    # that source admission may account for the one-step epoch increase.
    base = DisplayBase(
        principal, world, native, version, pins.expected_revision_id, edit.epoch - 1,
        edit.domain, edit.profile, support,
    )
    if token != _validator(base):
        return None
    following = replace(base, revision=pins.committed_revision_id, epoch=edit.epoch)
    return {"token": _validator(following), "node": edit.node, "edge": edit.edge}
