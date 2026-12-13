import { SurfaceNavbarIconButton } from "../../surfaceInteraction/contextHost/SurfaceNavbarIconButton";
import { useMemo, type ReactNode } from "react";

import type { WorldOwnedPlanRecordV2 } from "../../api/types";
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
  worldName: string;
  documentId: string | null;
  documentTitle?: string;
  localDraftId: string | null;
  records: WorldOwnedPlanRecordV2[];
  inventoryStatus?: "loading" | "ready" | "error";
  onRetryInventory?: () => void;
  disabled?: boolean;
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
        <SurfaceContextSelect
          id="world-plan-document-select"
          data-testid="world-plan-document-select"
          aria-label="Adventure document"
          aria-busy={inventoryStatus === "loading"}
          value={documentId ?? ""}
          disabled={disabled}
          onChange={(event) => event.target.value ? onSelect(event.target.value) : onNewPlan()}
        >
          <option value="">New Adventure</option>
          {inventoryStatus === "loading" && <option disabled>Loading saved Adventures…</option>}
          {documentId && !records.some(record => record.document_id === documentId) && (
            <option value={documentId}>{documentTitle || "Untitled Adventure"}</option>
          )}
          {records.map((record) => (
            <option key={record.document_id} value={record.document_id}>
              {record.title || "Untitled Adventure"}
            </option>
          ))}
        </SurfaceContextSelect>
        {inventoryStatus === "error" && (
          <SurfaceContextStatus tone="warning">
            <button type="button" disabled={disabled} onClick={event => {
              event.currentTarget.closest(".plan-surface-context__row")?.querySelector("select")?.focus();
              onRetryInventory?.();
            }}>Retry loading saved Adventures</button>
          </SurfaceContextStatus>
        )}
        {documentId ? (
          <SurfaceNavbarIconButton icon="new" label="New Adventure" className="plan-compact-action" showLabel onClick={onNewPlan} disabled={disabled} />
        ) : null}
        {toolbar}
      </div>
    </SurfaceContextModule>
  ), [disabled, documentId, documentTitle, inventoryStatus, onNewPlan, onRetryInventory, onSelect, records, toolbar]);

  useSurfaceContextContribution({
    id: "plan-world-context",
    order: 10,
    surfaceIdentity,
    content,
  });

  return null;
}
