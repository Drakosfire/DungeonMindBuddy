import {afterEach,expect,it,vi} from 'vitest';
const id='11111111-1111-4111-8111-111111111111';
const meta={conversation_id:id,world_id:'world-one',title:'Work',name_revision:1,status:'archived',turn_count:2,created_at:'2026-10-24T12:00:00Z',updated_at:'2026-10-24T12:00:00Z'};
afterEach(()=>{vi.restoreAllMocks();vi.unstubAllEnvs();vi.unstubAllGlobals();vi.resetModules();});
async function modules(base=''){vi.stubEnv('VITE_LIVE_API_BASE_URL',base);vi.resetModules();return {live:await import('./liveApi'),library:await import('./conversationLibraryApi')};}
it.each(['list','name','turns','rename'] as const)('uses guarded bearer transport for %s',async operation=>{
 const {live,library}=await modules();live.setNativeGraphAccessToken('synthetic-library-token');
 const body=operation==='list'?{schema:'dmb_conversation_library_v1',world_id:'world-one',status:'all',items:[meta],next_before:null}:operation==='turns'?{schema:'dmb_conversation_library_turns_v3',world_id:'world-one',conversation_id:id,turns:[],next_before_sequence:null}:meta;
 const fetch=vi.spyOn(globalThis,'fetch').mockResolvedValue(Response.json(body));
 if(operation==='list')await library.listConversations('world-one','all');if(operation==='name')await library.readConversationName('world-one',id);if(operation==='turns')await library.readConversationTurns('world-one',id);if(operation==='rename')await library.renameConversation('world-one',id,'Work',0);
 expect(new Headers(fetch.mock.calls[0][1]?.headers).get('Authorization')).toBe('Bearer synthetic-library-token');expect(fetch.mock.calls[0][1]).toMatchObject({redirect:'error',cache:'no-store'});
});
it('uses session CSRF for naming and refuses remote dispatch',async()=>{
 let {library}=await modules();const fetch=vi.spyOn(globalThis,'fetch').mockResolvedValueOnce(Response.json({status:'active',csrf_token:'synthetic-csrf'})).mockResolvedValueOnce(Response.json(meta));await library.renameConversation('world-one',id,'Work',0);expect(new Headers(fetch.mock.calls[1][1]?.headers).get('X-DMB-Graph-CSRF')).toBe('synthetic-csrf');
 vi.restoreAllMocks();const foreign=await modules('https://outside.invalid');foreign.live.setNativeGraphAccessToken('synthetic-library-token');const untouched=vi.spyOn(globalThis,'fetch');await expect(foreign.library.listConversations('world-one','all')).rejects.toThrow(/loopback/);expect(untouched).not.toHaveBeenCalled();
});
it('does not turn a local session outage into a New command on the next session',async()=>{
  const {live}=await modules();
  const {selectThread}=await import('../agentInteraction/conversationSelection');
  const fetch=vi.spyOn(globalThis,"fetch")
    .mockResolvedValueOnce(new Response(null,{status:503}))
    .mockResolvedValueOnce(Response.json({status:"active",csrf_token:"test-csrf"}))
    .mockImplementation(async()=>Response.json({}));
  const command=selectThread('world-one',{expected_pointer_revision:3,expected_active_conversation_id:id});
  await expect(command.verify(new AbortController().signal)).rejects.toThrow();
  expect(fetch).toHaveBeenCalledTimes(1);
  await live.ensureNativeGraphSession();
  await expect(command.verify(new AbortController().signal)).rejects.toThrow();
  expect(fetch.mock.calls.map(([url])=>String(url))).toEqual([
    '/api/live/agent/local-session','/api/live/agent/local-session',
  ]);
});

