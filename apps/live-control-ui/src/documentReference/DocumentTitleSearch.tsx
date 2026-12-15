import { memo, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { listWorkspacePageInventory, listWorldPlanInventoryPage } from '../api/liveApi';
import { owningDocumentHref, type DocumentReference } from './documentReference';

type Result = { target: DocumentReference; title: string; updatedAt: string };
type Cursor = { updatedAt: string; documentId: string };
type Page = { results: Result[]; next: Cursor | null };
type SearchPage = Page & { failed: boolean };
type Inventory = { next_before_updated_at: string | null; next_before_document_id: string | null };
const pageSize = 24;

function nextPage(value: Inventory): Cursor | null {
  return value.next_before_updated_at && value.next_before_document_id
    ? { updatedAt: value.next_before_updated_at, documentId: value.next_before_document_id } : null;
}

async function searchPage(surface: DocumentReference['surface'], worldId: string, titleQuery: string,
  signal: AbortSignal, before?: Cursor): Promise<Page> {
  const response = surface === 'build'
    ? await listWorkspacePageInventory({ worldId, status: 'active', titleQuery, limit: pageSize }, before, signal)
    : await listWorldPlanInventoryPage(worldId, before, signal, { titleQuery, limit: pageSize });
  const results: Result[] = [];
  for (const record of response.records) {
    if (record.world_id !== worldId || record.status !== 'active') continue;
    if (surface === 'build' && (record.kind !== 'worldbuilding_source' || record.content_status !== 'committed')) continue;
    if (surface === 'plan' && record.kind !== 'plan') continue;
    results.push({ target: { surface, worldId, documentId: record.document_id }, title: record.title, updatedAt: record.updated_at });
  }
  return { results, next: nextPage(response) };
}

type Matches = { build: SearchPage; plan: SearchPage };

const TitleResults = memo(function TitleResults({ current }: { current: Matches }) {
  const results = [...current.build.results, ...current.plan.results].sort((a, b) =>
    a.title.localeCompare(b.title) || b.updatedAt.localeCompare(a.updatedAt) || a.target.documentId.localeCompare(b.target.documentId));
  const labels = new Map<string, string | null>();
  const rows = results.map(result => {
    const { target, title, updatedAt } = result;
    const label = JSON.stringify([target.surface, title, updatedAt]);
    const first = labels.get(label);
    labels.set(label, first === undefined || first === target.documentId ? target.documentId : null);
    return { ...result, label };
  });
  return <ul aria-label="Matching saved documents">
    {rows.map(({ target, title, updatedAt, label }) => <li key={target.documentId}>
      <a data-document-reference href={owningDocumentHref(target)}>{title}</a>{' '}
      <small>{target.surface === 'build' ? 'Build page' : 'Adventure'} · {new Date(updatedAt).toLocaleString()}
        {labels.get(label) === null && <> · {target.documentId}</>}
      </small>
    </li>)}
  </ul>;
});

export function DocumentTitleSearch({ worldId, query, onQueryChange, onResultsReady, visible = true }: {
  worldId: string;
  query: string;
  onResultsReady: () => void;
  onQueryChange: (query: string) => void;
  visible?: boolean;
}) {
  const requestedAt = useRef(performance.now());
  const [searchMs, setSearchMs] = useState<number>();
  const input = useRef<HTMLInputElement>(null);
  useLayoutEffect(() => { if (visible) input.current?.focus({ preventScroll: true }); }, [visible]);
  const [attempt, setAttempt] = useState(0);
  const [outcome, setOutcome] = useState<Matches & { key: string }>();
  const [loadingMore, setLoadingMore] = useState(false);
  const pending = useRef<AbortController | null>(null);
  const titleQuery = query.trim();
  const key = JSON.stringify([worldId, titleQuery, attempt]);
  useEffect(() => {
    if (!titleQuery) return;
    const abort = new AbortController();
    pending.current = abort;
    setLoadingMore(false);
    const timer = window.setTimeout(() => {
      const read = async (surface: DocumentReference['surface']): Promise<SearchPage> => {
        try { return { ...await searchPage(surface, worldId, titleQuery, abort.signal), failed: false }; }
        catch { return { results: [], next: null, failed: true }; }
      };
      void Promise.all([read('build'), read('plan')]).then(([build, plan]) => {
        if (!abort.signal.aborted) setOutcome({ key, build, plan });
      });
    }, 150);
    return () => { window.clearTimeout(timer); abort.abort(); };
  }, [worldId, titleQuery, key]);

  const current = outcome?.key === key ? outcome : undefined;
  const hasResults = current && (current.build.results.length > 0 || current.plan.results.length > 0);
  const incomplete = current?.build.failed || current?.plan.failed;
  useLayoutEffect(() => {
    if (!visible || !current) return;
    onResultsReady();
    if (searchMs !== undefined) return;
    const frame = requestAnimationFrame(() => setSearchMs(performance.now() - requestedAt.current));
    return () => cancelAnimationFrame(frame);
  }, [current, onResultsReady, visible, searchMs]);

  async function loadMore() {
    const signal = pending.current?.signal;
    if (!current || !signal || loadingMore) return;
    setLoadingMore(true);
    async function append(surface: DocumentReference['surface'], page: SearchPage): Promise<SearchPage> {
      if (!page.next) return page;
      try {
        const more = await searchPage(surface, worldId, titleQuery, signal!, page.next);
        const seen = new Set(page.results.map(result => result.target.documentId));
        return { results: [...page.results, ...more.results.filter(result => !seen.has(result.target.documentId))],
          next: more.next, failed: false };
      } catch {
        return { ...page, failed: true };
      }
    }
    const [build, plan] = await Promise.all([append('build', current.build), append('plan', current.plan)]);
    if (signal.aborted) return;
    setOutcome({ key, build, plan });
    setLoadingMore(false);
  }

  return <div hidden={!visible} data-document-search-ms={visible && !incomplete && hasResults ? searchMs?.toFixed(1) : undefined}>
    <label>
      Document title
      <input ref={input} type="search" autoFocus value={query} maxLength={120}
        onChange={event => {
          requestedAt.current = performance.now();
          setSearchMs(undefined);
          onQueryChange(event.target.value);
        }} />
    </label>
    {titleQuery && !current && <p role="status">Searching this World…</p>}
    {incomplete && <p role="status">Some saved documents could not be searched.{' '}
      <button type="button" onClick={() => {
        requestedAt.current = performance.now();
        setSearchMs(undefined);
        setAttempt(value => value + 1);
      }}>Retry search</button>
    </p>}
    {current && !hasResults && !incomplete && <p role="status">No matching saved documents.</p>}
    {hasResults && <TitleResults current={current} />}
    {(current?.build.next || current?.plan.next) &&
      <button type="button" disabled={loadingMore} onClick={() => void loadMore()}>
        {loadingMore ? 'Loading more documents…' : 'Load more documents'}
      </button>}
  </div>;
}
