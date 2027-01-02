import { useEffect, useState } from "react";
import { apiFetch } from "../api/liveTransport";

const FIRST_SAVE_RECHECK_MS = 2_000;
const POLL_MS = 5_000;

interface PublicationStatus {
  pending: boolean;
  pending_saved_changes?: boolean;
}

export function useWorldIndexingStatus(worldId: string | null, checkOnMount: boolean, subject: string | null) {
  const scope = JSON.stringify([worldId, checkOnMount, subject]);
  const [pendingScope, setPendingScope] = useState<string | null>(null);

  useEffect(() => {
    if (worldId === null) return;
    const path = `/api/live/agent/worlds/${encodeURIComponent(worldId)}/search-publication`;
    let request: AbortController | undefined;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let lastPending = false;

    function stopRead() {
      clearTimeout(timer);
      request?.abort();
      request = undefined;
    }

    function refresh(afterSave = false) {
      if (document.hidden || request) return;
      clearTimeout(timer);
      const controller = new AbortController();
      request = controller;
      const { signal } = controller;
      void apiFetch<PublicationStatus>(
        path,
        { signal, cache: "no-store" },
      ).then(status => {
        if (signal.aborted) return;
        lastPending = (status.pending_saved_changes ?? status.pending) === true;
        setPendingScope(lastPending ? scope : null);
      }).catch(() => {
        // Retry an already-observed pending save after a transient read failure.
      }).finally(() => {
        if (request !== controller) return;
        request = undefined;
        if (lastPending && !document.hidden) {
          timer = setTimeout(refresh, afterSave ? FIRST_SAVE_RECHECK_MS : POLL_MS);
        }
      });
    }

    function onSourceSave(event: Event) {
      if (!(event instanceof CustomEvent) || event.detail !== worldId) return;
      stopRead();
      refresh(true);
    }

    function onFocus() {
      refresh();
    }

    function onVisibilityChange() {
      if (document.hidden) stopRead();
      else refresh();
    }

    setPendingScope(null);
    if (checkOnMount) refresh();
    window.addEventListener("buddy:search-source-saved", onSourceSave);
    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => {
      stopRead();
      window.removeEventListener("buddy:search-source-saved", onSourceSave);
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, [worldId, checkOnMount, scope]);

  return worldId !== null && pendingScope === scope;
}
