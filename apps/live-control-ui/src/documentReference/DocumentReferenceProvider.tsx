import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode, type MouseEvent, type KeyboardEvent } from 'react';
import { createPortal } from 'react-dom';
import { slugifyHeading } from '../markdownReader/markdownReaderHeadingId';
import { getNativeGraphAccessGeneration, NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT } from '../api/liveApi';
import { createDocumentInspectionCache } from './documentInspectionCache';
import { followSavedTagLayout } from './followSavedTagLayout';
import { SurfaceWorldPicker } from '../shared/SurfaceWorldPicker';
import { DocumentImageContext, type DocumentImage } from './documentImageContext';
import { DocumentImageInspector } from './DocumentImageInspector';
import { DocumentTitleSearch } from './DocumentTitleSearch';
import { deferredComponent } from '../ui/deferredComponent';
import { findDocumentGraphTag, owningDocumentHref, parseDocumentReference, type ReferenceParse } from './documentReference';
import { resolveDocumentReference, type DocumentInspection } from './resolveDocumentReference';
import './documentReference.css';

const DeferredReferenceBody = deferredComponent(() => import('./DocumentReferenceBody'), 'saved document content');

const DeferredReferenceEditor = deferredComponent(() => import('./DocumentReferenceEditor'), 'document editor');

