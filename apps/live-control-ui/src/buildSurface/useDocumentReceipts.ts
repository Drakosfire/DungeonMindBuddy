import {useCallback, useEffect, useMemo, useRef, useState} from "react";
import {NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT} from "../api/liveTransport";
import {readDocumentReceipts, type DocumentReceipts} from "../api/documentReceipts";

const MAX_RECEIPT_CONFLICTS = 3;

type Result = {key: string; data?: DocumentReceipts; stale?: boolean; denied?: boolean; conflict?: boolean};
type ReceiptRead = Result & {retry?: () => void; observeGraph?: () => () => void};

export function useDocumentReceipts(
  worldId: string, documentId: string, revision: number, digest: string, deferGraphUntilInspection = false,
): ReceiptRead {
  const key = JSON.stringify([worldId, documentId, revision, digest]);
  const [result, setResult] = useState<Result>({key});
  const retry = useRef<(() => void) | undefined>(undefined);
  const graphViewers = useRef(0);
  const startGraphCheck = useRef<(() => void) | undefined>(undefined);
  const observeGraph = useCallback(() => {
    graphViewers.current++;
    startGraphCheck.current?.();
    return () => { graphViewers.current--; };
  }, []);
  useEffect(() => {
    let pending: AbortController | undefined;
    let timer: number | undefined;
    let delay = 1500;
    let activeReads = 0;
    let conflicts = 0;
    let awaitingInspection = false;
    // A gateway can return before the reservation transaction commits.
    // Re-read on a bounded backoff. Only the user can submit a command.
    let reservationChecks = 0;
    const refresh = async (includeGraph = false) => {
      awaitingInspection = false;
      window.clearTimeout(timer);
      pending?.abort();
      const request = pending = new AbortController();
      const timeout = window.setTimeout(() => request.abort(), 15000);
      try {
        const data = await readDocumentReceipts(worldId, documentId, request.signal, !includeGraph);
        if (request !== pending) return;
        const active = data.current?.refresh_pending || ["queued", "processing", "reconciling", "interrupted"].includes(data.state);
        if (!includeGraph && !active && data.current?.graph_check_pending === true) {
          // A partial outcome cannot settle a conflict in the full receipt.
          if (!conflicts) setResult({key, data});
          if (deferGraphUntilInspection && !conflicts && graphViewers.current === 0) {
            // The durable outcome is already visible. Only details need live Graph support.
            awaitingInspection = true;
            reservationChecks = 0;
            return;
          }
          timer = window.setTimeout(() => void refresh(true), 0);
          return;
        }
        conflicts = 0;
        setResult({key, data});
        if (data.current) reservationChecks = 0;
        // A successful active snapshot is not a failed connection. Keep the
        // first minute responsive, then limit read pressure on long jobs.
        if (data.current?.source === "requested" && data.current.refresh_pending &&
            ["queued", "processing", "reconciling"].includes(data.state) &&
            document.visibilityState !== "hidden") {
          delay = ++activeReads <= 40 ? 1500 : 5000;
        }
        if (reservationChecks > 0) reservationChecks--;
        else if (!active) return;
      } catch (error) {
        if (request !== pending) return;
        const status = (error as {status?: number})?.status;
        if (status === 409) {
          // The page or binding changed during inspection. Drop old evidence before retrying.
          const conflict = ++conflicts >= MAX_RECEIPT_CONFLICTS;
          setResult({key, stale: true, conflict});
          if (conflict) return;
        } else if (status && status >= 400 && status < 500 && status !== 429 && status !== 408) {
          setResult({key, denied: true});
          return;
        } else {
          setResult(old => ({key, stale: true, data: old.key === key ? old.data : undefined}));
        }
      } finally {
        window.clearTimeout(timeout);
      }
      timer = window.setTimeout(refresh, delay);
      delay = Math.min(30000, delay * 2);
    };
    startGraphCheck.current = () => {
      if (awaitingInspection) void refresh(true);
    };
    const wake = () => {
      delay = 1500;
      conflicts = 0;
      void refresh();
    };
    retry.current = () => {
      setResult({key, stale: true});
      wake();
    };
    const changed = (event: Event) => {
      const detail = (event as CustomEvent).detail;
      if (detail?.documentId === documentId && detail.worldId === worldId) {
        activeReads = 0;
        reservationChecks = detail.revision === revision ? 4 : 0;
        wake();
      }
    };
    const accessChanged = () => { setResult({key}); wake(); };
    window.addEventListener(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, accessChanged);
    window.addEventListener("focus", wake);
    window.addEventListener("online", wake);
    window.addEventListener("dmb:build-processing-changed", changed);
    wake();
    return () => {
      retry.current = undefined;
      startGraphCheck.current = undefined;
      window.clearTimeout(timer);
      pending?.abort();
      pending = undefined;
      window.removeEventListener(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, accessChanged);
      window.removeEventListener("focus", wake);
      window.removeEventListener("online", wake);
      window.removeEventListener("dmb:build-processing-changed", changed);
    };
  }, [key, worldId, documentId, revision, deferGraphUntilInspection]);
  return useMemo(() => {
    const current = result.key === key ? result : {key};
    if (!current.conflict && !deferGraphUntilInspection) return current;
    return {
      ...current,
      retry: current.conflict ? () => retry.current?.() : undefined,
      observeGraph: deferGraphUntilInspection ? observeGraph : undefined,
    };
  }, [result, key, deferGraphUntilInspection, observeGraph]);
}
