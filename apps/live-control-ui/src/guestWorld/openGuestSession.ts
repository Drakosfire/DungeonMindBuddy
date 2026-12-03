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

  const fresh = await fetcher(`${SESSION_PATH}?restart_expired=1`, init);
  // Another tab may have renewed the cookie before this request arrived.
  return fresh.status === 409 ? fetcher(SESSION_PATH, init) : fresh;
}
