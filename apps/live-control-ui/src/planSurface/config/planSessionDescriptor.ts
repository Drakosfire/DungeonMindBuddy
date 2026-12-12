import type { WorkspaceDocumentRecord } from "../../api/types";
import { workspaceDocumentStorageKey } from "../../tiptap/state/tiptapLocalState";
import type { PlanDocumentDescriptor, PlanSessionDescriptor } from "../types";

export type {
  PlanDocumentDescriptor,
  PlanDocumentContentStatus,
  PlanDocumentStatus,
  PlanSessionDescriptor,
  PlanSourceStatusKind,
} from "../types";

export const FIXTURE_DOC_ID = "11111111-1111-4111-8111-111111111111";

export function workspaceRecordToPlanDocumentDescriptor(
  record: WorkspaceDocumentRecord,
): PlanDocumentDescriptor {
  if (record.kind !== "plan" && record.kind !== "runbook") {
    throw new UnsupportedPlanningDocumentKindError(record.document_id, record.kind);
  }
  if (record.campaign_id === null) throw new Error("This Plan belongs to a World. Open it through World Adventure.");
  return {
    documentId: record.document_id,
    title: record.title,
    campaignId: record.campaign_id,
    targetSession: record.target_session,
    targetRelpath: record.target_relpath,
    storageKey: workspaceDocumentStorageKey(record.document_id),
    status: record.status,
    contentStatus: record.content_status,
    revision: record.revision,
    kind: record.kind,
    description: record.target_session != null
      ? `Session ${record.target_session} preparation board.`
      : undefined,
  };
}

export function fixtureWorkspaceDocumentRecord(
  overrides: Partial<Extract<WorkspaceDocumentRecord, { kind: "plan" | "runbook"; campaign_id: string }>> = {},
): WorkspaceDocumentRecord {
  return {
    schema_version: "dmb_workspace_document_record_v1",
    document_id: FIXTURE_DOC_ID,
    title: "C2 Session 23 Prep",
    campaign_id: "longmont-c2",
    target_session: 23,
    kind: "plan",
    target_relpath: "corpus/eldyrwild-markdown/Longmont Campaign/Campaign 2/Session Prep/Session 23 Prep.md",
    status: "active",
    content_status: "draft",
    revision: 1,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    ...overrides,
  };
}

export function fixturePlanDocumentDescriptor(
  overrides: Partial<PlanDocumentDescriptor> = {},
): PlanDocumentDescriptor {
  return workspaceRecordToPlanDocumentDescriptor(fixtureWorkspaceDocumentRecord({
    document_id: overrides.documentId ?? FIXTURE_DOC_ID,
    title: overrides.title ?? "C2 Session 23 Prep",
    campaign_id: overrides.campaignId ?? "longmont-c2",
    target_session: overrides.targetSession ?? 23,
    target_relpath: overrides.targetRelpath
      ?? "corpus/eldyrwild-markdown/Longmont Campaign/Campaign 2/Session Prep/Session 23 Prep.md",
    status: overrides.status ?? "active",
    content_status: overrides.contentStatus ?? "draft",
    revision: overrides.revision ?? 1,
    kind: overrides.kind ?? "plan",
  }));
}

export function fixturePlanSessionDescriptor(
  overrides: Partial<PlanSessionDescriptor> = {},
): PlanSessionDescriptor {
  const planningDocument = overrides.planningDocument ?? fixturePlanDocumentDescriptor();
  const { planningDocument: _pd, ...rest } = overrides;
  return {
    surfaceId: "plan",
    campaignId: "longmont-c2",
    campaignLabel: "Longmont C2",
    memorySession: null,
    liveSession: 22,
    sourceStatusLabel: "World graph (all sessions) · set ?session=N to focus",
    sourceStatusKind: "unknown",
    planningDocument,
    ...rest,
  };
}

export class NoActivePlanningDocumentsError extends Error {
  constructor(campaignId: string) {
    super(`No active planning documents for campaign ${campaignId}`);
    this.name = "NoActivePlanningDocumentsError";
  }
}

export class UnsupportedPlanningDocumentKindError extends Error {
  constructor(documentId: string, kind: WorkspaceDocumentRecord["kind"]) {
    super(`Document ${documentId} has kind ${kind}. Plan accepts only Plan or Runbook documents. Open this source in Build.`);
    this.name = "UnsupportedPlanningDocumentKindError";
  }
}

export function buildPlanIngestHref(sessionDescriptor: PlanSessionDescriptor): string {
  const params = new URLSearchParams({
    campaign: sessionDescriptor.campaignId,
  });
  if (sessionDescriptor.memorySession != null) {
    params.set("session", `session-${sessionDescriptor.memorySession}`);
  }
  return `/ingest?${params.toString()}`;
}
