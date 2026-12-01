import {afterEach, describe, expect, it, vi} from 'vitest';
import {canonicalPendingKey, legacyPendingKey, pendingTurnEntries, prepareLegacyReservation, retirePendingTurn} from './pendingTurnSlot';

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
  it('makes identical legacy bytes visible when reserved again', () => {
    const legacy = legacyPendingKey(world);
    localStorage.setItem(legacy, a);
    retirePendingTurn(localStorage, world, legacy, a);
    expect(pendingTurnEntries(localStorage, world)).toEqual([]);
    prepareLegacyReservation(localStorage, world);
    expect(pendingTurnEntries(localStorage, world)).toEqual([{key: legacy, bytes: a}]);
  });
  it('refuses a reservation if the suppression marker cannot be cleared', () => {
    const legacy = legacyPendingKey(world);
    localStorage.setItem(legacy, a);
    retirePendingTurn(localStorage, world, legacy, a);
    vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => {});
    expect(() => prepareLegacyReservation(localStorage, world)).toThrow(/marker could not be cleared/);
    expect(localStorage.getItem(legacy)).toBe(a);
    expect(pendingTurnEntries(localStorage, world)).toEqual([]);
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
