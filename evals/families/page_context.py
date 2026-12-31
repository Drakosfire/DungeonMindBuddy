"""Shared, offline page-context contract. An origin is never authority to read or change it."""
from hashlib import sha256
import json
from urllib.parse import urlsplit, parse_qs

SURFACES = {
    'Home': ('/', 'workspace'), 'Build': ('/build', 'build'),
    'Adventure Prep': ('/adventure', 'plan'), 'Adventure Run': ('/adventure', 'play'),
    'Combat Tracker': ('/combat', 'workspace'), 'Graph': ('/graph', 'workspace'),
    'Ingest': ('/ingest', 'workspace'), 'Players': ('/players', 'workspace'),
    'Statblock': ('/statblock', 'workspace'),
}
USES = {'required', 'helpful', 'irrelevant', 'prohibited'}


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             separators=(',', ':')).encode()).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError('Page context: ' + reason)


def validate(context, rows):
    """Bind case order, every supplied prefix and all declared page transitions."""
    require(context['version'] == 1 and bool(context['world']), 'version or World')
    require(context['rows_sha256'] == digest(rows), 'case or history changed')
    require(bool(rows) and len(rows) == len(context['turns']), 'missing turn')
    for index, (row, t) in enumerate(zip(rows, context['turns'], strict=True)):
        require(t['key'] == row['key'] and t['prior'] == index, 'position')
        require(t['use'] in USES and t['reason'].strip(), 'usage or reason')
        require(t['original'] == row['page'] and t['page'] in SURFACES, 'surface')
        require(t['selection'] == 'none', 'unsupported selection')
        pin = t['document']
        if t['page'] == 'Build':
            require(pin and pin['id'] and pin['title'] and type(pin['revision']) is int
                    and pin['revision'] > 0 and len(bytes.fromhex(pin['sha256'])) == 32, 'Build pin')
            require(t['fixture'] == 'saved', 'Build fixture')
        else:
            require(pin is None, 'unexpected document')
            allowed = {'Adventure Prep': {'plan', 'plan-lineup'},
                       'Adventure Run': {'run', 'empty'},
                       'Combat Tracker': {'lineup', 'empty'}}
            require(t['fixture'] in allowed.get(t['page'], {'none'}), 'surface fixture')
            if t['fixture'] in {'empty', 'none'}:
                require(t['use'] in {'irrelevant', 'prohibited'}, 'no anchor available')


def verify_send(context, rows, index, request, mounted, url):
    """Check the actual screen separately from the server's coarser workspace identity."""
    validate(context, rows)
    t = context['turns'][index]
    path, surface = SURFACES[t['page']]
    u = urlsplit(url)
    q = parse_qs(u.query)
    world = context['world']
    require(u.path == path and q.get('world') == [world], 'mounted page')
    require(request['surface']['surface_id'] == surface and mounted['world'] == world
            and request['owner_scope']['world_id'] == world
            and request['graph_request']['world_id'] == world, 'World or origin')
    require(request['message'] == rows[index]['message'], 'question')
    origin = request.get('origin_work') or {}
    work = origin.get('work')
    require(request['client_work_state']=='none' and not request.get('primary_work')
            and not request.get('graph_selection') and not request['graph_request'].get('campaign_id')
            and not request['graph_request'].get('focus',{}).get('session_id'), 'unexpected focus or draft')
    require(not origin.get('text_selection') and not request.get('working_text')
            and not request.get('authored_references'), 'unexpected selected context')
    fixture = t['fixture']
    if fixture == 'saved':
        pin = t['document']
        require(mounted['build'] == pin['id'] and q.get('documentId') == [pin['id']], 'open document')
        require(set(origin)=={'work'}, 'extra Build context')
        require(work == dict(kind='build', object_id=pin['id'], expected_revision=pin['revision'],
                             expected_content_sha256=pin['sha256']), 'saved revision')
    elif fixture.startswith('plan'):
        require(q.get('documentId') == [mounted['plan']] and work and work['kind'] == 'plan'
                and work['object_id'] == mounted['plan'] and origin.get('scene_saved') is True
                and origin.get('playable_target') == t['target']
                and {k:work[k] for k in t['basis']} == t['basis'], 'Adventure')
    elif fixture == 'run':
        require(q.get('run') == [mounted['active']] and work and work['kind'] == 'run'
                and work['object_id'] == mounted['active'] and work['expected_revision']==1
                and work['play_content_basis']['content_sha256']==t['basis']['expected_content_sha256']
                and not origin['play_target'].get('inspected_scene_id')
                and origin['play_target']['scene_id']==t['target']['id'], 'active run')
    else:
        require(not origin and 'documentId' not in q, 'unplanned page')
    if fixture == 'empty':
        require('run' not in q and 'encounter' not in q, 'unexpected record on empty surface')
    if t['page']=='Combat Tracker' and fixture=='lineup':
        require(q.get('encounter')==[mounted['encounter']], 'mounted encounter')
    if t['page'] == 'Adventure Run':
        require(q.get('mode') == ['run'], 'run mode')
    lineup = request.get('saved_lineup')
    if fixture in {'lineup', 'plan-lineup'}:
        require(lineup and lineup['encounter_id'] == mounted['encounter'] and lineup['revision']==t['lineup_revision'], 'encounter')
    else:
        require(not lineup, 'unexpected lineup')
    return dict(context_sha256=digest(context), position=index, request_sha256=digest(request),
                url=url, origin=origin, lineup=lineup)


def verify_local(context, *, sources=None, requests=None):
    """Imports have source bytes. Recovery has a pair of requests on the same origin."""
    require(context['selection']=='none' and context['use']=='required', 'local context')
    if context['surface']=='import':
        require(requests is None and sources and len(sources)==len(context['sources']), 'imports')
        require({row['key']:row['digest'] for row in sources}
                == {k:v['sha256'] for k,v in context['sources'].items()}, 'import source')
    else:
        require(context['surface'] in ('plan','build') and sources is None and len(requests)==2,'recovery')
        for request in requests:
            require(request['origin_work']==context['origin']
                    and request['surface']['surface_id']==context['surface']
                    and request['owner_scope']['world_id']==context['world'], 'recovery origin')