it.each([401,403])('never creates a thread while local session recovery is waiting for HTTP %i details',async status=>{
  const {live}=await modules();
  const {selectThread}=await import('../agentInteraction/conversationSelection');
  let release!:()=>void;
  const waiting=new Promise<void>(resolve=>{release=resolve;});
  const denied=Response.json({},{status});
  const stalled=vi.spyOn(denied,"clone").mockImplementation(()=>{
    const response=Response.json({},{status});
    vi.spyOn(response,"json").mockImplementation(async()=>{await waiting;return {};});
    return response;
  });
  const fetch=vi.spyOn(globalThis,"fetch")
    .mockResolvedValueOnce(Response.json({status:"active",csrf_token:"test-csrf"}))
    .mockResolvedValueOnce(denied)
    .mockImplementation(async()=>Response.json({}));
  await live.ensureNativeGraphSession();
  vi.useFakeTimers();
  try {
    const command=selectThread('world-one',{expected_pointer_revision:3,expected_active_conversation_id:id});
    const observed=command.verify(new AbortController().signal).catch(()=>undefined);
    await vi.advanceTimersByTimeAsync(12000);
    expect(stalled).toHaveBeenCalled();
    expect(fetch.mock.calls.map(([url])=>String(url))).toEqual([
      '/api/live/agent/local-session',
      '/api/live/agent/worlds/world-one/conversations/active/messages?view=selection',
    ]);
    release();
    await observed;
    expect(fetch).toHaveBeenCalledTimes(2);
  } finally {
    release();
    vi.useRealTimers();
  }
});
it('does not attach credentials to near-miss library paths',async()=>{
 const {live}=await modules();live.setNativeGraphAccessToken('synthetic-library-token');const fetch=vi.spyOn(globalThis,'fetch').mockImplementation(async()=>Response.json({}));for(const path of ['/api/live/agent/worlds/world-one/conversations-extra','/api/live/agent/worlds/world-one/conversations/not-id/name','/api/live/agent/worlds/world-one/conversations/'+id+'/name-extra'])await live.authenticatedApiFetch(path);fetch.mock.calls.forEach(call=>expect(new Headers(call[1]?.headers).has('Authorization')).toBe(false));
});
it('refuses metadata from a different World',async()=>{
 const {live,library}=await modules();live.setNativeGraphAccessToken('synthetic-library-token');vi.spyOn(globalThis,'fetch').mockResolvedValueOnce(Response.json({...meta,world_id:'foreign'}));await expect(library.readConversationName('world-one',id)).rejects.toThrow(/owner/);
});

it('uses guarded resume transport with exact command identity and excludes near misses',async()=>{
 const {live,library}=await modules();live.setNativeGraphAccessToken('synthetic-library-token');
 const command={world_id:'world-one',conversation_id:id,command_id:'22222222-2222-4222-8222-222222222222',expected_pointer_revision:8,expected_active_conversation_id:null};
 const receipt={world_id:'world-one',conversation_id:id,command_id:command.command_id,command_kind:'reopen',active_conversation_id:id,pointer_revision:9,recorded_at:'2026-11-05T12:00:00Z'};
 const fetch=vi.spyOn(globalThis,'fetch').mockResolvedValue(Response.json(receipt));await library.resumeConversation(command);
 expect(new Headers(fetch.mock.calls[0][1]?.headers).get('Authorization')).toBe('Bearer synthetic-library-token');expect(JSON.parse(String(fetch.mock.calls[0][1]?.body))).toEqual(command);
 await live.authenticatedApiFetch('/api/live/agent/worlds/world-one/conversations/'+id+'/resume-extra',{method:'POST'});
 expect(new Headers(fetch.mock.calls[1][1]?.headers).has('Authorization')).toBe(false);
});

it.each(['trash','restore'] as const)('uses guarded lifecycle transport for %s only',async operation=>{
 const {live,library}=await modules();live.setNativeGraphAccessToken('synthetic-library-token');
 const command={world_id:'world-one',conversation_id:id,command_id:'22222222-2222-4222-8222-222222222222',expected_pointer_revision:8,expected_active_conversation_id:null};
 const receipt={world_id:'world-one',conversation_id:id,command_id:command.command_id,command_kind:operation,active_conversation_id:null,pointer_revision:9,recorded_at:'2026-11-05T12:00:00Z'};
 const fetch=vi.spyOn(globalThis,'fetch').mockResolvedValue(Response.json(receipt));await library.changeConversationLifecycle(command,operation);
 expect(new Headers(fetch.mock.calls[0][1]?.headers).get('Authorization')).toBe('Bearer synthetic-library-token');
 await live.authenticatedApiFetch('/api/live/agent/worlds/world-one/conversations/'+id+'/'+operation+'-extra',{method:'POST'});expect(new Headers(fetch.mock.calls[1][1]?.headers).has('Authorization')).toBe(false);
});

