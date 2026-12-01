/** Serialize all mutations of a World's exact pending Build/Play request. */
export function pendingTurnSlotLock(worldId: string): string {
  return `dmb:world-pending-turn:${encodeURIComponent(worldId)}`;
}

export async function withPendingTurnSlot<T>(worldId: string, mutate: () => T): Promise<T> {
  if (!navigator.locks) throw new Error('Browser locking is required to preserve saved requests across tabs.');
  return navigator.locks.request(pendingTurnSlotLock(worldId), () => mutate());
}
