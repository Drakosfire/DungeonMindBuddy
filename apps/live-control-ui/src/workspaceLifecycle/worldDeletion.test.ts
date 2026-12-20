import { reviewSelection, runDeletion, pendingDeletions } from "./worldDeletionWorkflow";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { authenticatedApiFetch } from "../api/liveApi";
import { deletionPath } from "../api/worldDeletionContract";
import { confirmDeletion, impactLabels, previewDeletion, recoverDeletion, retainedLabels } from "./worldDeletion";

const fetchMock = vi.fn<typeof fetch>();
beforeEach(() => {
  vi.stubGlobal("window", { location: {href: "https://buddy.example/"}, dispatchEvent: vi.fn() });
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => { vi.unstubAllGlobals(); fetchMock.mockReset(); });

const ids = ["a", "blocked", "b"];
const operations = [1, 2].map(n => "00000000-0000-4000-8000-00000000000" + n);
const confirmation = "a".repeat(64);
const counts = (labels: object, n: number) => Object.fromEntries(Object.keys(labels).map(key => [key, n]));
function fixture() {
  return {unavailable: ["blocked"], eligible: {confirmation, totals: counts(impactLabels, 3),
    worlds: ["a", "b"].map((world_id, i) => ({world_id, catalog_revision:"7", name: "Same", operation_id: operations[i],
      affected: counts(impactLabels, i+1), protected: counts(retainedLabels, 1)}))}};
}
function sent() {
  return fetchMock.mock.calls.map(([,init]) => JSON.parse(String(init?.body)));
}

it("confirms only reviewed pairs once and recovers the unresolved operation", async () => {
  fetchMock.mockResolvedValueOnce(Response.json(fixture()))
    .mockResolvedValueOnce(Response.json({a:"complete", b:"finish_files"}))
    .mockResolvedValueOnce(Response.json({b:"complete"}));
  const {eligible} = await previewDeletion(ids);
  expect(fetchMock.mock.calls[0][1]).toMatchObject({credentials:"same-origin", redirect:"error", cache:"no-store"});
  const pending = confirmDeletion(eligible!);
  expect(() => confirmDeletion({...eligible!})).toThrow();
  expect(() => confirmDeletion(eligible!)).toThrow();
  const result = await pending;
  expect(result.get("b")).toBe("finish_files");
  await recoverDeletion(eligible!.worlds.filter(w => result.get(w.world_id) !== "complete"));
  expect(sent()).toEqual([{action:"preview",world_ids:ids},
    {action:"confirm",world_ids:["a","b"],operation_ids:operations,confirmation},
    {action:"recover",catalog_revisions:["7"],world_ids:["b"],operation_ids:[operations[1]]}]);
});

it("accepts an entirely blocked review", async () => {
  fetchMock.mockResolvedValueOnce(Response.json({eligible:null, unavailable:ids}));
  expect((await previewDeletion(ids)).eligible).toBeNull();
});

it.each(["order","revision","operation","blocked","total","negative","missing","overflow","token"])("rejects invalid %s", async kind => {
  const review = fixture();
  const {worlds,totals} = review.eligible;
  if (kind === "revision") worlds[0].catalog_revision = "0";
  if (kind === "order") worlds.reverse();
  if (kind === "operation") worlds[0].operation_id = operations[1];
  if (kind === "blocked") review.unavailable.push("b");
  if (kind === "total") totals.pages++;
  if (kind === "negative") worlds[0].protected.objects = -1;
  if (kind === "missing") delete worlds[0].affected.sessions;
  if (kind === "overflow") worlds[1].protected.source_bytes = 2**53;
  if (kind === "token") review.eligible.confirmation = "";
  fetchMock.mockResolvedValueOnce(Response.json(review));
  await expect(previewDeletion(ids)).rejects.toThrow();
});

it.each(["lost","partial","invalid","changed"])("handles %s without reissuing confirmation", async kind => {
  fetchMock.mockResolvedValueOnce(Response.json(fixture()));
  if (kind === "lost") fetchMock.mockRejectedValueOnce(new Error("private"));
  else if (kind === "changed") fetchMock.mockResolvedValueOnce(Response.json({detail:{code:"world_review_changed"}},{status:409}));
  else fetchMock.mockResolvedValueOnce(Response.json(kind === "partial" ? {a:"complete"} : {a:"complete",b:"deleted"}));
  const {eligible} = await previewDeletion(ids);
  const state = kind === "changed" ? "changed" : "unknown";
  expect([...(await confirmDeletion(eligible!)).values()]).toEqual([state,state]);
  expect(() => confirmDeletion({...eligible!})).toThrow();
  expect(fetchMock).toHaveBeenCalledTimes(2);
});

it("rejects malformed requests before dispatch", async () => {
  const packet = {action:"recover",world_ids:["a","b"],operation_ids:operations};
  for (const body of [{...packet,actor:"a"}, {...packet,action:"confirm"}, {...packet,operation_ids:operations.slice(1)},
    {...packet, world_ids:["a","a"]}, {action:"preview",world_ids:Array.from({length:65},(_,i)=>"w"+i)}]) {
    await expect(authenticatedApiFetch(deletionPath, {method:"POST", body:JSON.stringify(body)})).rejects.toThrow();
  }
  expect(fetchMock).not.toHaveBeenCalled();
});


it("uses one review for 65 Worlds and reconciles only the lost group", async () => {
  const selected = new Map(Array.from({length:65}, (_, i) => ["w"+i,"World "+i] as const));
  const signal = new AbortController().signal;
  const scope = "account:many";
  for (const group of [[...selected.keys()].slice(0,64),["w64"]]) {
    fetchMock.mockResolvedValueOnce(Response.json({eligible:{confirmation,totals:counts(impactLabels, group.length),
      worlds:group.map(world_id => ({world_id, catalog_revision:"7", name:"World", operation_id:crypto.randomUUID(),
        affected:counts(impactLabels,1), protected:counts(retainedLabels,0)}))},unavailable:[]}));
  }
  const review = await reviewSelection(selected,signal);
  expect(review.totals.images).toBe(65);
  fetchMock.mockResolvedValueOnce(Response.json(Object.fromEntries([...selected.keys()].slice(0,64).map(id=>[id,"complete"]))))
    .mockRejectedValueOnce(Error("lost")).mockResolvedValueOnce(Response.json({w64:"complete"}));
  await runDeletion(scope,review,[],signal,vi.fn());
  expect(pendingDeletions(scope)[0].pairs).toEqual([{world_id:"w64",catalog_revision:"7",operation_id:review.worlds[64].operation_id}]);
  await runDeletion(scope,undefined,["w64"],signal,vi.fn());
  expect(pendingDeletions(scope)).toEqual([]);
  expect(sent().map(b=>[b.action,b.world_ids.length])).toEqual([
    ["preview",64],["preview",1],["confirm",64],["confirm",1],["recover",1]]);
});
