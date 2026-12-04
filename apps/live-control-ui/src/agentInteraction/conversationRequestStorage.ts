/** Check and save exact bytes. Callers coordinate concurrent writers separately. */
export function saveConversationRequest(storage: Storage, key: string, bytes: string): void {
  const existing = storage.getItem(key);
  if (existing !== null && existing !== bytes) {
    throw new Error('A different saved request uses this identity. It was kept and the new request was not sent.');
  }
  if (existing === null) storage.setItem(key, bytes);
  if (storage.getItem(key) !== bytes) throw new Error('The exact request could not be saved. Nothing was sent.');
}

/** Check and remove exact bytes. Callers coordinate concurrent writers separately. */
export function removeConversationRequest(storage: Storage, key: string, bytes: string): boolean {
  if (storage.getItem(key) !== bytes) return false;
  storage.removeItem(key);
  return storage.getItem(key) === null;
}
