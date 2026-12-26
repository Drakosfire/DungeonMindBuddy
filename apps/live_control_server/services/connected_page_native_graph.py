"""Connected author declarations through existing native Core and WorldKeeper owners."""
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from functools import wraps
from hashlib import sha256

from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
from dungeonmind.application.vnext import (
    EntityReadService, get_prospective_publication, open_admitted_native_text,
    publish_native_source_evidence_extension,
)
from dungeonmind.contracts.vnext.native_source import NativeSourceEvidenceExtensionV1, NativeTextEvidenceSpanRequestV1
from fastapi.encoders import jsonable_encoder
from worldkeeper.application import contracts as wk

from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from apps.live_control_server.integrations.dungeonmind.native_world_source_admission import admit_native_world_source, NativeWorldSourceAdmissionError
from apps.live_control_server.integrations.worldkeeper import registry_standing_consumer as transport
from apps.live_control_server.integrations.dungeonmind.native_world_source_admission import bind_native_source_write
from apps.live_control_server.integrations.worldkeeper.record_graph_review import restore_document_review
from apps.live_control_server.services import automatic_record_document as document, automatic_record_identity as identity
from apps.live_control_server.services.automatic_markdown_commit import AutomaticPublicationPinChanged
from worldkeeper.integrations.dungeonmind.record_commit import RecordLookupUnavailable
from apps.live_control_server.services.agent_graph_auth import require_native_graph_gm
from apps.live_control_server.services.graph_object_authoring_prepare import sign_publication_intent, decode_publication_intent
from apps.live_control_server.services.workspace_document_registry import get_committed_page_snapshot
from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL

from dungeonmind.domain.errors import DungeonMindError
from worldkeeper.application.preparation import InvalidWorldChange
from worldkeeper.application.commit import (
    PreparedChangeIntegrityFailure, PreparedChangeStale, PreparedChangeConflict,
    CommitAuthorityIntegrityFailure, CommittedChangeOutcomeUnknown,
    CommittedChangeVerificationUnavailable, CommittedChangeVerificationIntegrityFailure,
)



class ConnectedLookupUnavailable(RuntimeError):
    status_code = 503


NATIVE_ERRORS = (ConnectedLookupUnavailable, DungeonMindError, NativeWorldSourceAdmissionError, InvalidWorldChange,
    PreparedChangeIntegrityFailure, PreparedChangeStale, PreparedChangeConflict,
    CommitAuthorityIntegrityFailure, CommittedChangeOutcomeUnknown,
    CommittedChangeVerificationUnavailable, CommittedChangeVerificationIntegrityFailure)

SCHEMA = 'dmb_connected_page_operation_v3'
PURPOSE = 'dmb_connected_page_native_review_v1'
PRODUCER = 'dungeonbuddy:connected-page-v1'
PERSON_CLASSES = {'dnd5e:npc', 'dungeonbuddy:character'}


class ConnectedGraphError(ValueError):
    status_code = 409


def require(condition, message):
    if not condition:
        raise ConnectedGraphError(message)


def _parent(prepared, context):
    try:
        transport.verify_prepared_parent(prepared, context)
    except ValueError as exc:
        raise ConnectedGraphError('The native Graph changed; retry the original page review') from exc


def publication_id(intent):
    return 'dmb-connected-page:v1:' + str(intent.operation_id)


