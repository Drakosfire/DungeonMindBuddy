import {it,expect} from "vitest";
import reference from "./equipment.json";
import {compareWeapon,properties} from "./equipment";

it("follows all weapon rows to complete property and conditional mastery passages",()=>{
  expect(reference.items).toHaveLength(38);
  for(const row of reference.items){
    expect(compareWeapon("sheet",row.name)).toEqual(row);
    for(const label of row.properties.split(", ")){
      if(label!=="—")expect(row.rules).toContain(label.split(" (")[0]);
    }
    expect(row.rules.slice(-2)).toEqual(["Mastery Properties",row.mastery]);
    for(const key of row.rules){
      expect(properties[key].page).toBeGreaterThan(0);
      expect(properties[key].text.trim()).toBeTruthy();
    }
  }
});
it("only compares complete sheet labels and never infers a custom item's identity",()=>{
  expect(compareWeapon("sheet"," DAGGER ")).toMatchObject({page:91,damage:"1d4 Piercing",rules:["Finesse","Light","Thrown","Range","Mastery Properties","Nick"]});
  expect(compareWeapon("sheet","Dagger +1")).toBeUndefined();
  expect(compareWeapon("graph","Dagger")).toBeUndefined();
  expect(compareWeapon("gm","Dagger")).toBeUndefined();
});
