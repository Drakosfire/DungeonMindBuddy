import {useMemo, useState, useSyncExternalStore} from 'react';
import {subscribeReadWave} from '../api/inFlightReads';
import {cell, useSource} from './encounterSources';
import {getNativeGraphAccessGeneration} from '../api/liveTransport';
import {ruleRoster} from './combatApi';
import type {CombatEncounterRecord} from './combatTypes';

export type Delivery = 'melee'|'ranged';
export type Damage = {kind:string} & ({fixed:number}|{average:number;dice:number;sides:number;modifier:number});
export type OnHit={
  when:{property:string;domain:string[];accept:string[]};
  grant:{label:string;near:number;stand:number;crawl:number;until:'stand'};
};
export type Attack = {
  on_hit?:OnHit;
  key:string;title:string;page:number;bonus:number;
  cost:{pool:string;amount:number};
  distances:Partial<Record<Delivery,number[]>>;
  repeat?:{count:number;title:string};
  damage:Damage | {components: Damage[]};
};
export type Combination = Pick<Attack,'key'|'title'|'page'|'cost'> & {count:number;options:string[]};
export type Creature = {
  subject?:{properties:Record<string,string[]>;immunities:Record<string,boolean>;speed:number};
  combinations?:Combination[];
  definition:string;title:string;page:number;ac:number;hp:number;actions:Attack[];
};
export type Roster = {status:'roster';release:string;actors:Creature[];previous?:Record<string,string[]>};
export type Use = {
  property_value?:string;immune?:boolean;close?:boolean;
  child?:string;target:string;mode:Delivery;
  defense:string|Record<string,string>;roll:string;long_range:boolean;
  answers:{request:string;value:number[]|'average'}[];
};

export type Strike = Use & {
  cast:string;actor:string;strike:string;prior?:Use[];finish?:boolean;
};

export type RuleSource = ReturnType<typeof useRuleSource>;

// The roster is immutable for an installation. Revision changes invalidate
// turn balances and prompts, but should never reload the creature library.
export function useRuleSource(record?:CombatEncounterRecord|null){
  const world=record?.world_id;
  const id=record?.ruleset?.config_id==='dnd5e.manual-tracking'?record.encounter_id:undefined;
  const access=useSyncExternalStore(subscribeReadWave,getNativeGraphAccessGeneration);
  const [retry,refresh]=useState(0);
  const source=useMemo(()=>world&&id?cell(()=>ruleRoster(world,id)):undefined,[world,id,access,retry]);
  const reading=useSource(source);
  return source?{...reading,retry:()=>refresh(n=>n+1)}:undefined;
}
