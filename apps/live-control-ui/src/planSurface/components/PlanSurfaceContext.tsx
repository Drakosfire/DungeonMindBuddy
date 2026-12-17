import { SurfaceNavbarIconButton } from "../../surfaceInteraction/contextHost/SurfaceNavbarIconButton";
import { useMemo, useRef, useState, type ReactNode } from "react";

import type { WorldPlanOption } from "../../api/types";
import {
  SurfaceContextModule,
  SurfaceContextStatus,
  useSurfaceContextContribution,
} from "../../surfaceInteraction/contextHost";
import { buildWorldPlanSurfaceIdentity } from "../worldPlanIdentity";
import { createPortal } from "react-dom";
import "../../buildSurface/buildDocumentPicker.css";
import "./PlanSurfaceContext.css";

/** World-owned Plan context uses its real World/document key, never campaign/session aliases. */
export interface WorldPlanSurfaceContextProps {
  worldId: string;
  documentId: string | null;
  documentTitle?: string;
  localDraftId: string | null;
  records: WorldPlanOption[];
  inventoryStatus?: "loading" | "ready" | "error";
  onRetryInventory?: () => void;
  disabled?: boolean;
  rejected?: boolean;
  onSelect: (documentId: string) => void;
  onNewPlan: () => void;
  toolbar?: ReactNode;
}

export function WorldPlanSurfaceContext({
  worldId,
  documentId,
  documentTitle,
  localDraftId,
  records,
  inventoryStatus = "ready",
  onRetryInventory,
  disabled = false,
  rejected = false,
  onSelect,
  onNewPlan,
  toolbar,
}: WorldPlanSurfaceContextProps) {
  const surfaceIdentity = useMemo(() => buildWorldPlanSurfaceIdentity({
    worldId,
    documentId,
    localDraftId,
  }), [documentId, localDraftId, worldId]);

  const content = useMemo(() => (
    <SurfaceContextModule className="plan-surface-context">
      <div className="plan-surface-context__row" data-testid="world-plan-surface-context">
        <AdventureLoader key={worldId} records={records} currentId={rejected ? null : documentId}
          title={rejected ? "Adventure unavailable" : documentTitle} disabled={disabled}
          status={inventoryStatus} onRetry={onRetryInventory} onSelect={onSelect} />
        <SurfaceNavbarIconButton icon="new" label="New Adventure" className="plan-compact-action" showLabel onClick={onNewPlan} disabled={disabled} />
        {toolbar}
      </div>
    </SurfaceContextModule>
  ), [disabled, documentId, documentTitle, inventoryStatus, onNewPlan, onRetryInventory, onSelect,
    records, rejected, toolbar, worldId]);

  useSurfaceContextContribution({
    id: "plan-world-context",
    order: 10,
    surfaceIdentity,
    content,
  });

  return null;
}

function AdventureLoader({ records, currentId, title, disabled, status, onRetry, onSelect }: {
  records: WorldPlanOption[];
  currentId: string | null;
  title?: string;
  disabled: boolean;
  status: "loading" | "ready" | "error";
  onRetry?: () => void;
  onSelect: (id: string) => void;
}) {
  const trigger = useRef<HTMLButtonElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const savedTitle = useMemo(() => records.find(row => row.document_id === currentId)?.title, [records, currentId]);
  const label = savedTitle || title || (currentId ? "Untitled Adventure" : "New Adventure");
  const filter = query.trim().toLowerCase();
  const matches = open ? records.filter(row => (row.title || "Untitled Adventure").toLowerCase().includes(filter)) : [];

  function close() {
    dialog.current?.close?.();
    dialog.current?.removeAttribute("open");
    setOpen(false);
    trigger.current?.focus();
  }

  return <>
    <div className="adventure-loader">
      <button type="button" className="surface-context-action surface-navbar-icon surface-navbar-icon--labeled"
        ref={trigger} aria-label="Load Adventure" title="Load Adventure" aria-haspopup="dialog"
        value={currentId ?? ""} disabled={disabled} onClick={() => {
          setQuery("");
          setOpen(true);
          if (dialog.current?.showModal) dialog.current.showModal();
          else dialog.current?.setAttribute("open", "");
          search.current?.focus();
        }}>
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M3 18V6a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v2M3 18l2-7h17l-2 7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z" />
        </svg>
        <span>Load</span>
      </button>
      <span className="adventure-loader__title" title={label}>{label}</span>
    </div>
    {status === "error" && !open && <SurfaceContextStatus tone="warning">
      <button type="button" disabled={disabled} onClick={() => {
        trigger.current?.focus();
        onRetry?.();
      }}>Retry loading saved Adventures</button>
    </SurfaceContextStatus>}
    {createPortal(
      <dialog ref={dialog} className="build-document-picker" aria-label="Saved adventures" data-native-escape-owner
        onCancel={event => { event.preventDefault(); close(); }}>
        <header className="build-document-picker__toolbar">
          <input ref={search} type="search" aria-label="Search adventures" placeholder="Search adventures"
            value={query} onChange={event => setQuery(event.target.value)} />
          <button type="button" aria-label="Close adventure picker" onClick={close}>×</button>
        </header>
        {open && <div className="build-document-picker__body adventure-loader__body">
          <section className="build-document-picker__results" aria-label="Saved adventures">
            {status === "loading" && <p role="status">Loading saved adventures…</p>}
            {status === "error" && <button type="button" onClick={onRetry}>Retry loading saved Adventures</button>}
            {status === "ready" && !matches.length && <p role="status">
              {filter ? "No matching adventures." : "No saved adventures in this World."}
            </p>}
            <ul>{matches.map(row => <li key={row.document_id}>
              <button type="button" disabled={disabled} data-document-id={row.document_id}
                aria-current={currentId === row.document_id ? "page" : undefined}
                onClick={() => {
                  close();
                  if (currentId !== row.document_id) onSelect(row.document_id);
                }}>
                {row.title || "Untitled Adventure"}
              </button>
            </li>)}</ul>
          </section>
        </div>}
      </dialog>, document.body)}
  </>;
}
