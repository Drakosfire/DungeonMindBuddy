import reference from "./equipment.json";

export const {pdf,attribution}=reference;
export type Weapon=typeof reference.items[number];
export const properties:Readonly<Record<string,{page:number;text:string}>>=reference.rules;

// A comparison is never an identity join, an action grant or an item effect.
export function compareWeapon(source:string,name:string){
  if(source!=="sheet")return;
  const matches=reference.items.filter(w=>w.name.toLowerCase()===name.trim().toLowerCase());
  return matches.length===1?matches[0]:undefined;
}
