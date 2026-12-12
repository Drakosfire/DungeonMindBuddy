import { guestBuildActive } from "../guestWorld/guestBuildSession";
import { useSelectedWorld } from "../selectedWorld/SelectedWorldContext";
import { navigatePrimaryAppHref } from "../chrome/appNavigation";
import { WorkspaceTrashControl } from "../workspaceLifecycle/WorkspaceTrashControl";
import { loadNativeDocuments, nativeDocumentHref } from "./buildNativeDocuments";
import type { NativeSourceMetadata } from "../api/nativeSourceInspection";
import { useEffect, useId, useMemo, useState, useRef } from "react";

import { listRetainedPdfDocuments, retainedPdfBuildHref, type RetainedPdf } from "../api/retainedPdfRegions";
import { deleteBuildStatblock, listPdfStatblockReviews, listWorldMechanicsAssociations, listWorldThreatDrafts, withdrawBuildSource, type PdfStatblockReviewSummary, type WorldThreatDraftSummary } from "../api/liveApi";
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

export function buildDocumentOptionLabel(
  record: WorkspaceDocumentRecord,
  sameCampaignRecords: WorkspaceDocumentRecord[],
): string {
  const duplicateTitle = sameCampaignRecords.filter(
    (entry) => entry.title.trim().toLowerCase() === record.title.trim().toLowerCase(),
  ).length > 1;
  if (!duplicateTitle) return record.title;
  const documentClass = record.document_class ?? "lore";
  return `${record.title} · ${documentClass} · updated ${formatShortDate(record.updated_at)}`;
}

