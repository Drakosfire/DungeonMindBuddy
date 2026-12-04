import {afterEach, describe, expect, it, vi} from 'vitest';
import {canonicalPendingKey, legacyPendingKey, pendingTurnEntries, retirePendingTurn, withPendingTurnSlot} from './pendingTurnSlot';

afterEach(() => { vi.restoreAllMocks(); localStorage.clear(); });

describe('per-turn recovery storage', () => {
  const world = 'world:/%';
  const a = '{"request":"A"}', b = '{"request":"B"}';
  it('does not delete a legacy request written while a current request completes', () => {
    const current = canonicalPendingKey(world, 'turn-a');
    localStorage.setItem(current, a);
    localStorage.setItem(legacyPendingKey(world), b);
    retirePendingTurn(localStorage, world, current, a);
    expect(localStorage.getItem(legacyPendingKey(world))).toBe(b);
    expect(pendingTurnEntries(localStorage, world)).toEqual([{key: legacyPendingKey(world), bytes: b}]);
  });
  it('does not suppress a different legacy request that arrives during retirement', () => {
    const legacy = legacyPendingKey(world);
    localStorage.setItem(legacy, a);
    const set = Storage.prototype.setItem;
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(function(key, value) {
      if (key.startsWith('dmb:world-agent-legacy-handled:v1:')) set.call(this, legacy, b);
      return set.call(this, key, value);
    });
    retirePendingTurn(localStorage, world, legacy, a);
    expect(localStorage.getItem(legacy)).toBe(b);
    expect(pendingTurnEntries(localStorage, world)).toEqual([{key: legacy, bytes: b}]);
  });
  it('suppresses only the exact handled legacy bytes and detects later replacement', () => {
    const legacy = legacyPendingKey(world);
    localStorage.setItem(legacy, a);
    retirePendingTurn(localStorage, world, legacy, a);
    expect(localStorage.getItem(legacy)).toBe(a);
    expect(pendingTurnEntries(localStorage, world)).toEqual([]);
    localStorage.setItem(legacy, b);
    expect(pendingTurnEntries(localStorage, world)).toEqual([{key: legacy, bytes: b}]);
  });
  it('preserves a legacy request if the suppression write fails', () => {
    const legacy = legacyPendingKey(world);
    localStorage.setItem(legacy, a);
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('quota'); });
    expect(() => retirePendingTurn(localStorage, world, legacy, a)).toThrow('quota');
    expect(localStorage.getItem(legacy)).toBe(a);
  });
  it('refuses to retire changed bytes or a foreign key', () => {
    const key = canonicalPendingKey(world, 'turn-a');
    localStorage.setItem(key, b);
    expect(() => retirePendingTurn(localStorage, world, key, a)).toThrow(/changed/);
    expect(() => retirePendingTurn(localStorage, 'another-world', key, b)).toThrow(/Unknown/);
    expect(localStorage.getItem(key)).toBe(b);
  });
  it('isolates Worlds and preserves every current record for inspection', () => {
    const one = canonicalPendingKey(world, 'one'), two = canonicalPendingKey(world, 'two');
    localStorage.setItem(one, a); localStorage.setItem(two, b);
    localStorage.setItem(canonicalPendingKey(world + 'x', 'three'), 'foreign');
    expect(pendingTurnEntries(localStorage, world)).toEqual([{key: one, bytes: a}, {key: two, bytes: b}]);
  });
});

describe('shared conversation request storage', () => {
  it.each(['plan', 'build', 'play'])('keeps a conflicting %s request instead of replacing it', async surface => {
    const {saveConversationRequest} = await import('./conversationRequestStorage');
    const key = `request:${surface}`;
    saveConversationRequest(localStorage, key, 'original');
    expect(() => saveConversationRequest(localStorage, key, 'different')).toThrow(/different saved request/);
    expect(localStorage.getItem(key)).toBe('original');
  });
  it('serializes competing surface reservations under the shared World lock', async () => {
    const {saveConversationRequest} = await import('./conversationRequestStorage');
    let release!: () => void;
    const first = withPendingTurnSlot('world', () => new Promise<void>(resolve => { release = resolve; }));
    await vi.waitFor(() => expect(release).toBeDefined());
    const plan = withPendingTurnSlot('world', () => saveConversationRequest(localStorage, 'same-request', 'plan'));
    const build = withPendingTurnSlot('world', () => saveConversationRequest(localStorage, 'same-request', 'build'));
    release();
    await first; await plan;
    await expect(build).rejects.toThrow(/different saved request/);
    expect(localStorage.getItem('same-request')).toBe('plan');
  });
  it('does not retire a request whose saved bytes changed', async () => {
    const {removeConversationRequest} = await import('./conversationRequestStorage');
    localStorage.setItem('request', 'newer');
    expect(removeConversationRequest(localStorage, 'request', 'old')).toBe(false);
    expect(localStorage.getItem('request')).toBe('newer');
  });
  it('does not claim a request was saved when storage rejects it', async () => {
    const {saveConversationRequest} = await import('./conversationRequestStorage');
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('quota'); });
    expect(() => saveConversationRequest(localStorage, 'request', 'original')).toThrow('quota');
    expect(localStorage.getItem('request')).toBeNull();
  });
});

afterEach(() => vi.useRealTimers());

it('reports the timeout when an aborted lock rejects and never runs a late callback', async () => {
  vi.useFakeTimers();
  let callback!: () => unknown;
  Object.defineProperty(navigator, 'locks', { configurable: true, value: {
    request: (_key: string, options: LockOptions, work: () => unknown) => {
      callback = work;
      return new Promise((_resolve, reject) => {
        options.signal!.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')));
      });
    },
  }});
  const mutate = vi.fn();
  const result = withPendingTurnSlot('world', mutate);
  const rejection = expect(result).rejects.toThrow('Saving the request took too long. Your draft was kept; try again.');
  await vi.advanceTimersByTimeAsync(2000);
  await rejection;
  expect(() => callback()).toThrow('The saving attempt expired. Nothing was sent.');
  expect(mutate).not.toHaveBeenCalled();
});
