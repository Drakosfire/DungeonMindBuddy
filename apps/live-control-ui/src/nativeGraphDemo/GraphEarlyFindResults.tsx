import { useEffect, useLayoutEffect, useRef, useState, type RefObject } from "react";
import type { AuthoredGraphReferenceV1 } from "../api/types";
import { isGraphAccessDenied, NativeGraphDemoApiError, type NativeGraphDemoApi } from "./nativeGraphDemoApi";

type FindObjects = NonNullable<NativeGraphDemoApi["findObjects"]>;

type SearchResult = {
  readonly term: string;
  readonly search: FindObjects;
} & (
  | { readonly matches: readonly AuthoredGraphReferenceV1[]; readonly error?: never }
  | { readonly matches?: never; readonly error: string; readonly retryable?: boolean }
);

export function GraphEarlyFindResults({ query, search, inputRef, onOpen }: {
  readonly query: string;
  readonly search: FindObjects;
  readonly inputRef: RefObject<HTMLInputElement | null>;
  readonly onOpen: (reference: AuthoredGraphReferenceV1) => void;
}) {
  const term = query.trim();
  const length = [...term].length;
  const canSearch = length >= 2 && length <= 120;
  const [result, setResult] = useState<SearchResult>();
  const [attempt, setAttempt] = useState(0);
  const matchesRef = useRef<HTMLUListElement>(null);
  useLayoutEffect(() => () => {
    if (matchesRef.current?.contains(document.activeElement)) {
      inputRef.current?.focus({ preventScroll: true });
    }
  }, [inputRef]);
  useEffect(() => {
    setResult(undefined);
    if (!canSearch) return;
    const controller = new AbortController();
    const debounce = window.setTimeout(() => {
      void search(term, controller.signal).then(matches => {
        if (!controller.signal.aborted) setResult({ term, search, matches });
      }, error => {
        if (controller.signal.aborted) return;
        let message = "Name search is unavailable. Try another search or wait for the canvas.";
        if (isGraphAccessDenied(error)) message = "You no longer have access to search this World.";
        else if (error instanceof NativeGraphDemoApiError && error.code === "find_unavailable") {
          message = "Find is available when the Graph opens.";
        } else if (error instanceof NativeGraphDemoApiError && error.code === "stale_revision") {
          setResult({ term, search, error: error.message, retryable: true });
          return;
        }
        setResult({ term, search, error: message });
      });
    }, 200);
    return () => { window.clearTimeout(debounce); controller.abort(); };
  }, [attempt, canSearch, search, term]);

  if (length < 2) return <p>Enter the full name or alias of an object.</p>;
  if (length > 120) return <p>Use up to 120 characters for name search.</p>;
  if (result?.term !== term || result.search !== search) return <p role="status">Searching recorded names…</p>;
  if (result.error) return <>
    <p role="status">{result.error}</p>
    {result.retryable ? <button type="button" onClick={() => {
      inputRef.current?.focus({ preventScroll: true });
      setResult(undefined);
      setAttempt(attempt + 1);
    }}>Retry search</button> : null}
  </>;
  if (!result.matches?.length) return <p role="status">No exact matches. Try another name or search the canvas when it opens.</p>;
  return <>
    <p role="status">Showing up to 20 exact name matches.</p>
    <ul ref={matchesRef} aria-label="Matching graph objects">{result.matches.map(reference => (
      <li key={reference.node_id}>
        <button type="button" data-graph-search-result
          aria-label={`Open ${reference.label} (${reference.node_id})`} onClick={() => onOpen(reference)}>
          {reference.label} <small>{reference.node_id}</small>
        </button>
      </li>
    ))}</ul>
  </>;
}
