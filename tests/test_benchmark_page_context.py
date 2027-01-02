from copy import deepcopy

import pytest

from evals.families.page_context import digest, verify_send, verify_local


def example():
    rows = [dict(key='one', page='Home', message='Imagine a complication.')]
    pin = dict(id='abc', title='Tower', revision=3, sha256='a'*64)
    turn = dict(key='one', prior=0, original='Home', page='Build', fixture='saved', document=pin,
                selection='none', use='helpful', reason='Location for the scene')
    context = dict(version=1, world='w', rows_sha256=digest(rows), turns=[turn])
    origin = dict(work=dict(kind='build', object_id='abc', expected_revision=3, expected_content_sha256='a'*64))
    request = dict(message=rows[0]['message'], owner_scope=dict(world_id='w'), client_work_state='none',
                   graph_request=dict(world_id='w'), surface=dict(surface_id='build'), origin_work=origin)
    return context, rows, 0, request, dict(world='w', build='abc'), '/build?world=w&documentId=abc'


def test_context_matches():
    args = example()
    assert verify_send(*args)['request_sha256'] == digest(args[3])


@pytest.mark.parametrize('mutation', ['page', 'revision', 'history', 'selection', 'absent', 'target', 'world', 'use'])
def test_context_rejects_drift(mutation):
    c, rows, i, r, m, url = example()
    if mutation == 'page':
        url = '/?world=w'
    elif mutation == 'revision':
        r['origin_work']['work']['expected_revision'] += 1
    elif mutation == 'history':
        rows[0]['message'] = 'Something else'
    elif mutation == 'selection':
        r['origin_work']['text_selection'] = True
    elif mutation == 'absent':
        c['turns'] = []
    elif mutation == 'target':
        m['build'] = 'other'
    elif mutation == 'world':
        r['owner_scope']['world_id'] = 'other'
    elif mutation == 'use':
        c['turns'][0]['use'] = 'whatever'
    with pytest.raises(ValueError):
        verify_send(c, rows, i, r, m, url)


def test_non_chat_cases():
    c, _, _, req, _, _ = example()
    c.update(selection='none', use='required', surface='build', origin=deepcopy(req['origin_work']))
    verify_local(c, requests=[req, req])
    changed = deepcopy(req)
    changed['origin_work']['work']['object_id'] = 'other'
    with pytest.raises(ValueError):
        verify_local(c, requests=[req, changed])
    c.update(surface='import', sources={'one': {'sha256': 'a'*64}})
    verify_local(c, sources=[dict(key='one', digest='a'*64)])
    with pytest.raises(ValueError):
        verify_local(c, sources=[dict(key='one', digest='b'*64)])


@pytest.mark.parametrize('page,url,surface', [
    ('Combat Tracker','/combat?world=w&encounter=undefined','workspace'),
    ('Adventure Run','/adventure?mode=run&world=w&run=hidden','play')])
def test_empty_screen_has_no_record_parameter(page,url,surface):
    c, rows, i, r, m, _ = example()
    c['turns'][0].update(page=page, fixture='empty', use='irrelevant', document=None)
    r.update(origin_work=None, surface={'surface_id':surface})
    with pytest.raises(ValueError):
        verify_send(c, rows, i, r, m, url)


def test_inspected_scene_cannot_override_active_anchor():
    c, rows, i, r, m, _ = example()
    c['turns'][0].update(page='Adventure Run', fixture='run', document=None,
                         basis={'expected_content_sha256':'a'*64}, target={'id':'scene:one'})
    m.update(active='run')
    target = dict(scene_id='scene:one')
    r.update(surface=dict(surface_id='play'), origin_work=dict(play_target=target,
        work=dict(kind='run',object_id='run',expected_revision=1,
                  play_content_basis=dict(content_sha256='a'*64))))
    url='/adventure?world=w&mode=run&run=run'
    verify_send(c, rows, i, r, m, url)
    target['inspected_scene_id']='scene:two'
    with pytest.raises(ValueError):
        verify_send(c, rows, i, r, m, url)