it('guards the text-only message endpoint and excludes near misses',async()=>{
 const {live,library}=await modules();live.setNativeGraphAccessToken('synthetic-library-token');const fetch=vi.spyOn(globalThis,'fetch').mockResolvedValue(Response.json({schema:'dmb_conversation_messages_v1',world_id:'world-one',conversation_id:id,messages:[],next_before_sequence:null}));
 await library.readConversationMessages('world-one',id);expect(new Headers(fetch.mock.calls[0][1]?.headers).get('Authorization')).toBe('Bearer synthetic-library-token');
 await live.authenticatedApiFetch('/api/live/agent/worlds/world-one/conversations/'+id+'/messages-extra');expect(new Headers(fetch.mock.calls[1][1]?.headers).has('Authorization')).toBe(false);
});


it('shares the guarded active message read and never authorizes a near-miss route',async()=>{
 const {live,library}=await modules();live.setNativeGraphAccessToken('synthetic-library-token');
 let finish!:(response:Response)=>void;const waiting=new Promise<Response>(resolve=>{finish=resolve});
 const fetch=vi.spyOn(globalThis,'fetch').mockReturnValue(waiting);
 const first=library.readActiveConversationMessages('world-one'),second=library.readActiveConversationMessages('world-one');
 await vi.waitFor(()=>expect(fetch).toHaveBeenCalledTimes(1));
 expect(new Headers(fetch.mock.calls[0][1]?.headers).get('Authorization')).toBe('Bearer synthetic-library-token');
 finish(Response.json({schema:'dmb_active_conversation_messages_v4',world_id:'world-one',conversation_state:'active',conversation_id:id,active_conversation_id:id,pointer_revision:3,messages:[],next_before_sequence:null}));
 await Promise.all([first,second]);
 fetch.mockResolvedValue(Response.json({}));await live.authenticatedApiFetch('/api/live/agent/worlds/world-one/conversations/active/messages-extra');
 expect(new Headers(fetch.mock.calls[1][1]?.headers).has('Authorization')).toBe(false);
});

it.each(['resume', 'archive', 'trash', 'restore', 'delete'] as const)(
  'allows only the exact hosted same-origin conversation %s command', async (operation) => {
  vi.stubGlobal('window', { location: { href: 'https://buddy.example/build' }, dispatchEvent: vi.fn(), addEventListener: vi.fn(), removeEventListener: vi.fn() });
  const { live, library } = await modules();
  live.setNativeGraphAccessToken('synthetic-local-token');
  const command = {
    world_id: 'world-one', conversation_id: id,
    command_id: '22222222-2222-4222-8222-222222222222',
    expected_pointer_revision: 8, expected_active_conversation_id: null,
  };
  const receipt = {
    world_id: command.world_id, conversation_id: id, command_id: command.command_id,
    command_kind: operation === 'resume' ? 'reopen' : operation,
    active_conversation_id: operation === 'resume' ? id : null, pointer_revision: 9,
    recorded_at: '2026-11-05T12:00:00Z',
  };
  const fetch = vi.spyOn(globalThis, 'fetch').mockResolvedValue(Response.json(receipt));
  const path = '/api/live/agent/worlds/world-one/conversations/' + id + '/' + operation;
  const result = operation === 'resume'
    ? library.resumeConversation(command)
    : library.changeConversationLifecycle(command, operation);
  await expect(result).resolves.toEqual(receipt);
  expect(fetch.mock.calls[0][0]).toBe(path);
  expect(fetch.mock.calls[0][1]).toMatchObject({ method: 'POST', credentials: 'same-origin', redirect: 'error' });
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has('Authorization')).toBe(false);
  await expect(live.authenticatedApiFetch(path, {
    method: 'POST', body: JSON.stringify({ ...command, world_id: 'foreign' }),
  })).rejects.toThrow(/exact same-origin HTTPS route/);
  await expect(live.authenticatedApiFetch(path, {
    method: 'POST', body: JSON.stringify({ ...command, conversation_id: command.command_id }),
  })).rejects.toThrow(/exact same-origin HTTPS route/);
  await expect(live.authenticatedApiFetch(path + '?extra=1', {
    method: 'POST', body: JSON.stringify(command),
  })).rejects.toThrow(/exact same-origin HTTPS route/);
  await expect(live.authenticatedApiFetch(path, {
    method: 'PUT', body: JSON.stringify(command),
  })).rejects.toThrow(/exact same-origin HTTPS route/);
  expect(fetch).toHaveBeenCalledTimes(1);
});


