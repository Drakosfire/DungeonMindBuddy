import { useCallback, useEffect, useRef, useState } from "react";

import {
  admitNativeWorldSource,
  getNativeWorldSourceAdmissionStatus,
} from "../api/liveApi";
import type { NativeWorldSourceAdmissionStatus } from "../api/types";

export interface BuildNativeWorldSourceEvidenceState {
  status: NativeWorldSourceAdmissionStatus | null;
  loading: boolean;
  retrying: boolean;
  error: string | null;
  reload: () => Promise<void>;
  retry: () => Promise<void>;
}

export function useBuildNativeWorldSourceEvidence(
  documentId: string,
  revision: number | null,
): BuildNativeWorldSourceEvidenceState {
  const [response, setResponse] = useState<NativeWorldSourceAdmissionStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [retrying, setRetrying] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const generation = useRef(0);
  const status = response?.document_id === documentId && response.loaded_revision === revision
    ? response : null;

  const reload = useCallback(async () => {
    if (revision === null) return;
    const current = ++generation.current;
    setLoading(true);
    setRetrying(false);
    setError(null);
    try {
      const result = await getNativeWorldSourceAdmissionStatus(documentId, revision);
      if (generation.current === current) setResponse(result);
    } catch (caught) {
      if (generation.current === current) {
        setResponse(null);
        setError(caught instanceof Error ? caught.message : "Native source status is unavailable");
      }
    } finally {
      if (generation.current === current) setLoading(false);
    }
  }, [documentId, revision]);

  const retry = useCallback(async () => {
    if (!status) {
      await reload();
      return;
    }
    const current = ++generation.current;
    const isCurrent = () => generation.current === current;
    setRetrying(true);
    setError(null);
    try {
      const result = await admitNativeWorldSource(
        documentId,
        status.loaded_revision,
        status.body_sha256,
      );
      if (isCurrent()) setResponse(result);
    } catch (caught) {
      if (isCurrent()) {
        setError(caught instanceof Error ? caught.message : "Native source admission is still pending");
        await reload();
      }
    } finally {
      if (isCurrent()) setRetrying(false);
    }
  }, [documentId, reload, status]);

  useEffect(() => {
    if (revision === null) {
      setResponse(null);
      setError(null);
      setLoading(true);
      setRetrying(false);
      return;
    }
    void reload();
    return () => {
      generation.current += 1;
    };
  }, [reload, revision]);

  return {
    status,
    loading,
    retrying,
    error,
    reload,
    retry,
  };
}
