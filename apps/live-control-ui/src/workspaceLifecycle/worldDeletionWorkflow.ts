import { deletionRequest } from "../api/worldDeletionContract";
import { confirmDeletion, impactLabels, previewDeletion, recoverDeletion,
  type Operation, type Outcome, type Review } from "./worldDeletion";

type Batch = NonNullable<Review["eligible"]>;
type Pending = {key: string; pairs: Operation[]};

function prefix(scope: string) {
  return "buddy:world-deletion:" + encodeURIComponent(scope) + ":";
}

// Save only exact pairs. Never persist or reconstruct authority to confirm.
export function pendingDeletions(scope: string): Pending[] {
  const result: Pending[] = [];
  const start = prefix(scope);
  for (const key of Object.keys(sessionStorage)) {
    if (!key.startsWith(start)) continue;
    const data = JSON.parse(sessionStorage.getItem(key)!);
    if (!data || typeof data !== "object" || !deletionRequest({...data, action:"recover"})) {
      throw new Error("Invalid World recovery record.");
    }
    result.push({key, pairs: data.world_ids.map((world_id: string, i: number) =>
      ({world_id, operation_id: data.operation_ids[i], catalog_revision:data.catalog_revisions[i]}))});
  }
  return result;
}

function save({key, pairs}: Pending) {
  if (!pairs.length) sessionStorage.removeItem(key);
  else sessionStorage.setItem(key, JSON.stringify({
    world_ids: pairs.map(w => w.world_id), operation_ids: pairs.map(w => w.operation_id),
    catalog_revisions: pairs.map(w => w.catalog_revision),
  }));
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
  const pending = pendingDeletions(scope);
  const retry = new Set(retryIds);
  const jobs = review ? review.batches.map(batch => ({
    key: prefix(scope) + batch.worlds[0].operation_id, pairs: batch.worlds, batch,
  })) : pending.filter(item => item.pairs.every(w => retry.has(w.world_id)))
    .map(item => ({...item, batch:undefined}));
  for (const {key, pairs, batch} of jobs) {
    const report: Report = new Map();
    if (signal.aborted) return;
    if (batch) {
      try {
        save({key, pairs:[...pairs]});
      } catch {
        for (const w of pairs) report.set(w.world_id, "skipped");
        update(report);
        continue;
      }
    }
    const results = batch ? await confirmDeletion(batch) : await recoverDeletion(pairs);
    for (const [id, state] of results) report.set(id, state);
    const remaining = pairs.filter(w => {
      const state = results.get(w.world_id);
      return state !== "complete" && state !== "changed" && state !== "not_started";
    });
    // A stale record can safely repeat a receipt lookup after a storage failure.
    if (!signal.aborted) update(report);
    save({key, pairs:remaining});
  }
}
