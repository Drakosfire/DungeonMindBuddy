import {it,expect} from "vitest";
import {battleBridge} from "./battleBridge";
import type {Chapter} from "./graphPaths";

const group=(id:string,activity="scene",actions:string[]=[])=>({
  id,activity,actions,members:[id,...actions],activities:[],highlights:[],reason:"test"
});
const a:Chapter={campaign:"north",session:4,source:"a",positions:{},links:[],
  segments:[group("gate","exploration",["early","late"]),group("alarm")]};
const b:Chapter={...a,session:5,source:"b",segments:[group("siege","combat")],
  links:[{id:"link",now:["siege"],earlier:["late","early"]}]};

it("links a cited closing action to the opening battle in member order",()=>{
  expect(battleBridge(a,b)).toEqual({from:a.segments[0],to:b.segments[0],back:"late",continuation:false});
  expect(battleBridge({...a,segments:[group("early","combat"),group("gate","exploration",["late"])]},b)?.continuation).toBe(true);
});
it("rejects distant, uncited and non-action context",()=>{
  for(const next of [{...b,campaign:"other"},{...b,session:6},{...b,links:[]},
    {...b,segments:[group("rest"),...b.segments]},
    {...b,links:[{id:"link",now:["siege"],earlier:["gate"]}]},
    {...b,links:[{id:"link",now:["other"],earlier:["late"]}]}]){
    expect(battleBridge(a,next)).toBeUndefined();
  }
  expect(battleBridge({...a,segments:[...a.segments,group("planning")]},b)).toBeUndefined();
});
