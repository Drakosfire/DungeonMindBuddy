"""Manual Save through real HTTP, acceptance journal and APP; synthetic DMS IO."""
from copy import deepcopy
from types import SimpleNamespace
from uuid import uuid4
import pytest
from tests.test_world_mechanics_associations import prepared
from tests.application_state.test_world_catalog_postgres import stamp_dsn
from apps.live_control_server.services import statblock_saved_revision as service
from apps.live_control_server.services.threat_draft_store import get_threat_draft
from apps.live_control_server.integrations.dungeonmind_statblocks.models import ExactRevisionResourceV1
from apps.live_control_server.integrations.dungeonmind_statblocks.generated import ValidationResponseV1
from apps.live_control_server.integrations.dungeonmind_statblocks.definition_digest import source_definition_digest_from_body,canonicalize_definition_dict
from apps.live_control_server.integrations.dungeonmind_statblocks.errors import downstream_timeout,downstream_conflict


@pytest.fixture
def revision_case(prepared,monkeypatch):
    p=prepared
    class DMS:
        def __init__(self):
            self.versions={p.revision.revision_id:p.revision};self.keys={};self.appends=0;self.timeout=False
        def get_exact_revision(self,sb,rev):return self.versions[rev]
        def validate_definition(self,body):
            definition=body.definition.model_dump(mode='json') if hasattr(body,'definition') else body['definition']
            digest=source_definition_digest_from_body(definition)
            receipt=p.revision.validation_receipt.model_copy(update={'definition_digest':digest})
            return ValidationResponseV1(definition_digest=digest,validation_receipt=receipt)
        def append_revision(self,sb,body):
            key=body['idempotency_key']
            if key in self.keys:
                assert self.keys[key][0]==body
                return self.keys[key][1]
            if body['parent_revision_id']!=list(self.versions)[-1]:
                raise downstream_conflict('stale',error_code='stale_parent_revision')
            self.appends+=1
            definition=body['definition'];digest=source_definition_digest_from_body(definition)
            raw=p.revision.model_dump(mode='json')|dict(revision_id='rev_saved'+str(self.appends),parent_revision_id=body['parent_revision_id'],
                definition=definition,definition_digest=digest,canonical_definition=canonicalize_definition_dict(definition),asset_bindings=body['asset_bindings'],
                provenance={'accepted_through':body['accepted_through']})
            raw['validation_receipt']=raw['validation_receipt']|dict(definition_digest=digest)
            exact=ExactRevisionResourceV1.model_validate(raw)
            self.keys[key]=(deepcopy(body),exact);self.versions[exact.revision_id]=exact
            if self.timeout:self.timeout=False;raise downstream_timeout()
            return exact
        def close(self):pass
    p.manual=DMS();monkeypatch.setattr(service,'build_statblock_v1_client',lambda:p.manual)
    p.url=f'/api/live/threat-drafts/{p.draft.draft_id}/mechanics-revisions'
    definition=deepcopy(p.revision.model_dump(mode='json')['definition']);definition['identity']['name']='Stronger keeper'
    p.request=dict(operation_id=str(uuid4()),world_id='elderwyld',base=p.draft.accepted_mechanics_ref.to_mechanics_locator().model_dump(mode='json'),definition=definition,change_summary='Stronger enemy')
    return p


@pytest.mark.parametrize("kind", ["creature", "hazard"])
def test_exact_packet_exposes_review_version_only_for_creatures(monkeypatch, kind):
    locator = SimpleNamespace(model_dump=lambda **_: {"revision_id": "exact"})
    draft = SimpleNamespace(draft_id="draft", threat_kind=kind, version=12)
    client = object()
    selected = []
    def select(root, world_id, draft_id, revision_id):
        selected.append((world_id, draft_id, revision_id))
        return draft, locator, None, locator

    monkeypatch.setattr(service, "_selected", select)
    monkeypatch.setattr(service, "_exact", lambda *_: SimpleNamespace(model_dump=lambda **_: {}))
    packet = service.open_version(None, world_id="owned", draft_id="draft", revision_id="exact", client=client)
    assert selected == [("owned", "draft", "exact")]
    assert packet.get("creature_review_draft_version") == (12 if kind == "creature" else None)


def test_manual_success_exact_replay_history_old_new_and_original_unchanged(revision_case):
    p=revision_case;before=get_threat_draft(p.root,p.draft.draft_id)
    response=p.client.post(p.url,json=p.request);assert response.status_code==200,response.text
    saved=response.json();assert saved['state']=='committed' and p.manual.appends==1
    assert p.client.post(p.url,json=p.request).json()==saved and p.manual.appends==1
    history=p.client.get(p.url,params={'world_id':'elderwyld'}).json()
    assert history['original']==p.request['base'] and history['operations'][0]['result']==saved['result']
    for locator in (history['original'],saved['result']):
        opened=p.client.get(p.url+'/'+locator['revision_id'],params={'world_id':'elderwyld'})
        assert opened.status_code==200,opened.text
        assert opened.json()['locator']==locator
        assert opened.json()['creature_review_draft_version']==before.version
    assert get_threat_draft(p.root,p.draft.draft_id)==before


def test_timeout_after_remote_commit_blocks_new_key_and_recovers_exact_once(revision_case):
    p=revision_case;p.manual.timeout=True
    response=p.client.post(p.url,json=p.request);assert response.status_code==200,response.text
    assert response.json()['state']=='outcome_unknown' and p.manual.appends==1
    assert p.client.post(p.url,json=p.request|dict(operation_id=str(uuid4()))).status_code==409
    changed=deepcopy(p.request);changed['change_summary']='Different intent'
    assert p.client.post(p.url,json=changed).status_code==409
    recovery=p.client.post(p.url.replace('mechanics-revisions','mechanics-revision-operations')+'/'+p.request['operation_id']+':recover',params={'world_id':'elderwyld'})
    assert recovery.status_code==200,recovery.text
    assert recovery.json()['state']=='committed' and p.manual.appends==1


def test_stale_parent_refused_without_rebase_and_unknown_version_rejected(revision_case):
    p=revision_case
    assert p.client.post(p.url,json=p.request).json()['state']=='committed'
    stale=p.client.post(p.url,json=p.request|dict(operation_id=str(uuid4())))
    assert stale.status_code==200,stale.text
    assert stale.json()['state']=='refused' and stale.json()['refusal_code']=='stale_parent_revision'
    assert p.manual.appends==1
    assert p.client.get(p.url+'/rev_other',params={'world_id':'elderwyld'}).status_code==409


@pytest.mark.parametrize('change',['world','digest','ruleset'])
def test_foreign_or_changed_source_never_dispatches(revision_case,change):
    p=revision_case
    if change=='world':p.request['world_id']='other-world'
    elif change=='digest':p.request['base']['definition_digest']='sha256:'+'a'*64
    else:p.request['definition']['ruleset']['edition']='2014'
    response=p.client.post(p.url,json=p.request)
    assert response.status_code==409,response.text
    assert p.manual.appends==0


def test_new_revision_can_be_parent_without_extending_original_acceptance(revision_case):
    p=revision_case
    first=p.client.post(p.url,json=p.request).json();assert first['state']=='committed'
    request=p.request|dict(operation_id=str(uuid4()),base=first['result'])
    response=p.client.post(p.url,json=request);assert response.status_code==200,response.text
    assert response.json()['state']=='committed' and p.manual.appends==2
    assert get_threat_draft(p.root,p.draft.draft_id).accepted_mechanics_ref.to_mechanics_locator().model_dump(mode='json')==p.request['base']


