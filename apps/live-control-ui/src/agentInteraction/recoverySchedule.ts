// This clock owns cadence only. Each delivery owner supplies a read-only
// observation and decides whether its evidence settles the original request.
export const observable = () => document.visibilityState !== 'hidden' && navigator.onLine !== false;

export function observeRecovery(read: () => Promise<number|undefined> | void, paused: (value:boolean) => void) {
  let active = true;
  let reading = false;
  let attempts = 0;
  let delay = 750;
  let revision = 0;
  let timer:number | undefined;

  function schedule() {
    if (!active) return;
    if (!observable() || attempts >= 12) return paused(true);
    timer = window.setTimeout(check, delay);
    delay = Math.min(delay * 2, 15000);
  }
  async function check() {
    if (!active || reading) return;
    if (!observable()) return paused(true);
    reading = true;
    attempts++;
    try {
      const observed = await read();
      // A renewed worker can still commit for another full lease. Extend
      // observation only on verified progress, without speeding up polling.
      if (typeof observed === "number" && observed > revision) {
        revision = observed;
        attempts = 0;
      }
    }
    finally {
      reading = false;
      schedule();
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
