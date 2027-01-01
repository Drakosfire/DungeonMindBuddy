import {EncounterInventory} from '../../players/Inventory';
import {EncounterTime,type Position} from '../../combat/EncounterTime';
import {placeEncounter} from '../../combat/combatApi';
import {usePublishLineup} from "../../agentInteraction/savedLineup";
import {useCombatLight} from '../../combat/CombatLight';
import {ArmorProvider,ArmorValue} from '../../combat/DerivedArmor';
import {useCombatOpening,useCombatNoteRefresh} from '../../combat/useCombatNoteRefresh';
import {castSummary,damageBreakdown,slotSpendSummary} from '../../combat/castSummary';
import {SavedAreaConsequence} from '../../combat/AreaConsequence';
import {castOffers,castDecision} from '../../combat/combatApi';
import {finishSummons} from '../../combat/summon';
import {SavedEffectHistory} from '../../combat/SavedEffectHistory';
import {guardLinks,lostActivation,useEffectControls} from '../../combat/useEffectControls';
import {priorTurn} from '../../combat/ongoingEffects';
import {traverseRecorded} from '../../combat/combatTurn';
import {damageCheck} from '../../combat/effectResolution';
import {CombatDuplicateMenu,duplicateCombatant,type MenuPosition} from '../../combat/CombatDuplicate';
import {CombatReference} from "../../players/CombatReference";
import { createPortal } from "react-dom";
import {useCombatAutosave} from '../../combat/useCombatAutosave';
import {isCombatantInAction, rollEnemyInitiative, rollsEnemyInitiative, stepCombatTurn} from "../../combat/combatTurn";
import {CombatSamplePreview} from "../../combat/CombatSamplePreview";
import {combatEncounterHref} from "../../combat/combatEncounterLocation";
import type {SavedConversationVariantTarget} from '../../statblocks/savedStatblockLocation';
import {useTourNavigationGuard} from '../../guidedTour/Navigation';
import {useTourEncounter,type TourEncounterScope} from '../../guidedTour/EncounterScope';
import type {TourDispatchScope} from '../../guidedTour/GuidedTour';
import {useTourRun} from '../../guidedTour/RunScope';
import {useGuidedTour} from '../../guidedTour/GuidedTour';
import {CombatTourObservation,type AcknowledgedCombatSave} from '../../guidedTour/CombatObservations';
import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from "react";

import {
  createWorldCombatEncounter,
  createManualCombatEncounter,
  listWorldCombatEncounterPicker,
  combatEncounterPickerRecord,
  type CombatEncounterPickerRecord,
  saveWorldCombatEncounter,
} from "../../combat/combatApi";
import {ManualCombatEditor} from "../../combat/ManualCombatEditor";
import {ManualCombatProfileForm} from "../../combat/ManualCombatProfileForm";
import {isManualCombatRecord,type AnyCombatRecord,type ManualCombatRecord} from "../../combat/ManualCombatTypes";
import type { CombatEncounterDraft, CombatEncounterRecord, CombatEntity } from "../../combat/combatTypes";
import { CombatMechanicsAdoption } from '../../combat/CombatMechanicsAdoption';
import {CompanionDialog,type CompanionControls} from '../../combat/CompanionDialog';
import {groupCompanions,moveNeighbor,removeParticipant,linkSummons} from '../../combat/companions';
import {useRuleSource} from '../../combat/ruleRoster';
import {CombatPickerPanel} from '../../combat/CombatPicker';
import {handoff} from '../../players/CombatPlayers';
import {CombatRosterWorkspace, type CombatProjectionControl} from '../../combat/CombatRosterWorkspace';
import "../../combat/combatRoster.css";
import {CombatRecoverySession, combatDraftEqual, combatSelectionKey, type CombatRecovery} from "../../combat/combatRecovery";
import { useSelectedWorld } from "../../selectedWorld/SelectedWorldContext";

const DND5E_RULESET_ID = "dnd5e.manual-tracking";

function asInput(value: unknown): string {
  if (value === null || value === undefined) return "";
  return String(value);
}

