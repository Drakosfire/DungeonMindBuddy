"""Closed request shapes for the managed native graph explorer."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


ManagedWorldId = Annotated[
    str, Field(min_length=1, max_length=63, pattern=r"^[a-z][a-z0-9_-]{0,62}$")
]
NativeWorldId = Annotated[str, Field(min_length=1, max_length=256, pattern=r"^\S+$")]
RevisionId = Annotated[str, Field(min_length=1, max_length=256, pattern=r"^\S+$")]
OperationId = Annotated[
    str,
    Field(
        min_length=36,
        max_length=36,
        pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    ),
]


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class NativeGraphExplorerWorldRequest(Closed):
    managed_world_id: ManagedWorldId


class NativeGraphPathsRequest(NativeGraphExplorerWorldRequest):
    native_world_id: NativeWorldId
    binding_version: Annotated[int, Field(gt=0)]
    revision_id: RevisionId


class NativeGraphExplorerGraphRequest(NativeGraphExplorerWorldRequest):
    compact: bool = False
    retained_only: bool = False


class NativeGraphExplorerMentionSearch(Closed):
    managed_world_id: ManagedWorldId
    query: Annotated[str, Field(min_length=2, max_length=120)]


class NativeGraphExplorerFindRequest(NativeGraphExplorerWorldRequest):
    query: Annotated[str, Field(min_length=2, max_length=120, pattern=r"\S")]


class NativeGraphExplorerObjectDraft(Closed):
    managed_world_id: ManagedWorldId
    native_world_id: NativeWorldId
    binding_version: int = Field(ge=1, strict=True)
    expected_revision_id: RevisionId
    operation_id: OperationId
    name: Annotated[str, Field(min_length=1, max_length=256)]
    object_kind: Literal["person", "location"]


class NativeGraphExplorerCreateRequest(NativeGraphExplorerObjectDraft):
    kind: Literal["create_object"]


class PlayerCharacterDraft(NativeGraphExplorerCreateRequest):
    """Internal draft for the Players sheet route."""

    object_kind: Literal["player_character"] = "player_character"


def saved_create_model(payload: dict) -> type[NativeGraphExplorerCreateRequest]:
    """Reopen a server-owned creation draft without widening the public API."""
    if payload.get("object_kind") == "player_character":
        return PlayerCharacterDraft
    return NativeGraphExplorerCreateRequest


class NativeGraphExplorerCreateAndConnectRequest(NativeGraphExplorerObjectDraft):
    kind: Literal["create_and_connect"]
    existing_id: NativeWorldId
    new_object_end: Literal["source", "target"]
    predicate: Annotated[str, Field(min_length=1, max_length=256)]


class NativeGraphExplorerConnectRequest(Closed):
    managed_world_id: ManagedWorldId
    native_world_id: NativeWorldId
    binding_version: int = Field(ge=1, strict=True)
    expected_revision_id: RevisionId
    operation_id: OperationId
    kind: Literal["connect"]
    source_id: NativeWorldId
    target_id: NativeWorldId
    predicate: Annotated[str, Field(min_length=1, max_length=256)]


NativeGraphExplorerPrepareRequest = Annotated[
    NativeGraphExplorerCreateRequest | NativeGraphExplorerConnectRequest
    | NativeGraphExplorerCreateAndConnectRequest,
    Field(discriminator="kind"),
]


class NativeGraphExplorerOperationRequest(Closed):
    managed_world_id: ManagedWorldId
    operation_id: OperationId


# Status checks may include the exact saved draft to check retry eligibility.
NativeGraphExplorerLookupRequest = (
    NativeGraphExplorerOperationRequest | NativeGraphExplorerPrepareRequest
)


def canonical_operation_id(value: str) -> str:
    try:
        parsed = str(UUID(value))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("operation_id must be a canonical UUID") from exc
    if parsed != value:
        raise ValueError("operation_id must be a lowercase canonical UUID")
    return parsed
