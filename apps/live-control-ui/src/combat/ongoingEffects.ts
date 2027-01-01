/** Encounter-local identity is shared by ordered, side and spotlight combat. */
export interface EffectLinks {
  id: string;
  name: string;
  source_id: string;
  target_ids: string[];
  summon_ids: string[];
  owner_id: string | null;
  concentration: boolean;
}

export function validateEffectLinks(effects: readonly EffectLinks[], actors: ReadonlySet<string>) {
  const byId = new Map<string, EffectLinks>();
  const concentrating = new Set<string>();
  for (const effect of effects) {
    if (!effect.id.trim() || !effect.name.trim() || byId.has(effect.id)) {
      throw new Error('Each active effect needs a unique ID and a name.');
    }
    byId.set(effect.id, effect);
    if (!actors.has(effect.source_id)) throw new Error('Unknown effect source.');
    for (const ids of [effect.target_ids, effect.summon_ids]) {
      if (new Set(ids).size !== ids.length || ids.some(id => !actors.has(id))) {
        throw new Error('Check affected creatures and linked summons.');
      }
    }
    if (effect.concentration) {
      if (concentrating.has(effect.source_id)) throw new Error('Confirm concentration replacement.');
      concentrating.add(effect.source_id);
    }
  }
  const checked = new Set<string>();
  for (const effect of effects) {
    let current = effect;
    const path = new Set<string>();
    while (!checked.has(current.id)) {
      if (path.has(current.id)) throw new Error('An effect cannot depend on itself.');
      path.add(current.id);
      if (current.owner_id === null) break;
      const owner = byId.get(current.owner_id);
      if (!owner) throw new Error('Unknown owning effect.');
      current = owner;
    }
    for (const id of path) checked.add(id);
  }
}

/** Use the same result to preview and commit. Creatures never cascade. */
export function planEffectEnd<T extends EffectLinks>(effects: readonly T[], id: string) {
  if (!effects.some(effect => effect.id === id)) throw new Error('Effect is no longer active.');
  const children = new Map<string, string[]>();
  for (const effect of effects) {
    if (effect.owner_id === null) continue;
    const links = children.get(effect.owner_id) ?? [];
    links.push(effect.id);
    children.set(effect.owner_id, links);
  }
  const ending = new Set([id]);
  for (const parent of ending) {
    for (const child of children.get(parent) ?? []) ending.add(child);
  }
  const ended = effects.filter(effect => ending.has(effect.id));
  return {
    ended,
    remaining: effects.filter(effect => !ending.has(effect.id)),
    reviewSummons: [...new Set(ended.flatMap(effect => effect.summon_ids))],
  };
}

export interface EffectInstruction {
  action: 'damage' | 'healing' | 'save' | 'reminder';
  timing: 'start' | 'end' | 'round';
  whose: 'source' | 'target' | 'each' | 'round';
  instruction: string;
  amount: string;
  dc: number | null;
  // Existing true ends the instance, false keeps it active.
  ends_on_success: boolean | 'recipient';
}

export interface OngoingEffect extends EffectLinks {
  condition?: {action:string;program:string;name:string;until:"end_caster_next_turn";source_turn_started:boolean};
  delayed?: {id:string;cast:string;source:string;target:string;action:string;slot:number;program:string;
    critical:boolean;count:number;sides:number;damage_type:string;when:'end_target_next_turn';turn_started:boolean};
  next_attack?: {action:string;program:string;kind:"next_attack";role:"defender"|"attacker";
    mode:"advantage"|"disadvantage";until:"end_of_casters_next_turn"|"end_of_recipients_next_turn";turn_started:boolean};
  terrain?: {action:string;program:string;terrain:"Difficult Terrain";substrate:"ground_in_cylinder";
    ends:"end_of_casters_next_turn";extra_foot_per_foot:number;source_turn_started:boolean};
  prevention?: {action:string;program:string;kind:"prevent";operation:"regain_hp"|"opportunity_attack";
    expires:"source_next_end"|"target_next_start";source_turn_started:boolean};
  capability?: {choice:string;kind:"link"|"armor"|"light"|"skill";expires:number;value?:number|null;detail?:string|null};
  standard?: {origin_action?:string;kind:"nonprovoking"|"extra_movement"|"evasion"|"assist_attack"|"assist_roll"|"hidden"|"held"|"retry"|"grappled"|"prone"|"stable"|"against"|"outgoing"|"light";
    until:"turn_end"|"next_start"|"removed"|"elapsed"|"next_end";value:number|string|null;choice:string|null;
    trigger:string|null;spell:string|null;intent:string|null};
  activation?: {grant:string;event:string;proof:string;kind:"nonprovoking"|"armor";until:"turn_end"|"next_start";value:number|null};
  roll_grant?: {armor?:"maintained"|"elapsed";retry?:{ability:string;condition:string;dc:number;bonuses:Record<string,number>};action:string;program:string;remaining_cycles:number;awaiting_source:boolean};
  sense?: {action:string;program:string;feet:number;remaining_cycles:number;awaiting_source:boolean};
  speed?: {action:string;kind:"reduce_speed";feet:number;include_special:true;expires:"source_next_start"}
    | {action:string;kind:"increase_speed";feet:number;include_special:true;expires:"elapsed";remaining_cycles:number;awaiting_source:boolean};
  stages?: {phase:"first"|"repeat"|"final";initial:string;final:string;ends_on_damage:boolean};
  end_queued_for?: string;
  round_queued?: boolean;
  notes: string;
  rounds_left: number | null;
  instructions: EffectInstruction[];
}

