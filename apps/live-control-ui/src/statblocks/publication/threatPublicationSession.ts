export const SESSION_SCHEMA = "dmb_threat_publication_workbench_session_v1" as const;

export const THREAT_PUBLICATION_SESSION_PREFIX = "dmb.statblock.threat-publication.v1:";

export type ThreatPublicationSessionStage =
  | "operation"
  | "identity"
  | "proposal"
  | "commit";

export interface ThreatPublicationWorkbenchSessionV1 {
  schema: typeof SESSION_SCHEMA;
  draft_id: string;
  draft_version: number;
  operation_id: string;
  resolution_id: string | null;
  proposal_id: string | null;
  commit_id: string | null;
  stage: ThreatPublicationSessionStage;
  updated_at: string;
}

export function threatPublicationSessionKey(draftId: string): string {
  return `${THREAT_PUBLICATION_SESSION_PREFIX}${draftId.trim()}`;
}

function isExactId(value: unknown): value is string {
  return typeof value === "string" && value.length > 0 && value === value.trim();
}

export function parseThreatPublicationSession(
  value: unknown,
  expectedDraftId: string,
): ThreatPublicationWorkbenchSessionV1 | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const { schema, draft_id, draft_version, operation_id, resolution_id, proposal_id,
    commit_id, stage, updated_at } = value as Record<string, unknown>;

  if (schema !== SESSION_SCHEMA || !isExactId(draft_id) || draft_id !== expectedDraftId) return null;
  if (typeof draft_version !== "number" || !Number.isInteger(draft_version) || draft_version < 1) return null;
  if (!isExactId(operation_id)) return null;
  if (resolution_id !== null && !isExactId(resolution_id)) return null;
  if (proposal_id !== null && (!isExactId(proposal_id) || !resolution_id)) return null;
  if (commit_id !== null && (!isExactId(commit_id) || !proposal_id)) return null;
  if (typeof updated_at !== "string" || !updated_at.trim()) return null;
  if (stage !== "operation" && stage !== "identity" && stage !== "proposal" && stage !== "commit") return null;
  if ((stage === "identity" && !resolution_id) || (stage === "proposal" && !proposal_id)
    || (stage === "commit" && !commit_id)) return null;

  return { schema, draft_id, draft_version, operation_id, resolution_id, proposal_id,
    commit_id, stage, updated_at: updated_at.trim() };
}
