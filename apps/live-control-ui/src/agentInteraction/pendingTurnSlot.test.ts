import { afterEach, expect, it, vi } from 'vitest';
import { withPendingTurnSlot } from './pendingTurnSlot';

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
