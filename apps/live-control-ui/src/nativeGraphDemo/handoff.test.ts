import {expect,it} from "vitest";
import {handoffPhrase} from "./handoff";
import type {Claim} from "./graphPaths";
import {directory} from "./WorldDirectory";
import type {NativeGraph} from "./nativeGraphDemoApi";

const event:Claim={id:"a",kind:"event",standing:"reported",predicate:"hands brass key to",
  modality:"completed",category:null,uncertainty:"receipt unclear",session:1,
  roles:[["x","actor",0],["y","target",0]],semantic:{rule:"preserve_event_roles",edges:[],facets:[]}};

it("indexes separate occurrences with the original qualifications",()=>{
  const graph={nodes:["a","b"].map(id=>({id,name:"Key exchange"}))} as NativeGraph;
  const entries=directory(graph,{claims:[event,{...event,id:"b"}],groups:[],related:[]});
  expect(entries.map(e=>e.id)).toEqual(["a","b"]);
  expect(entries[0].types.has("item")).toBe(true);
  expect(entries[0].names.has("brass key")).toBe(true);
  expect(entries[0].claims.has(event)).toBe(true);
});
it("keeps the physical wording and rejects ambiguous events",()=>{
  expect(handoffPhrase({...event,predicate:"leaves two silver rings with"})).toBe("two silver rings");
  for(const patch of [{standing:"planned"},{modality:"possible"},{roles:event.roles.slice(1)},
    {semantic:undefined},...["gives inspiration to","gives a shout to","leaves without speaking to",
    "gives no key to","gives directions to the key to"].map(predicate=>({predicate}))])
    expect(handoffPhrase({...event,...patch})).toBeUndefined();
});
