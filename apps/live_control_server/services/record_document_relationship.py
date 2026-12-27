"""Save the selected text and reviewed relationship in a single record revision."""

from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
from dungeonmind.infrastructure.postgres.record_extension import RecordExtensionCommand
from dungeonmind.infrastructure.postgres.record_extension_routing import resolve_record_extension_if_active
from dungeonmind.infrastructure.postgres.record_identity import read_record_identities
from worldkeeper.application.preparation import WorldChangePreparer
from worldkeeper.integrations.dungeonmind.record_prepare import DungeonMindRecordPreparationAuthority

from ..integrations.dungeonmind import native_registry_source as native
from ..integrations.dungeonmind import native_world_source_admission as source
from ..integrations.dungeonmind.vnext_complete_object import (
    VNextCompleteObjectProjectionError, world_object_display_values,
)
from . import automatic_record_document as document
from .graph_object_authoring_prepare import GraphObjectAuthoringError


def _ids(request):
    return frozenset(e.node_id for e in (request.source, request.target) if e.node_id)


def identities(repo, bound, head, request):
    ids = _ids(request)
    labels = frozenset(e.label for e in (request.source, request.target) if not e.node_id)
    predicate = "dnd5e:name"
    matches = read_record_identities(
        repo.record_database, space_id=head.space_id, revision_id=head.revision_id,
        name_predicate=predicate, entity_ids=ids, labels=labels,
        authorize=lambda _, *args: args == (head.space_id, head.revision_id, predicate, ids, labels)
        and document._allowed(bound),
        project=document.projection, source_projection=native.project_current_document_sources,
    )
    rows = []
    for match in matches:
        key = match.entity.entity_id
        aliases = [a.alias_text for a in match.aliases]
        try:
            label, kind, _ = world_object_display_values(match.assertions, key)
            selectable = True
        except VNextCompleteObjectProjectionError:
            label, kind, selectable = f"Unresolved identity · {key}", "entity", False
            aliases.extend(
                a.value.value for a in match.assertions
                if a.subject_entity_id == key and a.predicate == predicate
                and isinstance(getattr(a.value, "value", None), str)
            )
        rows.append(dict(node_id=key, label=label, kind=kind, aliases=aliases, selectable=selectable))
    return rows


def _resolve(repo, bound, extension, authorize):
    def check(_, selected):
        authorize()
        return selected == extension and selected.space_id == bound["native_world_id"] and document._allowed(bound)

    return resolve_record_extension_if_active(
        repo.record_database, request=extension, authorize=check, project=document.projection,
        source_projection=native.project_current_document_sources,
    )


def prepare(repo, bound, head, request, predicate, extension):
    from .graph_document_relationship import native_relationship_intent

    writer = _resolve(repo, bound, extension, lambda: None)
    if not isinstance(writer, RecordExtensionCommand):
        raise ValueError("Passage operation already used or storage changed")
    ids = _ids(request)
    preview = writer.preview(
        repo.record_database, entity_ids=ids,
        authorize=lambda _, lookup: lookup.entity_ids == ids and document._allowed(bound),
    )
    evidence, = preview.dependencies.evidence
    change = native_relationship_intent(
        request, space_id=head.space_id, predicate=predicate, evidence_ref_id=evidence.evidence_ref_id,
        audience_schema=head.graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA,
    )
    policy = document.projection(head)
    authority = DungeonMindRecordPreparationAuthority(
        lambda **_: preview, head.revision_id, preview.source_intent,
    )
    prepared = WorldChangePreparer(
        authority=authority, domain_contract=policy.domain_contract,
        semantic_profile=policy.semantic_profile, clock=lambda: extension.created_at,
        prepared_id_factory=lambda: extension.extension_id,
    ).prepare_change(change)
    if prepared.prepared_operations != change.operations or document.current(repo, bound) != head:
        raise ValueError("Review the current page and graph again")
    return prepared


def publish(repo, bound, root, request, extension, *, first_save, authorize_world):
    def authorize():
        if authorize_world is not None:
            authorize_world()
        document._allowed(bound)

    writer = _resolve(repo, bound, extension, authorize)
    if writer is None:
        raise ValueError("Relationship storage changed")
    if isinstance(writer, RecordExtensionCommand):
        db = repo.record_database
        intent = writer.prepare(db)
        receipt = writer.read(db, intent)
        if receipt is None and first_save is not None:
            first_save()

            def guard(world, space):
                if (world, space) != (request.world_id, extension.space_id):
                    raise ValueError("Relationship binding changed")
                authorize()

            selector = request.document_source
            try:
                fence = source.bind_native_source_write(
                    root, selector.document_id, expected_revision=selector.revision,
                    expected_body_sha256=selector.content_sha256, expected_campaign_id=request.world_id,
                    authorize_world=guard,
                )
                with fence():
                    writer.dispatch(db, intent)
            except source.NativeWorldSourceAdmissionError as exc:
                raise GraphObjectAuthoringError(str(exc), code=exc.code, status_code=exc.status_code) from exc
            receipt = writer.read(db, intent)
    else:
        receipt = writer
    authorize()
    if receipt is None or receipt.extension_id != extension.extension_id or not receipt.result_bindings:
        raise ValueError("Relationship save could not be verified")
    return receipt