def _checked(function):
    @wraps(function)
    def checked(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except RecordLookupUnavailable as exc:
            raise ConnectedLookupUnavailable("Retry the original page operation") from exc
        except ConnectedGraphError:
            raise
        except (ValueError, PermissionError) as exc:
            if hasattr(exc, "status_code"):
                raise
            raise ConnectedGraphError("Cannot verify the page graph. Retry the original operation.") from exc
    return checked


@_checked
def validate_identities(intent, principal, *, repository=None):
    require_native_graph_gm(principal)
    bound = native.binding(intent.world_id)
    selected = [obj for obj in (intent.place, intent.person) if obj and obj.node_id]
    if selected:
        repo = repository or native.read_repository()
        reader = identity.select(repo, bound, None)
        if reader is not None:
            for obj in selected:
                _, facts, _ = reader._subject(obj.node_id, include_campaigns=True)
                _check_identity(obj, facts)
            reader.check()
            return bound
        head = repo.get_head(bound['native_world_id'])
        require(head is not None, 'The selected native identities have no readable World revision')
        read, _, _, _ = native.read_context(repo, bound['native_world_id'], head.head_revision_id,
                                           None, principal.role, scope_mode='world')
        for obj in selected:
            entity = EntityReadService().get_complete_entity(read, obj.node_id)
            require(entity.found and entity.completeness.status == 'complete',
                    'An existing person or location is unavailable in this World')
            _check_identity(obj, entity.assertions)
    require(native.binding(intent.world_id) == bound, 'The World binding changed during identity review')
    return bound


def _check_identity(obj, facts):
    names = {a.value.value for a in facts if a.predicate == 'dnd5e:name'
             and a.value.kind == 'literal' and isinstance(a.value.value, str)}
    classes = {a.value.term for a in facts if a.predicate == 'dnd5e:classification'
               and a.value.kind == 'term_ref'}
    allowed = PERSON_CLASSES if obj.kind == 'npc' else {'dnd5e:location'}
    require(obj.label in names and bool(classes & allowed),
            'The selected native identity or classification changed; review it again')


def _source(root, state):
    selector = state['saved_source']
    snapshot = get_committed_page_snapshot(root, state['page_id'])
    require(snapshot.record.document_id == state['page_id']
            and snapshot.record.world_id == state['intent']['world_id']
            and selector['documentId'] == state['page_id']
            and snapshot.loaded_revision == selector['revision']
            and snapshot.content_sha256 == selector['contentSha256']
            and snapshot.markdown == state['initial_markdown'],
            'The created page has newer writing. It is retained; review it before publishing connections')
    return snapshot


def _intent(intent, packet, *, audience_schema):
    if audience_schema:
        model = wk.AudienceAssertionMetadata
        state = {"lifecycle": "active"}
    else:
        model = wk.AssertionMetadata
        state = {"standing": "established"}
    bindings = packet['extension_receipt']['bindings']
    evidence = {b['client_ref']: b['evidence_ref_id'] for b in bindings}
    def metadata(index=0):
        return model(
            scope=(), visibility=wk.Visibility('labels_any', (GM_LABEL,)),
            epistemic_basis='asserted', claim_mode='dungeonbuddy.claim:fact',
            evidence_ref_ids=(evidence[f'declaration:{index}'],), temporal_scope=wk.TemporalScope(kind='unknown'),
            **state)
    operations = []
    def endpoint(obj, key):
        facts = (wk.CreateFact(key+'.name', 'dnd5e:name', wk.LiteralFactValue(obj.label), metadata()),)
        if obj.node_id:
            # A mention adds its new authored source; it does not reclassify an
            # existing character or copy another assertion's qualifications.
            operations.append(wk.UseExisting(obj.node_id, facts))
            return wk.DurableObjectRef(obj.node_id)
        facts += (wk.CreateFact(key+'.kind', 'dnd5e:classification',
                               wk.TermRefFactValue('dnd5e:'+obj.kind), metadata()),)
        operations.append(wk.CreateObject(key, facts))
        return wk.ResultOf(key)
    place = endpoint(intent.place, 'place')
    if intent.person:
        person = endpoint(intent.person, 'person')
        for index, predicate in enumerate(intent.relationships):
            operations.append(wk.CreateRelationship(predicate, person, 'dungeonbuddy.custom:'+predicate,
                                                     place, metadata(index)))
    return wk.WorldChangeIntent(packet['binding']['native_world_id'], PRODUCER, tuple(operations))


def _committed(repo, intent, bound):
    return get_prospective_publication(bound['native_world_id'], publication_id(intent), repository=repo)


def _spans(snapshot, declarations):
    raw = snapshot.markdown.encode()
    blocks = raw.split(b'\n\n')
    offset = len(blocks[0]) + 2
    spans = []
    for index, sentence in enumerate(declarations):
        quote = sentence.encode()
        require(blocks[index+1] == quote, 'The initial declaration interval changed')
        spans.append(dict(client_ref=f'declaration:{index}', evidence_role='support',
            start_byte=offset, end_byte=offset+len(quote), expected_slice_sha256=sha256(quote).hexdigest()))
        offset += len(quote) + 2
    return spans


def _fence(root, state, bound, authorize):
    snapshot = _source(root, state)

    def check(world, space):
        require(world == bound["managed_world_id"] and space == bound["native_world_id"],
                "Connected page binding changed")
        if authorize is not None:
            authorize()

    return bind_native_source_write(
        root, state["page_id"], expected_revision=snapshot.loaded_revision,
        expected_body_sha256=snapshot.content_sha256, expected_campaign_id=snapshot.record.world_id,
        authorize_world=check,
    )


def _record_prepare(repo, root, state, intent, principal, declarations, bound, admitted, snapshot, authorize):
    spans = tuple(NativeTextEvidenceSpanRequestV1(**row) for row in _spans(snapshot, declarations))
    with _fence(root, state, bound, authorize)():
        context, ids = document.register(repo, admitted, spans, bound, document.current(repo, bound))
    head = document.current(repo, bound)
    require(head is not None and (head.revision_id, head.source_epoch)
            == (context["revision_id"], context["source_epoch"]), "Page graph changed during preparation")
    require(validate_identities(intent, principal, repository=repo) == bound, "World binding changed")
    used, missing = document._resolve(repo, bound, document._selection(admitted, head), spans)
    require(not missing and set(used.values()) == ids, "Page support changed during preparation")
    bindings = [{"client_ref": span.client_ref, "evidence_ref_id": used[span.client_ref]} for span in spans]
    packet = {"schema": PURPOSE, "binding": bound, "extension_receipt": {"bindings": bindings}}
    audience = head.graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA
    desired = _intent(intent, packet, audience_schema=audience)
    prepared = document.prepare(repo, bound, context, publication_id(intent), desired, ids)
    require(document.current(repo, bound) == head, "Page graph changed during preparation")
    state["graph_request"] = packet
    encoded = {"document": context, "review": prepared, "audience": audience}
    return _review(principal, bound, intent, state, encoded, datetime.now(UTC))


def _recover_record(repo, bound, intent, prior):
    encoded = prior["native_prepared"]
    try:
        return document.commit(repo, bound, encoded["document"], encoded["review"], None, PRODUCER,
                               publication_id(intent), recover_only=True) is not None
    except AutomaticPublicationPinChanged:
        return False


@_checked
def prepare(root, state, intent, principal, declarations, persist, *, authorize=None):
    require_native_graph_gm(principal)
    repo = native.repository()
    bound = native.binding(intent.world_id)
    packet = state['graph_request']
    prior = state['prepared']
    head = document.current(repo, bound)
    if prior:
        require(prior['envelope']['principal'] == principal.subject,
                'The connection review belongs to a different operator')
        require(packet['binding'] == bound, 'The reviewed World binding changed')
        if "document" in prior["native_prepared"]:
            require(head is not None, "The reviewed storage changed")
            signed = decode_publication_intent(prior["confirm_token"], allow_expired_recovery=True)
            require(signed == prior["envelope"] and signed["prepared_digest"] == transport.digest(prior["native_prepared"])
                    and signed["intent_sha256"] == state["intent_sha256"] and signed["binding"] == bound
                    and signed["operation_id"] == str(intent.operation_id) and signed["schema"] == PURPOSE,
                    "The signed page review changed")
            context = prior["native_prepared"]["document"]
            if _recover_record(repo, bound, intent, prior) or (
                (context["revision_id"], context["source_epoch"]) == (head.revision_id, head.source_epoch)
                and datetime.fromisoformat(signed["expires_at"]) > datetime.now(UTC)
            ):
                return prior
        elif _committed(repo, intent, bound) is not None:
            return prior
        elif head is None:
            snapshot_head = repo.get_head(bound['native_world_id'])
            prepared = transport.decode_prepared(prior['native_prepared'])
            if (snapshot_head and snapshot_head.head_revision_id == prepared.expected_parent_revision_id
                    and datetime.fromisoformat(prior['envelope']['expires_at']) > datetime.now(UTC)):
                return prior
    require(validate_identities(intent, principal, repository=repo) == bound, "World binding changed")
    snapshot = _source(root, state)
    if packet is None or head is not None:
        def authorize_source(world):
            require(world == intent.world_id, "Source World changed")
            authorize()

        guard = {"authorize_world": authorize_source} if authorize is not None else {}
        admitted = admit_native_world_source(root, state['page_id'],
            expected_revision=snapshot.loaded_revision, expected_body_sha256=snapshot.content_sha256, **guard)
        require(admitted.state == 'admitted' and admitted.world_id == intent.world_id
                and admitted.space_id == bound['native_world_id'] and admitted.document_id == state['page_id'],
                'The exact initial page source is not admitted to this native World')
        if head is not None:
            return _record_prepare(repo, root, state, intent, principal, declarations, bound, admitted, snapshot, authorize)
        context, _ = native.access_context(repo, bound['native_world_id'])
        spans = _spans(snapshot, declarations)
        extension = NativeSourceEvidenceExtensionV1(
            space_id=bound['native_world_id'], extension_id=publication_id(intent)+':source',
            original_admission_id=admitted.admission_id, source_artifact_id=admitted.source_artifact_id,
            source_revision_id=admitted.source_revision_id, expected_body_sha256=admitted.body_sha256,
            expected_parent_revision_id=context['revision_id'], expected_source_authority_epoch=context['source_epoch'],
            created_at=datetime.now(UTC), spans=spans)
        packet = {'schema': PURPOSE, 'binding': bound, 'admission': admitted.model_dump(mode='json'),
                  'extension_request': extension.model_dump(mode='json'), 'extension_receipt': None}
        state['graph_request'] = packet
        persist(state)
    require(packet['schema'] == PURPOSE and packet['binding'] == bound, 'The retained native connection request changed')
    if packet['extension_receipt'] is None:
        extension = NativeSourceEvidenceExtensionV1.model_validate(packet['extension_request'])
        prior_extension = repo.get_native_source_evidence_extension_receipt(extension.space_id, extension.extension_id)
        if prior_extension is None:
            context, _ = native.access_context(repo, bound['native_world_id'])
            extension = extension.model_copy(update={
                'expected_parent_revision_id': context['revision_id'],
                'expected_source_authority_epoch': context['source_epoch']})
            packet['extension_request'] = extension.model_dump(mode='json')
            persist(state)
        domain, profile = native.descriptors(repo, bound['native_world_id'], extension.expected_parent_revision_id)
        if authorize is not None:
            authorize()
        receipt = publish_native_source_evidence_extension(repository=repo, request=extension,
            domain_contract=domain, semantic_profile=profile, audience_labels=(GM_LABEL, PLAYER_LABEL))
        packet['extension_receipt'] = receipt.model_dump(mode='json')
        persist(state)
    context, access = native.access_context(repo, bound['native_world_id'])
    domain, profile = native.descriptors(repo, bound['native_world_id'], context['revision_id'])
    desired = _intent(
        intent, packet, audience_schema=access.parsed.graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA,
    )
    now = datetime.now(UTC)
    prepared = transport.runtime(repo, domain, profile, now=now, operation_id=publication_id(intent)).prepare_change(desired)
    _parent(prepared, context)
    require(prepared.prepared_operations == desired.operations, 'Native preparation changed the reviewed connections')
    require(native.binding(intent.world_id) == bound, 'The World binding changed during preparation')
    encoded = transport.encode_prepared(prepared)
    return _review(principal, bound, intent, state, encoded, now)


def _review(principal, bound, intent, state, encoded, now):
    envelope = dict(schema=PURPOSE, purpose=PURPOSE, principal=principal.subject, binding=bound,
                    operation_id=str(intent.operation_id), intent_sha256=state['intent_sha256'],
                    prepared_digest=transport.digest(encoded), expires_at=(now+timedelta(hours=1)).isoformat())
    return {'confirm_token': sign_publication_intent(envelope), 'envelope': envelope, 'native_prepared': encoded,
            'assertions_preview': [{'summary': f'Connect this page to {intent.place.label}'}]
                + [{'summary': f'{intent.person.label} {p} {intent.place.label}'} for p in intent.relationships]}


@_checked
def confirm(root, state, intent, principal, *, authorize=None):
    require_native_graph_gm(principal)
    review, packet = state['prepared'], state['graph_request']
    signed = decode_publication_intent(review['confirm_token'], allow_expired_recovery=True)
    require(signed == review['envelope'] and signed['schema'] == PURPOSE
            and signed['principal'] == principal.subject and signed['operation_id'] == str(intent.operation_id)
            and signed['intent_sha256'] == state['intent_sha256']
            and signed['prepared_digest'] == transport.digest(review['native_prepared']),
            'The native connection confirmation differs from its exact review')
    bound = native.binding(intent.world_id)
    require(bound == signed['binding'] == packet['binding'], 'The reviewed World binding changed')
    repo = native.repository()
    encoded = review['native_prepared']
    if "document" in encoded:
        require(document.current(repo, bound) is not None, "The reviewed storage changed")
        prepared = restore_document_review(encoded["review"])
        desired = _intent(intent, packet, audience_schema=encoded["audience"])
        require(prepared.prepared_operations == desired.operations, "The reviewed page declarations changed")

        @contextmanager
        def first_commit():
            decode_publication_intent(review["confirm_token"])
            with _fence(root, state, bound, authorize)():
                require(validate_identities(intent, principal, repository=repo) == bound, "World binding changed")
                yield

        if authorize is not None:
            authorize()
        result = document.commit(repo, bound, encoded["document"], encoded["review"], first_commit,
                                 PRODUCER, publication_id(intent), confirmed_by=principal.subject)
        return _result(result, bound)
    prepared = transport.decode_prepared(encoded)
    desired = _intent(intent, packet, audience_schema=encoded['schema'] == transport.AUDIENCE_CODEC)
    require(prepared.space_id == bound['native_world_id'] and prepared.producer == PRODUCER
            and prepared.prepared_change_id == prepared.dungeonmind_publication_id == publication_id(intent)
            and prepared.prepared_operations == desired.operations,
            'The prepared native connections differ from the reviewed intent')
    if _committed(repo, intent, bound) is None:
        require(document.current(repo, bound) is None, "Refresh the page review after storage conversion")
        decode_publication_intent(review['confirm_token'])
        _source(root, state)
        validate_identities(intent, principal, repository=repo)
        context, access = native.access_context(repo, bound['native_world_id'])
        _parent(prepared, context)
        for witness in prepared.evidence_witnesses:
            opened = open_admitted_native_text(access, witness.evidence_ref_id)
            require(opened.status == 'available'
                    and opened.source_artifact_id == packet['admission']['source_artifact_id']
                    and opened.source_revision_id == packet['admission']['source_revision_id'],
                    'The exact authored source evidence is unavailable')
        require(repo.open_native_source_view(bound['native_world_id']).epoch == context['source_epoch'],
                'Source authority changed during confirmation; retry the original request')
    domain, profile = native.descriptors(repo, bound['native_world_id'], prepared.expected_parent_revision_id)
    runtime = transport.runtime(repo, domain, profile, now=prepared.prepared_at,
                                operation_id=publication_id(intent))
    if authorize is not None:
        authorize()
    result = runtime.commit_prepared_change(prepared, confirmed_by=principal.subject)
    return _result(result, bound)


def _result(result, bound):
    return {'committed': True, 'created_node_ids': {o.client_op_id:o.durable_object_id for o in result.object_results},
            'native_world_id': bound['native_world_id'], 'published_revision_id': result.child_revision_id,
            'publication_id': result.dungeonmind_publication_id, 'verified_result': jsonable_encoder(result)}