interface BuildDocumentSelectorProps {
  worldId?: string | null;
  documents: WorkspaceDocumentRecord[] | null;
  listStatus: BuildDocumentListStatus;
  activeDocumentId: string | null;
  activeRecord: WorkspaceDocumentRecord | null;
  preferredCampaignId: string | null;
  switching: boolean;
  onPageTrashed?: (documentId: string) => void;
  activePageTrashBlocked?: boolean;
  loadMorePages?: () => void;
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
  onPageTrashed,
  activePageTrashBlocked,
  loadMorePages,
  onSelect,
}: BuildDocumentSelectorProps) {
  const guest = guestBuildActive();
  const pickerOpener = useRef<HTMLElement | null>(null);
  const selectedWorld = useSelectedWorld();
  const [query, setQuery] = useState("");
  const [catalogRequestedFor, setCatalogRequestedFor] = useState<string | null>(null);
  const [directDeleteRequest, setDirectDeleteRequest] = useState<{ id: string } | null>(null);
  const directDeleteId = directDeleteRequest?.id ?? null;
  const [category, setCategory] = useState<PickerCategory>("Recent");
  const recentKey = `buddy:build:recent:${worldId ?? preferredCampaignId ?? ""}`;
  const [recent, setRecent] = useState<string[]>([]);
  const filter = query.trim().toLowerCase();
  const route = new URLSearchParams(window.location.search);
  const activePdfId = route.get("pdf");
  const activeNativeId = route.get("nativeDocument");
  const recentSources = useMemo(() => {
    const keys = new Set<string>();
    for (const id of recent) {
      if (!id.startsWith("/build?")) continue;
      const params = new URLSearchParams(id.slice(7));
      if (params.get("world") !== worldId) continue;
      for (const key of ["pdf", "nativeDocument", "draft"]) if (params.has(key)) keys.add(key);
    }
    return keys;
  }, [recent, worldId]);
  const all = Boolean(filter) || category === "All documents";
  const onRecent = !filter && category === "Recent";
  const needReviews = !filter && category === "Statblock drafts";
  const needStatblocks = all || needReviews || category === "Statblocks" || (onRecent && recentSources.has("draft"));
  const needPdfs = all || category === "PDFs" || (onRecent && (Boolean(activePdfId) || recentSources.has("pdf")));
  const needNative = all || category === "Recaps" || category === "Ingested text" ||
    (onRecent && (Boolean(activeNativeId) || recentSources.has("nativeDocument")));
  const statblockCatalogWorld = directDeleteRequest ? worldId : needStatblocks ? catalogRequestedFor : null;
  const [catalog, setCatalog] = useState<{
    worldId: string;
    drafts: WorldThreatDraftSummary[];
    published: Map<string, Set<string>>;
    error: boolean;
    directDeleteRequest: typeof directDeleteRequest;
  }>();
  const cachedStatblockWorld = directDeleteRequest ? null : catalog?.worldId;
  useEffect(() => {
    if (guest || !worldId || statblockCatalogWorld !== worldId) return;
    if (cachedStatblockWorld === worldId) return;
    const request = new AbortController();
    Promise.all([listWorldThreatDrafts(worldId, request.signal), listWorldMechanicsAssociations(worldId)]).then(
      ([drafts, associations]) => {
        const published = new Map<string, Set<string>>();
        for (const { request: association, proof } of associations) {
          if (association.target.campaign_scope !== null) continue;
          const revisions = published.get(association.draft_id) ?? new Set<string>();
          revisions.add(proof.locator.revision_id);
          published.set(association.draft_id, revisions);
        }
        if (!request.signal.aborted) setCatalog({ worldId, drafts, published, error: false, directDeleteRequest });
      },
    ).catch(() => {
      if (!request.signal.aborted) setCatalog({ worldId, drafts: [], published: new Map(), error: true, directDeleteRequest });
    });
    return () => request.abort();
  }, [directDeleteRequest, statblockCatalogWorld, worldId, guest, cachedStatblockWorld]);
  const [reviewCatalog, setReviewCatalog] = useState<{ worldId: string; reviews: PdfStatblockReviewSummary[]; error?: boolean }>();
  useEffect(() => {
    if (guest || !worldId || catalogRequestedFor !== worldId || !needReviews || reviewCatalog?.worldId === worldId) return;
    const request = new AbortController();
    listPdfStatblockReviews(worldId, request.signal).then(
      reviews => { if (!request.signal.aborted) setReviewCatalog({ worldId, reviews }); },
      () => { if (!request.signal.aborted) setReviewCatalog({ worldId, reviews: [], error: true }); },
    );
    return () => request.abort();
  }, [catalogRequestedFor, worldId, guest, needReviews, reviewCatalog?.worldId]);
  const currentReviews = reviewCatalog?.worldId === worldId ? reviewCatalog : undefined;
  const currentCatalog = catalog?.worldId === worldId ? catalog : undefined;
  const rowPrefix = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    setCatalogRequestedFor(dialog.current?.open ? worldId ?? null : null);
    if (dialog.current?.open) setRecent(readRecent(recentKey));
    setCatalog(undefined);
    setReviewCatalog(undefined);
    setPdfCatalog(undefined);
    setNativeCatalog(undefined);
  }, [worldId, recentKey]);
  const search = useRef<HTMLInputElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const directDeleteTrigger = useRef<HTMLButtonElement>(null);
  const [deleteTarget, setDeleteTarget] = useState<PickerEntry | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");
  const [deletedStatblockDrafts, setDeletedStatblockDrafts] = useState<string[]>([]);
  const [withdrawn, setWithdrawn] = useState<string[]>([]);
  const statblocks = (currentCatalog?.drafts ?? []).flatMap(draft => {
    if (draft.world_id !== worldId || deletedStatblockDrafts.includes(draft.draft_id)) return [];
    return Array.from(currentCatalog?.published.get(draft.draft_id) ?? [], revisionId => ({
      href: buildSavedStatblockHref({ worldId: draft.world_id, draftId: draft.draft_id, revisionId }),
      title: draft.name,
      statblock: { draftId: draft.draft_id, version: draft.version },
      draftId: draft.draft_id,
    }));
  });
  const [pdfCatalog, setPdfCatalog] = useState<{ worldId: string; documents: RetainedPdf[]; error?: boolean }>();
  useEffect(() => {
    if (guest || !worldId || catalogRequestedFor !== worldId || !needPdfs || pdfCatalog?.worldId === worldId) return;
    const request = new AbortController();
    listRetainedPdfDocuments(worldId, request.signal).then(documents => {
      if (!request.signal.aborted) setPdfCatalog({ worldId, documents });
    }, () => {
      if (!request.signal.aborted) setPdfCatalog({ worldId, documents: [], error: true });
    });
    return () => request.abort();
  }, [catalogRequestedFor, worldId, guest, needPdfs, pdfCatalog?.worldId]);
  const currentPdfCatalog = pdfCatalog?.worldId === worldId ? pdfCatalog : undefined;
  const retainedPdfs = currentPdfCatalog?.documents ?? [];
  const activePdf = retainedPdfs.find(entry => entry.locator.source_revision_id === activePdfId);
  const [nativeCatalog, setNativeCatalog] = useState<{ worldId: string; sources: NativeSourceMetadata[]; error?: boolean }>();
  useEffect(() => {
    if (guest || !worldId || catalogRequestedFor !== worldId || !needNative || nativeCatalog?.worldId === worldId) return;
    const request = new AbortController();
    void loadNativeDocuments(worldId, request.signal).then(({ sources }) => {
      if (!request.signal.aborted) setNativeCatalog({ worldId, sources });
    }, () => {
      if (!request.signal.aborted) setNativeCatalog({ worldId, sources: [], error: true });
    });
    return () => request.abort();
  }, [catalogRequestedFor, worldId, guest, needNative, nativeCatalog?.worldId]);
  const currentNativeCatalog = nativeCatalog?.worldId === worldId ? nativeCatalog : undefined;
  const nativeSources = currentNativeCatalog?.sources ?? [];
  const activeNative = nativeSources.find(source => source.source_revision.source_revision_id === activeNativeId);
  const activeStatblock = readSavedStatblockTarget(window.location.href);

  const groupedOptions = useMemo(() => {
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
    const listed = (documents ?? []).map((entry) =>
      activeRecord && entry.document_id === activeRecord.document_id ? activeRecord : entry,
    );

    const byCampaign = new Map<string, WorkspaceDocumentRecord[]>();
    for (const record of listed) {
      const bucket = byCampaign.get(record.campaign_id ?? "") ?? [];
      bucket.push(record);
      byCampaign.set(record.campaign_id ?? "", bucket);
    }

    const groups: Array<{ campaignId: string; label: string; options: Array<{ id: string; label: string }> }> =
      [];
    const seenCampaigns = new Set<string>();

    for (const campaignId of campaignOrder) {
      const records = byCampaign.get(campaignId);
      if (!records?.length) continue;
      seenCampaigns.add(campaignId);
      groups.push({
        campaignId,
        label: formatReviewCampaignLabel(campaignId).replace(/^Longmont /, ""),
        options: records.map((record) => ({
          id: record.document_id,
          label: buildDocumentOptionLabel(record, records),
        })),
      });
    }

    for (const [campaignId, records] of byCampaign.entries()) {
      if (seenCampaigns.has(campaignId)) continue;
      groups.push({
        campaignId,
        label: selectedWorld.kind === "managed" && campaignId === selectedWorld.worldId
          ? selectedWorld.name : campaignId ? formatReviewCampaignLabel(campaignId) : "Pages without a campaign tag",
        options: records.map((record) => ({
          id: record.document_id,
          label: buildDocumentOptionLabel(record, records),
        })),
      });
    }

    if (
      activeRecord &&
      !listed.some((entry) => entry.document_id === activeRecord.document_id)
    ) {
      const orphanCampaign = activeRecord.campaign_id ?? "";
      groups.unshift({
        campaignId: orphanCampaign,
        label: selectedWorld.kind === "managed" && orphanCampaign === selectedWorld.worldId
          ? selectedWorld.name : orphanCampaign ? formatReviewCampaignLabel(orphanCampaign) : "Pages without a campaign tag",
        options: [
          {
            id: activeRecord.document_id,
            label: `${activeRecord.title} (no longer listed as active)`,
          },
        ],
      });
    }

    return groups;
  }, [activeRecord, documents, preferredCampaignId, guest, selectedWorld]);

  const activeId = activeNative && worldId ? nativeDocumentHref(worldId, activeNative)
    : activePdf && worldId ? retainedPdfBuildHref(worldId, activePdf)
    : activeStatblock ? buildSavedStatblockHref(activeStatblock) : activeDocumentId;
  const entries: PickerEntry[] = [
    ...groupedOptions.flatMap(group => group.options.map(option => ({
      ...option, category: "Pages" as const, detail: group.label,
    }))),
    ...statblocks.map(item => ({ id: item.href, label: item.title, statblock: item.statblock, category: "Statblocks" as const })),
    ...(worldId ? (currentReviews?.reviews ?? []).filter(review =>
      currentCatalog && !currentCatalog.error && !currentCatalog.published.has(review.draft_id)
    ).map(review => ({
      id: "/build?" + new URLSearchParams({ world: worldId, pdfReview: review.review_id }),
      label: review.name, category: "Statblock drafts" as const, detail: "PDF extraction draft",
    })) : []),
    ...(worldId ? retainedPdfs.map(entry => ({
      id: retainedPdfBuildHref(worldId, entry), label: entry.name, category: "PDFs" as const,
      withdrawal: { kind: "pdf" as const, revision_id: entry.locator.source_revision_id },
    })) : []),
    ...(worldId ? nativeSources.map(source => ({
      id: nativeDocumentHref(worldId, source), label: source.navigation.label ?? "Unnamed document",
      withdrawal: { kind: "text" as const, revision_id: source.source_revision.source_revision_id },
      category: source.navigation.kind === "recap" ? "Recaps" as const : "Ingested text" as const,
      detail: [source.navigation.campaign_id, source.navigation.session_id && `Session ${source.navigation.session_id}`]
        .filter(Boolean).join(" · "),
    })) : []),
  ].filter(entry => !withdrawn.includes(entry.id));
  useEffect(() => {
    if (!activeId) return;
    try {
      const ids = readRecent(recentKey);
      localStorage.setItem(recentKey, JSON.stringify([activeId, ...ids.filter(id => id !== activeId)].slice(0, 20)));
    } catch {
      // The picker remains available when browser storage is disabled.
    }
  }, [activeId, recentKey]);

  const pageRecords = new Map((documents ?? []).map(record => [record.document_id, record]));
  if (activeRecord) pageRecords.set(activeRecord.document_id, activeRecord);
  const byId = new Map(entries.map(entry => [entry.id, entry]));
  const directStatblockId = !guest && activeStatblock && activeStatblock.worldId === worldId
    ? buildSavedStatblockHref({ worldId: activeStatblock.worldId, draftId: activeStatblock.draftId, revisionId: activeStatblock.revisionId })
    : null;
  const directDeleteReadFinished = currentCatalog?.directDeleteRequest === directDeleteRequest;
  const confirmationTarget = directDeleteId
    ? directDeleteReadFinished && directDeleteId === directStatblockId ? byId.get(directDeleteId) : undefined
    : deleteTarget;
  const visible = filter
    ? entries.filter(entry => entry.category !== "Statblock drafts" && `${entry.label} ${entry.category} ${entry.detail ?? ""}`.toLowerCase().includes(filter))
    : category === "Recent"
      ? recent.flatMap(id => byId.get(id) ?? []).filter(entry => entry.category !== "Statblock drafts")
      : entries.filter(entry => category === "All documents" ? entry.category !== "Statblock drafts" : entry.category === category);
  const pending = ((all || onRecent || category === "Pages") && listStatus === "loading") ||
    Boolean(!guest && worldId && ((needStatblocks && !currentCatalog) || (needReviews && !currentReviews) ||
      (needPdfs && !currentPdfCatalog) || (needNative && !currentNativeCatalog)));
  const errors = [
    needReviews && currentReviews?.error && "PDF extraction drafts unavailable",
    needStatblocks && currentCatalog?.error && "Saved statblocks unavailable",
    needPdfs && currentPdfCatalog?.error && "PDF documents unavailable",
    needNative && currentNativeCatalog?.error && "Ingested text documents unavailable",
  ].filter(Boolean);

  function closePicker() {
    if (deleting) return;
    dismissPicker();
  }

  function dismissPicker() {
    setCatalogRequestedFor(null);
    setDeleteTarget(null);
    setDirectDeleteRequest(null);
    setDeleteError("");
    if (dialog.current?.close) dialog.current.close();
    else dialog.current?.removeAttribute("open");
    const returnFocus = pickerOpener.current?.isConnected ? pickerOpener.current : trigger.current;
    (directDeleteId ? directDeleteTrigger.current : returnFocus)?.focus();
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

  function openPicker() {
    if (dialog.current?.open) return;
    pickerOpener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setCatalogRequestedFor(worldId ?? null);
    setCategory("Recent");
    setQuery("");
    setRecent(readRecent(recentKey));
    showDialog();
    search.current?.focus();
  }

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
    closePicker();
    if (id.startsWith("/build?")) navigatePrimaryAppHref(id, { allowBuildTargetChange: true });
    else if (worldId && (activeStatblock || activeNativeId || route.has("pdf"))) {
      navigatePrimaryAppHref("/build?" + new URLSearchParams({ world: worldId, documentId: id }), { allowBuildTargetChange: true });
    } else onSelect(id);
  }

  return (
    <div className="build-document-selector build-document-selector--context" data-testid="build-document-selector">
      <button ref={trigger} type="button" className="surface-context-action surface-navbar-icon surface-navbar-icon--labeled" data-testid="build-document-select"
        data-guided-control="source" aria-label="Switch Build document" title="Switch Build document" aria-haspopup="dialog" disabled={switching} onClick={openPicker}>
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M3 18V6a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v2M3 18l2-7h17l-2 7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z" />
        </svg>
        <span aria-hidden="true">Switch</span>
      </button>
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
        </section> : <div className="build-document-picker__body">
          <nav aria-label="Document categories">
            {PICKER_CATEGORIES.filter(item => !guest || ["Recent", "All documents", "Pages"].includes(item)).map(item => <button key={item} type="button"
              aria-pressed={!filter && category === item} onClick={() => { setCategory(item); setQuery(""); }}>
              {item}
            </button>)}
          </nav>
          <section aria-label={filter ? "Search results" : category} className="build-document-picker__results">
            {errors.map(error => <p key={String(error)} role="status">{error}</p>)}
            {visible.length ? <ul>{visible.map((entry, index) => {
              const page = pageRecords.get(entry.id);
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
              {(entry.withdrawal || entry.statblock) && <button type="button" className="workspace-trash-delete"
                aria-label={`Delete ${entry.label}`} title="Delete document" onClick={() => setDeleteTarget(entry)}>
                <span aria-hidden="true">×</span>
              </button>}
            </li>;
            })}</ul> : <p role="status">{pending ? "Loading documents…" : filter ? (loadMorePages ? "No loaded documents match your search." : "No documents match your search.")
              : category === "Recent" ? "Documents you open will appear here." : "No documents in this category."}</p>}
            {loadMorePages && (filter || category === "Pages" || category === "All documents") &&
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
type PickerEntry = { id: string; label: string; category: PickerCategory; detail?: string; statblock?: { draftId: string; version: number }; withdrawal?: { kind: "pdf" | "text"; revision_id: string } };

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
