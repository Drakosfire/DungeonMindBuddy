import { mergePending, reviewSelection, runDeletion, pendingDeletions } from "./worldDeletionWorkflow";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { authenticatedApiFetch } from "../api/liveApi";
import { deletionPath } from "../api/worldDeletionContract";
import { discoverDeletions, confirmDeletion, impactLabels, previewDeletion, recoverDeletion, retainedLabels } from "./worldDeletion";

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
    worlds: ["a", "b"].map((world_id, i) => ({world_id, name: "Same", operation_id: operations[i],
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
    {action:"recover",world_ids:["b"],operation_ids:[operations[1]]}]);
});

it("accepts an entirely blocked review", async () => {
  fetchMock.mockResolvedValueOnce(Response.json({eligible:null, unavailable:ids}));
  expect((await previewDeletion(ids)).eligible).toBeNull();
});

it.each(["order","operation","blocked","total","negative","missing","overflow","token"])("rejects invalid %s", async kind => {
  const review = fixture();
  const {worlds,totals} = review.eligible;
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

it.each(["lost","partial","invalid"])("handles %s without reissuing confirmation", async kind => {
  fetchMock.mockResolvedValueOnce(Response.json(fixture()));
  if (kind === "lost") fetchMock.mockRejectedValueOnce(new Error("private"));
  else fetchMock.mockResolvedValueOnce(Response.json(kind === "partial" ? {a:"complete"} : {a:"complete",b:"deleted"}));
  const {eligible} = await previewDeletion(ids);
  expect([...(await confirmDeletion(eligible!)).values()]).toEqual(["unknown","unknown"]);
  expect(() => confirmDeletion({...eligible!})).toThrow();
  expect(fetchMock).toHaveBeenCalledTimes(2);
});

it.each(["settled","interrupted"])("checks the original operations once after a conflict (%s)", async kind => {
  const scope = "conflict:" + kind;
  const signal = new AbortController().signal;
  const conflict = () => Response.json({detail:{code:"world_review_changed"}}, {status:409});
  fetchMock.mockResolvedValueOnce(Response.json(fixture()))
    .mockResolvedValueOnce(conflict())
    .mockResolvedValueOnce(kind === "settled" ? Response.json({a:"complete", b:"not_started"}) : conflict());
  const review = await reviewSelection(new Map(ids.map(id => [id,id])), signal);
  const update = vi.fn();
  await runDeletion(scope, review, [], signal, update);
  const pairs = {world_ids:["a","b"], operation_ids:operations};
  expect(sent()).toEqual([
    {action:"preview",world_ids:ids}, {action:"confirm", ...pairs, confirmation}, {action:"recover", ...pairs},
  ]);
  expect([...update.mock.calls[0][0].values()]).toEqual(
    kind === "settled" ? ["complete","not_started"] : ["unknown","unknown"]);
  expect(pendingDeletions(scope).map(w => w.operation_id)).toEqual(kind === "settled" ? [] : operations);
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
      worlds:group.map(world_id => ({world_id, name:"World", operation_id:crypto.randomUUID(),
        affected:counts(impactLabels,1), protected:counts(retainedLabels,0)}))},unavailable:[]}));
  }
  const review = await reviewSelection(selected,signal);
  expect(review.totals.images).toBe(65);
  fetchMock.mockResolvedValueOnce(Response.json(Object.fromEntries([...selected.keys()].slice(0,64).map(id=>[id,"complete"]))))
    .mockRejectedValueOnce(Error("lost")).mockResolvedValueOnce(Response.json({w64:"complete"}));
  await runDeletion(scope,review,[],signal,vi.fn());
  expect(pendingDeletions(scope)).toEqual([{world_id:"w64",operation_id:review.worlds[64].operation_id}]);
  await runDeletion(scope,undefined,["w64"],signal,vi.fn());
  expect(pendingDeletions(scope)).toEqual([]);
  expect(sent().map(b=>[b.action,b.world_ids.length])).toEqual([
    ["preview",64],["preview",1],["confirm",64],["confirm",1],["recover",1]]);
});

