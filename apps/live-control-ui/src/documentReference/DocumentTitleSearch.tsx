import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { listWorkspacePageInventory, listWorldPlanInventoryPage } from '../api/liveApi';
import { owningDocumentHref, type DocumentReference } from './documentReference';

type Result = { target: DocumentReference; title: string; updatedAt: string };

export function DocumentTitleSearch({ worldId, query, onQueryChange, onResultsReady }: {
  worldId: string;
  query: string;
  onResultsReady: () => void;
  onQueryChange: (query: string) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  useLayoutEffect(() => { input.current?.focus({ preventScroll: true }); }, []);
  const [attempt, setAttempt] = useState(0);
  const [outcome, setOutcome] = useState<{
    worldId: string; query: string; attempt: number; results: Result[]; incomplete: boolean; truncated: boolean;
  }>();
  const titleQuery = query.trim();
  useEffect(() => {
    if (!titleQuery) return;
    const abort = new AbortController();
    const limit = 24;
    const timer = window.setTimeout(() => {
      void Promise.allSettled([
        listWorkspacePageInventory({ worldId, status: 'active', titleQuery, limit }, undefined, abort.signal),
        listWorldPlanInventoryPage(worldId, undefined, abort.signal, { titleQuery, limit }),
      ]).then(([pages, plans]) => {
        if (abort.signal.aborted) return;
        const results: Result[] = [];
        if (pages.status === 'fulfilled') {
          for (const page of pages.value.records) {
            if (page.world_id !== worldId || page.kind !== 'worldbuilding_source' || page.content_status !== 'committed') continue;
            results.push({ target: { worldId, surface: 'build', documentId: page.document_id },
              title: page.title, updatedAt: page.updated_at });
          }
        }
        if (plans.status === 'fulfilled') {
          for (const plan of plans.value.records) {
            if (plan.world_id !== worldId || plan.kind !== 'plan') continue;
            results.push({ target: { worldId, surface: 'plan', documentId: plan.document_id },
              title: plan.title, updatedAt: plan.updated_at });
          }
        }
        results.sort((a, b) => a.title.localeCompare(b.title) || b.updatedAt.localeCompare(a.updatedAt));
        const incomplete = pages.status === 'rejected' || plans.status === 'rejected';
        const truncated = (pages.status === 'fulfilled' && !!pages.value.next_before_document_id)
          || (plans.status === 'fulfilled' && !!plans.value.next_before_document_id);
        setOutcome({ query: titleQuery, worldId, attempt, results, incomplete, truncated });
      });
    }, 150);
    return () => { window.clearTimeout(timer); abort.abort(); };
  }, [worldId, titleQuery, attempt]);

  const current = outcome?.worldId === worldId && outcome.query === titleQuery && outcome.attempt === attempt
    ? outcome : undefined;
  useLayoutEffect(() => { if (current) onResultsReady(); }, [current, onResultsReady]);
  return <>
    <label>
      Document title
      <input ref={input} type="search" autoFocus value={query} maxLength={120}
        onChange={event => onQueryChange(event.target.value)} />
    </label>
    {titleQuery && !current && <p role="status">Searching this World…</p>}
    {current?.incomplete && <p role="status">Some saved documents could not be searched.{' '}
      <button type="button" onClick={() => setAttempt(value => value + 1)}>Retry search</button>
    </p>}
    {current && !current.results.length && !current.incomplete && <p role="status">No matching saved documents.</p>}
    {current?.results.length ? <ul aria-label="Matching saved documents">
      {current.results.map(({ target, title, updatedAt }) => <li key={target.documentId}>
        <a data-document-reference href={owningDocumentHref(target)}>{title}</a>{' '}
        <small>{target.surface === 'build' ? 'Build page' : 'Plan'} · {new Date(updatedAt).toLocaleDateString()}</small>
      </li>)}
    </ul> : null}
    {current?.truncated && <p>Refine the title to see more specific matches.</p>}
  </>;
}
