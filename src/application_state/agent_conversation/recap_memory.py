"""A campaign-relative view over already authorized, revision-bound recap records."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RecapMemory(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    campaign_id: str = Field(min_length=1, pattern=r"^\S(.*\S)?$")
    boundary: Literal["before", "through"]
    session: int = Field(ge=1)

    def admits(self, campaign, session):
        return (
            campaign == self.campaign_id
            and type(session) is int
            and session > 0
            and (session < self.session or (session == self.session and self.boundary == "through"))
        )

    def source_pairs(self, items, presentation):
        """Intersect with the exact Core revision. Never derive dates from titles."""
        allowed = set()
        for item in items:
            revision = item.source_revision
            pair = (item.source_artifact.source_artifact_id, revision.source_revision_id)
            placement = presentation.get((*pair, revision.content_sha256))
            if placement and self.admits(placement[2], placement[1]):
                allowed.add(pair)
        return allowed

    def admits_catalog(self, catalog):
        from .native_corpus import NativePublishedRecapCatalogV1
        return isinstance(catalog, NativePublishedRecapCatalogV1) and self.admits(
            catalog.source.registered_campaign_id, catalog.source.session_scope
        )