it("checks discovery subject and rejects duplicate or invalid operation identities", async () => {
  const signal = new AbortController().signal;
  const pair = {world_id:"one",operation_id:operations[0]};
  for (const body of [{subject:"other", operations:[pair]}, {subject:"owner",operations:[pair,pair]},
    {subject:"owner",operations:[pair,{...pair,world_id:"two"}]}, {subject:"owner",operations:[{...pair,operation_id:"bad"}]}]) {
    fetchMock.mockResolvedValueOnce(Response.json(body));
    await expect(discoverDeletions("owner",signal)).rejects.toThrow();
  }
  fetchMock.mockResolvedValueOnce(Response.json({subject:"owner", operations:[pair]}));
  expect(await discoverDeletions("owner",signal)).toEqual([pair]);
  expect(sent()).toEqual(Array(5).fill({action:"pending"}));
  await expect(authenticatedApiFetch(deletionPath,{method:"POST",
    body:JSON.stringify({action:"pending",subject:"owner"})})).rejects.toThrow();
  expect(fetchMock).toHaveBeenCalledTimes(5);
});

it("unifies discovered and local pairs without settling missing requests or repeating stale claims", async () => {
  const scope = "account:reconcile";
  const local = {world_id:"local", operation_id:crypto.randomUUID()};
  const first = {world_id:"first", operation_id:crypto.randomUUID()};
  const server = {...first,operation_id:crypto.randomUUID()};
  const extra = {world_id:"extra",operation_id:crypto.randomUUID()};
  mergePending(scope,[local,first]);
  expect(mergePending(scope,[server,extra])).toEqual(["local","first","extra"]);
  expect(mergePending(scope,[server,extra])).toEqual(["local","first","extra"]);
  expect(pendingDeletions(scope)).toEqual([local,server,extra]);
  fetchMock.mockResolvedValueOnce(Response.json({local:"not_started",first:"complete",extra:"complete"}));
  await runDeletion(scope,undefined,["local","first","extra"],new AbortController().signal,vi.fn());
  expect(sent()[0].operation_ids).toEqual([local.operation_id,server.operation_id,extra.operation_id]);
  expect(pendingDeletions(scope)).toEqual([]);
});

it("checks 65 pending pairs in order and retains only the lost second group", async () => {
  const scope = "account:many-pending";
  const pairs = Array.from({length:65}, (_,i)=>({world_id:"w"+i,operation_id:crypto.randomUUID()}));
  const ids = mergePending(scope,pairs);
  fetchMock.mockResolvedValueOnce(Response.json(Object.fromEntries(ids.slice(0,64).map(id=>[id,"complete"]))))
    .mockRejectedValueOnce(new Error("lost"));
  await runDeletion(scope,undefined,ids,new AbortController().signal,vi.fn());
  expect(sent()).toEqual([pairs.slice(0,64),pairs.slice(64)].map(group=>({
    action:"recover",world_ids:group.map(pair=>pair.world_id),operation_ids:group.map(pair=>pair.operation_id),
  })));
  expect(pendingDeletions(scope)).toEqual([pairs[64]]);
});

it("keeps a new discovered claim when an earlier operation expires in flight", async () => {
  const scope = "account:late";
  const original = {world_id:"same",operation_id:crypto.randomUUID()};
  const newer = {...original,operation_id:crypto.randomUUID()};
  let respond!: (response:Response) => void;
  fetchMock.mockImplementationOnce(() => new Promise(resolve => {respond = resolve;}));
  const waiting = runDeletion(scope,undefined,mergePending(scope,[original]),new AbortController().signal,vi.fn());
  await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  mergePending(scope,[newer]);
  respond(Response.json({same:"not_started"}));
  await waiting;
  expect(pendingDeletions(scope)).toEqual([newer]);
});