@pytest.mark.parametrize('change',[None,'parent','statblock','content','digest'])
def test_real_producer_adapter_checks_exact_append_response(change):
    import httpx,json
    from tests.test_dungeonmind_statblocks_client import _fixture,_client,_reseal_revision_payload
    from apps.live_control_server.integrations.dungeonmind_statblocks.errors import StatblockIntegrationError
    original=_fixture('exact-revision-response.json')
    definition=deepcopy(original['definition']);definition['identity']['name']='Manual successor'
    body=dict(idempotency_key=str(uuid4()),parent_revision_id=original['revision_id'],definition=definition,change_summary='Manual change')
    result=_reseal_revision_payload(original|dict(definition=definition,revision_id='rev_manual1',parent_revision_id=body['parent_revision_id']))
    if change=='parent':result['parent_revision_id']='rev_wrong'
    elif change=='statblock':result['statblock_id']='sb_wrong'
    elif change=='content':
        result['definition']['identity']['name']='Unrequested';result=_reseal_revision_payload(result)
    elif change=='digest':result['definition_digest']='sha256:'+'0'*64
    calls=[]
    def handler(request):
        calls.append(request);wire=json.loads(request.content)
        assert wire['idempotency_key']==body['idempotency_key'] and wire['parent_revision_id']==body['parent_revision_id']
        return httpx.Response(200,json=result)
    client=_client(httpx.MockTransport(handler))
    try:
        if change:
            with pytest.raises(StatblockIntegrationError):client.append_revision(original['statblock_id'],body)
        else:assert client.append_revision(original['statblock_id'],body).revision_id=='rev_manual1'
        assert len(calls)==1
    finally:client.close()


def test_http_manual_revision_auth_required(revision_case,monkeypatch):
    p=revision_case;p.app.dependency_overrides.clear()
    monkeypatch.setenv('DMB_AGENT_GRAPH_AUTH_MODE','local_operator')
    monkeypatch.setenv('DMB_AGENT_GRAPH_AUTH_ENVIRONMENT','development')
    monkeypatch.setenv('DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN','a'*40)
    assert p.client.post(p.url,json=p.request).status_code==401
    assert p.manual.appends==0


def test_committed_replay_does_not_require_producer_availability(revision_case,monkeypatch):
    p=revision_case;first=p.client.post(p.url,json=p.request);assert first.json()['state']=='committed'
    monkeypatch.setattr(service,'build_statblock_v1_client',lambda:pytest.fail('Acknowledged Save must replay locally'))
    assert p.client.post(p.url,json=p.request).json()==first.json()


def test_application_failure_after_remote_commit_recovers_without_second_revision(revision_case,monkeypatch):
    from application_state.errors import ApplicationStateUnavailableError
    p=revision_case;settle=service.operations.settle
    def fail_commit(record,**kwargs):
        if kwargs['state']=='committed':raise ApplicationStateUnavailableError('Synthetic DB interruption')
        return settle(record,**kwargs)
    monkeypatch.setattr(service.operations,'settle',fail_commit)
    failed=p.client.post(p.url,json=p.request);assert failed.status_code==503
    assert p.manual.appends==1
    monkeypatch.setattr(service.operations,'settle',settle)
    recovered=p.client.post(p.url,json=p.request)
    assert recovered.status_code==200 and recovered.json()['state']=='committed' and p.manual.appends==1


@pytest.mark.parametrize('change',['parent','provenance','receipt'])
def test_unverified_producer_result_remains_unknown_until_exact_recovery(revision_case,monkeypatch,change):
    p=revision_case;append=p.manual.append_revision
    def forged(sb,body):
        result=append(sb,body).model_copy(deep=True)
        if change=='parent':result.parent_revision_id='rev_wrong'
        elif change=='provenance':result.provenance={'accepted_through':{'buddy_manual_revision':'wrong'}}
        else:
            from apps.live_control_server.integrations.dungeonmind_statblocks.generated import ValidationStatus
            result.validation_receipt.status=ValidationStatus.invalid
        return result
    monkeypatch.setattr(p.manual,'append_revision',forged)
    response=p.client.post(p.url,json=p.request)
    assert response.status_code==200,response.text
    assert response.json()['state']=='outcome_unknown' and p.manual.appends==1
    monkeypatch.setattr(p.manual,'append_revision',append)
    assert p.client.post(p.url,json=p.request).json()['state']=='committed' and p.manual.appends==1


def test_manual_save_does_not_replace_association_or_retained_fight(revision_case):
    from tests.test_world_mechanics_associations import post
    from application_state.world_mechanics.service import list_current
    from application_state.combat_encounters.service import create_encounter,get_encounter
    from application_state.combat_encounters.types import CreateCombatEncounterRequest
    p=revision_case
    association=post(p);assert association.status_code==200,association.text
    before=list_current(world_id='elderwyld')
    fight=create_encounter(world_id='elderwyld',request=CreateCombatEncounterRequest(title='Retained manual fight'))
    response=p.client.post(p.url,json=p.request);assert response.json()['state']=='committed'
    assert list_current(world_id='elderwyld')==before
    assert get_encounter(world_id='elderwyld',encounter_id=fight.encounter_id)==fight