export interface EffectPrompt {
  id: string;
  effect_id: string;
  actor_id: string;
  instruction_index: number | null;
  damage: number | null;
  dc: number | null;
  amount: string;
  instruction: string;
}

export interface EffectReceipt {
  id: string;
  effect_name: string;
  actor_name: string;
  instruction: string;
  result: 'applied' | 'skipped' | 'success' | 'failure' | 'ended';
  value: number | null;
}

export type Boundary = {
  id: string;
  kind: 'turn.start' | 'turn.end' | 'round.end' | 'effect.applied' | 'effect.ended';
  actor: string | null;
  number: number | null;
};
export type Lifetime = {
  effect: string; name: string; source: string; targets: string[];
  applied: number; began: number; ended: number | null; stop_after?: number;
};
export type DecisionRecord = {
  id: string; effect: string; step: number; at: number; actor: string;
  result: 'pending' | 'success' | 'failure' | 'applied' | 'skipped' | 'assumed' | 'cancelled';
};
export type MechanicalHistory = {
  version: 1; stream: string; ticks: Boundary[]; intervals: Lifetime[]; decisions: DecisionRecord[];
};

function validHistory(state: EncounterEffects, history: MechanicalHistory) {
  const {ticks, intervals, decisions} = history;
  if (new Set(ticks.map(t=>t.id)).size !== ticks.length ||
      ticks.some(t=>(t.kind==='round.end') !== (t.actor===null))) return false;
  if (new Set(intervals.map(i=>i.effect)).size !== intervals.length) return false;
  if (new Set(intervals.map(i=>i.applied)).size !== intervals.length) return false;
  const live=new Map(state.active.map(a=>[a.id,a]));
  const spans = new Map(intervals.map(i=>[i.effect,i]));
  for (const i of intervals) {
    if (i.began>i.applied || ticks[i.applied]?.kind!=='effect.applied' ||
        ticks[i.applied].actor!==i.source || new Set(i.targets).size!==i.targets.length) return false;
    const active=state.active.find(a=>a.id===i.effect);
    if (i.stop_after!==undefined && (i.ended===null || i.stop_after<i.began || i.stop_after>=i.applied)) return false;
    if (i.ended===null) {
      if (!active || active.source_id!==i.source || JSON.stringify(active.target_ids)!==JSON.stringify(i.targets)) return false;
    } else if (active || i.ended<i.began || ticks[i.ended]?.kind!=='effect.ended' || ticks[i.ended].actor!==i.source) return false;
  }
  const prompts=new Map(state.pending.map(p=>[p.id,p]));
  const keys=new Set<string>();
  const ids=new Set<string>();
  for (const d of decisions) {
    const key=JSON.stringify([d.effect,d.step,d.at,d.actor]);
    if (keys.has(key) || ids.has(d.id) || !ticks[d.at]) return false;
    const span=spans.get(d.effect);
    if (!span || !span.targets.includes(d.actor) || d.at<span.began) return false;
    const effect=live.get(d.effect);
    if (effect && d.step>=effect.instructions.length) return false;
    if (span.stop_after!==undefined && d.at>span.stop_after) return false;
    if (span.ended!==null && d.at>=span.ended && d.result!=='cancelled') return false;
    keys.add(key);
    ids.add(d.id);
    const p=prompts.get(d.id);
    if ((d.result==='pending') !== !!p ||
        (p && (p.effect_id!==d.effect || p.instruction_index!==d.step || p.actor_id!==d.actor))) return false;
  }
  return state.pending.every(p=>p.instruction_index===null || !spans.has(p.effect_id) || ids.has(p.id));
}

export interface EncounterEffects {
  retcon?: string;
  anchors?: {actor:string;stream:string;id:string}[];
  history?: MechanicalHistory;
  active: OngoingEffect[];
  pending: EffectPrompt[];
  recent: EffectReceipt[];
  review_summons: string[];
  cursor: number;
  processed: number;
}

