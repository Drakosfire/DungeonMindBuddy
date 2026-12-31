import { useEffect, useState } from "react";
import { apiFetch } from "../api/liveTransport";

const POLL_MS = 5_000;

export function useWorldIndexingStatus(worldId: string | null, checkOnMount: boolean, subject: string | null) {
  const scope = JSON.stringify([worldId, checkOnMount, subject]);
  const [pendingScope, setPendingScope] = useState<string | null>(null);

  useEffect(() => {
    if (worldId === null) return;
    const path = `/api/live/agent/worlds/${encodeURIComponent(worldId)}/search-publication`;
    let request: AbortController | undefined;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let lastPending = false;

    function refresh() {
      clearTimeout(timer);
      request?.abort();
      const controller = new AbortController();
      request = controller;
      const { signal } = controller;
      void apiFetch<{ pending: boolean }>(
        path,
        { signal, cache: "no-store" },
      ).then(status => {
        if (signal.aborted) return;
        lastPending = status.pending === true;
        setPendingScope(lastPending ? scope : null);
      }).catch(() => {
        // Retry an already-observed pending save after a transient read failure.
      }).finally(() => {
        if (!signal.aborted && lastPending) timer = setTimeout(refresh, POLL_MS);
      });
    }

    setPendingScope(null);
    if (checkOnMount) refresh();
    window.addEventListener("buddy:document-saved", refresh);
    window.addEventListener("focus", refresh);
    return () => {
      clearTimeout(timer);
      request?.abort();
      window.removeEventListener("buddy:document-saved", refresh);
      window.removeEventListener("focus", refresh);
    };
  }, [worldId, checkOnMount, scope]);

  return worldId !== null && pendingScope === scope;
}
