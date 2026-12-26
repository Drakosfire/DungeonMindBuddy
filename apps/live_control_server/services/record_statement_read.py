"""Discover statements from one subject's admitted links at a retained revision."""

from contextlib import contextmanager

from dungeonmind.domain.errors import DungeonMindError
from dungeonmind.infrastructure.postgres.record_entity import open_record_object_if_active
from dungeonmind.infrastructure.postgres.record_head import RecordHead

from application_state.errors import ApplicationStateError

from ..integrations.dungeonmind import native_registry_source as native
from ..models.native_graph_inspection import InspectionPin
from . import source_statements as service
from .hosted_native_graph_access import HostedGuestGraphPrincipal, require_explorer_access, require_guest_read_access
from .native_graph_record_assertion import _options


class RecordStatements:
    """Keep one authorization scope across independently opened evidence views."""

    def __init__(self, repo, bound, principal, pin, *, require_access=require_explorer_access):
        self.require_access = require_access
        self.repo = repo
        self.bound = bound
        self.principal = principal
        self.pin = pin
        self.epoch = None
        self.identity = None
        self.passages = {}
        self.roles = {}
        self.documents = {}

    def _sources(self, space, sources):
        projected = native.project_current_document_sources(space, sources)
        for source, result in zip(sources, projected, strict=True):
            artifact, revision, origin = source
            if origin is not None:
                key = (artifact.source_artifact_id, revision.source_revision_id)
                if self.documents.setdefault(key, (source, result)) != (source, result):
                    raise PermissionError("Document authority changed")
        return projected

    @contextmanager
    def open_object(self, key, *, revision=None):
        pin = self.pin if revision is None else self.pin.model_copy(update={"revision_id": revision})
        options = _options(self.bound, pin, self.principal, key, require_access=self.require_access)
        options["source_projection"] = self._sources
        with open_record_object_if_active(
            self.repo.record_database, entity_id=key, expand_related=False, **options
        ) as selected:
            if selected is not None:
                result = selected.complete
                identity = result.identity
                access = selected.support
                if (
                    (identity.space_id, identity.revision_id, identity.entity_id)
                    != (pin.native_world_id, pin.revision_id, key)
                    or (access.space_id, access.revision_id) != (pin.native_world_id, pin.revision_id)
                    or result.found != (result.entity is not None)
                    or (result.found and result.entity.entity_id != key)
                ):
                    raise PermissionError("Different object selected")
                if self.epoch is None:
                    self.identity = access.parsed.identity
                    self.epoch = access.source_view.epoch
                if access.source_view.epoch != self.epoch:
                    raise PermissionError("Source authority changed")
            yield selected

    def allowed(self):
        self.require_access(self.principal, self.pin.managed_world_id)
        return native.binding(self.pin.managed_world_id) == self.bound

    def _remember(self, access, evidence_id, *, reader=None):
        # Keep only the verified passage. The scoped source view expires
        # when the statement transaction closes.
        passage = (reader or service._open_statement_passage)(access, evidence_id)
        if self.passages.setdefault(evidence_id, passage) != passage:
            raise PermissionError("Selected passage changed")
        return passage

    def selected_bundle(self, key):
        return self.bundle(key, open_passage=self._remember)

    def bundle(self, key, *, revision=None, open_passage=service._open_statement_passage):
        with self.open_object(key, revision=revision) as selected:
            if selected is None:
                raise PermissionError("Statement storage changed")
            return self._checked(key, selected, open_passage)

    def _checked(self, key, selected, open_passage):
        checked = service._checked_bundle(
            self.repo, self.pin.native_world_id, selected.support.revision_id, self.pin.campaign_id,
            key, selected.complete, selected.support, open_passage, converted_access=self.allowed,
        )
        roles = service._statement_roles(selected.complete, key)
        if self.roles.setdefault(key, roles) != roles:
            service._refuse("statement_receipt_invalid", "Selected roles differ from original statement")
        return checked

    def check_release(self):
        # Current host policy can change even when Core's epoch stays fixed.
        space = self.pin.native_world_id
        if self.documents:
            sources, expected = zip(*self.documents.values(), strict=True)
            if tuple(native.project_current_document_sources(space, sources)) != expected:
                raise PermissionError("Document authority changed")
        if self.repo.open_native_source_view(space).epoch != self.epoch:
            raise PermissionError("Source authority changed")
        if not self.allowed():
            raise PermissionError("World binding changed")