type Entry = (Exclude<ReferenceParse, { kind: 'other' }> | { kind: 'search'; worldId: string | null; identity: string }) & { scroll: number | null; returnLink?: { href: string; occurrence: number } };
export function DocumentReferenceProvider({ children, worldId, worldName, sourceIdentity, searchIdentity = sourceIdentity, enabled = true, toolbar, editorAccount, load = resolveDocumentReference }: {
  children: ReactNode; worldId: string | null; worldName?: string; sourceIdentity: string; searchIdentity?: string; enabled?: boolean;
  toolbar?: HTMLElement | null;
  editorAccount?: string | null;
  load?: typeof resolveDocumentReference;
}) {
  const cache = useMemo(() => load === resolveDocumentReference ? createDocumentInspectionCache(load) : null,
    [load, sourceIdentity, worldId, enabled]);
  const [searchWorld, setSearchWorld] = useState<{ id: string; name: string }>();
  const effectiveWorldId = worldId ?? searchWorld?.id ?? null;
  const titleInput = useRef<HTMLInputElement>(null);
  const [history, setHistory] = useState<Entry[]>([]);
  const [editing, setEditing] = useState<{ entry: Entry; target: Extract<ReferenceParse, { kind: 'document' }>['target']; title: string; digest?: string; scroll: number }>();
  const [editHold, setEditHold] = useState(false);
  const [editMessage, setEditMessage] = useState(false);
  const editReturn = useRef<number | null>(null);
  const [media, setMedia] = useState<{ entry: Entry; image: DocumentImage; trigger: HTMLElement; scroll: number; accessGeneration: number; failed?: boolean }>();
  const mediaReturn = useRef<{ trigger: HTMLElement; scroll: number } | null>(null);
  const [missingPassage, setMissingPassage] = useState<Entry | null>(null);
  const [outcome, setOutcome] = useState<{ entry: Entry; readId?: number; data?: DocumentInspection; error?: string } | null>(null);
  const trigger = useRef<HTMLElement | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const opening = useRef<{ started: number; recorded: boolean; cached: boolean; readReady?: number } | null>(null);
  const [passageSample, setPassageSample] = useState<{
    readId: number; ms: number; readMs: number; read: "reopen" | "uncached";
    readerTransferBytes?: number;
    readerEncodedBytes?: number;
  }>();
  const positionedDocument = useRef<Entry | null>(null);
  const restoredSearch = useRef<Entry | null>(null);
  const pane = useRef<HTMLElement | null>(null);
  const openButton = useRef<HTMLButtonElement>(null);
  const closeButton = useRef<HTMLButtonElement | null>(null);
  const generation = useRef(0);
  const sourceScroll = useRef<{ element: HTMLElement; top: number; left: number }[]>([]);
  const restoreOnClose = useRef(false);
  const active = history.at(-1);
  const currentEdit = editing?.entry === active ? editing : undefined;
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    if (!cache) return;
    const invalidate = (event: Event) => {
      if (!(event instanceof CustomEvent) || typeof event.detail !== 'string') return;
      cache.invalidate(event.detail);
      if (active?.kind === 'document' && active.target.documentId === event.detail) {
        generation.current += 1;
        setRefresh(value => value + 1);
      }
    };
    window.addEventListener('buddy:document-saved', invalidate);
    return () => window.removeEventListener('buddy:document-saved', invalidate);
  }, [cache, active]);
  const inspected = media?.entry === active && media?.accessGeneration === getNativeGraphAccessGeneration()
    && outcome?.entry === active && outcome?.data ? media : undefined;
  useEffect(() => {
    const retire = () => {
      generation.current += 1;
      setMedia(undefined);
      setEditing(undefined);
      setEditHold(false);
      setEditMessage(false);
      setOutcome(null);
      setRefresh(value => value + 1);
    };
    window.addEventListener(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, retire);
    return () => window.removeEventListener(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, retire);
  }, []);
  const openMedia = useCallback((image: DocumentImage, trigger: HTMLElement) => {
    if (!active) return;
    setMedia({ entry: active, image, trigger, scroll: pane.current?.scrollTop ?? 0,
      accessGeneration: getNativeGraphAccessGeneration() });
    closeButton.current?.focus({ preventScroll: true });
  }, [active]);
  const backFromMedia = () => {
    if (!inspected) return;
    mediaReturn.current = inspected;
    setMedia(undefined);
  };
  useLayoutEffect(() => {
    if (inspected && pane.current) pane.current.scrollTop = 0;
    if (inspected || !mediaReturn.current || !pane.current) return;
    const { trigger, scroll } = mediaReturn.current;
    mediaReturn.current = null;
    pane.current.scrollTop = scroll;
    (trigger.isConnected ? trigger : closeButton.current)?.focus({ preventScroll: true });
  }, [inspected]);
  const dismissEditor = useCallback(() => {
    if (currentEdit) editReturn.current = currentEdit.scroll;
    setEditing(undefined);
    setEditHold(false);
    setEditMessage(false);
  }, [currentEdit]);
  useLayoutEffect(() => {
    if (currentEdit && pane.current) pane.current.scrollTop = 0;
    if (!currentEdit && editReturn.current !== null && pane.current) {
      pane.current.scrollTop = editReturn.current;
      editReturn.current = null;
      pane.current.querySelector<HTMLElement>('[data-edit-saved-document]')?.focus({ preventScroll: true });
    }
  }, [currentEdit]);
  function requestClose() {
    if (currentEdit && editHold) { setEditMessage(true); return; }
    close();
  }
  const close = useCallback(() => {
    generation.current += 1;
    opening.current = null;
    restoreOnClose.current = true;
    setHistory([]); setOutcome(null); setSearchWorld(undefined); setMedia(undefined); setEditing(undefined); setEditHold(false); setEditMessage(false);
    dialog.current?.close?.();
  }, []);
  useLayoutEffect(() => {
    // The toolbar can open before the workspace publishes its first document.
    if (enabled && active?.kind === 'search' && active.worldId === worldId && active.identity === searchIdentity) return;
    generation.current += 1; setHistory([]); setOutcome(null); setSearchWorld(undefined); setMedia(undefined); setEditing(undefined); setEditHold(false); setEditMessage(false); trigger.current = null;
    sourceScroll.current = []; restoreOnClose.current = false;
  }, [worldId, sourceIdentity, searchIdentity, enabled]);
  useLayoutEffect(() => {
    if (active || !restoreOnClose.current) return;
    for (const saved of sourceScroll.current) {
      if (saved.element.isConnected) { saved.element.scrollTop = saved.top; saved.element.scrollLeft = saved.left; }
    }
    sourceScroll.current = []; restoreOnClose.current = false;
    if (trigger.current?.isConnected) trigger.current.focus({ preventScroll: true });
    trigger.current = null;
  }, [active]);
  useEffect(() => {
    if (!active || active.kind === "search") return;
    const current = ++generation.current;
    const accessGeneration = getNativeGraphAccessGeneration();
    if (active.kind === 'invalid') { setOutcome({ entry: active, error: active.message }); return; }
    if (!effectiveWorldId) { setOutcome({ entry: active, error: 'Select a World to inspect this reference.' }); return; }
    if (opening.current && !opening.current.recorded) {
      opening.current.cached = cache?.isReopen(active.target, effectiveWorldId, accessGeneration) ?? false;
    }
    DeferredReferenceBody.preload();
    void (cache?.read(active.target, effectiveWorldId, accessGeneration) ?? load(active.target, effectiveWorldId)).then(data => {
      if (generation.current !== current) return;
      if (getNativeGraphAccessGeneration() !== accessGeneration) {
        cache?.invalidate(active.target.documentId);
        setOutcome({ entry: active, error: 'World access changed. Reopen this document to check access.' });
        return;
      }
      if (opening.current && !opening.current.recorded) opening.current.readReady = performance.now();
      setOutcome({ entry: active, data, readId: current });
    }).catch(error => {
      if (generation.current === current) setOutcome({ entry: active, error: error instanceof Error ? error.message : 'Saved document unavailable.' });
    });
    return () => { generation.current += 1; };
  }, [active, cache, effectiveWorldId, load, refresh]);
  const open = Boolean(active);
  useLayoutEffect(() => {
    const element = dialog.current;
    if (!open || !element) return;
    if (element.showModal) element.showModal();
    else element.setAttribute("open", "");
    if (active?.kind !== "search") closeButton.current?.focus({ preventScroll: true });
    return () => { if (element.open) element.close?.(); };
  }, [open]);
  useLayoutEffect(() => {
    // Native modal opening moves focus. Only take it back for a new search.
    if (active?.kind === 'search' && active.scroll === null) {
      titleInput.current?.focus({ preventScroll: true });
    }
  }, [active, effectiveWorldId]);
  useEffect(() => {
    if (!toolbar || !enabled || open) return;
    const shortcut = (event: globalThis.KeyboardEvent) => {
      if (event.defaultPrevented || event.repeat || event.isComposing || event.code !== "KeyO"
        || !event.altKey || !event.shiftKey || event.ctrlKey || event.metaKey) return;
      if (event.target instanceof Element && event.target.closest('dialog, input, textarea, select, [contenteditable="true"]')) return;
      event.preventDefault();
      openButton.current?.click();
    };
    window.addEventListener('keydown', shortcut);
    return () => window.removeEventListener('keydown', shortcut);
  }, [toolbar, enabled, open]);
  function rememberOrigin(element: HTMLElement) {
    trigger.current = element;
    sourceScroll.current = [];
    for (let ancestor = element.parentElement; ancestor; ancestor = ancestor.parentElement) {
      sourceScroll.current.push({ element: ancestor, top: ancestor.scrollTop, left: ancestor.scrollLeft });
    }
  }
  const activate = (event: MouseEvent<HTMLDivElement> | KeyboardEvent<HTMLDivElement>) => {
    if (!enabled || currentEdit || event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey
      || ('button' in event && event.button !== 0) || ('key' in event && event.key !== 'Enter')) return;
    const element = event.target instanceof Element ? event.target.closest('a[data-web-source-link],a[data-document-reference]') : null;
    if (!(element instanceof HTMLAnchorElement)) return;
    const parsed = parseDocumentReference(element.getAttribute('href') ?? '', window.location.origin);
    if (parsed.kind === 'other') return;
    event.preventDefault(); event.stopPropagation();
    opening.current = { started: performance.now(), recorded: false, cached: false };
    if (parsed.kind === "document") DeferredReferenceBody.preload();

    generation.current += 1;
    if (!active) rememberOrigin(element);
    if (active) closeButton.current?.focus({ preventScroll: true });
    const scroll = pane.current?.scrollTop ?? 0;
    const href = element.getAttribute('href');
    const occurrence = href && pane.current ? Array.from(pane.current.querySelectorAll('a:not([hidden] a)'))
      .filter(link => link.getAttribute('href') === href).indexOf(element) : -1;
    const returnLink = href && occurrence >= 0 ? { href, occurrence } : undefined;
    setHistory(items => [...items.slice(-15).map((item, index, kept) => index === kept.length - 1 ? { ...item, scroll, returnLink } : item), { ...parsed, scroll: null }]);
  };
  const data = outcome && outcome.entry === active ? outcome.data : undefined;
  const error = outcome && outcome.entry === active ? outcome.error : undefined;
  const restoreBodyScroll = useCallback((bundleUrl?: string) => {
    const body = pane.current;
    if (!body || !active || (active.kind !== 'search' && outcome?.entry !== active)) return;
    if (active.kind === 'search') {
      if (active.scroll === null || restoredSearch.current === active) return;
      restoredSearch.current = active;
    }
    if (active.kind === 'document') {
      if (positionedDocument.current === active) return;
      positionedDocument.current = active;
    }
    body.scrollTop = active.scroll ?? 0;
    if (active.returnLink) {
      const { href, occurrence } = active.returnLink;
      const links = Array.from(body.querySelectorAll<HTMLAnchorElement>('a:not([hidden] a)')).filter(link =>
        link.getAttribute('href') === href);
      links[occurrence]?.focus({ preventScroll: true });
    }
    if (active.kind !== 'document') return;
    const { heading: hint, graphTag } = active.target;
    let id = hint ?? "";
    try { id = decodeURIComponent(id); } catch { /* An invalid escape cannot match a generated heading. */ }
    const heading = id ? Array.from(body.querySelectorAll<HTMLElement>('h1,h2,h3,h4,h5,h6'))
      .find(element => (element.id || slugifyHeading(element.textContent ?? '')) === id) : undefined;
    const tag = graphTag ? findDocumentGraphTag(body, graphTag) : undefined;
    const target = tag ?? heading;
    const header = body.querySelector('header');
    const reveal = () => {
      if (!target) return;
      body.scrollTop += target.getBoundingClientRect().top - body.getBoundingClientRect().top
        - (header?.offsetHeight ?? 0);
    };
    setMissingPassage((hint || graphTag) && !target ? active : null);
    if (target && active.scroll === null) {
      reveal();
      target.setAttribute('data-reference-target', '');
    }
    const content = body.querySelector<HTMLElement>('[data-document-reading-body]');
    const stopFollowing = tag && content && active.scroll === null
      ? followSavedTagLayout(content, body, () => {
          const targetBounds = tag.getBoundingClientRect();
          const viewport = body.getBoundingClientRect();
          if (targetBounds.top < (header?.getBoundingClientRect().bottom ?? viewport.top)
            || targetBounds.bottom > viewport.bottom) reveal();
        })
      : undefined;
    const sample = opening.current;
    let painted = 0;
    const frame = requestAnimationFrame(() => {
      painted = requestAnimationFrame(() => {
        if (!sample || sample.readReady === undefined || sample !== opening.current || sample.recorded || active.scroll !== null || ((hint || graphTag) && !target)) return;
        const next = heading?.nextElementSibling;
        const beginning = body.querySelector('[data-document-reading-body] p, [data-document-reading-body] li');
        const passage = heading
          ? next && !next.matches('h1,h2,h3,h4,h5,h6') && next.textContent?.trim() ? next : heading
          : tag ?? beginning;
        if (!passage?.textContent?.trim()) return;
        const bounds = passage.getBoundingClientRect();
        const viewport = body.getBoundingClientRect();
        const headerBottom = body.querySelector('header')?.getBoundingClientRect().bottom ?? viewport.top;
        if (bounds.bottom <= headerBottom || bounds.top >= viewport.bottom) return;
        sample.recorded = true;
        const name = sample.cached ? 'buddy-document-reopen-passage' : 'buddy-document-uncached-passage';
        performance.clearMeasures(name);
        const duration = performance.measure(name, { start: sample.started, end: performance.now() }).duration;
        const readerResource = bundleUrl ? performance.getEntriesByName(bundleUrl, "resource")
          .find(entry => entry.startTime >= sample.started) as PerformanceResourceTiming | undefined : undefined;
        if (outcome?.readId !== undefined) setPassageSample({
          readId: outcome.readId, ms: duration, readMs: sample.readReady - sample.started, read: sample.cached ? "reopen" : "uncached",
          readerTransferBytes: readerResource?.transferSize,
          readerEncodedBytes: readerResource?.encodedBodySize,
        });
      });
    });
    return () => {
      stopFollowing?.();
      if (positionedDocument.current === active) positionedDocument.current = null;
      cancelAnimationFrame(frame);
      cancelAnimationFrame(painted);
      target?.removeAttribute('data-reference-target');
    };
  }, [outcome, active]);
  const observed = data && passageSample?.readId === outcome?.readId && !inspected && !currentEdit
    ? passageSample : undefined;
  return <div className="document-reference-capability" onClickCapture={activate} onKeyDownCapture={activate}>
    {children}
    {toolbar && enabled && createPortal(
      <button ref={openButton} type="button" className="document-window-open" aria-label="Open document"
        aria-keyshortcuts="Alt+Shift+O" title="Open document (Alt+Shift+O)"
        onClick={event => {
          rememberOrigin(event.currentTarget);
          setHistory([{ kind: "search", worldId, identity: searchIdentity, scroll: null }]);
        }}>
        <svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none"
          stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round">
          <path d="M12 6Q7 3 2 5V19Q7 17 12 20Q17 17 22 19V5Q17 3 12 6V20" />
        </svg>
      </button>, toolbar)}
    {active && createPortal(
      <dialog ref={dialog} className="document-reference-window" aria-label={inspected?.image.alt || (active.kind === 'search' ? 'Open document' : data?.title ?? 'Document reference')}
        onCancel={event => {
          if (event.target !== event.currentTarget) return;
          event.preventDefault(); event.stopPropagation();
          if (inspected) backFromMedia(); else requestClose();
        }}
        onKeyDown={event => { if (event.key === 'Escape') event.stopPropagation(); }}>
      <section ref={pane} className="document-reference" aria-label="Document reference"
        data-passage-ms={observed?.ms.toFixed(1)} data-passage-read={observed?.read}
        data-passage-chars={observed ? data?.markdown.length : undefined} data-passage-read-ms={observed?.readMs.toFixed(1)}
        data-reader-transfer-bytes={observed?.readerTransferBytes} data-reader-encoded-bytes={observed?.readerEncodedBytes}>
        <header>
          {inspected && <button type="button" onClick={backFromMedia}>← Back to document</button>}
          {!inspected && !currentEdit && history.length > 1 && <button type="button" onClick={() => { closeButton.current?.focus({ preventScroll: true }); generation.current += 1; setHistory(items => items.slice(0, -1)); }}>← Previous reference</button>}
          <button ref={closeButton} type="button" onClick={requestClose}>Close reference</button>
        </header>
        {inspected && (inspected.failed
          ? <p role="alert">This image is unavailable. <button type="button" onClick={backFromMedia}>Return to document</button></p>
          : <DocumentImageInspector {...inspected.image} onUnavailable={() => setMedia({ ...inspected, failed: true })} />)}
        {currentEdit && editorAccount && <>
          <h2>Edit {currentEdit.title}</h2>
          <p>World · {searchWorld?.name ?? worldName ?? currentEdit.target.worldId}</p>
          {editMessage && <p role="status">Use the editor’s return action to keep your draft. If Save is running, wait for it to finish.</p>}
          <DeferredReferenceEditor target={currentEdit.target} account={editorAccount}
            expectedDigest={currentEdit.digest} onDismiss={dismissEditor} onHold={setEditHold} />
        </>}
        <div hidden={Boolean(inspected || currentEdit)}>
        {history[0]?.kind === 'search' && effectiveWorldId && <>
          {searchWorld && active.kind === 'search' && <p>Searching {searchWorld.name}</p>}
          <DocumentTitleSearch key={effectiveWorldId} worldId={effectiveWorldId} inputRef={titleInput}
            visible={active.kind === 'search'} onResultsReady={restoreBodyScroll} />
        </>}
        {active.kind === 'search' ? effectiveWorldId ? null
          : <SurfaceWorldPicker onSelect={world => setSearchWorld({ id: world.world_id, name: world.name })} /> : error ? <p role="alert">{error}</p> : data ? <>
          <h2>{data.title}</h2><p>{data.revisionLabel}</p>
          {editorAccount && active.kind === 'document' && (() => {
            const { digest, registryRevision, revisionN, ...latest } = active.target;
            const pinned = Boolean(digest || registryRevision || revisionN);
            return <button type="button" data-edit-saved-document onClick={() => {
              closeButton.current?.focus({ preventScroll: true });
              setEditing({ entry: active, target: latest, title: data.title, digest: pinned ? undefined : data.digest, scroll: pane.current?.scrollTop ?? 0 });
            }}>{pinned ? 'Edit current version' : active.target.surface === 'plan' ? 'Edit Adventure' : 'Edit page'}</button>;
          })()}
          {missingPassage === active && <p role="status">The linked passage could not be found in this saved document.</p>}
          <div data-document-reading-body>
          <DocumentImageContext.Provider value={openMedia}>
            <DeferredReferenceBody markdown={data.markdown} onReady={restoreBodyScroll} worldId={effectiveWorldId ?? undefined}
              buildTitle={active.kind === 'document' && active.target.surface === 'build' ? data.title : undefined} />
          </DocumentImageContext.Provider>
          </div>
          <details><summary>Source details</summary><p>SHA-256: {data.digest}</p></details>
          {active?.kind === 'document' && active.target.registryRevision === undefined && active.target.revisionN === undefined && !active.target.digest
            && <a href={owningDocumentHref(active.target)} target="_blank" rel="noopener noreferrer">Open owning surface in a new tab</a>}
        </> : <p role="status">Opening saved document…</p>}
        </div>
      </section>
      </dialog>, document.body)}
  </div>;
}
