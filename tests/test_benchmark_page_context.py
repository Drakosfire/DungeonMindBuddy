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
