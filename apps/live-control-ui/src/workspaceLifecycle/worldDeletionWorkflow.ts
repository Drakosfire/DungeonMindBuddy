import { confirmDeletion, impactLabels, operationPairs, previewDeletion, recoverDeletion,
  type Operation, type Outcome, type Review } from "./worldDeletion";

type Batch = NonNullable<Review["eligible"]>;

function storageKey(scope: string) {
  return "buddy:world-deletion:" + encodeURIComponent(scope);
}

// A tab can know about a lost request before the durable journal has a claim.
// Server discovery alone cannot settle or remove those local operations.
export function pendingDeletions(scope: string): Operation[] {
  return operationPairs(JSON.parse(sessionStorage.getItem(storageKey(scope)) ?? "[]"));
}

function save(scope: string, pairs: Operation[]) {
  if (!pairs.length) sessionStorage.removeItem(storageKey(scope));
  else sessionStorage.setItem(storageKey(scope), JSON.stringify(operationPairs(pairs)));
}

export function reviewPending(scope: string, discovered: readonly Operation[]) {
  const pending = new Map(pendingDeletions(scope).map(pair => [pair.world_id, pair]));
  // The server permits one live World claim. Prefer its exact operation to
  // a different unclaimed request left behind in this tab.
  for (const pair of discovered) pending.set(pair.world_id, pair);
  return operationPairs([...pending.values()]);
}

export function mergePending(scope: string, discovered: readonly Operation[]) {
  const merged = reviewPending(scope, discovered);
  if (discovered.length) save(scope, merged);
  return merged.map(pair => pair.world_id);
}

export async function reviewSelection(selected: ReadonlyMap<string, string>, signal: AbortSignal) {
  const ids = [...selected.keys()];
  const batches: Batch[] = [];
  const unavailable: string[] = [];
  const totals: Record<string, number> = {};
  for (let start = 0; start < ids.length; start += 64) {
    signal.throwIfAborted();
    const group = ids.slice(start, start + 64);
    const {eligible, unavailable: skipped} = await previewDeletion(group, signal);
    unavailable.push(...skipped);
    if (!eligible) continue;
    batches.push(eligible);
    for (const key of Object.keys(impactLabels) as (keyof typeof impactLabels)[]) {
      totals[key] = (totals[key] ?? 0) + eligible.totals[key];
      if (!Number.isSafeInteger(totals[key])) throw new Error("Impact too large to display.");
    }
  }
  return {batches, unavailable, totals, worlds: batches.flatMap(b => b.worlds)};
}

export type SelectionReview = Awaited<ReturnType<typeof reviewSelection>>;
export type Report = Map<string, Outcome | "skipped">;

export async function runDeletion(scope: string, review: SelectionReview | undefined,
  retryIds: readonly string[], signal: AbortSignal, update: (report: Report) => void) {
  const retry = new Set(retryIds);
  const pairs = review ? [] : pendingDeletions(scope).filter(pair => retry.has(pair.world_id));
  const groups = review?.batches.length ?? Math.ceil(pairs.length / 64);
  for (let i = 0; i < groups; i++) {
    if (signal.aborted) return;
    const batch = review?.batches[i];
    const group = batch?.worlds ?? pairs.slice(i * 64, (i+1) * 64);
    if (batch) {
      try {
        save(scope, [...pendingDeletions(scope), ...group]);
      } catch {
        update(new Map(group.map(w => [w.world_id, "skipped" as const])));
        continue;
      }
    }
    const results = batch ? await confirmDeletion(batch) : await recoverDeletion(group);
    if (!signal.aborted) update(new Map(results));
    // A late response must never discard a newer operation for this World.
    const settled = new Set(group.filter(w => {
      const state = results.get(w.world_id);
      return state === "complete" || state === "changed" || state === "not_started";
    }).map(w => w.operation_id));
    if (settled.size) save(scope, pendingDeletions(scope).filter(pair => !settled.has(pair.operation_id)));
  }
}