/** Index from the newest recorded start, never from initiative order.
 * The opening turn may only have a recorded end. */
export function recordedTurns(state: EncounterEffects) {
  const turns: Boundary[] = [];
  for (const tick of state.history?.ticks ?? []) {
    if (tick.kind === 'turn.start' || (!turns.length && tick.kind === 'turn.end')) turns.push(tick);
  }
  return turns;
}

export function priorTurn(draft: {effects?: EncounterEffects|null; active_turn_entity_id?: string|null; round?: number}) {
  const state = draft.effects;
  if (!state || state.cursor >= state.processed) return;
  const tick = recordedTurns(state).at(-1 - (state.processed - state.cursor));
  if (tick?.actor && tick.actor === draft.active_turn_entity_id && tick.number === draft.round) return tick;
}

/** Check relationships only after checking the generated JSON shape. */
// Influence waits on GM-observed elapsed hours. Advancing initiative alone
// is not evidence that the wait passed. End it in Effects when time has passed.
function validStandard(t:NonNullable<OngoingEffect["standard"]>) {
  const expected=t.kind==="against"?"next_end":["light","extra_movement","nonprovoking"].includes(t.kind)?"turn_end":
    ["assist_roll","assist_attack","held","evasion","outgoing"].includes(t.kind)?"next_start":
    t.kind==="retry"?"elapsed":"removed";
  if(t.origin_action!==undefined&&(t.kind!=="prone"||typeof t.origin_action!=="string"||!t.origin_action.trim()))return false;
  if(t.until!==expected||(t.kind==="held"?!(t.trigger&&t.choice):!!(t.trigger||t.choice))||
      !!t.spell!==(t.choice==="cast")||!!t.intent!==(t.kind==="retry"))return false;
  if(["evasion","extra_movement","grappled","retry","hidden"].includes(t.kind))return typeof t.value==="number";
  return t.kind==="assist_roll"||t.kind==="light"||t.kind==="against"?typeof t.value==="string":t.value===null;
}

