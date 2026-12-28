import {verifyWorldCreatureCatalog} from './worldMechanicsTypes';
import type {
  ExtractionRunRecord,
  WorkspaceDocumentRecord,
  WorkspaceDocumentsListResponse,
  WorkspaceDocumentSnapshot,
  WorldOwnedCommittedRevisionV2,
  PlayRunRecord,
  WorldContainerRecord,
  WorldContainersListResponse,
  CreateWorldContainerRequest,
  WorldOwnedPlansResponseV2,
  WorldOwnedPlanRecordV2,
  WorldOwnedPlanSnapshotV2,
} from "./types";
import type { ObservePlanRevisionStep } from "../agentInteraction/browserReplyTiming";
import { apiFetch, hostedWorldLookupPath, HOSTED_WORLD_GRAPH_INITIALIZE_PATH } from "./liveTransport";

export type WorkspacePageInventoryResponse = WorkspaceDocumentsListResponse & {
  campaign_tags: string[] | null;
  next_before_updated_at: string | null;
  next_before_document_id: string | null;
};

function inventoryObservation(record?: (ms: number) => void) {
  if (!record) return undefined;
  return {
    receiptHeader: "server-timing",
    startRequest: () => (value?: string) => {
      const duration = value?.match(/(?:^|,)\s*buddy;dur=(\d+(?:\.\d+)?)\s*(?:,|$)/)?.[1];
      if (duration && Number.isFinite(Number(duration))) record(Number(duration));
    },
    startJson: () => undefined,
  };
}

export function listWorkspacePageInventory(
  filters: { worldId?: string; campaignId?: string; status?: "active" | "discarded"; titleQuery?: string; limit?: number },
  before?: { updatedAt: string; documentId: string },
  signal?: AbortSignal,
  onServerMs?: (ms: number) => void,
): Promise<WorkspacePageInventoryResponse> {
  const query = new URLSearchParams();
  if (filters.worldId) query.set("world_id", filters.worldId);
  if (filters.campaignId) query.set("campaign_id", filters.campaignId);
  if (filters.status) query.set("status", filters.status);
  if (filters.titleQuery) query.set("title_query", filters.titleQuery);
  if (filters.limit !== undefined) query.set("limit", String(filters.limit));
  if (before) {
    query.set("before_updated_at", before.updatedAt);
    query.set("before_document_id", before.documentId);
  }
  const suffix = query.size ? `?${query}` : "";
  return apiFetch<WorkspacePageInventoryResponse>(
    `/api/live/workspace-documents/pages/inventory${suffix}`, { signal },
    undefined, undefined, inventoryObservation(onServerMs),
  );
}

export function getHostedWorldContainer(worldId: string, signal: AbortSignal): Promise<WorldContainerRecord> {
  return apiFetch<WorldContainerRecord>(hostedWorldLookupPath(worldId), { signal });
}

export function initializeWorldGraph(worldId: string): Promise<WorldContainerRecord> {
  return apiFetch<WorldContainerRecord>(
    HOSTED_WORLD_GRAPH_INITIALIZE_PATH + "?" + new URLSearchParams({ managed_world_id: worldId }),
    { method: "POST" },
  );
}

export async function listWorldContainers(signal?: AbortSignal, mode?: "recheck"): Promise<WorldContainersListResponse> {
  if (mode === "recheck") return apiFetch<WorldContainersListResponse>("/api/live/world-containers", { signal, cache:"reload" });
  return apiFetch<WorldContainersListResponse>("/api/live/world-containers", signal ? { signal } : undefined);
}

