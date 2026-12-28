import { canChangeWorld } from "../selectedWorld/worldChangeGuard";
import { createPortal } from "react-dom";
import { useHostedAuthStatus } from "../auth/HostedAuthGate";
import { DocumentButton, WorkspaceDocumentButton } from "../chrome/DocumentButton";
import { useWorkspacePrimaryNavigation } from "../chrome/WorkspacePrimaryNavigation";
import { guestBuildActive } from "../guestWorld/guestBuildSession";
import { useSelectedWorld } from "../selectedWorld/SelectedWorldContext";
import { navigatePrimaryAppHref } from "../chrome/appNavigation";
import { WorkspaceTrashControl } from "../workspaceLifecycle/WorkspaceTrashControl";
import { loadNativeDocuments, nativeDocumentHref } from "./buildNativeDocuments";
import { useEffect, useId, useMemo, useState, useRef } from "react";

import { listRetainedPdfDocuments, retainedPdfBuildHref, type PdfCatalog } from "../api/retainedPdfRegions";
import { deleteBuildStatblock, listPdfStatblockReviews, loadPublishedRevisions, listWorldThreatDrafts, withdrawBuildSource } from "../api/liveApi";
import { buildSavedStatblockHref, readSavedStatblockTarget } from "../statblocks/savedStatblockLocation";
import type { WorkspaceDocumentRecord } from "../api/types";
import { formatReviewCampaignLabel } from "../graphLens/sessionCampaignContext";
import "./buildDocumentPicker.css";
import {
  BUILD_KNOWN_CAMPAIGN_IDS,
  type BuildKnownCampaignId,
} from "./buildBareEntryCampaign";
import type { BuildDocumentListStatus } from "./useBuildWorkspaceDocumentController";

function formatShortDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function pageCampaign(page: WorkspaceDocumentRecord) {
  return (page.document_class === "recap" ? page.recap_campaign_id : null) ?? page.campaign_id ?? "";
}

function pageDetail(page: WorkspaceDocumentRecord, label: string) {
  return page.document_class === "recap" && page.recap_session
    ? `${label} · Session ${page.recap_session}` : label;
}

