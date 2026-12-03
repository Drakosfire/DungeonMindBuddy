const SESSION_PATH = "/api/live/index-graph/session";

type SessionFetch = (path: string, init: RequestInit) => Promise<Response>;

/** Open the workspace after expiry without replaying any document or graph operation. */
export async function openGuestSession(
  fetcher: SessionFetch,
  init: RequestInit,
  recoverExpired: boolean,
): Promise<Response> {
  const session = await fetcher(SESSION_PATH, init);
  if (!recoverExpired || session.status !== 401) return session;
  const rejection = await session.clone().json().catch(() => null);
  if (rejection?.code !== "session_expired") return session;

  async function restart(): Promise<Response> {
    const fresh = await fetcher(`${SESSION_PATH}?restart_expired=1`, init);
    // A waiting view can now present the cookie another view renewed.
    return fresh.status === 409 ? fetcher(SESSION_PATH, init) : fresh;
  }

  // Serialize renewal across views sharing this origin's HttpOnly guest cookie.
  return typeof navigator !== "undefined" && navigator.locks
    ? navigator.locks.request("buddy-guest-session-renewal", { signal: init.signal ?? undefined }, restart)
    : restart();
}
