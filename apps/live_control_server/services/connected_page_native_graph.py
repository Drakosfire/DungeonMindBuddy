"""Connected author declarations through existing native Core and WorldKeeper owners."""
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from functools import wraps
from hashlib import sha256

from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
from dungeonmind.application.vnext import get_prospective_publication
from dungeonmind.contracts.vnext.native_source import NativeTextEvidenceSpanRequestV1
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
from graph_memory.vnext.domain_runtime import GM_LABEL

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
    repo = repository or native.read_repository()
    require(document.current(repo, bound) is not None, "Convert the World to records before connecting a page")
    selected = [obj for obj in (intent.place, intent.person) if obj and obj.node_id]
    if selected:
        reader = identity.select(repo, bound, None)
        require(reader is not None, "The selected native identities have no readable World revision")
        for obj in selected:
            _, facts, _ = reader._subject(obj.node_id, include_campaigns=True)
            _check_identity(obj, facts)
            if obj == intent.person and "operates" in intent.relationships:
                require({a.value.term for a in facts
                         if a.predicate == "dnd5e:classification" and a.value.kind == "term_ref"}
                        == {"dnd5e:npc"}, "Operating a place requires an identified NPC")
        reader.check()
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
        from graph_memory.vnext.world_vocabulary import directed
        for index, predicate in enumerate(intent.relationships):
            operations.append(wk.CreateRelationship(predicate, *directed(predicate, person, place),
                                                     metadata(index)))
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
    used, missing = document._resolve(
        repo, document._selection(admitted, head), spans, allowed=lambda: document._allowed(bound),
    )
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
def prepare(root, state, intent, principal, declarations, *, authorize=None):
    require_native_graph_gm(principal)
    repo = native.repository()
    bound = native.binding(intent.world_id)
    packet = state['graph_request']
    prior = state['prepared']
    if packet is not None:
        require(packet['schema'] == PURPOSE and packet['binding'] == bound,
                'The retained page review or World binding changed')
    head = document.current(repo, bound)
    require(head is not None, "Convert the World to records before connecting a page")
    if prior:
        require(prior['envelope']['principal'] == principal.subject,
                'The connection review belongs to a different operator')
        if "document" in prior["native_prepared"]:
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
    require(validate_identities(intent, principal, repository=repo) == bound, "World binding changed")
    snapshot = _source(root, state)

    def authorize_source(world):
        require(world == intent.world_id, "Source World changed")
        authorize()

    guard = {"authorize_world": authorize_source} if authorize is not None else {}
    admitted = admit_native_world_source(root, state['page_id'],
        expected_revision=snapshot.loaded_revision, expected_body_sha256=snapshot.content_sha256, **guard)
    require(admitted.state == 'admitted' and admitted.world_id == intent.world_id
            and admitted.space_id == bound['native_world_id'] and admitted.document_id == state['page_id'],
            'The exact initial page source is not admitted to this native World')
    return _record_prepare(repo, root, state, intent, principal, declarations, bound, admitted, snapshot, authorize)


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
        if prepared.prepared_operations != desired.operations:
            # Signed pre-cutover operations may recover an exact prior commit only.
            if authorize is not None:
                authorize()
            saved = document.commit(repo, bound, encoded["document"], encoded["review"], None,
                                    PRODUCER, publication_id(intent), recover_only=True)
            require(saved is not None, "The reviewed page declarations changed")
            return _result(saved, bound)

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
    require(prepared.space_id == bound['native_world_id'] and prepared.producer == PRODUCER
            and prepared.prepared_change_id == prepared.dungeonmind_publication_id == publication_id(intent),
            'The prepared native connections differ from the reviewed intent')
    def check():
        require(native.binding(intent.world_id) == bound, "World binding changed")
        if authorize is not None:
            authorize()

    check()
    require(document.current(repo, bound) is not None, "Convert the World to records before confirming a page")
    saved = _committed(repo, intent, bound)
    require(saved is not None, "Refresh the page review after storage conversion")
    reader = native.read_repository()
    domain, profile = native.descriptors(reader, bound['native_world_id'], prepared.expected_parent_revision_id)
    result = transport.verify_saved_publication(
        reader, saved, prepared, domain, profile, check=check, confirmed_by=principal.subject,
    )
    check()
    return _result(result, bound)


def _result(result, bound):
    return {'committed': True, 'created_node_ids': {o.client_op_id:o.durable_object_id for o in result.object_results},
            'native_world_id': bound['native_world_id'], 'published_revision_id': result.child_revision_id,
            'publication_id': result.dungeonmind_publication_id, 'verified_result': jsonable_encoder(result)}