function appendPages(pages: PickerEntry[], records: WorkspaceDocumentRecord[], detail: string) {
  const counts = new Map<string, number>();
  for (const { title } of records) {
    const key = title.trim().toLowerCase();
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  for (const page of records) pages.push({
    id: page.document_id, page, category: "Pages",
    detail: pageDetail(page, detail),
    label: counts.get(page.title.trim().toLowerCase()) === 1
      ? page.title
      : `${page.title} · ${page.document_class ?? "lore"} · updated ${formatShortDate(page.updated_at)}`,
  });
}

interface BuildDocumentSelectorProps {
  worldId?: string | null;
  documents: WorkspaceDocumentRecord[] | null;
  listStatus: BuildDocumentListStatus;
  activeDocumentId: string | null;
  activeRecord: WorkspaceDocumentRecord | null;
  preferredCampaignId: string | null;
  switching: boolean;
  externalOpener?: HTMLButtonElement;
  onClose?: () => void;
  onPageTrashed?: (documentId: string) => void;
  activePageTrashBlocked?: boolean;
  loadMorePages?: () => void;
  onOpenPages?: () => void;
  onSelect: (documentId: string) => void;
}

export function BuildDocumentSelector({
  worldId,
  documents,
  listStatus,
  activeDocumentId,
  activeRecord,
  preferredCampaignId,
  switching,
  externalOpener,
  onClose,
  onPageTrashed,
  activePageTrashBlocked,
  loadMorePages,
  onOpenPages,
  onSelect,
}: BuildDocumentSelectorProps) {
  const guest = guestBuildActive();
  const pickerOpener = useRef<HTMLElement | null>(null);
  const selectedWorld = useSelectedWorld();
  const [query, setQuery] = useState("");
  const [pickerOpen, setPickerOpen] = useState(false);
  const [directDeleteRequest, setDirectDeleteRequest] = useState<{ id: string } | null>(null);
  const directDeleteId = directDeleteRequest?.id ?? null;
  const [category, setCategory] = useState<PickerCategory>("Recent");
  const recentKey = `buddy:build:recent:${worldId ?? preferredCampaignId ?? ""}`;
  const [recent, setRecent] = useState<string[]>([]);
  const filter = query.trim().toLowerCase();
  const route = new URLSearchParams(window.location.search);
  const activePdfId = externalOpener ? null : route.get("pdf");
  const activeNativeId = externalOpener ? null : route.get("nativeDocument");
  const recentSources = useMemo(() => {
    const keys = new Set<string>();
    const pdfs = new Set(activePdfId ? [activePdfId] : []);
    for (const id of recent) {
      if (!id.startsWith("/build?")) continue;
      const params = new URLSearchParams(id.slice(7));
      if (params.get("world") !== worldId) continue;
      const pdf = params.get("pdf");
      if (pdf) pdfs.add(pdf);
      for (const key of ["nativeDocument", "draft"]) if (params.has(key)) keys.add(key);
    }
    return { keys, pdfs: [...pdfs] };
  }, [recent, worldId, activePdfId]);
  const all = Boolean(filter) || category === "All documents";
  const onRecent = !filter && category === "Recent";
  const needsPages = all || onRecent || category === "Pages" || category === "Recaps";
  useEffect(() => {
    if (pickerOpen && needsPages) onOpenPages?.();
  }, [pickerOpen, needsPages, onOpenPages]);
  const needReviews = !filter && category === "Statblock drafts";
  const activeStatblock = externalOpener ? null : readSavedStatblockTarget(window.location.href);
  const needStatblocks = all || category === "Statblocks" ||
    (onRecent && (recentSources.keys.has("draft") || Boolean(activeStatblock && activeStatblock.worldId === worldId)));
  const needAssociations = needStatblocks || needReviews;
  const needPdfs = all || category === "PDFs" || (onRecent && recentSources.pdfs.length > 0);
  const needNative = all || category === "Ingested text" ||
    (onRecent && (Boolean(activeNativeId) || recentSources.keys.has("nativeDocument")));
  const pickerWorld = guest ? null : worldId ?? null;
  const currentCatalog = usePickerCatalog(pickerWorld, pickerOpen && needStatblocks, listWorldThreatDrafts, directDeleteRequest);
  const associations = usePickerCatalog(pickerWorld, pickerOpen && needAssociations, loadPublishedRevisions, directDeleteRequest);
  const currentReviews = usePickerCatalog(pickerWorld, pickerOpen && needReviews, listPdfStatblockReviews);
  const wantedPdfs = onRecent ? recentSources.pdfs : null;
  const loadPdfs = useMemo(() => (world: string, signal: AbortSignal, prior?: PdfCatalog) =>
    listRetainedPdfDocuments(world, signal, wantedPdfs, prior), [wantedPdfs]);
  const currentPdfCatalog = usePickerCatalog(pickerWorld, pickerOpen && needPdfs, loadPdfs, null,
    catalog => catalog.next === null || Boolean(wantedPdfs?.every(id => catalog.documents.has(id))));
  const currentNativeCatalog = usePickerCatalog(pickerWorld, pickerOpen && needNative, loadNativeDocuments);
  const rowPrefix = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (dialog.current?.open) setRecent(readRecent(recentKey));
  }, [worldId, recentKey]);
  const search = useRef<HTMLInputElement>(null);
  const chrome = useWorkspacePrimaryNavigation();
  const auth = useHostedAuthStatus();
  const directDeleteTrigger = useRef<HTMLButtonElement>(null);
  const [deleteTarget, setDeleteTarget] = useState<PickerEntry | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");
  const [deletedStatblockDrafts, setDeletedStatblockDrafts] = useState<string[]>([]);
  const [withdrawn, setWithdrawn] = useState<string[]>([]);
  const drafts = currentCatalog?.value;
  const published = associations?.value;
  const reviews = currentReviews?.value;
  const pdfs = currentPdfCatalog?.value?.documents;
  const activePdf = activePdfId ? pdfs?.get(activePdfId) : undefined;
  const nativeSources = currentNativeCatalog?.value?.sources;
  const activeNative = activeNativeId && nativeSources?.find(source => source.source_revision.source_revision_id === activeNativeId);

  const pageEntries = useMemo(() => {
    if (!pickerOpen) return [];
    const campaignOrder = [...BUILD_KNOWN_CAMPAIGN_IDS] as BuildKnownCampaignId[];
    if (preferredCampaignId && isBuildKnownCampaignId(preferredCampaignId)) {
      const idx = campaignOrder.indexOf(preferredCampaignId);
      if (idx > 0) {
        campaignOrder.splice(idx, 1);
        campaignOrder.unshift(preferredCampaignId);
      }
    }

    // Live Canvas/active record wins over a stale registry list entry for the same id
    // (rename can adopt before refreshDocuments completes or if refresh fails).
    const byCampaign = new Map<string, WorkspaceDocumentRecord[]>();
    let activeListed = false;
    for (const entry of documents ?? []) {
      const record = activeRecord && entry.document_id === activeRecord.document_id ? activeRecord : entry;
      if (record === activeRecord) activeListed = true;
      const key = pageCampaign(record);
      const bucket = byCampaign.get(key);
      if (bucket) bucket.push(record);
      else byCampaign.set(key, [record]);
    }

    const labelFor = (id: string) => selectedWorld.kind === "managed" && id === selectedWorld.worldId
      ? selectedWorld.name : id ? formatReviewCampaignLabel(id) : "Pages without a campaign tag";
    const pages: PickerEntry[] = [];
    if (activeRecord && !activeListed) {
      pages.push({
        id: activeRecord.document_id, page: activeRecord, category: "Pages",
        detail: pageDetail(activeRecord, labelFor(pageCampaign(activeRecord))),
        label: listStatus === "ready" ? `${activeRecord.title} (no longer listed as active)` : activeRecord.title,
      });
    }
    for (const id of campaignOrder) {
      const records = byCampaign.get(id);
      if (!records) continue;
      appendPages(pages, records, formatReviewCampaignLabel(id).replace(/^Longmont /, ""));
      byCampaign.delete(id);
    }
    for (const [id, records] of byCampaign) {
      appendPages(pages, records, labelFor(id));
    }
    return pages;
  }, [pickerOpen, activeRecord, documents, listStatus, preferredCampaignId, selectedWorld]);

  const directStatblockId = !guest && activeStatblock && activeStatblock.worldId === worldId
    ? buildSavedStatblockHref({ worldId: activeStatblock.worldId, draftId: activeStatblock.draftId, revisionId: activeStatblock.revisionId })
    : null;
  const activeId = activeNative && worldId ? nativeDocumentHref(worldId, activeNative)
    : activePdf && worldId ? retainedPdfBuildHref(worldId, activePdf)
    : directStatblockId ?? activeDocumentId;
  const entries = useMemo<PickerEntry[]>(() => {
    if (!pickerOpen && !directDeleteId) return [];
    const statblocks = (drafts ?? []).flatMap(draft => {
      if (draft.world_id !== worldId || deletedStatblockDrafts.includes(draft.draft_id)) return [];
      return Array.from(published?.get(draft.draft_id) ?? [], revisionId => ({
        id: buildSavedStatblockHref({ worldId: draft.world_id, draftId: draft.draft_id, revisionId }),
        label: draft.name, category: "Statblocks" as const,
        statblock: { draftId: draft.draft_id, version: draft.version },
      }));
    });
    if (!pickerOpen) return statblocks.filter(entry => !withdrawn.includes(entry.id));
    const retainedPdfs = wantedPdfs ? wantedPdfs.flatMap(id => pdfs?.get(id) ?? []) : [...pdfs?.values() ?? []];
    return [
      ...pageEntries,
      ...statblocks,
      ...(worldId ? (reviews ?? []).filter(review =>
        published && !published.has(review.draft_id)
      ).map(review => ({
        id: "/build?" + new URLSearchParams({ world: worldId, pdfReview: review.review_id }),
        label: review.name, category: "Statblock drafts" as const, detail: "PDF extraction draft",
      })) : []),
      ...(worldId ? retainedPdfs.map(entry => ({
        id: retainedPdfBuildHref(worldId, entry), label: entry.name, category: "PDFs" as const,
        withdrawal: { kind: "pdf" as const, revision_id: entry.locator.source_revision_id },
      })) : []),
      ...(worldId && nativeSources ? nativeSources.map(source => ({
        origin: source.navigation.status === "available" ? source.origin : null,
        id: nativeDocumentHref(worldId, source), label: source.navigation.label ?? "Unnamed document",
        withdrawal: { kind: "text" as const, revision_id: source.source_revision.source_revision_id },
        category: "Ingested text" as const,
        detail: [source.navigation.campaign_id, source.navigation.session_id && `Session ${source.navigation.session_id}`]
          .filter(Boolean).join(" · "),
      })) : []),
    ].filter(entry => !withdrawn.includes(entry.id));
  }, [pickerOpen, directDeleteId, drafts, published, worldId, deletedStatblockDrafts, withdrawn,
    wantedPdfs, pdfs, pageEntries, reviews, nativeSources]);
  useEffect(() => {
    if (!activeId) return;
    try {
      const ids = readRecent(recentKey);
      localStorage.setItem(recentKey, JSON.stringify(withActive(ids, activeId)));
    } catch {
      // The picker remains available when browser storage is disabled.
    }
  }, [activeId, recentKey]);

  const byId = useMemo(() => new Map(entries.map(entry => [entry.id, entry])), [entries]);
  const directDeleteReadFinished = currentCatalog?.refresh === directDeleteRequest && associations?.refresh === directDeleteRequest;
  const confirmationTarget = directDeleteId
    ? directDeleteReadFinished && directDeleteId === directStatblockId ? byId.get(directDeleteId) : undefined
    : deleteTarget;
  const matches = !pickerOpen ? [] : filter
    ? entries.filter(entry => entry.category !== "Statblock drafts" && `${entry.label} ${entry.category} ${entry.detail ?? ""}`.toLowerCase().includes(filter))
    : category === "Recent"
      ? (activeId ? withActive(recent, activeId) : recent).flatMap(id => byId.get(id) ?? []).filter(entry => entry.category !== "Statblock drafts")
      : entries.filter(entry => category === "All documents" ? entry.category !== "Statblock drafts" :
          category === "Recaps" ? entry.page?.document_class === "recap" : entry.category === category);
  const visible = groupPageHistory(matches, byId, worldId);
  const pending = (needsPages && listStatus === "loading") ||
    Boolean(!guest && worldId && ((needStatblocks && !currentCatalog) || (needAssociations && !associations) || (needReviews && !currentReviews) ||
      (needPdfs && (!currentPdfCatalog || currentPdfCatalog.pending)) || (needNative && !currentNativeCatalog)));
  const errors = [
    listStatus === "error" && "Pages unavailable",
    needReviews && currentReviews?.failedLoad && "PDF extraction drafts unavailable",
    ((needStatblocks && currentCatalog?.failedLoad) || (needAssociations && associations?.failedLoad)) && "Saved statblocks unavailable",
    needPdfs && currentPdfCatalog?.failedLoad && "PDF documents unavailable",
    needNative && currentNativeCatalog?.failedLoad && "Ingested text documents unavailable",
  ].filter(Boolean);

  function closePicker() {
    if (deleting) return;
    dismissPicker();
  }

  function dismissPicker() {
    setPickerOpen(false);
    setDeleteTarget(null);
    setDirectDeleteRequest(null);
    setDeleteError("");
    if (dialog.current?.close) dialog.current.close();
    else dialog.current?.removeAttribute("open");
    const returnFocus = pickerOpener.current?.isConnected ? pickerOpener.current : null;
    if (onClose) onClose();
    else (directDeleteId ? directDeleteTrigger.current : returnFocus)?.focus();
  }

  function showDialog() {
    if (dialog.current?.showModal) dialog.current.showModal();
    else dialog.current?.setAttribute("open", "");
  }

  function openDirectDelete() {
    if (!directStatblockId) return;
    setDirectDeleteRequest({ id: directStatblockId });
    setDeleteError("");
    showDialog();
  }

  function cancelDelete() {
    if (directDeleteId) closePicker();
    else {
      setDeleteTarget(null);
      setDeleteError("");
    }
  }

  function openPicker(opener: HTMLButtonElement) {
    if (dialog.current?.open) return;
    pickerOpener.current = opener;
    setPickerOpen(true);
    const ids = readRecent(recentKey);
    setCategory(externalOpener && !ids.length ? "Pages" : "Recent");
    setQuery("");
    setRecent(ids);
    showDialog();
    search.current?.focus();
  }

  useEffect(() => {
    if (externalOpener) openPicker(externalOpener);
  }, [externalOpener]);

  const button = !worldId && !guest && auth.status === "authenticated"
    ? <WorkspaceDocumentButton worldId={null} disabled={switching} />
    : <DocumentButton build disabled={switching} onOpen={openPicker} />;

  async function deleteSource() {
    const target = confirmationTarget;
    if (!worldId || !target || deleting) return;
    setDeleting(true);
    setDeleteError("");
    try {
      if (target.withdrawal) await withdrawBuildSource(worldId, target.withdrawal);
      else if (target.statblock) {
        const { draftId, version } = target.statblock;
        await deleteBuildStatblock(worldId, draftId, version);
        setDeletedStatblockDrafts(ids => [...ids, draftId]);
      }
      else return;
      setWithdrawn(ids => [...ids, target.id]);
      if (directDeleteId) dismissPicker();
      else setDeleteTarget(null);
      const openStatblock = readSavedStatblockTarget(window.location.href);
      const deletedOpenStatblock = target.statblock && openStatblock?.worldId === worldId
        && openStatblock?.draftId === target.statblock.draftId;
      if (deletedOpenStatblock || (!target.statblock && target.id === activeId)) {
        navigatePrimaryAppHref("/build?" + new URLSearchParams({ world: worldId }), { allowBuildTargetChange: true });
      }
    } catch (error) {
      setDeleteError(error instanceof Error ? error.message : "Could not delete the document.");
    } finally {
      setDeleting(false);
    }
  }

  function openDocument(id: string) {
    if (externalOpener && !canChangeWorld() && !window.confirm("Leave without saving your statblock edits?")) return;
    closePicker();
    if (id.startsWith("/build?")) navigatePrimaryAppHref(id, { allowBuildTargetChange: true });
    else if (!externalOpener && worldId && (activeStatblock || activeNativeId || route.has("pdf"))) {
      navigatePrimaryAppHref("/build?" + new URLSearchParams({ world: worldId, documentId: id }), { allowBuildTargetChange: true });
    } else onSelect(id);
  }

  return (
    <div className="build-document-selector build-document-selector--context" data-testid="build-document-selector">
      {!externalOpener && (chrome ? chrome.documentHost && createPortal(button, chrome.documentHost) : button)}
      {directStatblockId && <button ref={directDeleteTrigger} type="button" className="surface-context-action" aria-label="Delete statblock"
        disabled={switching} onClick={openDirectDelete}>Delete</button>}
      <dialog ref={dialog} className="build-document-picker" aria-label={directDeleteId ? "Delete statblock" : "Switch Build document"} data-native-escape-owner
        onCancel={event => {
          if (event.target !== event.currentTarget) return;
          if (confirmationTarget && !deleting) { event.preventDefault(); cancelDelete(); return; }
          event.preventDefault();
          closePicker();
        }}>
        {!directDeleteId && <header className="build-document-picker__toolbar">
          <input ref={search} type="search" aria-label="Search documents" placeholder="Search documents"
            value={query} onChange={event => setQuery(event.target.value)} />
          <button type="button" aria-label="Close document picker" onClick={closePicker}>×</button>
        </header>}
        {confirmationTarget ? <section className="build-document-picker__confirmation" aria-label="Confirm document deletion">
          {confirmationTarget.statblock ? <>
            <p>Permanently delete “{confirmationTarget.label}”?</p>
            <p>All saved statblock revisions and artwork that belongs only to this statblock will be removed. The World creature, shared artwork, and saved encounters will remain. Links to the deleted revisions will stop opening them.</p>
          </> : <p>Delete “{confirmationTarget.label}” from this World? Existing links to this source will stop opening it.</p>}
          {deleteError && <p role="alert">{deleteError}</p>}
          <button type="button" disabled={deleting} autoFocus={Boolean(directDeleteId)} onClick={cancelDelete}>Cancel</button>
          <button type="button" disabled={deleting} onClick={() => void deleteSource()}>{deleting ? "Deleting…" : confirmationTarget.statblock ? "Permanently delete statblock" : "Delete document"}</button>
        </section> : directDeleteId ? <section className="build-document-picker__confirmation">
          <p role="status">{directDeleteReadFinished || directDeleteId !== directStatblockId
            ? "This statblock is unavailable to delete. Reopen it from the document picker and try again."
            : "Checking the saved statblock…"}</p>
          <button type="button" autoFocus onClick={cancelDelete}>Cancel</button>
        </section> : pickerOpen && <div className="build-document-picker__body">
          <nav aria-label="Document categories">
            {PICKER_CATEGORIES.filter(item => !guest || ["Recent", "All documents", "Pages"].includes(item)).map(item => <button key={item} type="button"
              aria-pressed={!filter && category === item} onClick={() => { setCategory(item); setQuery(""); }}>
              {item}
            </button>)}
          </nav>
          <section aria-label={filter ? "Search results" : category} className="build-document-picker__results">
            {errors.map(error => <p key={String(error)} role="status">{error}</p>)}
            {visible.length ? <ul>{visible.map((entry, index) => {
              const page = entry.page;
              return <li key={entry.id}>
              <button type="button" data-document-id={entry.id} aria-label={entry.label}
                aria-describedby={`${rowPrefix}-${index}`} aria-current={entry.id === activeId ? "page" : undefined}
                onClick={() => openDocument(entry.id)}>
                <span>{entry.label}</span>
                <small id={`${rowPrefix}-${index}`}>{[entry.category, entry.detail].filter(Boolean).join(" · ")}</small>
              </button>
              {!guest && worldId && page && onPageTrashed && <WorkspaceTrashControl showTrash={false} deleteLabel={`Move ${page.title} to Trash`}
                worldId={worldId} current={{ kind: "document", id: entry.id, title: page.title, surface: "build", revision: page.revision }}
                blocked={switching || (entry.id === activeDocumentId && activePageTrashBlocked)}
                onTrashed={() => onPageTrashed(entry.id)} />}
              {!externalOpener && (entry.withdrawal || entry.statblock) && <button type="button" className="workspace-trash-delete"
                aria-label={`Delete ${entry.label}`} title="Delete document" onClick={() => setDeleteTarget(entry)}>
                <span aria-hidden="true">×</span>
              </button>}
              {entry.history && <details className="build-source-history" open={entry.history.some(item => item.id === activeId) || (!filter && category === "Ingested text")}>
                <summary>Processing history ({entry.history.length})</summary>
                {entry.history.map(item => <div key={item.id}>
                  <button type="button" data-document-id={item.id} aria-current={item.id === activeId ? "page" : undefined}
                    onClick={() => openDocument(item.id)}>Source revision {item.origin?.revision_id.split(":")[1]} · Read only</button>
                  {!externalOpener && <button type="button" className="workspace-trash-delete"
                    aria-label={`Delete source revision ${item.origin?.revision_id.split(":")[1]} of ${entry.label}`}
                    onClick={() => setDeleteTarget({...item, label:`Source revision ${item.origin?.revision_id.split(":")[1]} of ${entry.label}`})}>×</button>}
                </div>)}
              </details>}
            </li>;
            })}</ul> : <p role="status">{pending ? "Loading documents…" : filter ? (loadMorePages ? "No loaded documents match your search." : "No documents match your search.")
              : category === "Recaps" && loadMorePages ? "No Recaps on the loaded pages."
              : category === "Recent" ? "Documents you open will appear here." : "No documents in this category."}</p>}
            {loadMorePages && (filter || category === "Pages" || category === "Recaps" || category === "All documents") &&
              <button type="button" disabled={listStatus !== "ready" || switching} onClick={loadMorePages}>
                Load more pages
              </button>}
          </section>
        </div>}
      </dialog>
    </div>
  );
}