@contextmanager
def open_subject(repo, bound, principal, managed_world_id, revision, campaign, entity_id):
    """Only snapshot storage or an alternate repository may use the full reader."""
    if type(repo) not in (native._GraphRepository, native.GraphReadRepository):
        yield None
        return
    try:
        if bound.get("managed_world_id") != managed_world_id:
            raise PermissionError("World binding differs")
        pin = InspectionPin(
            managed_world_id=managed_world_id, native_world_id=bound["native_world_id"],
            binding_version=bound["binding_version"], revision_id=revision,
            scope_mode="campaign", campaign_id=campaign,
        )
        records = RecordStatements(repo, bound, principal, pin)
        with records.open_object(entity_id) as selected:
            subject = selected.complete if selected is not None else None
        if subject is not None:
            yield records, subject
            records.check_release()
            return
    except (ApplicationStateError, PermissionError, DungeonMindError) as exc:
        raise service.StatementError("statement_read_unavailable", "Subject access unavailable") from exc
    yield None


def plan_records(repo, authority, principal, *, campaign=None):
    """Bind one selected read to the query or its statement's narrower campaign."""
    world, space = authority.managed_world_id, authority.native_world_id
    pin = InspectionPin(
        managed_world_id=world, native_world_id=space, binding_version=authority.binding_version,
        revision_id=authority.revision_id, scope_mode="campaign" if campaign else authority.scope_mode,
        campaign_id=campaign or authority.campaign_id,
    )
    bound = native.binding(world)
    if (bound["managed_world_id"], bound["native_world_id"], bound["binding_version"]) != (
        world, space, pin.binding_version,
    ):
        raise ValueError("Graph binding differs from selected query")
    # The authored read can already hold the guest session row for update.
    # Revalidate the session without taking a second lock on that same row.
    require_access = require_guest_read_access if isinstance(principal, HostedGuestGraphPrincipal) else require_explorer_access
    return RecordStatements(repo, bound, principal, pin, require_access=require_access)


def plan_selection(context, match, principal, open_passage):
    """Read an authorized statement and retain its exact verified passage."""
    from functools import partial
    from .native_statement_answer_context import authority as descriptor

    repo = context.repository
    if type(repo) not in (native._GraphRepository, native.GraphReadRepository):
        return None
    authority = context.query.authority
    if authority.scope_mode == "campaign" and authority.campaign_id != match.campaign_id:
        raise ValueError("Statement campaign differs from selected query")
    records = plan_records(repo, authority, principal, campaign=match.campaign_id)
    pin = records.pin
    with records.open_object(match.statement_id) as selected:
        if selected is None:
            if isinstance(context.pinned, RecordHead):
                raise ValueError("Statement storage changed")
            return None
        if isinstance(context.pinned, RecordHead):
            head = context.pinned
            expected = head.space_id, head.revision_id, head.source_epoch
        else:
            access = context.pinned[1]
            expected = access.space_id, access.revision_id, access.source_view.epoch
        if (descriptor(records.identity.domain_contract_ref, "domain") != authority.domain_ref.model_dump()
                or descriptor(records.identity.semantic_profile_ref, "profile") != authority.profile_ref.model_dump()):
            raise ValueError("Statement descriptors differ from selected query")
        if (expected != (pin.native_world_id, pin.revision_id, records.epoch)
                or records.epoch < authority.acquisition_epoch):
            raise ValueError("Statement source authority differs from selected query")
        bundle = records._checked(match.statement_id, selected, partial(records._remember, reader=open_passage))
    return records, bundle