def test_http_recovery_fences_a_paused_preflight_before_it_can_dispatch(revision_case,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from apps.live_control_server.models.statblock_saved_revision import SaveMechanicsRevisionRequest
    from application_state.errors import ApplicationStateConflictError
    p=revision_case;ready=Event();release=Event();claim=service.operations.claim
    def pause(record, **kwargs):
        ready.set();assert release.wait(timeout=5);return claim(record, **kwargs)
    monkeypatch.setattr(service.operations,'claim',pause)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future=pool.submit(service.save,p.root,draft_id=p.draft.draft_id,request=SaveMechanicsRevisionRequest.model_validate(p.request),client=p.manual)
        assert ready.wait(timeout=5)
        response=p.client.post(p.url.replace('mechanics-revisions','mechanics-revision-operations')+'/'+p.request['operation_id']+':recover',params={'world_id':'elderwyld'})
        assert response.status_code==200 and response.json() is None
        release.set()
        with pytest.raises(ApplicationStateConflictError,match='canceled before dispatch'):future.result(timeout=5)
    assert p.manual.appends==0



def test_source_media_bindings_survive_nullable_input_output_projection(revision_case):
    from apps.live_control_server.integrations.dungeonmind_statblocks.generated import AssetBindingV1Output
    p=revision_case
    binding=AssetBindingV1Output.model_validate(dict(role='portrait',asset=dict(asset_id='synthetic-portrait',provider_kind='image_pipeline',
        url='https://example.test/keeper.png',mime_type='image/png',created_at='2026-10-22T00:00:00Z')))
    p.revision.asset_bindings=[binding]
    result=p.client.post(p.url,json=p.request)
    assert result.status_code==200,result.text
    assert result.json()['state']=='committed'
    assert p.manual.versions[result.json()['result']['revision_id']].asset_bindings==[binding]


def test_validation_outage_is_unavailable_not_a_bad_mechanics_claim(revision_case,monkeypatch):
    p=revision_case
    def timeout(_body):raise downstream_timeout()
    monkeypatch.setattr(p.manual,'validate_definition',timeout)
    response=p.client.post(p.url,json=p.request)
    assert response.status_code==503,response.text
    assert 'validation is unavailable' in response.json()['detail']
    assert p.manual.appends==0
    status=p.client.get(p.url.replace('mechanics-revisions','mechanics-revision-operations')+'/'+p.request['operation_id'],params={'world_id':'elderwyld'})
    assert status.status_code==200 and status.json()['operation'] is None


def test_invalid_mechanics_is_a_correction_request_not_a_provider_outage(revision_case,monkeypatch):
    from apps.live_control_server.integrations.dungeonmind_statblocks.generated import ValidationStatus
    p=revision_case;validate=p.manual.validate_definition
    def invalid(body):
        result=validate(body);result.validation_receipt.status=ValidationStatus.invalid;return result
    monkeypatch.setattr(p.manual,'validate_definition',invalid)
    response=p.client.post(p.url,json=p.request)
    assert response.status_code==409,response.text
    assert 'correct the mechanics' in response.json()['detail'] and p.manual.appends==0



def stage_portrait(owner='local_operator'):
    import io
    from PIL import Image
    from application_state import media
    content=io.BytesIO();Image.new('RGB',(3,2),'green').save(content,format='PNG')
    return media.stage_image(content.getvalue(),owner,{'prompt':'Synthetic ooze portrait','model':'synthetic'})


def save_portrait(row,monkeypatch):
    """Real media Save/receipt admission with synthetic CDN IO, never a provider."""
    import asyncio,httpx
    from apps.live_control_server.services import media_storage
    monkeypatch.setenv('CLOUDFLARE_ACCOUNT_ID','a'*32)
    monkeypatch.setenv('CLOUDFLARE_IMAGES_API_TOKEN','synthetic-token')
    def transport(request):
        assert request.method=='GET'
        return httpx.Response(200,json={'success':True,'result':{
            'id':media_storage._object_id(row),'meta':media_storage._metadata(row),'requireSignedURLs':False,
            'variants':['https://imagedelivery.net/synthetic/'+media_storage._object_id(row)+'/public']}})
    async def save():
        async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as client:
            return await media_storage.save_asset(row['asset_id'],row['owner_id'],client=client)
    return asyncio.run(save())


def test_owned_saved_portrait_replaces_only_default_slot_and_replays_locally(revision_case,monkeypatch):
    from apps.live_control_server.integrations.dungeonmind_statblocks.generated import AssetBindingV1Output
    from application_state import media
    p=revision_case;row=save_portrait(stage_portrait(),monkeypatch)
    def old(role,phase=None):
        return AssetBindingV1Output.model_validate(dict(role=role,phase_key=phase,asset=dict(
            asset_id=role+(phase or ''),provider_kind='image_pipeline',url='https://example.test/old.png',
            mime_type='image/png',created_at='2026-10-22T00:00:00Z')))
    token,phased=old('token'),old('portrait','enraged')
    p.revision.asset_bindings=[old('portrait'),token,phased]
    request=p.request|dict(portrait_asset_id=str(row['asset_id']))
    response=p.client.post(p.url,json=request);assert response.status_code==200,response.text
    outcome=response.json();assert outcome['state']=='committed' and p.manual.appends==1
    opened=p.client.get(p.url+'/'+outcome['result']['revision_id'],params={'world_id':'elderwyld'})
    assert opened.status_code==200,opened.text
    bindings=opened.json()['resource']['asset_bindings'];assert bindings[:2]==[b.model_dump(mode='json') for b in (token,phased)]
    portrait=bindings[2];assert portrait['role']=='portrait' and portrait['phase_key'] is None
    assert portrait['asset']['asset_id']==row['receipt']['object_id']
    assert portrait['asset']['url']==row['receipt']['delivery_url']
    assert portrait['asset']['provider_kind']=='cloudflare_images' and portrait['asset']['width']==3 and portrait['asset']['height']==2
    assert p.revision.asset_bindings[0].asset.asset_id=='portrait'
    assert opened.json()['resource']['provenance']['accepted_through']['buddy_portrait_asset_id']==str(row['asset_id'])
    history=p.client.get(p.url,params={'world_id':'elderwyld'});assert history.status_code==200,history.text
    assert history.json()['operations'][0]['result']==outcome['result']
    monkeypatch.setattr(media,'get_asset',lambda *_args,**_kwargs:pytest.fail('Replay must not reopen admitted media'))
    assert p.client.post(p.url,json=request).json()==outcome and p.manual.appends==1
    assert p.client.post(p.url,json=request|dict(portrait_asset_id=str(uuid4()))).status_code==409


def test_portrait_unknown_save_recovers_the_frozen_binding_without_media_recheck(revision_case,monkeypatch):
    from application_state import media
    p=revision_case;row=save_portrait(stage_portrait(),monkeypatch);p.manual.timeout=True
    request=p.request|dict(portrait_asset_id=str(row['asset_id']))
    response=p.client.post(p.url,json=request);assert response.status_code==200,response.text
    assert response.json()['state']=='outcome_unknown' and p.manual.appends==1
    monkeypatch.setattr(media,'get_asset',lambda *_args,**_kwargs:pytest.fail('Recover the frozen native append, not current media'))
    assert p.client.post(p.url,json=request|dict(portrait_asset_id=str(uuid4()))).status_code==409
    recovered=p.client.post(p.url.replace('mechanics-revisions','mechanics-revision-operations')+'/'+request['operation_id']+':recover',params={'world_id':'elderwyld'})
    assert recovered.status_code==200,recovered.text
    assert recovered.json()['state']=='committed' and p.manual.appends==1
    assert p.manual.versions[recovered.json()['result']['revision_id']].asset_bindings[0].asset.asset_id==row['receipt']['object_id']


@pytest.mark.parametrize('state',['staged','uploading','unknown'])
def test_unsaved_portrait_never_claims_or_appends_a_revision(revision_case,state):
    from application_state import media
    p=revision_case;row=stage_portrait()
    if state!='staged':
        fence=media.claim_upload(row['asset_id'],'local_operator')
        if state=='unknown':media.mark_upload_unknown(row['asset_id'],'local_operator',fence)
    response=p.client.post(p.url,json=p.request|dict(portrait_asset_id=str(row['asset_id'])))
    assert response.status_code==409 and 'Save the selected image' in response.json()['detail']
    assert p.manual.appends==0 and service.operations.read(world_id='elderwyld',draft_id=p.draft.draft_id,operation_id=p.request['operation_id']) is None
    assert media.get_asset(row['asset_id'],'local_operator')['state']==state


@pytest.mark.parametrize('foreign',[False,True])
def test_portrait_uuid_does_not_grant_foreign_or_missing_media_access(revision_case,monkeypatch,foreign):
    p=revision_case;asset_id=save_portrait(stage_portrait('other-owner'),monkeypatch)['asset_id'] if foreign else uuid4()
    response=p.client.post(p.url,json=p.request|dict(portrait_asset_id=str(asset_id)))
    assert response.status_code==404,response.text
    assert p.manual.appends==0


@pytest.mark.parametrize('change',[{'visibility':'private'},{'backend':'cloudflare_r2'}])
def test_ready_media_requires_supported_public_native_delivery(revision_case,monkeypatch,change):
    from application_state import media
    p=revision_case;ready=save_portrait(stage_portrait(),monkeypatch);row=stage_portrait()
    fence=media.claim_upload(row['asset_id'],'local_operator')
    receipt=ready['receipt']|dict(asset_id=str(row['asset_id']),original_sha256=row['content_sha256'],
        provenance_sha256=row['provenance_sha256'],object_id='buddy-'+row['asset_id'].hex,
        delivery_url='https://imagedelivery.net/synthetic/buddy-'+row['asset_id'].hex+'/public')|change
    media.complete_upload(row['asset_id'],'local_operator',fence,receipt)
    response=p.client.post(p.url,json=p.request|dict(portrait_asset_id=str(row['asset_id'])))
    assert response.status_code==409,response.text
    assert p.manual.appends==0


@pytest.mark.parametrize('field',['portrait_url','asset_bindings','media_owner'])
def test_portrait_save_never_accepts_browser_authority_fields(revision_case,field):
    p=revision_case;response=p.client.post(p.url,json=p.request|{field:'https://example.test/untrusted.png'})
    assert response.status_code==422 and p.manual.appends==0


def test_omitted_and_null_portrait_keep_original_intent_digest(revision_case):
    from application_state.mechanics_revisions.types import digest
    p=revision_case;response=p.client.post(p.url,json=p.request);assert response.status_code==200,response.text
    operation=service.operations.read(world_id='elderwyld',draft_id=p.draft.draft_id,operation_id=p.request['operation_id'])
    assert operation.input_digest==digest(p.request)
    assert p.client.post(p.url,json=p.request|dict(portrait_asset_id=None)).json()==response.json()
    assert p.manual.appends==1



@pytest.mark.parametrize('corruption',['manual','portrait','extra','nonmap'])
def test_changed_portrait_acceptance_proof_remains_unknown_until_exact_recovery(revision_case,monkeypatch,corruption):
    p=revision_case;row=save_portrait(stage_portrait(),monkeypatch);append=p.manual.append_revision
    def mismatch(statblock,body):
        result=append(statblock,body)
        through=deepcopy(body['accepted_through'])
        if corruption=='manual':through['buddy_manual_revision']=str(uuid4())
        elif corruption=='portrait':through['buddy_portrait_asset_id']=str(uuid4())
        elif corruption=='extra':through['unrequested']='foreign proof'
        else:through=None
        return result.model_copy(update={'provenance':{'accepted_through':through}})
    monkeypatch.setattr(p.manual,'append_revision',mismatch)
    request=p.request|dict(portrait_asset_id=str(row['asset_id']))
    response=p.client.post(p.url,json=request);assert response.status_code==200,response.text
    assert response.json()['state']=='outcome_unknown' and p.manual.appends==1
    monkeypatch.setattr(p.manual,'append_revision',append)
    recovered=p.client.post(p.url,json=request);assert recovered.status_code==200,recovered.text
    assert recovered.json()['state']=='committed' and p.manual.appends==1



def test_portrait_intent_cannot_be_rebound_by_resealing_only_the_append_body(revision_case,monkeypatch):
    from importlib import import_module
    from application_state.mechanics_revisions.types import RevisionOperation,digest
    p=revision_case;row=save_portrait(stage_portrait(),monkeypatch)
    response=p.client.post(p.url,json=p.request|dict(portrait_asset_id=str(row['asset_id'])))
    assert response.status_code==200,response.text
    record=service.operations.read(world_id='elderwyld',draft_id=p.draft.draft_id,operation_id=p.request['operation_id'])
    body=deepcopy(record.request_body);body['accepted_through']['buddy_portrait_asset_id']=str(uuid4())
    changed=record.model_dump(mode='json',by_alias=True)|dict(request_body=body,request_digest=digest(body))
    with pytest.raises(ValueError,match='Submitted input digest changed'):RevisionOperation.model_validate(changed)
    with pytest.raises(RuntimeError,match='Older readers cannot reconstruct'):
        import_module('application_state.migrations.versions.20261108_0131_portrait_revision_intent').downgrade()


def test_selected_successor_association_uses_existing_revision_proof_not_original_acceptance(revision_case):
    from tests.test_world_mechanics_associations import post
    from application_state.world_mechanics import service as associations
    p=revision_case
    saved=p.client.post(p.url,json=p.request).json()
    assert saved['state']=='committed'
    selected={**p.body,'locator':saved['result']}
    response=post(p,selected);assert response.status_code==200,response.text
    record=response.json()['association']
    assert record['request']['locator']==record['proof']['locator']==saved['result']
    assert record['proof']['origin_locator']==p.body['locator']
    assert record['proof']['revision_operation_id']==p.request['operation_id']
    assert associations.list_current(world_id='elderwyld')[0].proof.locator.revision_id==saved['result']['revision_id']
    assert post(p,selected).json()=={'association':record,'replayed':True}
    assert get_threat_draft(p.root,p.draft.draft_id)==p.draft


def test_lookup_opens_exact_saved_revision_in_selected_world(revision_case):
    p = revision_case
    from tests.test_threat_draft_store import _update_request
    from apps.live_control_server.services.threat_draft_store import update_threat_draft

    name = p.revision.definition.identity.name
    renamed = update_threat_draft(
        p.root, p.draft.draft_id, _update_request(p.draft, description=p.draft.description).model_copy(update={"name": "Unrelated draft label", "expected_version": get_threat_draft(p.root, p.draft.draft_id).version}),
    )
    entries = list(service.iter_saved_mechanics(p.root, world_id=p.draft.world_id))
    assert service.read_accepted_definition(entries[0][2]) == p.revision.definition.model_dump(mode="json")
    assert list(service.iter_saved_mechanics(p.root, world_id=p.draft.world_id, optional_lookup=True,
                                             only_draft=p.draft.draft_id)) == entries
    assert not list(service.iter_saved_mechanics(p.root, world_id=p.draft.world_id, optional_lookup=True,
                                                 only_draft=str(uuid4())))
    assert [(label, draft_id, locator.model_dump(mode="json")) for label, draft_id, locator in entries] == [
        (name, p.draft.draft_id, p.request["base"]),
    ]
    assert list(service.iter_saved_mechanics(p.root, world_id="other-world")) == []

    result = service.find_saved_version(
        p.root, world_id=p.draft.world_id, name=name.upper(), client=p.manual,
    )
    assert result["status"] == "found"
    assert result["draft_id"] == p.draft.draft_id
    assert result["locator"] == p.request["base"]
    assert result["resource"]["definition_digest"] == p.revision.definition_digest
    for world_id, query in ((p.draft.world_id, renamed.name), ("other-world", name)):
        assert service.find_saved_version(
            p.root, world_id=world_id, name=query, client=p.manual,
        ) == {"status": "not_found"}


def test_lookup_rejects_a_different_opened_locator(revision_case, monkeypatch):
    p = revision_case
    name = p.revision.definition.identity.name
    monkeypatch.setattr(
        service, "open_version",
        lambda *args, **kwargs: {"locator": {**p.request["base"], "revision_id": "rev_other"}},
    )
    with pytest.raises(service.ApplicationStateIntegrityError, match="selected saved locator"):
        service.find_saved_version(p.root, world_id=p.draft.world_id, name=name, client=p.manual)


def test_lookup_does_not_open_an_ambiguous_name(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "iter_saved_mechanics", lambda *a, **kw: [
        ("Meat Mind", "draft-1", None), ("Meat Mind", "draft-2", None),
    ])
    assert service.find_saved_version(
        tmp_path, world_id="elderwyld", name="  meat   mind ",
    ) == {"status": "ambiguous"}


def test_gm_lookup_route_returns_exact_revision(revision_case):
    p = revision_case
    response = p.client.get(
        "/api/live/saved-statblocks/lookup",
        params={"world_id": p.draft.world_id, "name": p.revision.definition.identity.name},
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "found"
    assert response.json()["locator"] == p.request["base"]


def test_gm_lookup_refuses_unauthenticated_request_before_read(revision_case, monkeypatch):
    p = revision_case
    p.app.dependency_overrides.clear()
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_ENVIRONMENT", "development")
    monkeypatch.setenv("DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN", "a" * 40)

    def unexpected_read(*args, **kwargs):
        pytest.fail("Unauthorized request reached the statblock lookup")

    monkeypatch.setattr(service, "find_saved_version", unexpected_read)
    response = p.client.get(
        "/api/live/saved-statblocks/lookup",
        params={"world_id": p.draft.world_id, "name": p.revision.definition.identity.name},
    )
    assert response.status_code == 401, response.text


def test_pdf_append_recovers_exact_review_after_source_changes(revision_case):
    from apps.live_control_server.models.statblock_saved_revision import AppendPdfStatblockReviewRequest
    from application_state.errors import ApplicationStateConflictError

    p = revision_case
    review_id = uuid4()
    request = AppendPdfStatblockReviewRequest(
        operation_id=p.request["operation_id"], expected_revision=2, base=p.request["base"],
    )
    review = {"revision": 1, "definition": p.request["definition"], "regions": [{"page": 2, "source_revision_id": "srev:fixture"}],
              "artwork": {"jpeg_base64": "/9hwb3J0cmFpdP/Z"}}
    args = dict(draft_id=p.draft.draft_id, world_id="elderwyld", review_id=review_id,
                request=request, load_review=lambda: review)
    with pytest.raises(ApplicationStateConflictError, match="review changed"):
        service.append_pdf_review(p.root, **args)
    assert p.manual.appends == 0

    review["revision"] = 2
    p.manual.timeout = True
    first = service.append_pdf_review(p.root, **args)
    assert first["state"] == "outcome_unknown"
    from uuid import UUID
    from application_state.mechanics_revisions import pdf_portraits

    assert pdf_portraits.read(
        statblock_id=p.revision.statblock_id, world_id="elderwyld",
        draft_id=UUID(p.draft.draft_id), review_id=review_id,
    ) == bytes.fromhex("ffd8706f727472616974ffd9")
    review["revision"] = 3
    assert service.append_pdf_review(p.root, **args)["state"] == "committed"
    assert p.manual.appends == 1
    body, _ = next(iter(p.manual.keys.values()))
    assert body["accepted_through"][service.PDF_REVIEW_PROVENANCE] == {
        "world_id": "elderwyld", "review_id": str(review_id), "revision": 2,
        "regions": [{"page": 2, "source_revision_id": "srev:fixture"}],
    }


def test_delayed_pdf_append_leaves_no_portrait_or_intent(revision_case, application_state_dsn):
    import psycopg
    from uuid import UUID
    from application_state.errors import ApplicationStateConflictError
    from application_state.mechanics_revisions import pdf_portraits
    from apps.live_control_server.models.statblock_saved_revision import AppendPdfStatblockReviewRequest
    from tests.application_state.test_purge_journal import _insert

    p = revision_case
    review_id = uuid4()
    request = AppendPdfStatblockReviewRequest(
        operation_id=p.request["operation_id"], expected_revision=2, base=p.request["base"],
    )
    review = {"revision": 2, "definition": p.request["definition"],
              "regions": [{"source_revision_id": "one"}],
              "artwork": {"jpeg_base64": "/9hwb3J0cmFpdP/Z"}}
    key = dict(world_id="elderwyld", draft_id=UUID(p.draft.draft_id))
    portrait = dict(key, statblock_id=p.revision.statblock_id, review_id=review_id)
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        _insert(conn, world="elderwyld", target_kind="pdf_revision", target_id="one")
        for cleaned in (False, True):
            if cleaned:
                conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=repeat('a',64)")
                conn.execute("""UPDATE workspace.purge_operation SET receipt=jsonb_build_object(
                    'request_sha256',request_sha256,'preview_sha256',preview_sha256,'purge_id',purge_id)""")
                conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
            with pytest.raises(ApplicationStateConflictError, match="being deleted"):
                service.append_pdf_review(p.root, **key, review_id=review_id, request=request,
                                          load_review=lambda: review)
            with pytest.raises(ApplicationStateConflictError, match="being deleted"):
                pdf_portraits.retain(**portrait, artwork=review["artwork"]["jpeg_base64"], regions=review["regions"])
            assert pdf_portraits.read(**portrait) is None
            assert service.operations.read(**key, operation_id=request.operation_id) is None
            assert p.manual.appends == 0


@pytest.mark.parametrize("busy", ["store", "journal"])
def test_optional_catalog_never_waits_for_save(revision_case, busy):
    from concurrent.futures import ThreadPoolExecutor
    from apps.live_control_server.services import statblock_acceptance_reconciliation as journal
    from apps.live_control_server.services import threat_draft_store as store

    p = revision_case
    lock = (store._store_lock(p.root) if busy == "store"
            else journal._draft_acceptance_lock(p.root, p.draft.draft_id))
    error = store.ThreatDraftStoreError if busy == "store" else journal.AcceptanceReconciliationError

    def discover():
        return list(service.iter_saved_mechanics(p.root, world_id=p.draft.world_id, optional_lookup=True))

    # Release the held lock before joining even if the read regresses to blocking.
    with ThreadPoolExecutor(max_workers=1) as pool:
        with lock:
            future = pool.submit(discover)
            with pytest.raises(error, match="storage unavailable"):
                future.result(timeout=2)
    assert discover() == list(service.iter_saved_mechanics(p.root, world_id=p.draft.world_id))
    assert len(discover()) == 1


def test_saved_inventory_reads_each_draft_once_and_rechecks_proof(revision_case, monkeypatch):
    from apps.live_control_server.services import threat_draft_store as store

    p = revision_case
    reads = []
    read = store._read_draft_file

    def counted(root, key):
        reads.append(key)
        return read(root, key)

    monkeypatch.setattr(store, "_read_draft_file", counted)
    assert len(list(service.iter_saved_mechanics(p.root, world_id=p.draft.world_id))) == 1
    assert reads.count(p.draft.draft_id) == 1
    monkeypatch.setattr(service, "list_acceptance_operations_for_draft", lambda *a, **kw: [])
    with pytest.raises(service.ApplicationStateIntegrityError, match="unique acceptance proof"):
        list(service.iter_saved_mechanics(p.root, world_id=p.draft.world_id))


def test_history_page_includes_pending_beyond_page_without_empty_continuation(revision_case):
    from application_state.storage_observation import observe_storage

    p = revision_case
    saved = p.client.post(p.url, json=p.request).json()
    assert saved["state"] == "committed"
    params = {"world_id": p.draft.world_id, "limit": 1}
    p.manual.timeout = True
    second = deepcopy(p.request)
    second.update(operation_id=str(uuid4()), base=saved["result"])
    second["definition"]["identity"]["name"] = "Another keeper"
    pending = p.client.post(p.url, json=second).json()
    assert pending["state"] == "outcome_unknown"

    with observe_storage() as counters:
        first = service.list_versions(p.root, draft_id=p.draft.draft_id, **params)
    assert first["next_offset"] == 1
    assert [row["operation_id"] for row in first["operations"]] == [saved["operation_id"]]
    assert first["pending"]["operation_id"] == second["operation_id"]
    last = p.client.get(p.url, params={**params, "offset": 1}).json()
    assert last["operations"] == [first["pending"]]
    assert last["next_offset"] is None
    assert counters["connection"].count == 1


def test_world_provider_plan_batches_archived_and_edited_drafts(revision_case):
    from application_state.storage_observation import observe_storage
    from application_state.unit_of_work import checked_unit_of_work
    from apps.live_control_server.services.threat_draft_store import archive_saved_threat_draft
    from apps.live_control_server.services.world_statblock_inventory import locked_statblock_review, plan_world_statblocks
    from tests.test_world_mechanics_associations import accept_test_creature

    p = revision_case
    saved = p.client.post(p.url, json=p.request).json()
    assert saved["state"] == "committed"
    second, _, original = accept_test_creature(p.root, p.request["definition"], number=42)
    archive_saved_threat_draft(p.root, world_id=second.world_id, draft_id=second.draft_id,
                              expected_version=get_threat_draft(p.root, second.draft_id).version)
    with observe_storage() as counters, checked_unit_of_work() as conn:
        with locked_statblock_review(p.root, p.draft.world_id) as review:
            before = counters["sql_select"].count
            plans = plan_world_statblocks(conn, review)
            assert counters["sql_select"].count - before == 1
    by_id = {plan.draft_id: plan for plan in plans}
    assert set(by_id) == {p.draft.draft_id, second.draft_id}
    assert [item.revision_id for item in by_id[p.draft.draft_id].lineage] == [
        p.revision.revision_id, saved["result"]["revision_id"],
    ]
    assert [item.revision_id for item in by_id[second.draft_id].lineage] == [original.revision_id]


@pytest.mark.parametrize("damage", ["pending", "missing_proof", "foreign_portrait", "detached"])
def test_world_provider_plan_rejects_unknown_or_unowned_history(revision_case, damage):
    from application_state.unit_of_work import checked_unit_of_work
    from apps.live_control_server.services import statblock_acceptance_reconciliation as acceptance
    from apps.live_control_server.services.world_statblock_inventory import locked_statblock_review, plan_world_statblocks

    p = revision_case
    if damage == "pending":
        p.manual.timeout = True
        assert p.client.post(p.url, json=p.request).json()["state"] == "outcome_unknown"
    if damage == "missing_proof":
        path, = (acceptance.acceptance_root(p.root) / p.draft.draft_id).glob("*.json")
        path.unlink()
    with checked_unit_of_work() as conn, locked_statblock_review(p.root, p.draft.world_id) as review:
        if damage in {"foreign_portrait", "detached"}:
            conn.execute("""INSERT INTO mechanics_revision.pdf_portrait
                (world_id, draft_id, statblock_id, review_id, jpeg) VALUES (%s,%s,%s,%s,%s)""",
                ("other" if damage == "foreign_portrait" else p.draft.world_id, uuid4(),
                 p.revision.statblock_id if damage == "foreign_portrait" else "sb_other", uuid4(), b"jpeg"))
        with pytest.raises((service.ApplicationStateConflictError, service.ApplicationStateIntegrityError)):
            plan_world_statblocks(conn, review)


def test_world_provider_plan_protects_detached_acceptance(revision_case):
    from apps.live_control_server.services import statblock_acceptance_reconciliation as acceptance
    from apps.live_control_server.services.world_statblock_inventory import review_world_statblocks
    from live_store import load_json, write_json

    p = revision_case
    base = acceptance.acceptance_root(p.root)
    path, = (base / p.draft.draft_id).glob("*.json")
    detached = str(uuid4())
    destination = base / detached / path.name
    destination.parent.mkdir()
    write_json(destination, load_json(path) | {"source_draft_id": detached})
    review = review_world_statblocks(p.root, {p.draft.world_id})[p.draft.world_id]
    assert review.blockers == ("Verify competing statblock acceptance records before deletion.",)


def test_world_provider_plan_protects_foreign_draft_lineage(revision_case):
    from apps.live_control_server.models.threat_draft import ThreatDraftCandidateRefV1
    from apps.live_control_server.services import threat_draft_store as store
    from apps.live_control_server.services.world_statblock_inventory import review_world_statblocks
    from tests.test_threat_draft_store import _world_create_request

    p = revision_case
    other = store.create_threat_draft(p.root, _world_create_request(world_id="other"))
    ref = ThreatDraftCandidateRefV1(
        candidate_id="cand_derived", request_id="derived", generated_from_draft_version=1,
        created_at=other.created_at, lineage=dict(
            revise_request_id="derived", source_origin_kind="accepted_revision", created_at=other.created_at,
            instruction_options_digest="sha256:" + "a" * 64, accepted_revision=p.body["locator"],
        ),
    )
    with store._store_lock(p.root):
        store._save_draft_unlocked(
            p.root, other.model_copy(update={"candidate_refs": [ref]}), as_draft_id=other.draft_id,
        )
    review = review_world_statblocks(p.root, {p.draft.world_id})[p.draft.world_id]
    assert review.blockers == ("Another World references a saved statblock.",)


def test_world_provider_plan_confirmation_locks_and_rechecks(revision_case):
    from application_state.errors import ApplicationStateConflictError
    from application_state.mechanics_revisions.purge import _lock, require_available_statblocks
    from application_state.unit_of_work import checked_unit_of_work
    from apps.live_control_server.services.world_statblock_inventory import (
        confirm_world_statblocks, locked_statblock_review, plan_world_statblocks,
    )

    p = revision_case
    world = p.draft.world_id
    with locked_statblock_review(p.root, world) as review, checked_unit_of_work() as conn:
        preview = plan_world_statblocks(conn, review)
    key = preview[0].lineage[-1].statblock_id
    with checked_unit_of_work() as writer:
        _lock(writer, key)
        with pytest.raises(ApplicationStateConflictError, match="Retry World deletion"):
            with locked_statblock_review(p.root, world) as review, checked_unit_of_work() as conn:
                confirm_world_statblocks(conn, review, preview)

    saved = p.client.post(p.url, json=p.request).json()
    assert saved["state"] == "committed"
    with locked_statblock_review(p.root, world) as review:
        with pytest.raises(ApplicationStateConflictError, match="Review World deletion"):
            with checked_unit_of_work() as conn:
                confirm_world_statblocks(conn, review, preview)
        with checked_unit_of_work() as conn:
            current = plan_world_statblocks(conn, review)
            target, = confirm_world_statblocks(conn, review, current)
            assert target.expected_revision_id == saved["result"]["revision_id"]
            assert str(target.draft_id) == p.draft.draft_id
            assert target.world_id == world and target.statblock_id == key
            with checked_unit_of_work() as other:
                with pytest.raises(ApplicationStateConflictError, match="changing"):
                    require_available_statblocks(other, [key], wait=False)
        with checked_unit_of_work() as other:
            require_available_statblocks(other, [key], wait=False)


@pytest.mark.parametrize("reserved", [False, True], ids=["active", "reserved"])
@pytest.mark.parametrize("loss", ["provider", "database"])
def test_world_provider_retries_only_unconfirmed_revisions(revision_case, stamp_dsn, monkeypatch, loss, reserved):
    application_state_dsn = stamp_dsn
    import psycopg
    from psycopg.types.json import Jsonb
    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.services.world_local_review import review_local_world, confirm_local_world
    from apps.live_control_server.services import world_statblock_erasure as erasure
    from apps.live_control_server.services.world_statblock_inventory import provider_targets
    from tests.application_state.test_world_mechanics_associations_postgres import _managed_world
    from tests.application_state.test_world_statblock_erasure import _reserve
    from tests.test_world_mechanics_associations import accept_test_creature

    p = revision_case
    if reserved:
        from application_state.world_catalog.service import save_world
        from tests.application_state.test_world_catalog_postgres import _catalog, _world
        record = _world(binding=_catalog().records[3].native_graph_binding, owner="owner")
        save_world(record.model_copy(update={"access_grants": []}), expected_revision=0)
    else:
        _managed_world()
    assert p.client.post(p.url, json=p.request).json()["state"] == "committed"
    accept_test_creature(p.root, p.request["definition"], number=42)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""INSERT INTO mechanics_revision.pdf_portrait
            (statblock_id,world_id,draft_id,review_id,jpeg) VALUES
            (%s,'elderwyld',%s,gen_random_uuid(),%s),
            ('sb_other','other',gen_random_uuid(),gen_random_uuid(),%s)""",
            (p.revision.statblock_id, p.draft.draft_id, b'jpeg', b'kept'))
    world = p.draft.world_id
    preview = review_local_world(actor_subject="owner", world_id=world)
    binding, manifest = preview.binding, preview.files
    targets = provider_targets(preview.plans)
    with confirm_local_world(actor_subject="owner", world_id=world, expected=preview) as (conn, evidence):
        operation = _reserve(conn, reversed(targets), manifest, evidence=evidence)
    expected = [(t.statblock_id, t.expected_revision_id) for t in sorted(targets, key=lambda t: t.draft_id)]
    assert len(expected) == 2
    calls = []

    def remove(key, revision):
        calls.append((key, revision))
        if loss == "provider" and len(calls) == 1:
            raise erasure.StatblockIntegrationError("timeout", "lost acknowledgement")

    client = SimpleNamespace(purge_statblock_revisions=remove, close=lambda: None)
    monkeypatch.setattr(erasure, "build_statblock_v1_client", lambda: client)
    args = dict(actor_subject="owner", world_id=world, operation_id=operation)
    with pytest.raises(ApplicationStateConflictError, match="receipt"):
        erasure.erase_world_provider_statblocks(**args, verified_receipt={})
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=repeat('a',64)")
        receipt = conn.execute("""UPDATE workspace.purge_operation SET receipt=jsonb_build_object(
            'request_sha256',request_sha256,'preview_sha256',preview_sha256,'purge_id',purge_id)
            RETURNING receipt""").fetchone()[0]
        for actor, proof, rev in [("other", receipt, expected[0][1]), ("owner", {}, expected[0][1]),
                                  ("owner", receipt, "rev_wrong")]:
            with pytest.raises(psycopg.errors.CheckViolation):
                conn.execute("SELECT workspace.ack_world_statblock(%s,%s,%s,%s,%s,%s)",
                             (operation, actor, world, Jsonb(proof), expected[0][0], rev))
        conn.execute("SELECT pg_advisory_lock(hashtextextended(%s,0))", ("world-statblock-erasure:" + world,))
        assert not erasure.erase_world_provider_statblocks(**args, verified_receipt=receipt)
    draft_path = p.root / manifest["files"][-1][0]
    original = draft_path.read_bytes()
    draft_path.write_bytes(original + b" ")
    with pytest.raises(ApplicationStateConflictError, match="files changed"):
        erasure.erase_world_provider_statblocks(**args, verified_receipt=receipt)
    draft_path.write_bytes(original)
    import asyncio
    from apps.live_control_server.services.world_local_cleanup import finish_local_world

    assert not calls
    if loss == "database":
        # Fail the second acknowledgement after the provider returned success.
        execute = psycopg.Connection.execute

        def fail_second_ack(self, query, *args, **kwargs):
            if "SELECT workspace.ack_world_statblock" in str(query) and len(calls) == 2:
                raise psycopg.OperationalError("lost database connection")
            return execute(self, query, *args, **kwargs)

        with monkeypatch.context() as patch:
            patch.setattr(psycopg.Connection, "execute", fail_second_ack)
            with pytest.raises(psycopg.OperationalError, match="lost database"):
                erasure.erase_world_provider_statblocks(**args, verified_receipt=receipt)
    else:
        assert not asyncio.run(finish_local_world(**args, verified_receipt=receipt))
    assert calls == expected
    with pytest.raises(ApplicationStateConflictError, match="provider cleanup"):
        erasure.erase_world_statblock_files(**args, verified_receipt=receipt)
    assert draft_path.exists()
    assert erasure.erase_world_provider_statblocks(**args, verified_receipt=receipt)
    assert erasure.erase_world_provider_statblocks(**args, verified_receipt=receipt)
    assert calls == expected + (expected[:1] if loss == "provider" else expected[1:])

    from application_state.world_catalog.purge_saved_work import finish_world_cleanup
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        for actor, proof, files in [("other", receipt, manifest), ("owner", {}, manifest),
                                    ("owner", receipt, dict(manifest, files=[]))]:
            with pytest.raises(psycopg.errors.CheckViolation, match="exact statblock file manifest"):
                conn.execute("SELECT workspace.ack_world_statblock_files(%s,%s,%s,%s,%s)",
                             (operation, actor, world, Jsonb(proof), Jsonb(files)))
            assert conn.execute("SELECT count(*) FROM mechanics_revision.purge WHERE files_removed").fetchone() == (0,)
            with pytest.raises(psycopg.errors.CheckViolation, match="provider cleanup"):
                conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
    unlink = type(draft_path).unlink

    def interrupt(path, *a, **kw):
        if path == draft_path:
            raise OSError("interrupted last draft")
        return unlink(path, *a, **kw)

    with monkeypatch.context() as patch:
        patch.setattr(type(draft_path), "unlink", interrupt)
        with pytest.raises(erasure.drafts.ThreatDraftStoreError, match="Cannot verify draft storage"):
            erasure.erase_world_statblock_files(**args, verified_receipt=receipt)
    erasure.erase_world_statblock_files(**args, verified_receipt=receipt)
    erasure.erase_world_statblock_files(**args, verified_receipt=receipt)
    assert all(not (p.root / name).exists() for name, _ in manifest["files"])
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        with conn.transaction(force_rollback=True):
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
            assert conn.execute("SELECT count(*) FROM mechanics_revision.operation").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM mechanics_revision.operation").fetchone() == (1,)
        assert conn.execute("SELECT count(*) FROM mechanics_revision.pdf_portrait").fetchone() == (2,)
        finish_world_cleanup(binding, operation, receipt)
        finish_world_cleanup(binding, operation, receipt)
        assert conn.execute("SELECT count(*) FROM mechanics_revision.operation").fetchone() == (0,)
        assert conn.execute("SELECT jpeg FROM mechanics_revision.pdf_portrait").fetchall() == [(b'kept',)]
        assert conn.execute("SELECT count(*) FROM mechanics_revision.purge WHERE complete").fetchone() == (2,)


def test_local_world_review_rejects_changed_revision_and_owner(revision_case, stamp_dsn):
    from application_state.errors import ApplicationStateConflictError
    from application_state.unit_of_work import checked_unit_of_work
    from apps.live_control_server.services.world_local_review import review_local_world, confirm_local_world
    from tests.application_state.test_world_mechanics_associations_postgres import _managed_world

    _managed_world()
    p = revision_case
    world = p.draft.world_id
    preview = review_local_world(actor_subject="owner", world_id=world)
    with pytest.raises(ApplicationStateConflictError, match="another owner"):
        with confirm_local_world(actor_subject="other", world_id=world, expected=preview):
            pytest.fail("wrong owner")
    assert p.client.post(p.url, json=p.request).json()["state"] == "committed"
    with pytest.raises(ApplicationStateConflictError, match="Saved statblocks changed"):
        with confirm_local_world(actor_subject="owner", world_id=world, expected=preview):
            pytest.fail("stale plan")
    preview = review_local_world(actor_subject="owner", world_id=world)
    with checked_unit_of_work() as conn:
        conn.execute("""INSERT INTO mechanics_revision.pdf_portrait
            (statblock_id,world_id,draft_id,review_id,jpeg)
            VALUES (%s,%s,%s,gen_random_uuid(),%s)""",
            (p.revision.statblock_id, world, p.draft.draft_id, b'jpeg'))
    with pytest.raises(ApplicationStateConflictError, match="World contents changed"):
        with confirm_local_world(actor_subject="owner", world_id=world, expected=preview):
            pytest.fail("stale content")
    with checked_unit_of_work() as conn:
        assert conn.execute("SELECT count(*) FROM workspace.purge_operation").fetchone() == (0,)


def test_local_world_review_empty_then_draft_invalidates(stamp_dsn, tmp_path, monkeypatch):
    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.services.threat_draft_store import create_threat_draft
    from apps.live_control_server.services.world_local_review import review_local_world, confirm_local_world
    from tests.application_state.test_world_mechanics_associations_postgres import _managed_world
    from tests.test_threat_draft_store import _world_create_request

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    _managed_world()
    args = dict(actor_subject="owner", world_id="elderwyld")
    preview = review_local_world(**args)
    with confirm_local_world(**args, expected=preview) as (_, evidence):
        assert evidence["statblock_targets"] == []
        assert evidence["statblock_files"]["files"] == []
    create_threat_draft(tmp_path, _world_create_request(world_id="elderwyld"))
    with pytest.raises(ApplicationStateConflictError, match="World contents changed"):
        with confirm_local_world(**args, expected=preview):
            pytest.fail("stale draft inventory")


def test_local_cleanup_mixed_provider_retry(revision_case, stamp_dsn, monkeypatch):
    import asyncio
    import psycopg
    from apps.live_control_server.services import world_local_cleanup as cleanup
    from apps.live_control_server.services.world_local_review import review_local_world, confirm_local_world
    from tests.application_state.test_world_image_erasure import _stage_images
    from tests.application_state.test_world_mechanics_associations_postgres import _managed_world
    from tests.application_state.test_world_statblock_erasure import _reserve

    _managed_world()
    p = revision_case
    args = dict(actor_subject="owner", world_id=p.draft.world_id)
    _stage_images(monkeypatch, p.draft.world_id)
    preview = review_local_world(**args)
    with confirm_local_world(**args, expected=preview) as (conn, evidence):
        operation = _reserve(conn, (), evidence=evidence)
    with psycopg.connect(stamp_dsn, autocommit=True) as conn:
        conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=repeat('a',64)")
        receipt = conn.execute("""UPDATE workspace.purge_operation SET receipt=jsonb_build_object(
            'request_sha256',request_sha256,'preview_sha256',preview_sha256,'purge_id',purge_id)
            RETURNING receipt""").fetchone()[0]
    args.update(operation_id=operation, verified_receipt=receipt)
    calls = []

    def mechanics(**kwargs):
        calls.append("mechanics")
        if len(calls) == 1:
            return False
        tip = preview.plans[0].lineage[-1]
        from psycopg.types.json import Jsonb
        with psycopg.connect(stamp_dsn) as conn:
            conn.execute("SELECT workspace.ack_world_statblock(%s,'owner','elderwyld',%s,%s,%s)",
                         (operation, Jsonb(receipt), tip.statblock_id, tip.revision_id))
        return True

    async def images(**kwargs):
        calls.append("images")
        with psycopg.connect(stamp_dsn) as conn:
            conn.execute("""SELECT workspace.ack_world_image(%s,'owner','elderwyld',asset_id,receipt)
                FROM media.storage JOIN media.asset USING (asset_id)
                WHERE owner_id='hosted_world:elderwyld' AND state='ready'""", (operation,))
        return True

    monkeypatch.setattr(cleanup, "erase_world_provider_statblocks", mechanics)
    monkeypatch.setattr(cleanup, "erase_world_images", images)
    assert not asyncio.run(cleanup.finish_local_world(**args))
    assert all((p.root / name).exists() for name, _ in preview.files["files"])
    with psycopg.connect(stamp_dsn) as conn:
        assert conn.execute("SELECT 1 FROM workspace.managed_world WHERE world_id='elderwyld'").fetchone()
    assert asyncio.run(cleanup.finish_local_world(**args))
    assert calls == ["mechanics", "images", "mechanics"]
    assert not any((p.root / name).exists() for name, _ in preview.files["files"])


def test_world_consent_binds_exact_provider_and_local_inventory(revision_case, stamp_dsn):
    from dataclasses import asdict
    import psycopg
    from dungeonmind.domain.canonical import canonical_sha256
    from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError
    from apps.live_control_server.services.world_local_review import local_inventory, review_local_world
    from apps.live_control_server.services.world_purge_consent import claim_world_purge, worldkeeper_preview
    from tests.application_state.test_world_mechanics_associations_postgres import _managed_world

    _managed_world()
    actor = dict(actor_subject="owner", world_id=revision_case.draft.world_id)
    preview = review_local_world(**actor)
    operation = uuid4()
    inventory = canonical_sha256(local_inventory(preview))
    request = dict(asdict(preview.binding), operation_id=str(operation), expected_revision_id="head",
                   target_kind="world", target_id=preview.binding.space_id, inventory_sha256=inventory)
    native = dict(schema_version="dm_deletion_preview_v1", request=request, counts={}, protected_shared={},
                  state_sha256="a"*64)
    native["preview_sha256"] = canonical_sha256(native)
    provider = dict(owner_id="owner", target=dict(space_id=preview.binding.space_id), blockers=[],
                    authority_version=native["preview_sha256"], affected={}, protected_shared={},
                    confirmation="confirm this version", purge_id="purge:"+"b"*64)
    args = dict(actor, operation_id=operation, expected=preview, native_preview=native,
                provider_preview=provider, confirmation=provider["confirmation"])
    for change in (dict(confirmation="wrong"), dict(operation_id=uuid4()),
                   dict(native_preview=dict(native, counts={"rows": 2})),
                   dict(provider_preview=dict(provider, blockers=[{"code": "blocked"}])),
                   dict(provider_preview=dict(provider, target={"space_id": "other"}))):
        with pytest.raises(ApplicationStateConflictError):
            claim_world_purge(**(args | change))
    stale = dict(native, request=dict(request, inventory_sha256="f"*64))
    del stale["preview_sha256"]
    stale["preview_sha256"] = canonical_sha256(stale)
    with pytest.raises(ApplicationStateConflictError, match="Native request"):
        claim_world_purge(**(args | dict(native_preview=stale, provider_preview=dict(
            provider, authority_version=stale["preview_sha256"]))))
    with psycopg.connect(stamp_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM workspace.purge_operation").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM mechanics_revision.purge").fetchone() == (0,)
    claim_world_purge(**args)
    with psycopg.connect(stamp_dsn) as conn:
        row, = conn.execute("""SELECT owner_preview, native_preview, confirmation, receipt
                              FROM workspace.purge_operation""").fetchall()
        assert row[1:] == (native, dict(confirmed_by="owner", confirmation=provider["confirmation"]), None)
        assert worldkeeper_preview(row[0], inventory) == provider
        with pytest.raises(ApplicationStateIntegrityError):
            worldkeeper_preview(dict(row[0], statblock_targets=[]), inventory)
        assert conn.execute("SELECT world_operation_id FROM mechanics_revision.purge").fetchall() == [(operation,)]
