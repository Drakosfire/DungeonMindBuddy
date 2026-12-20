"""Hosted World deletion. No provider is installed until release qualification."""

from dataclasses import dataclass
from functools import partial
from typing import Annotated, Literal
from uuid import UUID

from anyio import to_thread
from fastapi import APIRouter, Body, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

from application_state.errors import ApplicationStateConflictError
from apps.live_control_server.services import hosted_native_graph_access as access
from apps.live_control_server.services.world_batch_confirmation import NativeDispatch, confirm_world_batch
from apps.live_control_server.services.world_batch_preview import NativePreview, preview_world_batch
from apps.live_control_server.services.world_batch_recovery import NativeReadback, recover_world_batch

router = APIRouter()


@dataclass(frozen=True)
class WorldDeletionProvider:
    preview: NativePreview
    dispatch: NativeDispatch
    readback: NativeReadback


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    world_ids: list[Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,62}$")]] = Field(min_length=1, max_length=64)

    @model_validator(mode="after")
    def distinct(self):
        if len(set(self.world_ids)) != len(self.world_ids):
            raise ValueError("Duplicate World")
        return self


class Preview(Selection):
    action: Literal["preview"]


class Operations(Selection):
    operation_ids: list[Annotated[str, Field(pattern=r"^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$")]] = Field(max_length=64)

    @model_validator(mode="after")
    def pairs(self):
        if len(self.operation_ids) != len(self.world_ids) or len(set(self.operation_ids)) != len(self.world_ids):
            raise ValueError("Expected one distinct operation per World")
        return self


class Recover(Operations):
    action: Literal["recover"]
    catalog_revisions: list[Annotated[str, Field(pattern=r"^[1-9][0-9]{0,18}$")]] = Field(max_length=64)

    @model_validator(mode="after")
    def revisions(self):
        if len(self.catalog_revisions) != len(self.world_ids):
            raise ValueError("Expected one reviewed revision per World")
        return self


class Confirm(Operations):
    action: Literal["confirm"]
    confirmation: str = Field(pattern=r"^[0-9a-f]{64}$")


@router.post("/world-containers/deletion")
async def world_deletion(body: Annotated[Preview | Confirm | Recover, Body(discriminator="action")],
                         request: Request, response: Response):
    if getattr(request.state, "hosted_world_collection", None) != {"owner_deletion": True}:
        raise access._denied()
    actor = access._hosted_subject(request)
    response.headers["Cache-Control"] = "no-store"
    provider = getattr(request.app.state, "world_deletion_provider", None)
    if not isinstance(provider, WorldDeletionProvider):
        raise HTTPException(503, detail={"code": "world_deletion_disabled"})
    try:
        allowed = await to_thread.run_sync(access._owner_world_candidates, actor)
        operations = None
        if isinstance(body, Operations):
            operations = dict(zip(body.world_ids, map(UUID, body.operation_ids), strict=True))
            if isinstance(body, Recover):
                reviewed = dict(zip(body.world_ids, map(int, body.catalog_revisions), strict=True))
                return await recover_world_batch(actor_subject=actor, operations=operations,
                                                 readback=provider.readback, allowed=allowed,
                                                 reviewed=reviewed)
        review = await to_thread.run_sync(partial(
            preview_world_batch, actor_subject=actor, world_ids=body.world_ids, allowed=allowed,
            preview=provider.preview, operations=operations,
        ))
        if isinstance(body, Preview):
            return review.display(actor)
        if review.unavailable:
            raise ApplicationStateConflictError("Selection changed")
        return await confirm_world_batch(actor_subject=actor, selection=review.eligible,
                                         confirmation=body.confirmation, dispatch=provider.dispatch,
                                         readback=provider.readback)
    except ApplicationStateConflictError:
        raise HTTPException(409, detail={"code": "world_review_changed"}) from None
    except Exception:
        raise HTTPException(503, detail={"code": "world_deletion_unavailable"}) from None