it('admits only the exact same-origin hosted conversation name write',async()=>{
 vi.stubGlobal('window',{location:{href:'https://buddy.example/build'},dispatchEvent:vi.fn(),addEventListener:vi.fn(),removeEventListener:vi.fn()});
 const {live,library}=await modules();
 live.setNativeGraphAccessToken('synthetic-local-token');
 const fetch=vi.spyOn(globalThis,'fetch').mockResolvedValue(Response.json(meta));
 const path='/api/live/agent/worlds/world-one/conversations/'+id+'/name';
 const change={title:'Work',expected_revision:0};
 await expect(library.renameConversation('world-one',id,change.title,change.expected_revision)).resolves.toMatchObject(meta);
 expect(fetch).toHaveBeenCalledExactlyOnceWith(path,expect.objectContaining({
  method:'PUT',body:JSON.stringify(change),credentials:'same-origin',redirect:'error',
 }));
 expect(new Headers(fetch.mock.calls[0][1]?.headers).has('Authorization')).toBe(false);
 for(const [target,method,body] of [
  [path,'POST',change],
  [path+'?extra=1','PUT',change],
  [path,'PUT',{...change,expected_revision:-1}],
  [path,'PUT',{...change,world_id:'foreign'}],
 ] as const) {
  await expect(live.authenticatedApiFetch(target,{method,body:JSON.stringify(body)})).rejects.toThrow(/exact same-origin HTTPS route/);
 }
 expect(fetch).toHaveBeenCalledTimes(1);
});

it('allows only exact hosted World question readback, with or without an active conversation', async () => {
  vi.stubGlobal('window', { location: { href: 'https://buddy.example/build' }, dispatchEvent: vi.fn(), addEventListener: vi.fn(), removeEventListener: vi.fn() });
  const {live} = await modules();
  const fetch = vi.spyOn(globalThis,'fetch').mockImplementation(async () => Response.json({status:'unseen'}));
  const path = '/api/live/agent/worlds/world-one/conversations/turn-outcome?client_turn_id=' + id;
  for (const expected of [null,id]) {
    await expect(live.getWorldTurnOutcome('world-one',id,expected)).resolves.toEqual({status:'unseen'});
    expect(fetch.mock.lastCall?.[0]).toBe(path + (expected ? '&expected_conversation_id=' + id : ''));
    expect(fetch.mock.lastCall?.[1]).toMatchObject({credentials:'same-origin',redirect:'error'});
  }
  await live.getWorldTurnOutcome('world-one',id,id,{statusOnly:true});
  expect(fetch.mock.lastCall?.[0]).toBe(path+'&expected_conversation_id='+id+'&view=status');
  for (const invalid of [path+'&view=anything',path+'&view=status&view=status',path+'&client_turn_id=x', path+'&expected_conversation_id=x', path+'&extra=1',path.split('?')[0]]) {
    await expect(live.authenticatedApiFetch(invalid)).rejects.toThrow(/exact same-origin HTTPS route/);
  }
  await expect(live.authenticatedApiFetch(path,{method:'POST'})).rejects.toThrow(/exact same-origin HTTPS route/);
  expect(fetch).toHaveBeenCalledTimes(3);
});

