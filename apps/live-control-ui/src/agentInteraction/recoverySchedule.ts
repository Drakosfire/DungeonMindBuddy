// This clock owns cadence only. Each delivery owner supplies a read-only
// observation and decides whether its evidence settles the original request.
export const observable = () => document.visibilityState !== 'hidden' && navigator.onLine !== false;

const PENDING_INTERVAL_MS = 500;
const PENDING_WINDOW_MS = 6_000;

export function observeRecovery(read: () => Promise<number|undefined> | void, paused: (value:boolean) => void,
  {preferRecentPending = false}: {preferRecentPending?: boolean} = {}) {
  const pendingUntil = preferRecentPending ? performance.now() + PENDING_WINDOW_MS : 0;
  let active = true;
  let reading = false;
  let attempts = 0;
  let delay = 750;
  let revision = 0;
  let timer:number | undefined;

  function schedule(verifiedPending = false) {
    if (!active) return;
    if (!observable() || attempts >= 12) return paused(true);
    if (verifiedPending && performance.now() + PENDING_INTERVAL_MS <= pendingUntil) {
      // These extra checks leave the normal backoff and its attempt budget intact.
      timer = window.setTimeout(() => check(true), PENDING_INTERVAL_MS);
      return;
    }
    timer = window.setTimeout(check, delay);
    delay = Math.min(delay * 2, 15000);
  }
  async function check(early = false) {
    if (!active || reading) return;
    if (!observable()) return paused(true);
    reading = true;
    if (!early) attempts++;
    let verifiedPending = false;
    try {
      const observed = await read();
      verifiedPending = typeof observed === "number";
      // A renewed worker can still commit for another full lease. Extend
      // observation only on verified progress, without speeding up polling.
      if (typeof observed === "number" && observed > revision) {
        revision = observed;
        attempts = 0;
      }
    }
    finally {
      reading = false;
      schedule(verifiedPending);
    }
  }
  function resume() {
    window.clearTimeout(timer);
    if (!observable()) return paused(true);
    attempts = 0;
    delay = 750;
    paused(false);
    void check();
  }
  schedule();
  window.addEventListener('online',resume);
  window.addEventListener('offline',resume);
  window.addEventListener('focus',resume);
  document.addEventListener('visibilitychange',resume);
  function stop() {
    active = false;
    window.clearTimeout(timer);
    window.removeEventListener('online',resume);
    window.removeEventListener('offline',resume);
    window.removeEventListener('focus',resume);
    document.removeEventListener('visibilitychange',resume);
  }
  return Object.assign(stop,{resume});
}
