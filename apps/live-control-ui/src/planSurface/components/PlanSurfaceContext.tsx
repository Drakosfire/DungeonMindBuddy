import { usePublishCampaignTrashScope } from "../../workspaceLifecycle/campaignTrashScope";
import { SurfaceNavbarIconButton } from "../../surfaceInteraction/contextHost/SurfaceNavbarIconButton";
import { useMemo, type ReactNode } from "react";

import type { WorkspaceDocumentRecord, WorldOwnedPlanRecordV2 } from "../../api/types";
import { buildPlanSurfaceIdentity } from "../../agentInteraction/projectionSurfacePublication";
import { buildSurfaceInteractionIdentity } from "../../surfaceInteraction/surfaceIdentity";
import {
  SurfaceContextModule,
  SurfaceContextSelect,
  SurfaceContextStatus,
  SurfaceContextValue,
  useSurfaceContextContribution,
} from "../../surfaceInteraction/contextHost";
import type { PlanDocumentDescriptor } from "../types";
import {
  PlanDocumentCreateControl,
  type PlanDocumentCreateControlProps,
} from "./PlanDocumentCreateControl";
import { PlanDocumentSelector, type PlanDocumentListStatus } from "./PlanDocumentSelector";
import { buildWorldPlanSurfaceIdentity } from "../worldPlanIdentity";
import "./PlanSurfaceContext.css";

export interface PlanSurfaceContextProps {
  campaignId: string;
  liveSession: number;
  memorySession: number | null;
  documents: WorkspaceDocumentRecord[] | null;
  listStatus: PlanDocumentListStatus;
  activeDocument: PlanDocumentDescriptor | null;
  switching: boolean;
  switchError: string | null;
  /** Canvas authoring save/dirty label — board metadata, not canvas chrome. */
  saveStatusLabel?: string | null;
  onSelect: (documentId: string) => void;
  onRetryList: () => void;
  createControlProps: Omit<
    PlanDocumentCreateControlProps,
    "presentation" | "disabled"
  > & { disabled?: boolean };
}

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
          aria-label="Plan document"
          aria-busy={inventoryStatus === "loading"}
          value={documentId ?? ""}
          disabled={disabled}
          onChange={(event) => event.target.value ? onSelect(event.target.value) : onNewPlan()}
        >
          <option value="">New Plan</option>
          {inventoryStatus === "loading" && <option disabled>Loading saved Plans…</option>}
          {documentId && !records.some(record => record.document_id === documentId) && (
            <option value={documentId}>{documentTitle || "Untitled Plan"}</option>
          )}
          {records.map((record) => (
            <option key={record.document_id} value={record.document_id}>
              {record.title || "Untitled Plan"}
            </option>
          ))}
        </SurfaceContextSelect>
        {inventoryStatus === "error" && (
          <SurfaceContextStatus tone="warning">
            <button type="button" disabled={disabled} onClick={event => {
              event.currentTarget.closest(".plan-surface-context__row")?.querySelector("select")?.focus();
              onRetryInventory?.();
            }}>Retry loading saved Plans</button>
          </SurfaceContextStatus>
        )}
        {documentId ? (
          <SurfaceNavbarIconButton icon="new" label="New Plan" className="plan-compact-action" showLabel onClick={onNewPlan} disabled={disabled} />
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

export function PlanSurfaceContext({
  campaignId,
  liveSession,
  memorySession,
  documents,
  listStatus,
  activeDocument,
  switching,
  switchError,
  onSelect,
  onRetryList,
  createControlProps,
}: PlanSurfaceContextProps) {
  usePublishCampaignTrashScope(campaignId);
  const surfaceIdentity = useMemo(() => {
    if (activeDocument) {
      return buildPlanSurfaceIdentity({
        documentId: activeDocument.documentId,
        campaignId,
        liveSession,
        memorySession,
      });
    }
    return buildSurfaceInteractionIdentity({
      surfaceId: "plan",
      instanceParts: ["plan", "empty", campaignId, liveSession],
    });
  }, [activeDocument, campaignId, liveSession, memorySession]);

  const content = useMemo(
    () => (
      <SurfaceContextModule className="plan-surface-context">
        <div className="plan-surface-context__row">
          {activeDocument ? (
            <>
              {/* Active title for identity assertions; selector remains the visible control. */}
              <span data-testid="plan-canvas-title" hidden>
                {activeDocument.title}
              </span>
              <PlanDocumentSelector
                variant="context"
                documents={documents}
                listStatus={listStatus}
                activeDocument={activeDocument}
                switching={switching}
                switchError={null}
                onSelect={onSelect}
                onRetryList={onRetryList}
              />

            </>
          ) : (
            <SurfaceContextValue>No Plan loaded</SurfaceContextValue>
          )}
          <PlanDocumentCreateControl
            {...createControlProps}
            presentation="context"
            disabled={createControlProps.disabled ?? switching}
          />
        </div>
        {listStatus === "error" ? (
          <SurfaceContextStatus tone="error">
            Document list unavailable.{" "}
            <button type="button" className="plan-surface-context__retry" onClick={onRetryList}>
              Retry
            </button>
          </SurfaceContextStatus>
        ) : null}
        {switching ? <SurfaceContextStatus>Switching…</SurfaceContextStatus> : null}
        {switchError ? (
          <SurfaceContextStatus tone="error">
            {switchError} Try selecting another Plan document.
          </SurfaceContextStatus>
        ) : null}
      </SurfaceContextModule>
    ),
    [
      activeDocument,
      createControlProps,
      documents,
      listStatus,
      onRetryList,
      onSelect,
      switchError,
      switching,
    ],
  );

  useSurfaceContextContribution({
    id: "plan-prep",
    order: 10,
    surfaceIdentity,
    content,
  });

  return null;
}
