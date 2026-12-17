import { SurfaceNavbarIconButton } from "../../surfaceInteraction/contextHost/SurfaceNavbarIconButton";
import { useLayoutEffect, useMemo, useRef, type ReactNode } from "react";

import type { WorldPlanOption } from "../../api/types";
import {
  SurfaceContextModule,
  SurfaceContextSelect,
  SurfaceContextStatus,
  useSurfaceContextContribution,
} from "../../surfaceInteraction/contextHost";
import { buildWorldPlanSurfaceIdentity } from "../worldPlanIdentity";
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

  // Keep selection guards current without rebuilding every option on each editor change.
  const actions = useRef({ onSelect, onNewPlan });
  useLayoutEffect(() => { actions.current = { onSelect, onNewPlan }; }, [onSelect, onNewPlan]);
  const listed = useMemo(() => documentId && records.some(record => record.document_id === documentId), [records, documentId]);
  const fallbackTitle = documentId && !listed ? documentTitle || "Untitled Adventure" : null;
  const selector = useMemo(() => (
    <SurfaceContextSelect
      id="world-plan-document-select"
      data-testid="world-plan-document-select"
      aria-label="Adventure document"
      aria-busy={inventoryStatus === "loading"}
      value={rejected ? "__unavailable__" : documentId ?? ""}
      disabled={disabled}
      onChange={(event) => event.target.value ? actions.current.onSelect(event.target.value) : actions.current.onNewPlan()}
    >
      {rejected && <option disabled value="__unavailable__">Choose an Adventure…</option>}
      <option value="">New Adventure</option>
      {inventoryStatus === "loading" && <option disabled>Loading saved Adventures…</option>}
      {!rejected && documentId && fallbackTitle && (
        <option value={documentId}>{fallbackTitle}</option>
      )}
      {records.map((record) => (
        <option key={record.document_id} value={record.document_id}>
          {record.title || "Untitled Adventure"}
        </option>
      ))}
    </SurfaceContextSelect>
  ), [disabled, rejected, documentId, fallbackTitle, inventoryStatus, records]);

  const content = useMemo(() => (
    <SurfaceContextModule className="plan-surface-context">
      <div className="plan-surface-context__row" data-testid="world-plan-surface-context">
        {selector}
        {inventoryStatus === "error" && (
          <SurfaceContextStatus tone="warning">
            <button type="button" disabled={disabled} onClick={event => {
              event.currentTarget.closest(".plan-surface-context__row")?.querySelector("select")?.focus();
              onRetryInventory?.();
            }}>Retry loading saved Adventures</button>
          </SurfaceContextStatus>
        )}
        {documentId || rejected ? (
          <SurfaceNavbarIconButton icon="new" label="New Adventure" className="plan-compact-action" showLabel onClick={onNewPlan} disabled={disabled} />
        ) : null}
        {toolbar}
      </div>
    </SurfaceContextModule>
  ), [disabled, documentId, inventoryStatus, onNewPlan, onRetryInventory, selector, toolbar]);

  useSurfaceContextContribution({
    id: "plan-world-context",
    order: 10,
    surfaceIdentity,
    content,
  });

  return null;
}
