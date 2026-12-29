"""Query one retained graph using the existing authorized PostgreSQL readers."""

from dataclasses import dataclass

from dungeonmind.domain.errors import DungeonMindError
from dungeonmind.infrastructure.postgres.record_assertion import open_record_assertions_if_active
from dungeonmind.infrastructure.postgres.record_entity import (
    read_record_entity_claims_if_active,
    read_record_entity_if_active,
)
from dungeonmind.infrastructure.postgres.record_head import RecordHead, read_retained_record_metadata_if_active
from dungeonmind.infrastructure.postgres.record_search import read_record_search_if_active
from dungeonmind.infrastructure.postgres.record_source_catalog import open_record_source_catalog_if_active
from dungeonmind.infrastructure.postgres.vnext_sources import SourceLocalReadProjection

from application_state.errors import ApplicationStateError

from ..integrations.dungeonmind import native_registry_source as native
from ..models.native_graph_inspection import InspectionPin
from .native_graph_record_assertion import _project
from .record_statement_read import RecordStatements, plan_records


def _metadata(records):
    pin = records.pin
    return read_retained_record_metadata_if_active(
        records.repo.record_database, space_id=pin.native_world_id, revision_id=pin.revision_id,
        authorize=lambda _, space, revision: (
            (space, revision) == (pin.native_world_id, pin.revision_id) and records.allowed()
        ),
    )


def discovery(repo, binding, principal, revision, scope, campaign, *, enter_read_scope=None):
    if type(repo) not in (native._GraphRepository, native.GraphReadRepository):
        return None
    world = binding.managed_world_id
    if getattr(principal, "managed_world_id", world) != world:
        raise ValueError("Graph principal belongs to another World")
    pin = InspectionPin(
        managed_world_id=world, native_world_id=binding.native_world_id,
        binding_version=binding.binding_version, revision_id=revision,
        scope_mode=scope, campaign_id=campaign,
    )
    records = plan_records(repo, pin, principal)
    if enter_read_scope is not None:
        enter_read_scope(records.repo.record_database.reuse_record_read_connection())
    head = _metadata(records)
    if head is None:
        return None
    if (head.space_id, head.revision_id) != (pin.native_world_id, revision):
        raise ValueError("Graph discovery received a different revision")
    records.epoch = head.source_epoch
    return RecordDiscovery(records, head)


@dataclass(frozen=True)
class RecordDiscovery:
    """Pin all short indexed reads to one revision and one source epoch.

    Core validates each selection before projecting it. The caller must check
    retention, document policy and the current World binding again at release.
    """
    records: RecordStatements
    head: RecordHead

    def _authorize(self, *expected):
        def check(_connection, space, revision, *selected):
            return ((space, revision, selected) == (self.head.space_id, self.head.revision_id, expected)
                    and self.records.allowed())
        return check

    def _projection(self, head):
        if head != self.head:
            raise ValueError("Graph discovery authority changed")
        return _project(self.records.pin, self.records.principal, head)

    def _options(self, *selection):
        return dict(
            space_id=self.head.space_id, revision_id=self.head.revision_id,
            authorize=self._authorize(*selection), project=self._projection,
            source_projection=self.records._sources,
        )

    def source_access(self):
        """Preserve the independent GM source scope for graph-only callers."""
        projection = self._projection(self.head)
        access = open_record_source_catalog_if_active(
            self.records.repo, space_id=self.head.space_id, revision_id=self.head.revision_id,
            authorize=self._authorize(), domain_contract=projection.domain_contract,
            audience_labels=(native.GM_LABEL, native.PLAYER_LABEL),
        )
        if access is None:
            raise ValueError("Graph storage changed during discovery")
        return access

    def search_entities(self, query, *, limit=20):
        from .plan_source_turn import _selective_plan_fact_cache

        options = self._options(query, limit)
        # Document, map, and recap decisions are made per source. The release
        # check still verifies every source used by the query.
        options["source_projection"] = SourceLocalReadProjection(self.records._sources)
        result = read_record_search_if_active(
            self.records.repo.record_database, query=query, limit=limit,
            fact_cache=_selective_plan_fact_cache(), **options
        )
        if result is None or (result.identity.space_id, result.identity.revision_id) != (
            self.head.space_id, self.head.revision_id
        ):
            raise ValueError("Graph search lost its pinned revision")
        return result

    def entity(self, key, *, complete=True):
        row = read_record_entity_if_active(
            self.records.repo.record_database, entity_id=key, complete=complete, **self._options(key)
        )
        if row is None or (
            (row.identity.space_id, row.identity.revision_id, row.identity.entity_id)
            != (self.head.space_id, self.head.revision_id, key)
            or row.found != (row.entity is not None)
            or (row.entity is not None and row.entity.entity_id != key)
        ):
            raise ValueError("Graph discovery received a different entity")
        return row

    def get_entity_claims(self, keys):
        from .plan_source_turn import _selective_plan_fact_cache

        keys = tuple(keys)
        rows = read_record_entity_claims_if_active(
            self.records.repo.record_database, entity_ids=keys,
            fact_cache=_selective_plan_fact_cache(), **self._options(keys)
        )
        if rows is None or len(rows) != len(keys):
            raise ValueError("Graph discovery lost its entity claims")
        for key, row in zip(keys, rows, strict=True):
            identity = row.identity
            if (identity.space_id, identity.revision_id, identity.entity_id) != (
                self.head.space_id, self.head.revision_id, key
            ):
                raise ValueError("Graph discovery received different entity claims")
        return rows

    def get_assertions_evidence(self, ids):
        keys = tuple(ids)
        with open_record_assertions_if_active(
            self.records.repo.record_database, assertion_ids=keys, **self._options(keys)
        ) as opened:
            pin = self.head.space_id, self.head.revision_id
            if (opened is None or opened.support.source_view.epoch != self.head.source_epoch
                    or (opened.support.space_id, opened.support.revision_id) != pin):
                raise ValueError("Graph discovery lost its evidence scope")
            for key, result in zip(keys, opened.results, strict=True):
                if ((result.identity.space_id, result.identity.revision_id) != pin
                        or result.requested_assertion_id != key
                        or (result.assertion is not None and result.assertion.assertion_id != key)):
                    raise ValueError("Graph discovery received different evidence")
            return opened.results

    def check_release(self):
        if _metadata(self.records) != self.head:
            raise ValueError("Graph discovery lost its retained revision")
        self.records.check_release()


def hop_rows(context, node_ids):
    head = context.pinned
    try:
        records = plan_records(context.repository, context.query.authority, context.principal)
        records.epoch = head.source_epoch
        reader = RecordDiscovery(records, head)
        rows = tuple(reader.entity(key, complete=False) for key in node_ids)
        reader.check_release()
        return rows
    except (ApplicationStateError, PermissionError, DungeonMindError, ValueError):
        return ()