it('allows the exact hosted draft reply only by same-origin POST', async () => {
  vi.stubGlobal('window', { location: { href: 'https://buddy.example/build' }, dispatchEvent: vi.fn(), addEventListener: vi.fn(), removeEventListener: vi.fn() });
  const {live} = await modules();
  const fetch = vi.spyOn(globalThis,'fetch').mockImplementation(async () => new Response(null,{status:204}));
  const path = '/api/live/agent/worlds/world-one/conversation/draft-reply';
  const init = {method:'POST',body:JSON.stringify({draft:null})};
  await live.authenticatedApiFetch(path,init);
  expect(fetch.mock.lastCall?.[1]).toMatchObject({credentials:'same-origin',redirect:'error'});
  for (const invalid of [path+'?debug=1',path+'/other',path+'-extra']) {
    await expect(live.authenticatedApiFetch(invalid,init)).rejects.toThrow(/exact same-origin HTTPS route/);
  }
  await expect(live.authenticatedApiFetch(path)).rejects.toThrow(/exact same-origin HTTPS route/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it('limits hosted GM edits to the exact owner routes and typed changes',async()=>{
 vi.stubGlobal('window',{location:{href:'https://buddy.example/build'},dispatchEvent:vi.fn(),addEventListener:vi.fn(),removeEventListener:vi.fn()});
 const {live,library}=await modules();
 live.setNativeGraphAccessToken('synthetic-local-token');
 const fetch=vi.spyOn(globalThis,'fetch').mockImplementation(async()=>Response.json({choices:[]}));
 const path='/api/live/agent/worlds/world-one/conversations/creative-decisions';
 await library.creativeChoices('world-one',new AbortController().signal);
 const change={operation:'correct',expected:'f'.repeat(64),replacement:{adopted:'Bells',rejected:[],unresolved:[]}};
 const post=(url:string,body:object)=>live.authenticatedApiFetch(url,{method:'POST',body:JSON.stringify(body)});
 const constraint={...change,replacement:{rejected:['Drums'],unresolved:[]}};
 await post(path+'/'+id,constraint);
 for(const invalid of [{...constraint,operation:'supersede'},{...change,replacement:{rejected:[],unresolved:[]}},
     {...constraint,replacement:{...constraint.replacement,owner:'peer'}}]){
  await expect(post(path+'/'+id,invalid)).rejects.toThrow(/exact same-origin HTTPS route/);
 }
 await post(path+'/'+id,change);
 for(const bad of [path+'/AAAAAAAA-AAAA-4AAA-AAAA-AAAAAAAAAAAA',path+'%2F'+id,path.replace('creative','%63reative')+'/'+id]){
  await expect(post(bad,change)).rejects.toThrow(/exact same-origin HTTPS route/);
 }
 await expect(post(path,change)).rejects.toThrow(/exact same-origin HTTPS route/);
 await expect(post(path+'/'+id+'?actor=x',change)).rejects.toThrow(/exact same-origin HTTPS route/);
 await expect(post(path+'/'+id,{...change,actor:'x'})).rejects.toThrow(/exact same-origin HTTPS route/);
 expect(fetch).toHaveBeenCalledTimes(3);
 fetch.mock.calls.forEach(call=>expect(new Headers(call[1]?.headers).has('Authorization')).toBe(false));
});

it('reads a standalone rejection and refuses empty or mixed GM choice shapes',async()=>{
 vi.stubGlobal('window',{location:{href:'https://buddy.example/build'},dispatchEvent:vi.fn(),addEventListener:vi.fn(),removeEventListener:vi.fn()});
 const {live,library}=await modules();
 live.setNativeGraphAccessToken('synthetic-local-token');
 const entry={adoption_id:id,revision_sha256:'f'.repeat(64),adopted_at:meta.created_at,revised_at:meta.updated_at,
  can_undo:false,origins:[{conversation:id,turn:'22222222-2222-4222-8222-222222222222',sequence:1},{conversation:id,turn:id,sequence:2}]};
 const fetch=vi.spyOn(globalThis,'fetch');
 const load=(choice:object)=>{
  fetch.mockResolvedValueOnce(Response.json({choices:[{...entry,choice}]}));
  return library.creativeChoices('world-one',new AbortController().signal);
 };
 const constraint={rejected:['Drums'],unresolved:[]};
 await expect(load(constraint)).resolves.toEqual([{...entry,choice:constraint}]);
 for(const invalid of [{rejected:[],unresolved:[]},{...constraint,scene:'Gate',avoid:'Drums'}]){
  await expect(load(invalid)).rejects.toThrow('Invalid creative choices');
 }
});
