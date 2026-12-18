import {expect,it} from "vitest";
import {actionSections} from "./SheetActions";

it("joins split action columns in print order without losing reactions or paragraph breaks",()=>{
  const {sections,features}=actionSections([[
    {fieldName:"Actions2",fieldValue:"next turn.\n\n=== REACTIONS === \nParry\n\n=== SPECIAL ===\nFocus"},
    {fieldName:"Actions1",fieldValue:"=== ACTIONS === \nStrike\n\nDash\r\n=== BONUS ACTIONS ===\nUntil your"},
    {fieldName:"Backstory",fieldValue:"private notes"},
  ],[{fieldName:"FeaturesTraits1",fieldValue:"Parry details"}]]);
  expect(sections).toEqual([{title:"Actions",text:"Strike\nDash"},{title:"Bonus actions",text:"Until your next turn."},
    {title:"Reactions",text:"Parry"},{title:"Special",text:"Focus"}]);
  expect(features).toBe("Parry details");
});

it("keeps unheaded text and does not invent missing actions",()=>{
  expect(actionSections([[{fieldName:"Actions1",fieldValue:null}]]).sections).toEqual([]);
  expect(actionSections([[{fieldName:"Actions",fieldValue:"Hide"}]]).sections).toEqual([{title:"Actions",text:"Hide"}]);
});