const PICKER_CATEGORIES = ["Recent", "All documents", "Pages", "Statblocks", "Statblock drafts", "PDFs", "Recaps", "Ingested text"] as const;
type PickerCategory = typeof PICKER_CATEGORIES[number];
type PickerEntry = {
  origin?: import("../api/nativeSourceInspection").NativeSourceMetadata["origin"];
  history?: PickerEntry[];
  page?: WorkspaceDocumentRecord; id: string; label: string; category: PickerCategory; detail?: string; statblock?: { draftId: string; version: number }; withdrawal?: { kind: "pdf" | "text"; revision_id: string } };

// Join only scoped registry origins. A matching title or digest does not prove identity.
function groupPageHistory(matches: PickerEntry[], byId: Map<string, PickerEntry>, world?: string | null) {
  const rows = new Map<string, PickerEntry>();
  for (const source of matches) {
    const origin = source.origin;
    const parent = origin && byId.get(origin.object_id);
    if (world && origin?.namespace === "dungeonbuddy.workspace-document-registry" &&
        parent?.page?.world_id === world && parent.page.status === "active" &&
        /^registry-revision:[1-9][0-9]*$/.test(origin.revision_id) &&
        Number(origin.revision_id.split(":")[1]) <= parent.page.revision) {
      const entry = rows.get(parent.id) ?? {...parent, history: []};
      (entry.history ??= []).push(source);
      rows.set(parent.id, entry);
    } else if (!rows.has(source.id)) {
      rows.set(source.id, {...source});
    }
  }
  return [...rows.values()];
}