export async function createWorldContainer(
  request: CreateWorldContainerRequest,
): Promise<WorldContainerRecord> {
  return apiFetch<WorldContainerRecord>("/api/live/world-containers", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export type WorldPlanInventoryPage = WorldOwnedPlansResponseV2 & {
  next_before_updated_at: string | null;
  next_before_document_id: string | null;
};

export function listWorldPlanInventoryPage(
  worldId: string,
  before?: { updatedAt: string; documentId: string },
  signal?: AbortSignal,
  search?: { titleQuery: string; limit: number },
  onServerMs?: (ms: number) => void,
): Promise<WorldPlanInventoryPage> {
  const query = new URLSearchParams({ world_id: worldId });
  if (before) {
    query.set("before_updated_at", before.updatedAt);
    query.set("before_document_id", before.documentId);
  }
  if (search) {
    query.set("title_query", search.titleQuery);
    query.set("limit", String(search.limit));
  }
  return apiFetch<WorldPlanInventoryPage>(
    `/api/live/workspace-documents/world-plans/page?${query}`,
    { signal },
    undefined, undefined, inventoryObservation(onServerMs),
  );
}

export async function getWorldOwnedPlanSnapshot(documentId: string, signal?: AbortSignal): Promise<WorldOwnedPlanSnapshotV2> {
  return apiFetch<WorldOwnedPlanSnapshotV2>(
    `/api/live/workspace-documents/${encodeURIComponent(documentId)}/snapshot`,
    { signal },
  );
}

export async function getWorkspaceDocumentAny(
  documentId: string,
): Promise<WorkspaceDocumentRecord | WorldOwnedPlanRecordV2> {
  return apiFetch<WorkspaceDocumentRecord | WorldOwnedPlanRecordV2>(
    `/api/live/workspace-documents/${encodeURIComponent(documentId)}`,
  );
}

async function readPageSnapshot(documentId: string, view: "editor" | "committed", signal?: AbortSignal): Promise<WorkspaceDocumentSnapshot> {
  const query = view === "committed" ? "?view=committed" : "";
  const { committed_markdown_from_editor: sharedMarkdown, ...snapshot } = await apiFetch<
    WorkspaceDocumentSnapshot & { committed_markdown_from_editor?: true }
  >(
    `/api/live/workspace-documents/${encodeURIComponent(documentId)}/snapshot${query}`,
    { headers: { "X-Buddy-Compact-Editor-Snapshot": "1" }, ...(signal ? { signal } : {}) },
  );
  if (sharedMarkdown === undefined) return snapshot;
  if (sharedMarkdown !== true || snapshot.schema_version !== "dmb_workspace_document_snapshot_v1" ||
      snapshot.committed_markdown !== undefined || typeof snapshot.markdown !== "string" ||
      !snapshot.content_sha256 || snapshot.committed_content_sha256 !== snapshot.content_sha256) {
    throw new Error("The saved Page body does not match the snapshot.");
  }
  return { ...snapshot, committed_markdown: snapshot.markdown };
}

export function getWorkspaceDocumentSnapshot(documentId: string, signal?: AbortSignal): Promise<WorkspaceDocumentSnapshot> {
  return readPageSnapshot(documentId, "editor", signal);
}

export function getCommittedPageSnapshot(documentId: string): Promise<WorkspaceDocumentSnapshot> {
  return readPageSnapshot(documentId, "committed");
}

export async function getWorldOwnedPlanCommittedRevision(
  documentId: string,
  revisionN?: number,
  observe?: ObservePlanRevisionStep,
): Promise<WorldOwnedCommittedRevisionV2> {
  const encodedId = encodeURIComponent(documentId);
  const suffix = revisionN == null ? "" : `/${encodeURIComponent(String(revisionN))}`;
  return apiFetch<WorldOwnedCommittedRevisionV2>(
    `/api/live/workspace-documents/${encodedId}/committed-revision${suffix}`,
    undefined, undefined, undefined, observe ? {
      receiptHeader: "x-buddy-plan-revision-request",
      startRequest: () => observe("committed-revision-request"),
      startJson: () => observe("committed-revision-json"),
    } : undefined,
  );
}

export async function getExtractionRun(runId: string, signal?: AbortSignal): Promise<ExtractionRunRecord> {
  return apiFetch<ExtractionRunRecord>(
    `/api/live/graph-preview/extraction-runs/${encodeURIComponent(runId)}`,
    signal ? { signal } : undefined,
  );
}

export async function getPlayRun(
  runId: string,
  options: { ensureNativeReady?: boolean } = {},
): Promise<PlayRunRecord> {
  const query = options.ensureNativeReady ? "?ensure_native_ready=true" : "";
  return apiFetch<PlayRunRecord>(`/api/live/play-runs/${encodeURIComponent(runId)}${query}`);
}

export async function listWorldCreatures(worldId:string):Promise<import('./worldMechanicsTypes').WorldCreatureCatalog> {
  const view = await apiFetch<import('./worldMechanicsTypes').WorldCreatureCatalog>(`/api/live/world-mechanics/associations/creatures?world_id=${encodeURIComponent(worldId)}`);
  verifyWorldCreatureCatalog(view,worldId);
  return view;
}

export async function listWorldMechanicsAssociations(worldId: string, nodeId?: string, signal?: AbortSignal): Promise<import("./worldMechanicsTypes").WorldMechanicsAssociation[]> {
  const query = new URLSearchParams({ world_id: worldId });
  if (nodeId !== undefined) query.set("node_id", nodeId);
  return apiFetch(`/api/live/world-mechanics/associations?${query}`, { signal });
}
