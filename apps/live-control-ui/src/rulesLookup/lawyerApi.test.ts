import {afterEach,expect,it,vi} from 'vitest';
afterEach(()=>{vi.restoreAllMocks();vi.unstubAllGlobals();vi.resetModules()});
it('uses the hosted session for a single scoped POST and rejects mismatched sources',async()=>{
  vi.stubGlobal('window',{location:{href:'https://buddy.example/players'},dispatchEvent:vi.fn(),addEventListener:vi.fn(),removeEventListener:vi.fn()});
  const {askBook,booksFor}=await import('./lawyerApi');
  const {authenticatedApiFetch}=await import('../api/liveApi');
  const book={title:'Edition',book:'a',edition:'a'.repeat(64),examples:[]};
  const answer={kind:'answer',passages:[],segments:[]};
  const fetch=vi.spyOn(globalThis,'fetch').mockResolvedValueOnce(Response.json({books:[book]}))
    .mockResolvedValueOnce(new Response(JSON.stringify(answer)+'\n'));
  const signal=new AbortController().signal;
  expect(await booksFor('world-one',signal)).toEqual([book]);
  expect(await askBook('world-one',book,'Ask?',[],signal,vi.fn())).toEqual(answer);
  const path='/api/live/rules/worlds/world-one/ask';
  expect(fetch.mock.calls[1][0]).toBe(path);
  expect(fetch.mock.calls[1][1]).toMatchObject({method:'POST',redirect:'error',credentials:'same-origin'});
  await expect(authenticatedApiFetch(path+'?world_id=other',{method:'POST',body:'{}'})).rejects.toThrow(/same-origin/);
  expect(fetch).toHaveBeenCalledTimes(2);
});