function withActive(ids: string[], activeId: string) {
  return [activeId, ...ids.filter(id => id !== activeId)].slice(0, 20);
}

function usePickerCatalog<T>(
  worldId: string | null, needed: boolean, load: (world: string, signal: AbortSignal, prior?: T) => Promise<T>,
  refresh: object | null = null, complete?: (value: T) => boolean,
) {
  const [result, setResult] = useState<{ worldId: string; value?: T; failedLoad?: typeof load; refresh: object | null }>();
  const current = result && result.worldId === worldId ? result : undefined;
  // Direct deletion must verify both the draft version and publication again.
  const pending = Boolean(current?.value && complete && !complete(current.value));
  const ready = Boolean(current && !pending && (!refresh || current.refresh === refresh));
  useEffect(() => {
    // Retry failures on reentry, keeping direct deletion stable until dismissal.
    if (result && (result.worldId !== worldId || (result.failedLoad && (result.failedLoad !== load || (!needed && !refresh))))) {
      setResult(undefined);
      return;
    }
    if (!worldId || (!needed && !refresh) || ready) return;
    const request = new AbortController();
    load(worldId, request.signal, result?.value).then(
      value => { if (!request.signal.aborted) setResult({ worldId, value, refresh }); },
      () => { if (!request.signal.aborted) setResult({ worldId, failedLoad: load, refresh }); },
    );
    return () => request.abort();
  }, [worldId, needed, refresh, ready, load, result]);
  return current && { ...current, pending };
}

function readRecent(key: string): string[] {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(key) ?? "[]");
    return Array.isArray(value) ? value.filter((id): id is string => typeof id === "string") : [];
  } catch {
    return [];
  }
}

function isBuildKnownCampaignId(value: string): value is BuildKnownCampaignId {
  return (BUILD_KNOWN_CAMPAIGN_IDS as readonly string[]).includes(value);
}