function numericValue(value: number | string | null): number | null {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (typeof value !== "string" || value.trim() === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function manualStatValue(value: string): number | string | null {
  if (value.trim() === "") return null;
  const numeric = Number(value);
  return Number.isSafeInteger(numeric) ? numeric : value;
}

function activeActor(draft: CombatEncounterDraft | null): CombatEntity | null {
  if (!draft) return null;
  return draft.entities.find(
    (entity) => entity.id === draft.active_turn_entity_id && isCombatantInAction(entity),
  ) ?? null;
}

function nextActor(draft: CombatEncounterDraft | null): CombatEntity | null {
  if (!draft) return null;
  const recorded = traverseRecorded(draft,'next');
  if (recorded) return draft.entities.find(e=>e.id===recorded.active_turn_entity_id) ?? null;
  const living = draft.entities.filter(isCombatantInAction);
  if (living.length === 0) return null;
  const activeIndex = living.findIndex((entity) => entity.id === draft.active_turn_entity_id);
  return living[(activeIndex + 1 + living.length) % living.length] ?? living[0] ?? null;
}

function RosterRow({
  worldId,
  entity,
  active,
  disabled,
  companions,onChange,effectButton,concentrationButton,editCondition,
  onSetActive,
  onRemove,
  onDuplicate,
  projection,
  onMove,
  canMoveEarlier,
  canMoveLater,
}: {
  entity: CombatEntity;
  worldId: string | null;
  active: boolean;
  disabled: boolean;
  companions:CompanionControls;
  effectButton?:React.ReactNode;
  editCondition?:(id:string,value:string,anchor:HTMLElement)=>void;
  concentrationButton?:React.ReactNode;
  onChange: (entity: CombatEntity, damage?:number) => boolean;
  onSetActive: () => void;
  onRemove: () => void;
  onDuplicate: (unlinked:boolean) => string|void;
  projection: CombatProjectionControl;
  onMove: (direction: 'earlier' | 'later') => void;
  canMoveEarlier: boolean;
  canMoveLater: boolean;
}) {
  const [managing,manage]=useState(false);
  const owner=companions.roster.find(row=>row.id===entity.companion?.controller_id);
  const following=companions.roster.filter(row=>row.companion?.controller_id===entity.id&&row.companion.initiative==='after'&&isCombatantInAction(row));
  const action=owner?'Manage companion':'Add companion';
  const [menu,setMenu]=useState<MenuPosition|null>(null);
  const [damage, setDamage] = useState("1");
  const [heal, setHeal] = useState("1");
  const [error, setError] = useState<string | null>(null);
  const [nameInput, setNameInput] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const editor = useRef<HTMLDialogElement>(null);
  const editTrigger = useRef<HTMLButtonElement>(null);

  function numberOrNull(value: string): number | null {
    if (value.trim() === "") return null;
    const parsed = Number(value);
    return Number.isFinite(parsed) ? Math.trunc(parsed) : null;
  }

  function update(patch: Partial<CombatEntity>) {
    setError(null);
    return onChange({ ...entity, ...patch });
  }

  function applyDelta(action: "damage" | "heal", amount: number) {
    const hp = numericValue(entity.hp);
    const maximum = numericValue(entity.max_hp);
    const maxHp = maximum !== null && Number.isSafeInteger(maximum) ? maximum : null;
    if (hp === null) {
      setError("Enter numeric HP before applying damage or healing.");
      return;
    }
    if (action === "damage") {
      const absorbed = Math.min(entity.temp_hp, amount);
      const remaining = amount - absorbed;
      const result=Math.max(Math.min(0,hp),hp-remaining);
      if (!Number.isSafeInteger(hp)||!Number.isSafeInteger(result)||Math.abs(result)>999999) {
        setError("Damage requires whole HP within the supported range.");
        return;
      }
      setError(null);
      onChange({...entity,temp_hp:entity.temp_hp-absorbed,hp:result},amount);
      return;
    }
    update({ hp: maxHp === null ? hp + amount : Math.max(hp, Math.min(maxHp, hp + amount)) });
  }

  const damageAmount = Number.parseInt(damage, 10);
  const healAmount = Number.parseInt(heal, 10);

  const hp = numericValue(entity.hp);
  const maximum = numericValue(entity.max_hp);
  const meterValue = hp !== null && maximum !== null && Number.isSafeInteger(maximum) && maximum > 0 && hp >= 0
    ? Math.min(hp, maximum) : null;
  return (
    <tr data-companion={entity.companion?.initiative} hidden={projection.hidden||companions.hidden} role="row" onContextMenu={event=>{
      const trigger=event.target as HTMLElement;
      if(disabled||trigger.closest('dialog')||event.shiftKey)return;
      event.preventDefault();
      const rect=trigger.getBoundingClientRect();
      setMenu({x:event.clientX||rect.left,y:event.clientY||rect.bottom,trigger});
    }} onKeyDown={event=>{
      const trigger=event.target as HTMLElement;
      if(disabled||trigger.closest('dialog')||!(event.key==='ContextMenu'||(event.shiftKey&&event.key==='F10')))return;
      event.preventDefault();
      const rect=trigger.getBoundingClientRect();
      setMenu({x:rect.left,y:rect.bottom,trigger});
    }} className={active ? "combat-roster-active-row" : entity.defeated ? "combat-roster-defeated-row" : undefined}>
      <td role="cell" className="combat-order">
        <button type="button" aria-label={`Move ${entity.name} earlier`} disabled={disabled || !canMoveEarlier} onClick={() => onMove("earlier")}>↑</button>
        <button type="button" aria-label={`Move ${entity.name} later`} disabled={disabled || !canMoveLater} onClick={() => onMove("later")}>↓</button>
      </td>
      <td role="cell" className="combat-roster-init" data-column="Init">
        {entity.companion?.initiative==='after'?<span title={'After '+owner?.name} aria-label={'Acts after '+owner?.name}>↳</span>:<input aria-label={`Initiative for ${entity.name}`} type="number" disabled={disabled} placeholder="—" value={asInput(entity.init)}
          onChange={event => update({init: numberOrNull(event.target.value)})}/>}
      </td>
      <th role="rowheader" scope="row" className="combat-roster-participant">
        <div className="combat-inline-actor">
        {!!following.length&&isCombatantInAction(entity)&&<button type="button" className="companion-toggle"
          disabled={companions.activeGroup} title={companions.activeGroup?'A companion is taking its turn':undefined} aria-label={'Companions of '+entity.name} aria-expanded={!companions.collapsed}
          onClick={companions.toggle}>{companions.collapsed?'▸':'▾'} {following.length}</button>}
        {owner&&<button className="companion-owner" type="button" aria-label={'Manage companion '+entity.name+' of '+owner.name}
          disabled={disabled} title={'Controlled by '+owner.name} onClick={()=>manage(true)}>
          {entity.companion?.initiative==='after'&&isCombatantInAction(owner)&&isCombatantInAction(entity)?'└':owner.name}
        </button>}
        <input aria-label={`Name for ${entity.name}`} maxLength={160} value={nameInput ?? entity.name} disabled={disabled}
          onBlur={() => setNameInput(null)}
          onChange={event => {
            const text = event.target.value;
            const name = text.trim();
            setNameInput(!name || name === entity.name || update({name}) ? text : null);
          }}/>
        <select disabled={disabled} aria-label={`Team for ${entity.name}`} value={entity.team}
              onChange={event => update({team: event.target.value as CombatEntity["team"]})}>
              <option value="pc">PC</option><option value="ally">Ally</option>
              <option value="enemy">Enemy</option><option value="neutral">Neutral</option>
            </select>
        {entity.waiting_to_enter && <span className="combat-roster-out">Waiting</span>}
        </div>
      </th>
      <td role="cell" className="combat-roster-defense" data-column="AC">
        <ArmorValue entity={entity}><input aria-label={`AC for ${entity.name}`} value={asInput(entity.ac)} disabled={disabled} placeholder="—" maxLength={64}
          onChange={event => update({ac: manualStatValue(event.target.value)})}/></ArmorValue>
      </td>
      <td role="cell" className="combat-roster-health" data-column="HP">
        <div className="combat-inline-hp">
          <input aria-label={`HP for ${entity.name}`} value={asInput(entity.hp)} maxLength={64} disabled={disabled} placeholder="—"
            onChange={event => update({hp: manualStatValue(event.target.value)})}/>
          <button ref={editTrigger} type="button" className="combat-hp-divider"
            aria-label={`Turn and HP for ${entity.name}`} aria-haspopup="dialog" disabled={disabled}
            title="Turn, damage and healing" onClick={() => { setEditing(true); editor.current?.showModal(); }}>/</button>
          <input aria-label={`Maximum HP for ${entity.name}`} value={asInput(entity.max_hp)} disabled={disabled} placeholder="Max" maxLength={64}
            onChange={event => update({max_hp: manualStatValue(event.target.value)})}/>
        </div>
        <label className="combat-inline-hp">Temp
          <input aria-label={`Temp HP for ${entity.name}`} type="number" min={0} value={entity.temp_hp} disabled={disabled}
            onChange={event => update({temp_hp: Math.max(0, numberOrNull(event.target.value) ?? 0)})}/>
        </label>
        {meterValue !== null && maximum !== null && <meter className="combat-roster-hp-meter" min={0} max={maximum} value={meterValue} aria-label={`Recorded HP for ${entity.name}`}/>}
      </td>
      <td role="cell" className="combat-roster-condition-list" data-column="Conditions">
        <div className="combat-condition-pills">
          {entity.conditions.map(value => <span key={value} className="combat-roster-condition">
            {editCondition?<button type="button" className="combat-effect-name" title={value}
              aria-haspopup="dialog" disabled={disabled} onClick={e=>editCondition(entity.id,value,e.currentTarget)}>{value}</button>
              :<span title={value}>{value}</span>}
            <button type="button" disabled={disabled} aria-label={`Remove ${value} from ${entity.name}`}
              onClick={() => update({conditions: entity.conditions.filter(item => item !== value)})}>×</button>
          </span>)}
          {effectButton}
        </div>
      </td>
      <td role="cell" className="combat-roster-note-preview" data-column="Notes">
        <textarea rows={1} maxLength={4096} disabled={disabled} placeholder="Notes" aria-label={`Notes for ${entity.name}`}
          value={entity.notes} onChange={event => update({notes: event.target.value})}/>
      </td>
      <td role="cell" className="combat-roster-row-actions">
        <button type="button" className="combat-icon" aria-label={entity.defeated ? `Restore ${entity.name}` : `Defeated: ${entity.name}`} aria-pressed={entity.defeated}
          title={entity.defeated ? "Return to action" : "Mark defeated"} disabled={disabled}
          onClick={() => update({defeated: !entity.defeated})}>{entity.defeated ? 'Restore' : '☠︎'}</button>
        {concentrationButton}
        <button type="button" className="combat-icon" aria-label={owner?'Dismiss '+entity.name:`Remove ${entity.name} from encounter draft`}
          title={owner?'Dismiss companion':'Remove from encounter'} disabled={disabled} onClick={onRemove}>×</button>
        {entity.deleted_mechanics && <span title="Statblock deleted" role="img" aria-label="Statblock deleted">⚠</span>}
        {projection.available && <button type="button" className="combat-icon combat-sheet" title="Open sheet" aria-label={entity.rule_actor ? `Open creature sheet for ${entity.name}` : entity.companion_card ? `Open companion sheet for ${entity.name}` : entity.player_sheet ? `Open player sheet for ${entity.name}` : entity.mechanics_snapshot ? `Keep statblock open for ${entity.name}` : `Open corpus sheet for ${entity.name}`}
          aria-pressed={projection.selected} aria-controls={projection.selected ? projection.regionId : undefined}
          onClick={event => projection.open(event.currentTarget)}>
          <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round">
            <path d="M5 2h9l5 5v15H5zM14 2v6h5M8 12h8M8 16h6"/>
          </svg>
        </button>}
        {menu&&!disabled&&<CombatDuplicateMenu actor={entity} position={menu} close={()=>setMenu(null)} duplicate={onDuplicate} companion={()=>manage(true)}/>}
        {managing&&!disabled&&worldId&&<CompanionDialog actor={entity} worldId={worldId} controls={companions} close={()=>manage(false)}/>}
        <dialog ref={editor} className="combat-mechanics-dialog combat-roster-actor-editor" aria-label={`Edit ${entity.name}`}
          onClose={() => {
            setEditing(false);
            requestAnimationFrame(() => editTrigger.current?.focus({preventScroll: true}));
          }}
          onKeyDown={event => { if (event.key === "Escape") event.stopPropagation(); }}>
          <header>
            <strong>{entity.name}</strong>
            <button type="button" onClick={() => editor.current?.close()}>Done</button>
          </header>
          <button type="button" disabled={disabled} onClick={()=>{editor.current?.close();manage(true);}}>{action}</button>
          {entity.player_sheet && <p className="module-muted">Player sheet v{entity.player_sheet.revision} · Initiative bonus {entity.player_sheet.initiative_bonus??"—"}</p>}
          {editing && worldId && entity.player_sheet && <CombatReference world={worldId} pin={entity.player_sheet}/>}
          {(entity.world_identity || entity.statblock_title || entity.statblock_artifact_id) &&
            <p className="module-muted">{entity.world_identity ? `World: ${entity.world_identity.label} · Manual stats` : entity.statblock_title ?? entity.statblock_artifact_id}</p>}
          <fieldset disabled={disabled} className="combat-roster-edit-fields">
            <legend>Tracked values</legend>
            <div className="combat-roster-edit-deltas">
              <input aria-label={`Damage for ${entity.name}`} type="number" min="0" value={damage} onChange={event => setDamage(event.target.value)}/>
              <button type="button" disabled={!Number.isFinite(damageAmount) || damageAmount <= 0} onClick={() => applyDelta("damage", damageAmount)}>Damage</button>
              <input aria-label={`Healing for ${entity.name}`} type="number" min="0" value={heal} onChange={event => setHeal(event.target.value)}/>
              <button type="button" disabled={!Number.isFinite(healAmount) || healAmount <= 0} onClick={() => applyDelta("heal", healAmount)}>Heal</button>
            </div>
            <div className="combat-roster-edit-options">
              <button type="button" aria-label={`Set ${entity.name} as current actor`} onClick={onSetActive} disabled={!isCombatantInAction(entity)}>Set current</button>
              <button type="button" onClick={() => {
                editor.current?.close();
                if (entity.waiting_to_enter) {
                  const { waiting_to_enter, ...joining } = entity;
                  onChange(joining);
                } else {
                  update({ waiting_to_enter: true });
                }
              }}>{entity.waiting_to_enter ? "Enter encounter" : "Wait to enter"}</button>
            </div>
          </fieldset>
          {error && <p className="module-error" role="alert">{error}</p>}
        </dialog>
      </td>
    </tr>
  );
}

function cloneDraft(draft: CombatEncounterDraft): CombatEncounterDraft {
  return JSON.parse(JSON.stringify(draft)) as CombatEncounterDraft;
}

export interface PreparedCombatOwnerReading {record:AnyCombatRecord|null;blocked:boolean;error:string|null;acknowledged:{dispatchScope:TourDispatchScope|null;scope:TourEncounterScope;before:CombatEncounterRecord;saved:CombatEncounterRecord}|null}
export type CombatHostScope = {worldId:string;encounterId:string;label:string;initialRecord?:AnyCombatRecord;onPreparedState?:(reading:PreparedCombatOwnerReading|null)=>void;runScope?:import("../../combat/runEncountersApi").RunEncounterScope};
export function CombatRosterModule({scope,variant,encounterListHref,toolbar,resumeLast=false}:{resumeLast?:boolean;toolbar?:HTMLDivElement|null;scope?:CombatHostScope;variant?:SavedConversationVariantTarget;encounterListHref?:string} = {}) {
  const [manualActions, setManualActions] = useState<HTMLDivElement | null>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const turnRailRef = useRef<HTMLElement>(null);
  const tourRun=useTourRun(),tour=useGuidedTour(),tourEncounter=useTourEncounter();
  const [preparedAcknowledged,setPreparedAcknowledged]=useState<PreparedCombatOwnerReading["acknowledged"]>(null);
  const [tourAcknowledged,setTourAcknowledged]=useState<AcknowledgedCombatSave|null>(null);
  const selectedWorld = useSelectedWorld();
  const worldId = selectedWorld.kind === "managed" && (!scope || scope.worldId === selectedWorld.worldId) ? selectedWorld.worldId : null;
  const worldRequestGeneration = useRef(0);
  const recoverySession = useRef(new CombatRecoverySession());
  const draftRef = useRef<CombatEncounterDraft | null>(null);
  const recordRef = useRef<CombatEncounterRecord | null>(null);
  const pendingSave = useRef<CombatRecovery['pending']>(null);
  const [availableRecovery, setAvailableRecovery] = useState<CombatRecovery | null>(null);
  const [recoveryMessage, setRecoveryMessage] = useState<string | null>(null);
  const [encounters, setEncounters] = useState<CombatEncounterPickerRecord[]>([]);
  const [loadedWorldId, setLoadedWorldId] = useState<string | null>(null);
  const [selectedEncounterId, setSelectedEncounterId] = useState("");
  const [record, setRecord] = useState<CombatEncounterRecord | null>(null);
  const [manualRecord,setManualRecord]=useState<ManualCombatRecord|null>(null);
  const [manualBlocked,setManualBlocked]=useState(false);
  const [draft, setDraft] = useState<CombatEncounterDraft | null>(null);
  const [defeatUndo, setDefeatUndo] = useState<{before: CombatEncounterDraft; after: CombatEncounterDraft; id: string; name: string; trigger: Element | null} | null>(null);
  const [sampleWorld, setSampleWorld] = useState<string | null>(null);
  const sampleTarget = useRef<CombatEncounterRecord | null>(null);
  const [setupSystem, setSetupSystem] = useState<"dnd5e" | "custom">("dnd5e");
  const [chosenTime,setChosenTime]=useState<{world:string;value:Position|null}>();
  useEffect(()=>setChosenTime(undefined),[worldId]);
  const chosen=chosenTime && chosenTime.world===worldId?chosenTime.value:undefined;
  const [newTitle, setNewTitle] = useState("New encounter");
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [adoptionBlocked,setAdoptionBlocked]=useState(false);
  const operationsBlocked=busy!==null||adoptionBlocked||manualBlocked;
  const replacingDraft = busy==="resource" || adoptionBlocked || busy === "create" || busy === "open" || busy === "reload" || availableRecovery !== null;
  const [error, setError] = useState<string | null>(null);

  useLayoutEffect(() => {
    worldRequestGeneration.current += 1;
    return () => {
      worldRequestGeneration.current += 1;
      recoverySession.current.close();
    };
  }, [worldId, scope?.encounterId, resumeLast]);

  useEffect(() => {
    let alive = true;
    const generation = worldRequestGeneration.current;
    setManualRecord(null);setManualBlocked(false);
    setSampleWorld(null);
    sampleTarget.current = null;
    setRecord(null); recordRef.current = null;
    setDraft(null); draftRef.current = null; pendingSave.current = null;
    setAvailableRecovery(null); setRecoveryMessage(null);
    setEncounters([]);
    setLoadedWorldId(null);
    setSelectedEncounterId("");
    setBusy(null);
    setError(null);
    if (!worldId) {
      setLoading(false);
      return () => { alive = false; };
    }
    setLoading(true);
    if (scope) {
      const opening=scope.initialRecord ? Promise.resolve(scope.initialRecord) : openCombatSnapshot(worldId, scope.encounterId,...(scope.runScope?[scope.runScope] as const:[] as const));
      void opening.then(async opened => {
        if (!alive || generation !== worldRequestGeneration.current) return;
        await adoptRecord(opened,worldId,scope.encounterId,generation);
        if (alive && generation === worldRequestGeneration.current) setLoadedWorldId(worldId);
      }).catch(caught => {if(alive && generation===worldRequestGeneration.current)setError(String(caught));})
        .finally(()=>{if(alive && generation===worldRequestGeneration.current)setLoading(false);});
      return ()=>{alive=false;};
    }
    void listWorldCombatEncounterPicker(worldId)
      .then(async (items) => {
        if (alive && generation === worldRequestGeneration.current) {
          setEncounters(items);
          setLoadedWorldId(worldId);
          const selected = localStorage.getItem(combatSelectionKey(worldId));
          if (!selected || !items.some(item => item.world_id === worldId && item.encounter_id === selected)) return;
          setSelectedEncounterId(selected);
          if (!resumeLast) return;
          setBusy("open");
          try {
            const opened = await openCombatSnapshot(worldId, selected);
            if (alive && generation === worldRequestGeneration.current) {
              await adoptRecord(opened, worldId, selected, generation);
            }
          } finally {
            if (alive && generation === worldRequestGeneration.current) setBusy(null);
          }
        }
      })
      .catch((caught) => {
        if (alive && generation === worldRequestGeneration.current) {
          setError(caught instanceof Error ? caught.message : String(caught));
          setLoadedWorldId(worldId);
        }
      })
      .finally(() => {
        if (alive && generation === worldRequestGeneration.current) setLoading(false);
      });
    return () => { alive = false; };
  }, [worldId, scope?.encounterId, resumeLast]);

  const visibleRecord = record?.world_id === worldId ? record : null;
  const visibleDraft = visibleRecord ? draft : null;
  useEffect(()=>fold(new Set()),[worldId,visibleRecord?.encounter_id,scope?.runScope?.runId,scope?.runScope?.sceneId]);
  const livingOrder = visibleDraft?.entities.filter(isCombatantInAction).map(entity => entity.id) ?? [];
  useLayoutEffect(() => {
    const rail = turnRailRef.current, panel = panelRef.current;
    if (toolbar || !rail || !panel) return;
    const measure = () => panel.style.setProperty('--combat-turn-rail-height', `${rail.getBoundingClientRect().height}px`);
    measure();
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(measure);
    observer?.observe(rail);
    return () => {observer?.disconnect(); panel.style.removeProperty('--combat-turn-rail-height');};
  }, [visibleRecord?.encounter_id, worldId, toolbar]);
  const visibleEncounters = encounters.filter((item) => item.world_id === worldId);
  const worldListLoading = worldId !== null && (loading || loadedWorldId !== worldId);
  const dirty = Boolean(visibleRecord && visibleDraft && !combatDraftEqual(visibleRecord.draft, visibleDraft));
  const active = useMemo(() => activeActor(visibleDraft), [visibleDraft]);
  const reveal=active?.companion?.initiative==='after'?active.companion.controller_id:null;
  useEffect(()=>{
    if(reveal)fold(ids=>{
      if(!ids.has(reveal))return ids;
      const next=new Set(ids);next.delete(reveal);return next;
    });
  },[reveal,active?.id]);
  const next = useMemo(() => nextActor(visibleDraft), [visibleDraft]);
  const earlier = visibleDraft?.effects;
  const replaying = !!earlier && earlier.cursor < earlier.processed;
  const selected = visibleDraft && priorTurn(visibleDraft);
  const canBack = visibleDraft && !!traverseRecorded(visibleDraft,'previous');
  const lockTitle = !selected ? 'No recorded turn here. Use Next turn to continue.'
    : earlier?.retcon ? 'Lock this turn' : 'Unlock this turn to make changes';

  function toggleRetcon() {
    updateDraft(current=>{
      const tick=priorTurn(current);
      if (!tick || !current.effects) return current;
      const state={...current.effects};
      if (state.retcon) delete state.retcon;
      else state.retcon=tick.id;
      return {...current,effects:state};
    });
  }

  function updateDraft(update: (current: CombatEncounterDraft) => CombatEncounterDraft): boolean {
    const current = draftRef.current, base = recordRef.current;
    if (!current || !base || resourceLock.current===worldRequestGeneration.current) return false;
    try {
      if (adoptionBlocked) throw new Error('Resolve the pending mechanics adoption before editing.');
      if (availableRecovery) throw new Error('Recover or discard the retained Combat draft before editing.');
      if (pendingSave.current && busy !== 'save') throw new Error('The previous Save outcome is unknown. Retry the same Save or explicitly reload; local edits are retained.');
      let nextDraft = groupCompanions(finishSummons(update(current)));
      if (nextDraft.effects?.retcon && !priorTurn(nextDraft)) {
        const state = {...nextDraft.effects};
        delete state.retcon;
        nextDraft = {...nextDraft,effects:state};
      }
      guardLinks(nextDraft);
      recoverySession.current.write(base, nextDraft, pendingSave.current);
      effects.track(current,nextDraft);
      draftRef.current = nextDraft; setDraft(nextDraft); setError(null); return true;
    } catch (caught) {setError(String(caught)); return false;}
  }

  async function adoptRecord(opened: AnyCombatRecord, requestedWorld: string, requestedId: string | null, generation: number) {
    if (opened.world_id !== requestedWorld || (requestedId && opened.encounter_id !== requestedId)) throw new Error('Combat response belongs to a different encounter.');
    setRecord(null); recordRef.current = null; setDraft(null); draftRef.current = null;
    if(isManualCombatRecord(opened)) {
      recoverySession.current.close();setAvailableRecovery(null);setRecoveryMessage(null);
      setManualRecord(opened);setManualBlocked(true);return;
    }
    setManualRecord(null);setManualBlocked(false);
    const recovery = await recoverySession.current.open(opened, () => generation === worldRequestGeneration.current,!scope);
    if (generation !== worldRequestGeneration.current) return;
    recordRef.current = opened; draftRef.current = cloneDraft(opened.draft); pendingSave.current = null;
    setRecord(opened); setDraft(draftRef.current); setAvailableRecovery(recovery.recovery);
    setRecoveryMessage(recovery.committedMatch ? (recovery.recovery ? 'The submitted Save is committed. Later local edits remain available to recover.' : 'Committed encounter matches the retained Save. No request was reposted.') : null);
  }

  function recoverDraft() {
    if (!availableRecovery) return;
    recordRef.current = availableRecovery.base; draftRef.current = cloneDraft(availableRecovery.draft);
    pendingSave.current = availableRecovery.pending;
    setRecord(availableRecovery.base); setDraft(draftRef.current); setAvailableRecovery(null);
    setRecoveryMessage('Recovered local edits are unsaved. Save uses their original base revision.');
  }

  function discardRecovery() {
    try {recoverySession.current.clear(); setAvailableRecovery(null); setRecoveryMessage(null);}
    catch (caught) {setError(String(caught));}
  }

  function revertDraft() {
    if (!visibleRecord) return;
    try {
      recoverySession.current.clear(); pendingSave.current = null;
      draftRef.current = cloneDraft(visibleRecord.draft); setDraft(draftRef.current);
    } catch (caught) {setError(String(caught));}
  }

  function updateEntity(entityId: string, replacement: CombatEntity, damage?:number) {
    const before = draftRef.current;
    const actor = before?.entities.find(item => item.id === entityId);
    const defeated = actor && !actor.defeated && replacement.defeated;
    if (before && defeated && before.active_turn_entity_id===entityId) {
      const entities=before.entities.map(item=>item.id===entityId?replacement:item);
      // Step with the original round anchor, but wait for decisions before committing defeat.
      const next=entities.some(isCombatantInAction)?stepCombatTurn(before,'next'):
        {...before,active_turn_entity_id:null};
      const applied=effects.advance({...next,entities});
      if(applied && draftRef.current) {
        setDefeatUndo({before, after:draftRef.current, id:entityId, name:replacement.name, trigger:document.activeElement});
      }
      return applied;
    }
    const applied = updateDraft(current => {
      const entities = current.entities.map(entity => entity.id === entityId ? replacement : entity);
      if (current.active_turn_entity_id !== entityId || isCombatantInAction(replacement)) {
        const updated={...current,entities};
        return damage?damageCheck(updated,entityId,damage):updated;
      }
      if (!entities.some(isCombatantInAction)) return {...current,entities,active_turn_entity_id:null};
      return {...stepCombatTurn(current,'next'),round:current.round,entities};
    });
    if (applied && before && defeated && draftRef.current) {
      setDefeatUndo({before, after:draftRef.current, id:entityId, name:replacement.name, trigger:document.activeElement});
    }
    return applied;
  }

  async function createEncounter(sample?: CombatEncounterDraft) {
    if (!worldId) return;
    const requestedWorldId = worldId;
    const generation = worldRequestGeneration.current;
    setBusy("create");
    setError(null);
    try {
      const retainedTarget = sample ? sampleTarget.current : null;
      const created = retainedTarget ?? await createWorldCombatEncounter(requestedWorldId, {
        ...(!sample&&chosen?{position:chosen}:{}),
        title: sample?.title ?? (newTitle.trim() || "New encounter"),
        ruleset_id: DND5E_RULESET_ID,
      });
      if (generation !== worldRequestGeneration.current) return;
      if(!sample)setChosenTime(undefined);
      if (sample) sampleTarget.current = created;
      setEncounters((current) => [combatEncounterPickerRecord(created), ...current.filter((item) => item.encounter_id !== created.encounter_id)]);
      setSelectedEncounterId(created.encounter_id);
      if (!retainedTarget || recordRef.current?.encounter_id !== created.encounter_id) {
        await adoptRecord(created, requestedWorldId, null, generation);
      }
      if (sample && generation === worldRequestGeneration.current && recordRef.current?.encounter_id === created.encounter_id) {
        if (updateDraft(() => sample)) closeSample();
      }
    } catch (caught) {
      if (generation === worldRequestGeneration.current) setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      if (generation === worldRequestGeneration.current) setBusy(null);
    }
  }

  function closeSample() {
    sampleTarget.current = null;
    setSampleWorld(null);
  }

  async function openEncounter(requestedEncounterId = selectedEncounterId) {
    if (!worldId || !requestedEncounterId || dirty || operationsBlocked || availableRecovery || pendingSave.current) return;
    const requestedWorldId = worldId;
    const generation = worldRequestGeneration.current;
    setBusy("open");
    setError(null);
    try {
      const opened = await openCombatSnapshot(requestedWorldId, requestedEncounterId,...(scope?.runScope?[scope.runScope] as const:[] as const));
      if (generation !== worldRequestGeneration.current) return;
      await adoptRecord(opened, requestedWorldId, requestedEncounterId, generation);
    } catch (caught) {
      if (generation === worldRequestGeneration.current) setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      if (generation === worldRequestGeneration.current) setBusy(null);
    }
  }

  const validDraft = useMemo(() => {
    const validName = (name: string) => name.length > 0 && name === name.trim() && [...name].length <= 160;
    const validStat = (value: number | string | null) => value === null ||
      (typeof value === 'string' ? [...value].length <= 64 : Number.isInteger(value) && Math.abs(value) <= 999999);
    return visibleDraft && visibleDraft.round <= 9999 && validName(visibleDraft.title) && visibleDraft.entities.every(entity =>
      (entity.init === null || Number.isInteger(entity.init) && Math.abs(entity.init) <= 999)
      && Number.isInteger(entity.temp_hp) && entity.temp_hp >= 0 && entity.temp_hp <= 999999
      && [entity.ac, entity.hp, entity.max_hp].every(validStat)
      && validName(entity.name) && [...entity.notes].length <= 4096 && entity.conditions.length <= 32
      && new Set(entity.conditions).size === entity.conditions.length
      && entity.conditions.every(condition => condition.trim() && [...condition].length <= 80));
  }, [visibleDraft]);

  // Costs are shared across encounters. Never publish a speculative slot
  // count to the local draft or replay a spend through ordinary autosave.
  const resourceLock=useRef<number|null>(null);
  const casting:import('../../combat/AttackCast').Casting|undefined=
    !worldId||!visibleRecord||!visibleDraft||scope?.runScope||scope?.onPreparedState?undefined:{
      key:JSON.stringify([worldId,visibleRecord.encounter_id,visibleRecord.revision]),
      standard:visibleRecord.placement?actor=>import("../../combat/combatApi").then(api=>api.standardMenu(worldId,visibleRecord.encounter_id,visibleRecord.revision,actor)):undefined,
      directions:visibleRecord.placement?(actor,recipient)=>import("../../combat/combatApi").then(api=>api.directions(worldId,visibleRecord.encounter_id,visibleRecord.revision,actor,recipient)):undefined,
      allowances:actor=>import("../../combat/combatApi").then(api=>api.turnAllowances(worldId,visibleRecord.encounter_id,visibleRecord.revision,actor)),
      offers:(actor,version)=>castOffers(worldId,visibleRecord.encounter_id,visibleRecord.revision,actor,version),
      inspect:body=>castDecision(worldId,visibleRecord.encounter_id,visibleRecord.revision,{...body,commit:false}),
      async send(body){
        const generation=worldRequestGeneration.current;
        if(dirty||operationsBlocked||pendingSave.current||availableRecovery||resourceLock.current===generation||
          draftRef.current!==visibleDraft||recordRef.current!==visibleRecord)
          throw Error('Wait for the encounter to save, then retry.');
        resourceLock.current=generation;
        setBusy('resource');
        try{
          const answer=await castDecision(worldId,visibleRecord.encounter_id,visibleRecord.revision,
            'undo' in body||'equipment' in body?body:{...body,commit:true});
          if(generation!==worldRequestGeneration.current||recordRef.current!==visibleRecord||draftRef.current!==visibleDraft)
            throw Error('Encounter changed. Reopen to check the result.');
          if(answer.status==='saved'){
            const saved=answer.record;
            recordRef.current=saved;draftRef.current=saved.draft;
            setRecord(saved);setDraft(saved.draft);setError(null);
            setEncounters(rows=>[combatEncounterPickerRecord(saved),...rows.filter(r=>r.encounter_id!==saved.encounter_id)]);

          }
          return answer;
        }finally{
          if(resourceLock.current===generation)resourceLock.current=null;
          if(generation===worldRequestGeneration.current)setBusy(null);
        }
      }
    };
  async function spend(before:CombatEncounterDraft,after:CombatEncounterDraft,cast:boolean){
    if(!worldId||!visibleRecord||scope?.runScope||scope?.onPreparedState||dirty||
      operationsBlocked||pendingSave.current||availableRecovery||resourceLock.current===worldRequestGeneration.current||
      draftRef.current!==before||recordRef.current!==visibleRecord)
      throw Error('Wait for the encounter to save, then try again.');
    const generation=worldRequestGeneration.current;
    const {encounter_id,revision}=visibleRecord;
    resourceLock.current=generation;
    setBusy('resource');
    try{
      const saved=await saveWorldCombatEncounter(worldId,encounter_id,revision,after);
      if(generation!==worldRequestGeneration.current)throw Error("World changed.");
      if(saved.world_id!==worldId||saved.encounter_id!==encounter_id||saved.revision!==revision+1||
        !confirmedResourceDraft(saved.draft,after,before,revision)||draftRef.current!==before)
        throw Error('Reload the encounter to confirm the save.');
      recordRef.current=saved;draftRef.current=saved.draft;
      setRecord(saved);setDraft(saved.draft);setError(null);
      setEncounters(rows=>[combatEncounterPickerRecord(saved),...rows.filter(r=>r.encounter_id!==encounter_id)]);
      if(cast)effects.resolveCast();
    }catch(e){
      const message=(e instanceof Error?e.message:'Could not confirm the save.')+' Reopen the encounter before retrying.';
      if(generation===worldRequestGeneration.current)setError(message);
      throw Error(message);
    }finally{
      if(resourceLock.current===generation)resourceLock.current=null;
      if(generation===worldRequestGeneration.current)setBusy(null);
    }
  }

  async function saveEncounter() {
    if (!pendingSave.current && !validDraft) return;
    if (!worldId || !visibleRecord || !visibleDraft || (!dirty && !pendingSave.current)) return;
    const requestedWorldId = worldId;
    const submittedRecord = visibleRecord;
    const submittedDraft = cloneDraft(pendingSave.current?.draft ?? visibleDraft);
    const generation = worldRequestGeneration.current,tourAtDispatch=tour?.tracking?tourRun:null,tourDispatch=tour?.captureScope()??null,tourEncounterAtDispatch=tour?.tracking?tourEncounter:null;
    setBusy("save");
    setError(null);
    try {
      const submitted = {expected_revision: submittedRecord.revision, draft: submittedDraft};
      recoverySession.current.write(submittedRecord, draftRef.current ?? submittedDraft, submitted);
      pendingSave.current = submitted;
      const saved = await saveWorldCombatEncounter(requestedWorldId, submittedRecord.encounter_id, submittedRecord.revision, submittedDraft,...(scope?.runScope?[scope.runScope] as const:[] as const));
      if (generation !== worldRequestGeneration.current) return;
      if (saved.world_id !== requestedWorldId || saved.encounter_id !== submittedRecord.encounter_id
          || saved.revision !== submittedRecord.revision + 1 || !combatDraftEqual(saved.draft, submittedDraft)) {
        throw new Error('Save acknowledgement did not match the submitted encounter; recovery is retained.');
      }
      // The acknowledgement verifies the submitted content above. Keep the live
      // editor object, including edits made during the request.
      const nextDraft = draftRef.current ?? submittedDraft;
      if (combatDraftEqual(nextDraft, saved.draft)) recoverySession.current.clear();
      else recoverySession.current.write(saved, nextDraft);
      pendingSave.current = null; recordRef.current = saved; draftRef.current = nextDraft;
      setRecord(saved); setDraft(nextDraft); setRecoveryMessage(null);
      if(tourEncounterAtDispatch&&!scope?.runScope)setPreparedAcknowledged({dispatchScope:tourDispatch,scope:tourEncounterAtDispatch,before:submittedRecord,saved});
      if(tourAtDispatch&&scope?.runScope)setTourAcknowledged({dispatchScope:tourDispatch,scope:tourAtDispatch,sceneId:scope.runScope.sceneId,before:submittedRecord,saved});
      setEncounters((current) => [combatEncounterPickerRecord(saved), ...current.filter((item) => item.encounter_id !== saved.encounter_id)]);
    } catch (caught) {
      if (generation === worldRequestGeneration.current) setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      if (generation === worldRequestGeneration.current) setBusy(null);
    }
  }

  // Entering a pinned actor turn gates every sheet action. Keep the debounce
  // for roster edits and unpinned actors. Fetch the new player turn promptly.
  const turnChanged = !!visibleRecord && !!visibleDraft && (
    visibleRecord.draft.active_turn_entity_id !== visibleDraft.active_turn_entity_id ||
    visibleRecord.draft.round !== visibleDraft.round ||
    visibleRecord.draft.effects?.retcon !== visibleDraft.effects?.retcon ||
    (visibleRecord.draft.effects?.cursor ?? 0) !== (visibleDraft.effects?.cursor ?? 0)
  );
  // A rapid reversal can match the saved turn while a different turn is
  // already in flight. That revision will be superseded even on a reversal.
  const submittedTurn = pendingSave.current?.draft;
  const turnPending = turnChanged || (!!submittedTurn && !!visibleRecord && (
    submittedTurn.active_turn_entity_id !== visibleRecord.draft.active_turn_entity_id ||
    submittedTurn.round !== visibleRecord.draft.round ||
    submittedTurn.effects?.retcon !== visibleRecord.draft.effects?.retcon ||
    submittedTurn.effects?.cursor !== visibleRecord.draft.effects?.cursor
  ));
  useCombatAutosave(visibleDraft, dirty && !!validDraft && !operationsBlocked
    && !availableRecovery && !pendingSave.current && !error && !worldListLoading, saveEncounter,
    turnChanged && !!(active?.player_sheet||active?.rule_actor));

  const {openCombatSnapshot,invalidated:openingChange}=useCombatOpening(worldId,visibleRecord??manualRecord);
  // Adventure can load the template before this editor subscribes. Recheck
  // only that opening snapshot through the clean-draft refresh guard.
  const preparedOpening = scope?.runScope ? undefined : scope?.initialRecord;
  const invalidated = preparedOpening && (preparedOpening === visibleRecord || preparedOpening === manualRecord)
    ? preparedOpening : openingChange;
  useCombatNoteRefresh(scope?.runScope ? null : visibleRecord,
    dirty || operationsBlocked || !!availableRecovery || !!pendingSave.current || !!error || worldListLoading,
    saved=>{
      if(isManualCombatRecord(saved) || pendingSave.current || resourceLock.current===worldRequestGeneration.current ||
         recordRef.current!==visibleRecord || draftRef.current!==visibleDraft)return;
      recordRef.current=saved;draftRef.current=cloneDraft(saved.draft);
      setRecord(saved);setDraft(draftRef.current);setDefeatUndo(null);
      setEncounters(items=>items.map(item=>item.encounter_id===saved.encounter_id?combatEncounterPickerRecord(saved):item));
    },setRecoveryMessage,invalidated);


  async function reloadEncounter() {
    if (!worldId || !visibleRecord) return;
    const requestedWorldId = worldId;
    const requestedEncounterId = visibleRecord.encounter_id;
    const generation = worldRequestGeneration.current;
    setBusy("reload");
    setError(null);
    try {
      const opened = await openCombatSnapshot(requestedWorldId, requestedEncounterId,...(scope?.runScope?[scope.runScope] as const:[] as const));
      if (generation !== worldRequestGeneration.current) return;
      // Explicit reload discards only this owned local recovery after a verified read.
      if (opened.world_id !== requestedWorldId || opened.encounter_id !== requestedEncounterId) throw new Error('Combat response belongs to a different encounter.');
      if (isManualCombatRecord(opened)) throw new Error('Encounter version changed; reopen it before editing.');
      recoverySession.current.clear(); pendingSave.current = null; setAvailableRecovery(null);
      recordRef.current = opened; draftRef.current = cloneDraft(opened.draft);
      setRecord(opened); setDraft(draftRef.current); setRecoveryMessage(null);
    } catch (caught) {
      if (generation === worldRequestGeneration.current) setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      if (generation === worldRequestGeneration.current) setBusy(null);
    }
  }

  function removeEntity(entityId: string) {
    updateDraft(current=>removeParticipant(finishSummons(current,entityId),entityId));
  }

  function moveEntity(entityId:string,direction:'earlier'|'later'){
    updateDraft(current=>{
      const actor=current.entities.find(row=>row.id===entityId);
      const neighbor=actor&&moveNeighbor(current.entities,actor,direction);
      if(!neighbor)return current;
      const entities = [...current.entities];
      const from = entities.findIndex(entity => entity.id === entityId);
      const to = entities.findIndex(entity => entity.id === neighbor.id);
      [entities[from], entities[to]] = [entities[to], entities[from]];
      return {...current, entities: entities.map((entity, order) => ({...entity, order: order + 1}))};
    });
  }

  function setActive(entityId: string) {
    if (replaying) {setError("Use Back or Next turn to select a recorded turn.");return;}
    updateDraft((current) => current.entities.some((entity) => entity.id === entityId && isCombatantInAction(entity))
      ? { ...current, active_turn_entity_id: entityId, round_start_entity_id: current.round_start_entity_id ?? entityId }
      : current);
  }

  function advance(direction: "next" | "previous") {
    if (direction==='next' && visibleDraft) {
      effects.advance(stepCombatTurn(visibleDraft,direction),resolved=>stepCombatTurn(resolved,"next"));
      return;
    }
    updateDraft(current => traverseRecorded(current,'previous') ?? current);
  }

  function sortInitiative(rollEnemies = false) {
    return updateDraft((current) => ({
      ...current,
      entities: (rollEnemies ? rollEnemyInitiative(current.entities) : [...current.entities])
        .sort((left, right) => {
          if(left.companion?.initiative==='after'||right.companion?.initiative==='after'){
            if(left.companion?.initiative===right.companion?.initiative)return left.order-right.order;
            return left.companion?.initiative==='after'?1:-1;
          }
          const leftInit = numericValue(left.init);
          const rightInit = numericValue(right.init);
          if (leftInit === null && rightInit !== null) return 1;
          if (rightInit === null && leftInit !== null) return -1;
          return (rightInit ?? 0) - (leftInit ?? 0) || left.order - right.order;
        })
        .map((entity, index) => ({ ...entity, order: index + 1 })),
    }));
  }

  const preparedBlocked=busy!==null||dirty||availableRecovery!==null||!!pendingSave.current||adoptionBlocked||manualBlocked;
  useTourNavigationGuard(worldId?{worldId,reason:()=>preparedBlocked?'Save or recover the encounter work before leaving these controls.':null}:null);
  const preparedListener=scope?.onPreparedState;
  const preparedRecord=visibleRecord??(manualRecord?.world_id===worldId?manualRecord:null);
  const showSample = Boolean(worldId && sampleWorld === worldId);
  usePublishLineup(worldId,showSample || preparedBlocked || error || scope?.runScope || preparedListener
    || (scope && preparedRecord?.encounter_id!==scope.encounterId) ? null : preparedRecord);
  useEffect(()=>{preparedListener?.({record:preparedRecord,blocked:preparedBlocked,error,acknowledged:preparedAcknowledged});},[preparedListener,preparedRecord,preparedBlocked,error,preparedAcknowledged]);
  useEffect(()=>()=>preparedListener?.(null),[preparedListener]);

  const worldMessage = scope && selectedWorld.kind === "managed" && scope.worldId !== selectedWorld.worldId
    ? "This encounter belongs to another World. Reopen its scene in that World."
    : selectedWorld.kind === "loading"
    ? "Verifying selected World…"
    : selectedWorld.kind === "error"
      ? selectedWorld.message
      : selectedWorld.kind === "legacy"
        ? "Choose a verified World before creating or opening a Combat encounter."
        : null;

  const showSetup = !scope && !worldListLoading && (showSample || (!visibleRecord && !manualRecord && !error));
  const newTime=worldId&&<div className="combat-new-time">
    <EncounterTime key={worldId} world={worldId} disabled={operationsBlocked} value={chosen}
      onChange={value=>setChosenTime({world:worldId,value})}/>
    <label><input type="checkbox" checked={chosen===null} disabled={operationsBlocked}
      onChange={e=>setChosenTime(e.target.checked?{world:worldId,value:null}:undefined)}/> Practice only</label>
  </div>;
  const dndSetup = <>
    <label>
      <span className="eyebrow">New encounter</span>
      <input aria-label="New encounter title" value={newTitle} disabled={operationsBlocked} onChange={(event) => setNewTitle(event.target.value)} />
    </label>
    {newTime}
    <button type="button" disabled={chosen===undefined || operationsBlocked || !newTitle.trim() || dirty} onClick={() => void createEncounter()}>
      Create
    </button>
  </>;
  const customSetup = <ManualCombatProfileForm moment={showSetup?newTime:undefined} needsTime={chosen===undefined} inline={showSetup} disabled={operationsBlocked||dirty||availableRecovery!==null} onCreate={async(title,profile)=>{
    if (!worldId) return;
    const generation=worldRequestGeneration.current;
    setBusy('create');
    try {
      const created=await createManualCombatEncounter(worldId,title,profile,chosen??undefined);
      if(generation!==worldRequestGeneration.current)return;
      setChosenTime(undefined);
      setEncounters(items=>[combatEncounterPickerRecord(created),...items]);setSelectedEncounterId(created.encounter_id);
      await adoptRecord(created,worldId,created.encounter_id,generation);
    } finally {if(generation===worldRequestGeneration.current)setBusy(null);}
  }}/>;

  const disclosureGroup = useId();
  const running = !showSample && visibleRecord !== null && visibleDraft !== null;
  const encounterLink = !scope && preparedRecord && !preparedBlocked && !showSample && <a href={combatEncounterHref({
    worldId: preparedRecord.world_id, encounterId: preparedRecord.encounter_id,
  })}>Encounter link</a>;
  const encounterSetup = running && (
    <>
        <header className="combat-encounter-heading">
          <label>
            <span className="eyebrow">Encounter title</span>
            <input aria-label="Encounter title" maxLength={160} value={visibleDraft.title} disabled={replacingDraft} onChange={(event) => updateDraft((current) => ({ ...current, title: event.target.value }))} />
          </label>
          <span className="module-muted">
            {visibleRecord.ruleset.config_id === DND5E_RULESET_ID
              ? "D&D 5e" : `${visibleRecord.ruleset.system_id} · ${visibleRecord.ruleset.edition_id}`}
            {" · config rev "}{visibleRecord.ruleset.revision}{" · pinned "}{visibleRecord.ruleset_digest.slice(0, 12)}
          </span>
        </header>

        {toolbar && encounterLink}
        <CombatMechanicsAdoption key={`adoption:${worldId}:${visibleRecord.encounter_id}`}
          scope={scope?.runScope} record={visibleRecord} disabled={busy!==null||dirty||availableRecovery!==null||!!pendingSave.current}
          onLockChange={setAdoptionBlocked} onReconciled={current=>{
            const base=recordRef.current,local=draftRef.current;
            if(!base||!local||current.world_id!==worldId||current.encounter_id!==base.encounter_id)
              throw new Error('Combat view changed; adoption recovery is retained.');
            if(!combatDraftEqual(base.draft,local)||pendingSave.current||availableRecovery)
              throw new Error('Resolve the local Combat draft before reconciling adoption.');
            recoverySession.current.clear();recordRef.current=current;draftRef.current=cloneDraft(current.draft);
            setRecord(current);setDraft(draftRef.current);setAvailableRecovery(null);setRecoveryMessage(null);
            setEncounters(items=>[combatEncounterPickerRecord(current),...items.filter(item=>item.encounter_id!==current.encounter_id)]);
          }}/>
    </>
  );
  const [folded,fold]=useState<Set<string>>(()=>new Set());
  const [anchor,setAnchor]=useState<HTMLElement|null>(null);
  const addTrigger=useRef<HTMLButtonElement>(null);
  useLayoutEffect(()=>{
    setAnchor(worldId && handoff(worldId) ? addTrigger.current : null);
  },[worldId,visibleRecord?.encounter_id]);
  function togglePicker(trigger:HTMLElement){
    setAnchor(current=>current===trigger?null:trigger);
  }
  function appendEntities(entities:CombatEntity[],summon?:{controller:string;effect:string}){
    const current=draftRef.current;
    if(!current||replacingDraft)return 'Encounter is unavailable.';
    if(current.entities.length+entities.length>100)return 'This encounter holds up to 100 combatants.';
    let proposed = {...current,
      entities:[...current.entities,...entities].map((entity,index)=>({...entity,order:index+1})),
    };
    if(summon){
      try{proposed=linkSummons(proposed,summon.controller,summon.effect,entities.map(row=>row.id));}
      catch(error){return String(error);}
    }
    if(new TextEncoder().encode(JSON.stringify(proposed)).byteLength>700*1024)
      return 'These copies exceed the encounter’s 700 KiB storage capacity. Reduce copies before adding; your draft is unchanged.';
    if(!updateDraft(()=>proposed))return 'Combat draft could not be retained. Your prior draft and assembly inputs are unchanged.';
  }
  const rules=useRuleSource(casting?visibleRecord:undefined);
  const assembly = running && worldId && anchor && <CombatPickerPanel key={JSON.stringify([worldId,visibleRecord.encounter_id,variant])}
      rules={rules} anchor={anchor} close={()=>setAnchor(null)} entities={visibleDraft.entities}
      worldId={worldId} variant={variant} disabled={replacingDraft} remainingSlots={100-visibleDraft.entities.length}
      onAdd={appendEntities}/>;

  const saveWarning = pendingSave.current
    ? busy === "save" ? null : "Save outcome unconfirmed · exact request retained"
    : dirty && !validDraft ? "Autosave paused. Check names, stat limits and duplicate conditions." : null;
  const saveStatus = pendingSave.current ? busy === "save" ? "Saving…" : "Unconfirmed"
    : dirty ? validDraft ? "Unsaved" : "Paused" : "Saved";
  const guideToolbar = running || Boolean(toolbar);
  const light=useCombatLight(casting||scope?.runScope?visibleRecord:null,dirty||replacingDraft||!!pendingSave.current,scope?.runScope);
  const effects=useEffectControls(visibleDraft,replacingDraft,(before,next)=>
    draftRef.current===before&&updateDraft(()=>next),
    visibleRecord&&<SavedEffectHistory key={JSON.stringify([visibleRecord.world_id,visibleRecord.encounter_id,visibleRecord.revision])} record={visibleRecord} scope={scope?.runScope}/>,
    !casting||!worldId||!visibleRecord||!visibleDraft?undefined:async body=>{
      const generation=worldRequestGeneration.current;
      if(dirty||operationsBlocked||pendingSave.current||availableRecovery||resourceLock.current===generation||
        draftRef.current!==visibleDraft||recordRef.current!==visibleRecord)
        throw Error('Wait for the encounter to save, then retry.');
      const answer=await castDecision(worldId,visibleRecord.encounter_id,visibleRecord.revision,body);
      if(generation!==worldRequestGeneration.current||recordRef.current!==visibleRecord||draftRef.current!==visibleDraft)
        throw Error('Encounter changed. Start the roll again.');
      return answer;
    });
  const controls = (
    <section ref={!toolbar && visibleRecord && visibleDraft ? turnRailRef : undefined}
      onKeyDown={toolbar ? event => {
        if (event.key !== "Escape" || event.defaultPrevented || adoptionBlocked) return;
        const panel = event.currentTarget.querySelector<HTMLDetailsElement>(":scope > details[open]");
        if (!panel || event.currentTarget.querySelector("dialog[open]")) return;
        event.preventDefault();
        event.stopPropagation();
        panel.open = false;
        panel.querySelector("summary")?.focus();
      } : undefined}
      className={`combat-roster-save-rail${toolbar ? " combat-command-row" : ""}${visibleRecord && visibleDraft ? " combat-roster-active-toolbar" : ""}`} aria-label="Encounter selection and save" data-guided-control={guideToolbar ? "combat" : undefined} data-guided-control-group={guideToolbar ? "true" : undefined} tabIndex={guideToolbar ? -1 : undefined}>
      {encounterListHref && <a href={encounterListHref}>All encounters</a>}
      {scope ? <span className="combat-toolbar-scope" title={preparedRecord?.draft.title ?? scope.label}>{running ? visibleDraft.title : preparedRecord?.draft.title ?? scope.label}</span> : <>
      <label>
        {!running && !toolbar && <span className="eyebrow">Encounter</span>}
        <select
          aria-label="Encounter"
          value={resumeLast ? (visibleRecord?.encounter_id ?? manualRecord?.encounter_id ?? "") : selectedEncounterId}
          onChange={(event) => {
            if (resumeLast) void openEncounter(event.target.value);
            else setSelectedEncounterId(event.target.value);
          }}
          disabled={showSample || availableRecovery !== null || (resumeLast
            ? operationsBlocked || dirty || !!pendingSave.current
            : operationsBlocked && busy !== "save")}
        >
          <option value="" disabled={resumeLast}>Choose an encounter…</option>
          {visibleEncounters.map((item) => (
            <option key={item.encounter_id} value={item.encounter_id} aria-label={`${item.draft.title} · rev ${item.revision}`}>
              {item.draft.title}{!toolbar && ` · rev ${item.revision}`}
            </option>
          ))}
        </select>
      </label>
      {resumeLast && busy === "open" && <span role="status">Opening…</span>}
      {!resumeLast && <button type="button" disabled={showSample || operationsBlocked || manualRecord?.encounter_id===selectedEncounterId || !visibleEncounters.some((item) => item.encounter_id === selectedEncounterId) || dirty} onClick={() => void openEncounter()}>
        Open
      </button>}
      {!toolbar && encounterLink}
      {!showSetup && !running && (!toolbar || !worldListLoading) && (toolbar ?
        <details name={disclosureGroup}>{manualRecord ? <summary aria-label="Encounter options" title="Encounter options">…</summary> : <summary>New encounter</summary>}
          <div className="combat-toolbar-panel">{encounterLink}{dndSetup}{customSetup}</div>
        </details> : dndSetup)}
      </>}
      {worldId&&preparedRecord&&!showSample&&(!scope||scope.runScope)&&<EncounterTime
        key={preparedRecord.encounter_id+':'+preparedRecord.revision} world={worldId}
        value={preparedRecord.placement} disabled={preparedBlocked}
        onChange={async position=>{
          if(preparedBlocked)throw new Error("Save the encounter first.");
          const generation=worldRequestGeneration.current;
          setBusy("reload");
          try{
            const next=await placeEncounter(preparedRecord,position,scope?.runScope);
            if(generation!==worldRequestGeneration.current)return;
            setEncounters(items=>items.map(i=>i.encounter_id===next.encounter_id?combatEncounterPickerRecord(next):i));
            await adoptRecord(next,worldId,preparedRecord.encounter_id,generation);
          }finally{if(generation===worldRequestGeneration.current)setBusy(null);}
        }}/>}
      {running && <>
        {!toolbar && <span className="combat-toolbar-system">
          {visibleRecord.ruleset.config_id === DND5E_RULESET_ID
            ? "D&D 5e" : `${visibleRecord.ruleset.system_id} · ${visibleRecord.ruleset.edition_id}`}
        </span>}
        <div className="combat-roster-turn-rail" role="group" aria-label="Combat turn controls">
          <span className="combat-toolbar-turn" title={[active?.name ?? "No active actor", next?.name].filter(Boolean).join(" → ")}>
            <span>Round</span> {visibleDraft.round} · <strong>{active?.name ?? "No active actor"}</strong>
            {next && <> <span aria-label="Next">→</span> {next.name}</>}
          </span>
          {replaying&&casting&&<button type="button" className="combat-retcon-lock"
            title={lockTitle} aria-label={lockTitle} aria-pressed={!!earlier?.retcon}
            disabled={replacingDraft||!selected||(!earlier?.retcon&&visibleRecord.draft.effects?.processed!==earlier?.processed)}
            onClick={toggleRetcon}>
            <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor"
              strokeWidth="2" strokeLinecap="round" aria-hidden="true">
              <rect x="4" y="10" width="16" height="12" rx="3"/>
              <path d={earlier?.retcon?'M7 10V7a5 5 0 0 1 9-3':'M7 10V7a5 5 0 0 1 10 0v3'}/>
              <path d="M12 15v2"/>
            </svg>
          </button>}
          {light.rail}{effects.rail}
          {casting&&visibleDraft.last_cast?.revision===visibleRecord.revision&&!visibleDraft.last_cast.undone&&!dirty&&
                    <button type="button" title={damageBreakdown(visibleDraft)} aria-description={damageBreakdown(visibleDraft)}
                      disabled={replacingDraft} onClick={()=>void casting.send({undo:visibleDraft.last_cast!.cast})
                      .catch(e=>setError(e.message))}>{visibleDraft.last_cast.ability?'Undo ability':visibleDraft.expenditures?.some(e=>e.event===visibleDraft.last_cast?.cast&&["order","replace"].includes(e.operation??""))?'Undo action':visibleDraft.last_cast.item_pc?'Undo item':visibleDraft.entities.some(a=>a.rule_actor&&a.rule_actor.release===visibleDraft.last_cast?.artifact)?'Undo attack':'Undo cast'} · {castSummary(visibleDraft)}{visibleDraft.last_cast.payment&&' · '+slotSpendSummary(visibleDraft.last_cast.payment.pool)}</button>}
          <button type="button" onClick={() => advance("previous")} disabled={replacingDraft || !canBack} title={canBack?"Previous recorded turn":earlier?.pending.length?"Resolve due checks before going back":"No previous recording from this position"}>Back</button>
          <button className="combat-toolbar-next" type="button" onClick={() => advance("next")} disabled={replacingDraft || livingOrder.length === 0} {...effects.cue}>Next turn</button>
        </div>
      </>}
      {toolbar && manualRecord && <div className="combat-manual-actions" ref={setManualActions} />}
      {!manualRecord && (!toolbar || running) && <>
        <button type="button" disabled={operationsBlocked || ((!dirty || !validDraft) && !pendingSave.current)} onClick={() => void saveEncounter()}>
          {toolbar && pendingSave.current && busy !== "save" ? "Retry Save" : "Save"}
        </button>
        {running ? (
          <details className="combat-toolbar-more" name={disclosureGroup} open={adoptionBlocked ? true : undefined}>
            <summary aria-label="Encounter options" title="Encounter options">…</summary>
            <div className="combat-toolbar-panel">
              <button type="button" disabled={replacingDraft || !visibleDraft.entities.some(rollsEnemyInitiative)}
                title="Replace active enemy rolls and sort. Uses d20 plus initiative bonus or Dexterity modifier, +0 without a sheet."
                onClick={event => {
                  const panel = event.currentTarget.closest("details");
                  if (sortInitiative(true) && panel) {
                    panel.open = false;
                    panel.querySelector("summary")?.focus();
                  }
                }}>Roll enemy initiative</button>
              <button type="button" onClick={() => sortInitiative()} disabled={replacingDraft || visibleDraft.entities.length < 2}>Sort initiative</button>
              <button type="button" disabled={busy !== null || (!dirty && !pendingSave.current)} onClick={revertDraft}>Revert</button>
              {encounterSetup}
              {!scope && <>{dndSetup}{customSetup}</>}
              <p className="module-muted">Durable encounter · {visibleRecord.encounter_id} · revision {visibleRecord.revision}</p>
            </div>
          </details>
        ) : <button type="button" disabled={busy !== null || (!dirty && !pendingSave.current)} onClick={revertDraft}>Revert</button>}
        {visibleRecord && <span className={saveWarning ? "module-muted" : "sr-only"} role="status" aria-live={saveWarning ? "polite" : "off"} title={saveWarning ?? undefined}>
          {toolbar ? saveStatus : saveWarning ?? (dirty ? "Unsaved changes" : "Saved · rev " + visibleRecord.revision)}
        </span>}
      </>}
    </section>
  );

  return (
    <EncounterInventory.Provider value={{saved:showSample?null:preparedRecord,run:scope?.runScope}}>
    <ArmorProvider world={casting?worldId:null} id={visibleRecord?.encounter_id??""} revision={visibleRecord?.revision??0} draft={showSample?null:visibleDraft} dirty={dirty}>
    <div ref={panelRef} className="module-panel combat-roster" data-module-id="combat_roster">
      {light.modal}
      <CombatTourObservation record={visibleRecord} runScope={scope?.runScope??null} acknowledged={tourAcknowledged} blocked={busy!==null||dirty||availableRecovery!==null||!!pendingSave.current||adoptionBlocked} error={error}/>
      <h2 className={guideToolbar ? "sr-only" : "module-title"} data-guided-control={guideToolbar ? undefined : "combat"} data-guided-control-group={guideToolbar ? undefined : "true"} tabIndex={guideToolbar ? undefined : -1}>Combat</h2>
      {worldMessage ? <p className="module-muted">{worldMessage}</p> : null}
      {error ? <p className="module-error" role="alert">Combat: {error}</p> : null}
      {worldId ? (
        <>
          {toolbar ? createPortal(controls, toolbar) : controls}
          {toolbar && saveWarning && <p role="status">{saveWarning}</p>}
          {!scope && (showSetup ? (
            <section className="combat-start-workspace" aria-label="Empty Combat workspace">
              {showSample ? <CombatSamplePreview
                disabled={operationsBlocked}
                onClose={closeSample}
                onKeep={createEncounter}
              /> : <div className="combat-start-roster">
                <div className="combat-start-columns" aria-hidden="true">
                  <span>Participant</span><span>Stats</span><span>Conditions</span><span>Notes</span>
                </div>
                <div className="combat-start-card">
                  <h3>Set the scene</h3>
                  <p>{visibleEncounters.length ? "Start an encounter or open one above." : "No encounters yet. Set up your first encounter."}</p>
                  <label>System
                    <select value={setupSystem} onChange={event => setSetupSystem(event.target.value === "custom" ? "custom" : "dnd5e")} disabled={operationsBlocked}>
                      <option value="dnd5e">D&amp;D 5e</option>
                      <option value="custom">Custom system</option>
                    </select>
                  </label>
                  {setupSystem === "custom" ? customSetup : <div className="combat-start-fields">
                    {dndSetup}
                    <button type="button" disabled={operationsBlocked} onClick={() => setSampleWorld(worldId)}>Load sample</button>
                  </div>}
                </div>
              </div>}
              <aside className="combat-start-source">
                <h3>Statblock</h3>
                <p>Open a participant’s sheet here or in a pop-up.</p>
              </aside>
            </section>
          ) : !toolbar && !running && customSetup)}
          {manualRecord?.world_id===worldId&&<ManualCombatEditor invalidated={invalidated} onOpenError={resumeLast ? message => {
            setManualRecord(null);
            setManualBlocked(false);
            setError(message);
          } : undefined} toolbar={manualActions} key={JSON.stringify([manualRecord.world_id,manualRecord.encounter_id,scope?.runScope])} record={manualRecord} externallyDisabled={busy==='open'||busy==='create'||busy==='reload'} scope={scope?.runScope} onBlocked={setManualBlocked} onSaved={saved=>{setManualRecord(saved);setEncounters(items=>items.map(item=>item.encounter_id===saved.encounter_id?combatEncounterPickerRecord(saved):item));}}/>}
          {casting&&visibleRecord&&visibleDraft&&visibleDraft.last_cast?.revision===visibleRecord.revision&&!visibleDraft.last_cast.undone&&!dirty&&
            <SavedAreaConsequence artifact={visibleDraft.last_cast.artifact} consequences={visibleDraft.last_cast.consequences} entities={visibleDraft.entities}/>}
          {availableRecovery && <section aria-label="Combat draft recovery">
            <p>Local Combat draft available from revision {availableRecovery.base.revision}. Current committed revision: {visibleRecord?.revision}. Recover explicitly; newer server state is never overwritten automatically.</p>
            <button type="button" disabled={busy !== null} onClick={recoverDraft}>Recover local Combat draft</button>
            <button type="button" disabled={busy !== null} onClick={discardRecovery}>Discard local Combat draft</button>
          </section>}
          {recoveryMessage && <p role="status">{recoveryMessage}</p>}
          {worldListLoading ? <p className="module-muted">Loading World encounters…</p> : null}
          {!showSetup && !worldListLoading && !visibleRecord && !manualRecord && !error ? (
            <p className="module-muted">Choose an encounter and open it, or create a new one.</p>
          ) : null}
          {!showSample && visibleRecord && visibleDraft ? (
            <>
                {assembly}
                <CombatRosterWorkspace rules={rules} turnPending={turnPending} casting={casting} playerWorld={worldId} spend={scope?.runScope||scope?.onPreparedState?undefined:spend}
                  commit={replacingDraft ? undefined : (before,after)=>{
                    if(draftRef.current!==before||!updateDraft(()=>after))return false;
                    fold(new Set());
                    return true;
                  }} key={JSON.stringify([worldId, visibleRecord.encounter_id, scope?.runScope?.runId, scope?.runScope?.sceneId])}
                  draft={visibleDraft}
                  visibilityKey={JSON.stringify(['combat-defeated', worldId, visibleRecord.encounter_id, scope?.runScope?.runId, scope?.runScope?.sceneId])}
                  undo={defeatUndo?.after === visibleDraft && !lostActivation(defeatUndo.before,visibleDraft) && <button key={defeatUndo.id} type="button" disabled={replacingDraft}
                    autoFocus={defeatUndo.trigger?.matches(':focus-visible')}
                    onClick={() => {
                      const trigger = defeatUndo.trigger;
                      if (updateDraft(current => current === defeatUndo.after ? defeatUndo.before : current)
                          && trigger instanceof HTMLButtonElement) requestAnimationFrame(() => trigger.focus());
                    }}>
                    Undo defeat of {defeatUndo.name}
                  </button>}
                  footer={<button ref={addTrigger} className="combat-add-row" type="button" disabled={replacingDraft}
                    aria-haspopup="dialog" aria-expanded={!!anchor} onClick={event=>togglePicker(event.currentTarget)}>＋ Add combatant</button>}
                  corpusScope={scope?.runScope ? undefined : {worldId, encounterId: visibleRecord.encounter_id}}
                  renderRow={(entity, projection) => (
                        <RosterRow
                          worldId={worldId}
                          key={entity.id}
                          entity={entity}
                          active={entity.id === visibleDraft.active_turn_entity_id}
                          companions={{
                            roster:visibleDraft.entities,effects:visibleDraft.effects?.active??[],
                            add:(rows,effect)=>appendEntities(rows,effect?{controller:entity.id,effect}:undefined),
                            replace:row=>updateEntity(row.id,row),
                            collapsed:folded.has(entity.id)&&reveal!==entity.id,
                            activeGroup:reveal===entity.id,
                            toggle:()=>fold(previous=>{
                              const result=new Set(previous);
                              if(result.has(entity.id))result.delete(entity.id);else result.add(entity.id);
                              return result;
                            }),
                            hidden:entity.companion?.initiative==='after'&&isCombatantInAction(entity)&&
                              livingOrder.includes(entity.companion.controller_id)&&folded.has(entity.companion.controller_id)
                              &&entity.companion.controller_id!==reveal,
                          }}
                          projection={projection}
                          onMove={direction => moveEntity(entity.id, direction)}
                          canMoveEarlier={!!moveNeighbor(visibleDraft.entities,entity,'earlier')}
                          canMoveLater={!!moveNeighbor(visibleDraft.entities,entity,'later')}
                          disabled={replacingDraft}
                          editCondition={effects.editCondition} effectButton={<>{effects.row(entity.id)}{light.row(entity.id)}</>} concentrationButton={effects.concentration(entity.id)}
                          onChange={(updated,damage) => updateEntity(entity.id, updated,damage)}
                          onSetActive={() => setActive(entity.id)}
                          onDuplicate={unlinked=>appendEntities([duplicateCombatant(entity,visibleDraft.entities,unlinked)])}
                          onRemove={() => removeEntity(entity.id)}
                        />
                      )}/>
              {error?.includes("changed since it was opened") ? (
                <button type="button" disabled={operationsBlocked} onClick={() => void reloadEncounter()}>Reload latest revision</button>
              ) : null}
            </>
          ) : null}
        </>
      ) : null}
    </div>
    </ArmorProvider>
    </EncounterInventory.Provider>
  );
}


// Only the resource transaction may append server-produced action receipts.
function confirmedResourceDraft(saved:CombatEncounterDraft,after:CombatEncounterDraft,before:CombatEncounterDraft,revision:number) {
  const previous=before.expenditures??[], actual=saved.expenditures??[];
  const appended=actual.slice(previous.length);
  const cast=after.pools?.find(p=>p.operation==='cast'&&!before.pools?.includes(p));
  const summon=after.entities.find(a=>a.companion_card&&!before.entities.some(b=>a.id===b.id));
  const actor=cast?.actor??summon?.companion?.controller_id;
  if(!actor)return combatDraftEqual(saved,after);
  const {expenditures,...body}=saved;
  const {expenditures:prior,...expected}=after;
  return combatDraftEqual(body,expected)&&combatDraftEqual(previous,actual.slice(0,previous.length))&&
    appended.every(r=>r.actor===actor&&(r.event.startsWith('legacy-')||r.event==='draft-'+revision))&&
    appended.some(r=>r.event==='draft-'+revision&&r.units===1&&r.pool==='action'&&!r.voided)&&
    (!cast||appended.some(r=>r.event==='draft-'+revision&&r.pool==='slot'&&r.units===1&&!r.voided));
}
