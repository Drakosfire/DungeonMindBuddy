export const deletionPath = "/api/live/world-containers/deletion";

function distinct(ids: unknown, pattern: RegExp): ids is string[] {
  return Array.isArray(ids) && ids.length > 0 && ids.length <= 64 && new Set(ids).size === ids.length
    && ids.every(id => typeof id === "string" && pattern.test(id));
}

export function validOperations(ids: unknown): ids is string[] {
  return distinct(ids, /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/);
}

export function validConfirmation(value: unknown): value is string {
  return typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
}

export function validRevision(value: unknown): value is string {
  return typeof value === "string" && /^[1-9][0-9]{0,18}$/.test(value);
}

export function deletionRequest(body: Record<string, unknown> | null): boolean {
  if (!body || !distinct(body.world_ids, /^[a-z][a-z0-9_-]{0,62}$/)) return false;
  const fields = Object.keys(body).length;
  if (body.action === "preview") return fields === 2;
  if (!validOperations(body.operation_ids) || body.operation_ids.length !== body.world_ids.length) return false;
  return (body.action === "recover" && fields === 4 && Array.isArray(body.catalog_revisions)
      && body.catalog_revisions.length === body.world_ids.length && body.catalog_revisions.every(validRevision))
    || (body.action === "confirm" && fields === 4 && validConfirmation(body.confirmation));
}
