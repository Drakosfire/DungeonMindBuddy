import { authenticatedApiFetch } from "../api/liveApi";
import { deletionRequest, deletionPath, validConfirmation, validOperations } from "../api/worldDeletionContract";

export const retainedLabels = {
  objects: "Graph objects", assertions: "Assertions", evidence_refs: "Evidence references",
  source_records: "Source records", source_bytes: "Source bytes", citations: "Citations",
  publications: "Publications", revisions: "Revisions", receipts: "Receipts",
};
export const impactLabels = {
  ...retainedLabels, pages: "Pages", adventures: "Adventures", runbooks: "Runbooks",
  saved_versions: "Saved versions", sessions: "Sessions", encounters: "Encounters",
  loose_ends: "Loose ends", historical_scans: "Historical scans", conversations: "Conversations", turns: "Turns", images: "Images", source_artifacts: "Source artifacts",
  saved_statblocks: "Saved statblocks", statblock_files: "Statblock files",
};

type Counts<T> = Readonly<Record<keyof T, number>>;
export type Operation = Readonly<{world_id: string; operation_id: string}>;
type World = Operation & Readonly<{
  name: string; affected: Counts<typeof impactLabels>; protected: Counts<typeof retainedLabels>;
}>;
type Batch = Readonly<{worlds: readonly World[]; totals: Counts<typeof impactLabels>; confirmation: string}>;
export type Review = Readonly<{eligible: Batch | null; unavailable: readonly string[]}>;

function check(valid: unknown): asserts valid {
  if (!valid) throw new Error("Could not verify World deletion response.");
}
function record(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}
function counts<T extends object>(value: unknown, labels: T): Counts<T> {
  check(record(value) && Object.keys(value).length === Object.keys(labels).length);
  for (const key of Object.keys(labels)) {
    const n = value[key];
    check(typeof n === "number" && Number.isSafeInteger(n) && n >= 0);
  }
  return Object.freeze(value) as Counts<T>;
}

function post(packet: object, signal?: AbortSignal) {
  return authenticatedApiFetch(deletionPath, {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(packet), signal,
  });
}

export function operationPairs(value: unknown): Operation[] {
  check(Array.isArray(value));
  const worlds = new Set<string>();
  const operations = new Set<string>();
  return value.map(pair => {
    check(record(pair) && typeof pair.world_id === "string" && typeof pair.operation_id === "string"
      && deletionRequest({action:"recover", world_ids:[pair.world_id], operation_ids:[pair.operation_id]})
      && !worlds.has(pair.world_id) && !operations.has(pair.operation_id));
    worlds.add(pair.world_id);
    operations.add(pair.operation_id);
    return {world_id: pair.world_id, operation_id: pair.operation_id};
  });
}

export async function discoverDeletions(subject: string, signal: AbortSignal): Promise<Operation[]> {
  const {response} = await post({action:"pending"}, signal);
  check(response.ok);
  const result: unknown = await response.json();
  check(record(result) && result.subject === subject);
  return operationPairs(result.operations);
}

export async function previewDeletion(ids: readonly string[], signal?: AbortSignal): Promise<Review> {
  const selected = [...ids];
  const {response} = await post({action: "preview", world_ids: selected}, signal);
  check(response.ok);
  const result: unknown = await response.json();
  check(record(result) && Array.isArray(result.unavailable));
  const unavailable = Object.freeze(result.unavailable);
  const blocked = new Set(unavailable);
  const expected = selected.filter(id => !blocked.has(id));
  const excluded = selected.filter(id => blocked.has(id));
  check(excluded.length === unavailable.length && excluded.every((id, i) => unavailable[i] === id));
  const batch = result.eligible;
  if (!expected.length) {
    check(batch === null);
    return Object.freeze({eligible: null, unavailable});
  }
  check(record(batch) && validConfirmation(batch.confirmation)
    && Array.isArray(batch.worlds) && batch.worlds.length === expected.length);
  const worlds = batch.worlds.map((item: unknown, index): World => {
    check(record(item) && item.world_id === expected[index] && typeof item.operation_id === "string"
      && typeof item.name === "string" && item.name.trim());
    return Object.freeze({world_id: expected[index], operation_id: item.operation_id, name: item.name,
      affected: counts(item.affected, impactLabels), protected: counts(item.protected, retainedLabels)});
  });
  check(validOperations(worlds.map(w => w.operation_id)));
  const totals = counts(batch.totals, impactLabels);
  for (const key of Object.keys(impactLabels) as (keyof typeof impactLabels)[]) {
    check(worlds.reduce((sum, w) => sum + w.affected[key], 0) === totals[key]);
  }
  const eligible = Object.freeze({confirmation: batch.confirmation, worlds: Object.freeze(worlds), totals});
  ready.add(eligible);
  return Object.freeze({eligible, unavailable});
}

const statuses = ["not_started", "complete", "finish_local", "finish_files", "recover_native", "unavailable"] as const;
export type Outcome = typeof statuses[number] | "unknown";
export type Results = ReadonlyMap<string, Outcome>;

async function submit(operations: readonly Operation[], confirmation?: string): Promise<Results> {
  const world_ids = operations.map(w => w.world_id);
  const operation_ids = operations.map(w => w.operation_id);
  const fallback = (state: Outcome) => new Map(world_ids.map(id => [id, state]));
  try {
    const {response} = await post({action: confirmation ? "confirm" : "recover", world_ids, operation_ids, confirmation});
    const result: unknown = await response.json();
    check(record(result));
    // A replay after commit and a stale preview can both return this conflict.
    // Only recovery can verify completion or fence an unclaimed operation.
    if (confirmation && response.status === 409 && record(result.detail)
      && result.detail.code === "world_review_changed") return recoverDeletion(operations);
    check(response.ok && Object.keys(result).length === world_ids.length);
    const results = new Map<string, Outcome>();
    for (const id of world_ids) {
      const state = statuses.find(status => status === result[id]);
      check(state && !(confirmation && state === "not_started"));
      results.set(id, state);
    }
    return results;
  } catch {
    // Even an unreadable response can follow a commit. Only recover original pairs.
    return fallback("unknown");
  }
}

const ready = new WeakSet<Batch>();
export function confirmDeletion(batch: Batch): Promise<Results> {
  check(ready.delete(batch));
  return submit(batch.worlds, batch.confirmation);
}

export function recoverDeletion(operations: readonly Operation[]): Promise<Results> {
  return submit(operations);
}
