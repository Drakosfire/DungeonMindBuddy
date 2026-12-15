import type { DocumentReference } from './documentReference';
import type { DocumentInspection, resolveDocumentReference } from './resolveDocumentReference';

const latestReuseMs = 15_000;
const maxDocuments = 16;

const keyFor = (target: DocumentReference, generation: number) => JSON.stringify([
  target.worldId, target.surface, target.documentId,
  target.registryRevision, target.revisionN, target.digest, generation,
]);

/** One authorized reader scope. Callers discard the instance on account or World change. */
export function createDocumentInspectionCache(load: typeof resolveDocumentReference) {
  // Reopen telemetry only. A settled read must never retain or supply content.
  const recent = new Map<string, number>();
  const pending = new Map<string, Promise<DocumentInspection>>();

  return {
    isReopen(target: DocumentReference, worldId: string, generation = 0) {
      if (target.worldId !== worldId) return false;
      const key = keyFor(target, generation);
      const readAt = recent.get(key);
      if (readAt === undefined) return false;
      const pinned = target.registryRevision !== undefined || target.revisionN !== undefined || !!target.digest;
      return pinned || Date.now() - readAt < latestReuseMs;
    },
    read(target: DocumentReference, worldId: string, generation = 0) {
      if (target.worldId !== worldId) return Promise.reject(new Error('This reference belongs to another World.'));
      const key = keyFor(target, generation);
      const existing = pending.get(key);
      if (existing) return existing;
      const request = load(target, worldId).then(data => {
        if (pending.get(key) === request) {
          recent.delete(key);
          recent.set(key, Date.now());
          while (recent.size > maxDocuments) {
            const oldest = recent.keys().next();
            if (!oldest.done) recent.delete(oldest.value);
          }
        }
        return data;
      }).catch(error => {
        if (pending.get(key) === request) recent.delete(key);
        throw error;
      }).finally(() => {
        if (pending.get(key) === request) pending.delete(key);
      });
      pending.set(key, request);
      return request;
    },
    invalidate(documentId: string) {
      for (const key of new Set([...recent.keys(), ...pending.keys()])) {
        const [, , id] = JSON.parse(key) as [string, string, string];
        if (id !== documentId) continue;
        recent.delete(key);
        pending.delete(key);
      }
    },
  };
}