export function validEffectState(draft: {schema?: string; effects?: EncounterEffects | null; entities: {id: string}[]}) {
  const state = draft.effects;
  if (state == null) return true;
  if (state.retcon && priorTurn(draft)?.id !== state.retcon) return false;
  const actors = new Set(draft.entities.map(actor => actor.id));
  if (actors.size !== draft.entities.length) return false;
  try {
    validateEffectLinks(state.active, actors);
    if (state.history && !validHistory(state,state.history)) return false;
  } catch { return false; }
  if (state.cursor > state.processed || new Set(state.review_summons).size !== state.review_summons.length
      || state.review_summons.some(id => !actors.has(id))) return false;
  for (const effect of state.active) {
    if(effect.condition&&(effect.speed||effect.concentration||effect.stages||effect.owner_id||effect.instructions.length||
      effect.summon_ids.length||effect.rounds_left!==null||!effect.target_ids.length))return false;
    if(effect.terrain&&(effect.speed||effect.condition||effect.prevention||effect.concentration||
      effect.stages||effect.owner_id||effect.instructions.length||effect.summon_ids.length||
      effect.rounds_left!==null||effect.target_ids.length))return false;
    if(effect.delayed){
      const later=effect.delayed, step=effect.instructions[0];
      const prompts=state.pending.filter(row=>row.effect_id===effect.id);
      if(effect.id!=='later:'+later.id||effect.source_id!==later.source||effect.target_ids.length!==1||
        effect.target_ids[0]!==later.target||effect.owner_id||effect.summon_ids.length||effect.concentration||
        effect.stages||effect.condition||effect.next_attack||effect.speed||effect.prevention||effect.terrain||
        effect.rounds_left!==null||effect.round_queued||prompts.length>1||(prompts.length&&!later.turn_started)||
        (effect.end_queued_for&&(!later.turn_started||effect.end_queued_for!==later.target))||
        effect.instructions.length!==1||step.action!=='reminder'||step.timing!=='end'||step.whose!=='target'||
        step.ends_on_success||step.dc!==null)return false;
    }
    const roll=effect.next_attack;
    if(roll&&(effect.terrain||effect.speed||effect.prevention||effect.condition||effect.end_queued_for||effect.round_queued||
      (roll.role==='defender')!==(roll.mode==='advantage')||
      (roll.role==='defender')!==(roll.until==='end_of_casters_next_turn')))return false;
    const ban=effect.prevention;
    if(ban&&(effect.condition||effect.speed||
      (ban.operation==='regain_hp')!==(ban.expires==='source_next_end')||
      (ban.source_turn_started&&ban.expires!=='source_next_end')))return false;
    if(effect.sense&&(effect.speed||effect.prevention||effect.condition||effect.next_attack||effect.terrain||
      effect.delayed||effect.target_ids.length!==1))return false;
    if(effect.standard&&(!validStandard(effect.standard)||draft.schema!=="dmb_combat_encounter_draft_v1"||effect.target_ids.length!==1||
      effect.concentration!==!!effect.standard.spell||effect.activation||effect.roll_grant||effect.stages||
      effect.delayed||effect.sense||effect.next_attack||effect.speed||effect.instructions.length||
      effect.summon_ids.length||effect.rounds_left!==null||effect.owner_id||effect.condition||
      effect.prevention||effect.terrain||effect.end_queued_for||effect.round_queued))return false;
    if(effect.activation&&(draft.schema!=="dmb_combat_encounter_draft_v1"||
      effect.target_ids.length!==1||effect.target_ids[0]!==effect.source_id||effect.concentration||
      effect.instructions.length||effect.summon_ids.length||effect.rounds_left!==null||effect.owner_id||
      effect.roll_grant||effect.delayed||effect.stages||effect.sense||effect.next_attack||effect.speed||
      effect.condition||effect.prevention||effect.terrain||effect.end_queued_for||effect.round_queued||
      (effect.activation.kind==="armor")!==(effect.activation.value!==null)))return false;
    if(effect.roll_grant&&(draft.schema!=="dmb_combat_encounter_draft_v1"||
      effect.concentration!==(effect.roll_grant.armor!=="elapsed")||
      (effect.roll_grant.armor?(!!effect.roll_grant.retry||effect.target_ids.length!==1):effect.roll_grant.remaining_cycles>10)||
      !effect.target_ids.length||effect.target_ids.length>11||
      effect.stages||effect.owner_id||effect.summon_ids.length||effect.round_queued||
      (effect.roll_grant.retry?effect.instructions.length!==1||effect.instructions[0].ends_on_success!=="recipient"||
        effect.instructions[0].action!=="save"||effect.instructions[0].whose!=="target"||effect.instructions[0].timing!=="end":
        !!effect.instructions.length||!!effect.end_queued_for)||effect.rounds_left!==null))return false;
    const elapsed=!!effect.sense||effect.speed?.expires==='elapsed';
    if(elapsed&&(draft.schema!=='dmb_combat_encounter_draft_v1'||effect.end_queued_for||effect.round_queued||!effect.target_ids.length))return false;
    if((effect.sense||effect.speed||ban||roll)&&(effect.concentration||effect.stages||effect.owner_id||effect.instructions.length||
      effect.summon_ids.length||effect.rounds_left!==null||(!elapsed&&effect.target_ids.length!==1)))return false;
    if(effect.stages&&(!effect.owner_id||effect.target_ids.length!==1||effect.instructions.length!==1||
      effect.instructions[0].action!=="save"||!state.active.some(owner=>owner.id===effect.owner_id&&owner.concentration)))return false;
    if (effect.instructions.length && !effect.target_ids.length) return false;
    if (effect.instructions.some(step => (step.timing === 'round') !== (step.whose === 'round')
        || (step.ends_on_success && step.action !== 'save'))) return false;
  }
  const ids = [...state.recent, ...state.pending].map(item => item.id);
  if (ids.length !== new Set(ids).size) return false;
  return state.pending.every(row => {
    const parent = state.active.find(effect => effect.id === row.effect_id);
    if (!parent) return false;
    if (row.instruction_index === null) {
      return parent.concentration && row.actor_id === parent.source_id && row.damage !== null;
    }
    return row.instruction_index < parent.instructions.length
      && parent.target_ids.includes(row.actor_id) && row.damage === null;
  });
}


// Preserve independent lifetimes. Only the strongest instance of the same change applies.
export function strongestSpeed(active:OngoingEffect[],id:string) {
  const strongest=new Map<string,OngoingEffect>();
  for(const effect of active){
    const change=effect.speed;
    if(change&&effect.target_ids.includes(id)&&change.feet>=(strongest.get(change.action)?.speed?.feet??0))
      strongest.set(change.action,effect);
  }
  return strongest;
}

export function rowEffects(active:OngoingEffect[],id:string) {
  const strongest=strongestSpeed(active,id);
  return active.filter(a=>a.prevention||a.next_attack||a.delayed||a.standard?.origin_action ? a.target_ids.includes(id) : a.speed ?
    strongest.get(a.speed.action)===a || (a.speed.expires==='elapsed'&&a.source_id===id) :
    (!a.stages&&a.source_id===id)||a.target_ids.includes(id)||(!a.target_ids.length&&a.summon_ids.includes(id)));
}

export function remainingRounds(count:number) {
  return count + (count === 1 ? ' round remaining' : ' rounds remaining');
}
