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
        allowed, unplaced = set(), set()
        for item in items:
            revision = item.source_revision
            pair = (item.source_artifact.source_artifact_id, revision.source_revision_id)
            placement = presentation.get((*pair, revision.content_sha256))
            if not placement or not placement[2] or type(placement[1]) is not int:
                unplaced.add(pair)
            elif self.admits(placement[2], placement[1]):
                allowed.add(pair)
        return allowed, unplaced

    def admits_catalog(self, catalog):
        from .native_corpus import NativePublishedRecapCatalogV1
        return isinstance(catalog, NativePublishedRecapCatalogV1) and self.admits(
            catalog.source.registered_campaign_id, catalog.source.session_scope
        )

    def require_offer(self, events, query, candidates):
        """Validate the actual offer again during admission and retained replay."""
        from hashlib import sha256
        from .native_corpus import NativeBodySearchObservedV1, native_body_handle, native_corpus_search_handle

        search = next((e for e in events if isinstance(e, NativeBodySearchObservedV1)), None)
        if search is None:
            allowed = {native_corpus_search_handle(sha256(query.encode()).hexdigest())}
        else:
            allowed = {
                native_body_handle(c.catalog_sha256, part.section_id)
                for c in search.catalogs if self.admits_catalog(c)
                for part in c.sections if search.permits_read(c.catalog_sha256, part.section_id)
            }
        if any(row.handle not in allowed for row in candidates):
            raise ValueError("Offer outside historical recap scope")
