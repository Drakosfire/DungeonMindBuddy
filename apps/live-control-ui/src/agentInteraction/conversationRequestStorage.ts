export function conversationAccount(status: string, subject: string | null) {
  return status === "local_operator" ? "local"
    : status === "authenticated" && subject ? "user:" + subject : null;
}

// Retain the message and recovery keys, excluding the private draft excerpt, per signed-in World until delivery or readback.
// This slot never grants a retry, an editor target or a document identity.
export function worldQuestionSlot(account: string, world: string) {
  if (!account?.trim() || !world?.trim()) throw new Error('A signed-in World is required.');
  return 'dmb:world-question:v1:' + encodeURIComponent(account) + ':' + encodeURIComponent(world);
}

export function questionPrefix(account:string, world:string) {
  return 'dmb:world-question:v2:' + encodeURIComponent(account) + ':' + encodeURIComponent(world) + ':';
}

export function discussionPrefix(account: string, world: string) {
  return "buddy.discussion.v1:" + JSON.stringify([account, world]) + ":";
}

/** Snapshot keys once per confirmed group. Never read unrelated request bodies. */
export function forgetWorldRequests(subject: string, worlds: readonly string[]) {
  const account = conversationAccount("authenticated", subject);
  if (!account) return;
  try {
    const prefixes = worlds.flatMap(world => {
      const slot = worldQuestionSlot(account, world);
      return [slot + ":retained:", questionPrefix(account, world), discussionPrefix(account, world)];
    });
    const slots = new Set(worlds.map(world => worldQuestionSlot(account, world)));
    for (const key of Object.keys(localStorage)) {
      if (slots.has(key) || prefixes.some(prefix => key.startsWith(prefix))) {
        localStorage.removeItem(key);
      }
    }
  } catch { /* Browser storage failure must not prevent catalog refresh or exit. */ }
}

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
