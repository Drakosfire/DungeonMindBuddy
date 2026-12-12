import { removeConversationRequest } from './conversationRequestStorage';

/** Serialize all mutations of a World's exact pending Build/Play request. */
export function pendingTurnSlotLock(worldId: string): string {
  return `dmb:world-pending-turn:${encodeURIComponent(worldId)}`;
}

export async function withPendingTurnSlot<T>(worldId: string, mutate: () => T): Promise<T> {
  if (!navigator.locks) throw new Error('Browser locking is required to preserve saved requests across tabs.');
  const controller = new AbortController();
  let expired = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  const timeout = new Promise<never>((_, reject) => {
    timer = setTimeout(() => {
      expired = true;
      controller.abort();
      reject(new Error('Saving the request took too long. Your draft was kept; try again.'));
    }, 2000);
  });
  try {
    const pending = navigator.locks.request(pendingTurnSlotLock(worldId), { signal: controller.signal }, () => {
      if (expired) throw new Error('The saving attempt expired. Nothing was sent.');
      return mutate();
    });
    return await Promise.race([pending, timeout]);
  } catch (reason) {
    if (expired) throw new Error('Saving the request took too long. Your draft was kept; try again.');
    throw reason;
  } finally {
    if (timer !== undefined) clearTimeout(timer);
  }
}

// Cleanup never mutates the legacy shared slot: old clients do not take our lock.
// New requests use their own per-turn key, separate from legacy clients.
const CANONICAL_PREFIX = "dmb:world-agent-pending:v2:";
const LEGACY_PREFIX = "dmb:world-play-pending-turn:v1:";
const LEGACY_SUPPRESSION_PREFIX = "dmb:world-agent-legacy-handled:v1:";

export function canonicalPendingPrefix(worldId: string): string {
  return `${CANONICAL_PREFIX}${encodeURIComponent(worldId)}:`;
}

export function canonicalPendingKey(worldId: string, turnId: string): string {
  return `${canonicalPendingPrefix(worldId)}${turnId}`;
}

export function legacyPendingKey(worldId: string): string {
  return `${LEGACY_PREFIX}${encodeURIComponent(worldId)}`;
}

function legacySuppressionKey(worldId: string): string {
  return `${LEGACY_SUPPRESSION_PREFIX}${encodeURIComponent(worldId)}`;
}

export function* storageKeys(storage: Storage): Generator<string> {
  for (let index = 0; index < storage.length; index++) {
    const key = storage.key(index);
    if (key !== null) yield key;
  }
}

/** Caller owns the World lock for mutations. Each returned byte string remains untrusted. */
export function pendingTurnEntries(storage: Storage, worldId: string, keys: Iterable<string> = storageKeys(storage)): Array<{ key: string; bytes: string }> {
  const prefix = canonicalPendingPrefix(worldId);
  const entries: Array<{ key: string; bytes: string }> = [];
  for (const key of keys) {
    if (!key.startsWith(prefix)) continue;
    const bytes = storage.getItem(key);
    if (bytes === null) throw new Error("A saved request changed while it was being inspected.");
    entries.push({key, bytes});
  }
  entries.sort((a, b) => a.key.localeCompare(b.key));
  const legacy = storage.getItem(legacyPendingKey(worldId));
  if (legacy !== null && legacy !== storage.getItem(legacySuppressionKey(worldId))) {
    entries.push({key: legacyPendingKey(worldId), bytes: legacy});
  }
  return entries;
}

/** Retire only the exact owned key; a legacy slot is suppressed, never mutated. */
export function retirePendingTurn(storage: Storage, worldId: string, key: string, bytes: string): void {
  if (storage.getItem(key) !== bytes) throw new Error("The saved request changed. Its recovery record was retained.");
  if (key === legacyPendingKey(worldId)) {
    const marker = legacySuppressionKey(worldId);
    storage.setItem(marker, bytes);
    if (storage.getItem(marker) !== bytes) throw new Error("The legacy request could not be safely retained.");
    return;
  }
  if (!key.startsWith(canonicalPendingPrefix(worldId))) throw new Error("Unknown request recovery location.");
  if (!removeConversationRequest(storage, key, bytes)) throw new Error("The pending recovery copy could not be cleared. It was retained.");
}
