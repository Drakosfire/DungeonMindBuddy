import { useEffect, useState } from "react";
import { apiFetch } from "../api/liveTransport";

const POLL_MS = 5_000;

export function WorldIndexingStatus({ worldId, checkOnMount = true }: { worldId: string; checkOnMount?: boolean }) {
  const [pending, setPending] = useState(false);

  useEffect(() => {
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
        `/api/live/agent/worlds/${encodeURIComponent(worldId)}/search-publication`,
        { signal, cache: "no-store" },
      ).then(status => {
        if (signal.aborted) return;
        lastPending = status.pending === true;
        setPending(lastPending);
      }).catch(() => {
        // Retry an already-observed pending save after a transient read failure.
      }).finally(() => {
        if (!signal.aborted && lastPending) timer = setTimeout(refresh, POLL_MS);
      });
    }

    setPending(false);
    if (checkOnMount) refresh();
    window.addEventListener("buddy:document-saved", refresh);
    window.addEventListener("focus", refresh);
    return () => {
      clearTimeout(timer);
      request?.abort();
      window.removeEventListener("buddy:document-saved", refresh);
      window.removeEventListener("focus", refresh);
    };
  }, [worldId, checkOnMount]);

  return <span className="app-nav-indexing-status" role="status" hidden={!pending}>
    {pending ? "Indexing saved pages and recaps…" : null}
  </span>;
}
