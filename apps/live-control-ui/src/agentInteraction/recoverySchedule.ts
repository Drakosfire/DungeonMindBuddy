// This clock owns cadence only. Each delivery owner supplies a read-only
// observation and decides whether its evidence settles the original request.
export const observable = () => document.visibilityState !== 'hidden' && navigator.onLine !== false;

export function observeRecovery(read: () => unknown, paused: (value:boolean) => void) {
  let active = true;
  let reading = false;
  let attempts = 0;
  let timer:number | undefined;

  function schedule() {
    if (!active) return;
    if (!observable() || attempts >= 12) return paused(true);
    timer = window.setTimeout(check, Math.min(750 * 2 ** attempts, 15000));
  }
  async function check() {
    if (!active || reading) return;
    if (!observable()) return paused(true);
    reading = true;
    attempts++;
    try { await read(); }
    finally {
      reading = false;
      schedule();
    }
  }
  function resume() {
    window.clearTimeout(timer);
    if (!observable()) return paused(true);
    attempts = 0;
    paused(false);
    void check();
  }
  schedule();
  window.addEventListener('online',resume);
  window.addEventListener('offline',resume);
  window.addEventListener('focus',resume);
  document.addEventListener('visibilitychange',resume);
  return () => {
    active = false;
    window.clearTimeout(timer);
    window.removeEventListener('online',resume);
    window.removeEventListener('offline',resume);
    window.removeEventListener('focus',resume);
    document.removeEventListener('visibilitychange',resume);
  };
}
