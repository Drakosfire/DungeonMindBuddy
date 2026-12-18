import { expect, it } from "vitest";
import { fromFields } from "./importSheet";

it("keeps explicit zeros and signed saves without copying player identity", () => {
  const sheet = fromFields([{ CharacterName:"Ada", "CLASS  LEVEL":"Rogue 3 / Fighter 2",
    "PLAYER NAME":"Account", CurrentHP:"0", MaxHP:"30", "ST Wisdom":"−2", Animal:"+3",
    "Wpn Name":"Bow", "Wpn1 AtkBonus":"+4", Passive1:"12", STR:"14" },
    {"Eq Name0":"Torch", GP:"0"}, {spellSaveDC0:"14", spellName0:"Light"}]);
  expect(sheet).toMatchObject({player:"",level:5, current_hp:0,max_hp:30,ac:null, gold:0,
    saves:{wis:-2}, abilities:{str:14}, skills:{"Animal Handling":3}, senses:{Perception:12},
    attacks:"Bow · +4", inventory:"Torch", spellcasting:"Save DC 14\nLight"});
});

it("keeps a scanned sheet editable and refuses to guess ambiguous values", () => {
  expect(fromFields([{AC:"14 or 17"}])).toMatchObject({level:null, ac:null, current_hp:null, extraction:"manual"});
});

it.each(["Fighter 4 (Level 4)", "Fighter 3 or 4", "Fighter 3 / Rogue"])("leaves ambiguous level blank for %s", classes => {
  expect(fromFields([{"CLASS  LEVEL":classes}]).level).toBeNull();
});
