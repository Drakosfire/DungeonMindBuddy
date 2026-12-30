import type { PDFDocumentProxy } from "pdfjs-dist";

export const abilities = ["Strength", "Dexterity", "Constitution", "Intelligence", "Wisdom", "Charisma"];
export const skills = ["Acrobatics", "Animal Handling", "Arcana", "Athletics", "Deception", "History",
  "Insight", "Intimidation", "Investigation", "Medicine", "Nature", "Perception", "Performance",
  "Persuasion", "Religion", "Sleight of Hand", "Stealth", "Survival"];
export const senses = ["Perception", "Insight", "Investigation"];
export type Stats = Record<string, number | null>;
export const scoreMethods={array:"Standard array",budget:"Point buy",roll:"Rolled"};
export type Assignment={
  program:string;method:keyof typeof scoreMethods;domain:string;
  base:Record<string,number>;delta:Record<string,number>;rolls?:number[][];
};
export type TrainingAward={source:string;rank:number;witness:string;selected:string[]};
export type TrainingChoice={program:string;owner:string;domain:string;selected:string[];
  grants?:{program:string;awards:TrainingAward[]}};
export type PickAward={source:string;rank:number;choice:string;variant?:string;increase?:Record<string,number>;scores?:Record<string,number>};
export type Gain="fixed"|number;
export type Election={program:string;gains?:Gain[];advances?:string;owner:string;domain:string;species:string;choices:PickAward[]};
export type SpellRoster={program:string;rank:number;cantrips:string[];prepared:string[];collection?:string[]};
export interface Sheet {
  equipment_choices?:{program:string;picks:Record<string,string[]>};
  feature_choices?:{program:string;picks:Record<string,string[]>};
  spell_rosters?:Record<string,SpellRoster>;
  elective_choices?:Election;
  starting_skills?:TrainingChoice;
  starting_scores?:Assignment;
  class_path?:{order:string[];observations:{rank:number;scores:Record<string,number>}[]};
  starting_class?:string; subclasses?:Record<string,string>;
  name: string; player: string; level: number | null; classes: string; species: string; background: string;
  ac: number | null; max_hp: number | null; current_hp: number | null; initiative: number | null;
  speed: string; proficiency: number | null; abilities: Stats; saves: Stats; skills: Stats; senses: Stats;
  attacks: string; spellcasting: string; inventory: string; gold: number | null;
  extraction: "widgets" | "luna" | "manual";
}

export function numeric(text: string | undefined) {
  const value = text?.trim().replace("−", "-");
  return value && /^[+-]?\d+$/.test(value) && Number.isSafeInteger(+value) ? +value : null;
}

type Fields = Record<string,string>;
export function fromFields(pages: Fields[]): Sheet {
  const first = pages[0] ?? {};
  const equipment = pages.find(p => "Eq Name0" in p || "GP" in p) ?? {};
  const classes = first["CLASS  LEVEL"] ?? "";
  // Sum only unambiguous multiclass rows. Numeric notes need human review.
  const parts = classes.split(/[,/+]/).map(part => part.trim().match(/^[^0-9]+?\s+(\d{1,2})$/));
  const level = parts.every(part => part && +part[1] > 0)
    ? parts.reduce((total, part) => total + Number(part?.[1]), 0) : 0;
  const attacks = Array.from({length:6}, (_,i) => {
    const n = i+1;
    const weapon = first[i ? "Wpn Name "+n : "Wpn Name"];
    return weapon && [weapon, first["Wpn"+n+" AtkBonus"], first["Wpn"+n+" Damage"]].filter(Boolean).join(" · ");
  }).filter(Boolean);
  const spells = pages.flatMap(page => {
    const summary = [page.spellCastingClass0, page.spellSaveDC0 && "Save DC "+page.spellSaveDC0,
      page.spellAtkBonus0 && "Attack "+page.spellAtkBonus0].filter(Boolean).join(" · ");
    return [summary, ...Object.entries(page).filter(([k]) => /^spellName\d+$/.test(k)).map(([,v]) => v)];
  }).filter(Boolean);
  const items = pages.flatMap(page => Object.entries(page).filter(([k]) => /^Eq Name\d+$/.test(k)).map(([,v]) => v)).filter(Boolean);
  return {
    name:first.CharacterName ?? "", player:"", classes, level:level > 0 && level <= 20 ? level : null,
    species:first.RACE ?? "", background:first.BACKGROUND ?? "", ac:numeric(first.AC),
    max_hp:numeric(first.MaxHP), current_hp:numeric(first.CurrentHP), initiative:numeric(first.Init),
    speed:first.Speed ?? "", proficiency:numeric(first.ProfBonus),
    abilities:Object.fromEntries(abilities.map(a => [a.slice(0,3).toLowerCase(), numeric(first[a.slice(0,3).toUpperCase()])])),
    saves:Object.fromEntries(abilities.map(a => [a.slice(0,3).toLowerCase(), numeric(first["ST "+a])])),
    skills:Object.fromEntries(skills.map(s => [s, numeric(first[s === "Animal Handling" ? "Animal" :
      s === "Sleight of Hand" ? "SleightofHand" : s])])),
    senses:Object.fromEntries(senses.map((s,i) => [s, numeric(first["Passive"+(i+1)])])),
    attacks:attacks.join("\n"), inventory:items.join("\n"), gold:numeric(equipment.GP),
    spellcasting:spells.join("\n"), extraction:first.CharacterName ? "widgets":"manual",
  };
}

export async function readWidgets(pdf: PDFDocumentProxy) {
  const pages: Fields[] = [];
  for (let i=1; i<=pdf.numPages; i++) {
    const page = await pdf.getPage(i);
    const fields: Fields = Object.create(null);
    for (const annotation of await page.getAnnotations()) {
      if (typeof annotation.fieldName !== "string" || typeof annotation.fieldValue !== "string") continue;
      fields[annotation.fieldName.trim()] = annotation.fieldValue.trim();
    }
    pages.push(fields);
  }
  return fromFields(pages);
}
