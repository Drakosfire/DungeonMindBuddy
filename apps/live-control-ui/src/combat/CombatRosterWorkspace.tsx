import {Fragment} from 'react';
import {PostureActions,posture} from './CreaturePosture';
import {CreatureSheet,useActiveCreature} from './CreatureSheet';
import {timeSheet} from "./sheetTiming";
import {isCombatantInAction} from "./combatTurn";
import {PreparedActor,usePreparedTurn} from "./preparedTurn";
import {useEncounterSources,useSource} from "./encounterSources";
import {ArmorValue} from "./DerivedArmor";
import {ImmediateActions} from "../players/Immediate";
import {TrackerTargets,TargetRow,type Targeting} from './TrackerTargets';
import {Lines} from './SummonAction';
import type {Commit} from './summon';
import {CombatPlayerSheet} from "../players/CombatPlayerSheet";
import {CombatSheetNavigation, type SheetPosition} from './CombatSheetNavigation';
import {useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode} from 'react';
import type {CombatEncounterDraft, CombatEntity} from './combatTypes';
import {CombatRosterTable} from './CombatRosterTable';
import {CombatSavedStatblock} from './CombatMechanicsInspection';
import {MarkdownDocumentReader} from '../markdownReader/MarkdownDocumentReader';

export type CombatProjectionControl = {
  hidden: boolean;
  available: boolean;
  selected: boolean;
  regionId: string;
  open: (trigger: HTMLButtonElement) => void;
};

/** The caller keys this workspace by the full World/encounter/run scope. */
export function CombatRosterWorkspace({rules,playerWorld, turnPending, casting, spend, commit, draft, renderRow, corpusScope, footer, visibilityKey, undo}: {
  rules?:import('./ruleRoster').RuleSource;
  playerWorld?: string;
  turnPending?: boolean;
  commit?: Commit;
  casting?:import('./AttackCast').Casting;
  spend?: import('./stagedSave').Spend;
  visibilityKey?: string;
  undo?: ReactNode;
  footer?: ReactNode;
  draft: CombatEncounterDraft;
  renderRow: (entity: CombatEntity, projection: CombatProjectionControl) => ReactNode;
  corpusScope?: {worldId: string; encounterId: string};
}) {
  const turn = JSON.stringify(draft.active_turn_entity_id ? [draft.active_turn_entity_id, draft.round] : null);
  const [selection, setSelection] = useState<{turn:string; id:string; trigger?:HTMLButtonElement} | null>(null);
  // Replace a manual inspection only on a new turn. Sync before mounting any
  // sheet readers so a stale actor never receives the incoming turn's draft.
  if (selection && selection.turn !== turn) {
    const id = draft.active_turn_entity_id;
    setSelection(id ? {turn, id} : null);
  }
  const [modal, setModal] = useState(false);
  const host=useRef<HTMLDivElement>(null);
  const [targeting,setTargeting]=useState<Targeting|null>(null);
  const aiming=!!targeting;
  const started=useRef<number|undefined>(undefined);
  const report=useRef<HTMLOutputElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const workspace = useRef<HTMLDivElement>(null);
  const panel = useRef<HTMLElement>(null);
  const regionId = useId();
  const [positions] = useState(() => new Map<string, SheetPosition>());
  // Resolve live draft ownership; never retain a second copy of source mechanics.
  const selected = draft.entities.find(entity => entity.id === selection?.id);
  const snapshot = selected?.mechanics_snapshot;
  const bank=useEncounterSources(draft,playerWorld,corpusScope,!!casting);
  const prepared=usePreparedTurn(bank,draft,playerWorld,casting,!!spend,turnPending);
  const needsRenderer=draft.entities.some(entity=>entity.mechanics_snapshot&&isCombatantInAction(entity));
  useEffect(()=>{if(needsRenderer)CombatSavedStatblock.preload();},[needsRenderer]);
  const actorId = selected?.id;
  const source=actorId?bank.sources.get(actorId):undefined;
  const {value:markdown,error:corpusError}=useSource(source?.corpus);
  const pin = playerWorld && selected?.player_sheet;
  const card=selected?.companion_card;
  const creatureTurn=useActiveCreature(draft,casting,turnPending);
  const summary = selected && !selection?.trigger && !card && !snapshot && !source?.corpus && !pin;
  const hasSource = Boolean(selected?.rule_actor || card || snapshot || source?.corpus || pin || summary);
  useLayoutEffect(() => {
    if(aiming){
      dialog.current?.close();
      workspace.current?.querySelector<HTMLElement>('.tracker-pick button:enabled')?.focus({preventScroll:true});
      host.current?.scrollIntoView?.({block:'nearest'});
      return;
    }
    if (hasSource && modal && dialog.current && !dialog.current.open) dialog.current.showModal();
    // Back and Next turn keep keyboard focus when the sheet follows them.
    if (hasSource && !modal && panel.current && selection?.trigger) {
      panel.current.focus({preventScroll: true});
      panel.current.scrollIntoView?.({block: 'nearest'});
    }
  }, [selection, modal, hasSource, aiming]);
  useLayoutEffect(()=>{
    const reader=modal?dialog.current:panel.current;
    if(reader&&report.current&&started.current!==undefined&&selection?.trigger){
      const start=started.current;
      started.current=undefined;
      return timeSheet(reader,start,report.current);
    }
  },[selection,modal]);
  useEffect(() => {
    if (selection && !hasSource) {
      setSelection(null);
      workspace.current?.focus({preventScroll: true});
    }
  }, [selection, hasSource]);

  function close() {
    const trigger = selection?.trigger;
    dialog.current?.close();
    setSelection(null);
    if (trigger?.isConnected && !trigger.closest('[hidden]') && !trigger.disabled) trigger.focus({preventScroll: true});
    else workspace.current?.focus({preventScroll: true});
  }

  const sizeLabel=modal ? 'Dock statblock' : 'Open as modal';
  const controls = <>
    <button type="button" className="combat-window-control" aria-label={sizeLabel} onClick={() => {
      dialog.current?.close();
      setModal(!modal);
    }}>
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" aria-hidden="true">
        <path d={modal?"M3 8h5V3M21 8h-5V3M8 21v-5H3M16 21v-5h5":"M8 3H3v5M16 3h5v5M3 16v5h5M21 16v5h-5"}/>
      </svg>
      <span>{modal?'Dock beside roster':'Open in a larger window'}</span>
    </button>
    <button className="combat-window-control" type="button" onClick={close} aria-label="Close projected statblock">
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" aria-hidden="true">
        <path d="M6 6l12 12M18 6 6 18"/>
      </svg>
      <span>Close</span>
    </button>
  </>;
  const readingKey = JSON.stringify([selected?.id, snapshot?.resource.definition_digest]);
  useLayoutEffect(() => {
    if (!snapshot) {
      const reader = modal ? dialog.current : panel.current;
      if (reader) reader.scrollTop = 0;
    }
  }, [actorId, !!snapshot, modal]);
  const sheet = hasSource && selected && <PreparedActor.Provider value={prepared.get(selected.id)}>
    {!pin && snapshot && <CombatSheetNavigation key={readingKey} actor={readingKey} positions={positions}>
      {controls}
    </CombatSheetNavigation>}
    {!pin && !selected.rule_actor && <header>
      <div><strong>{selected.name}</strong><p>{summary ? <>AC <ArmorValue entity={selected}/> · HP {selected.hp ?? '—'} · No sheet linked</> : <>{card ? card.kind+' · '+card.source : snapshot ? 'Exact saved statblock' : 'Original corpus sheet'} · tracker edits stay separate</>}</p></div>
      {!snapshot && controls}
    </header>}
    {!turnPending && !pin && markdown!==undefined && <ImmediateActions actor={selected} draft={draft} casting={casting}/>}
    {pin && playerWorld ? <CombatPlayerSheet turnPending={turnPending} commands={controls} casting={casting} spend={spend} paper={source?.paper} key={source?.identity} world={playerWorld} pin={pin} actor={selected} draft={draft} commit={commit} close={close}/>
      : selected.rule_actor ? <CreatureSheet key={JSON.stringify([actorId,casting?.key])}
        commands={controls} actor={selected} rules={rules} casting={casting} draft={draft} turn={creatureTurn} pending={turnPending}/>
      : card ? <Lines lines={card.lines}/>
      : snapshot ? <CombatSavedStatblock revision={snapshot.resource} chrome="campaign" />
      : summary ? null
      : corpusError ? <p role="alert">{corpusError}</p>
      : markdown !== undefined ? <div className="combat-corpus-paper"><MarkdownDocumentReader markdown={markdown}/></div>
      : <p role="status">Opening the original corpus sheet…</p>}
  </PreparedActor.Provider>;

  return <div ref={workspace} tabIndex={-1}
    onClickCapture={event=>{
      if(location.hash==="#sheet-timing")started.current=event.timeStamp;
    }} role="region" aria-label="Combat roster and statblock" className="combat-roster-workspace"
    onKeyDownCapture={event=>{if(targeting&&event.key==='Escape'){event.stopPropagation();targeting.cancel()}}}>
    {location.hash==="#sheet-timing"&&<output ref={report} className="combat-sheet-timing"/>}
    <div ref={host} hidden={!aiming}/>
    <div className={`combat-roster-workspace-layout${aiming ? ' is-targeting' : hasSource && !modal ? ' has-projection' : ''}`}>
      <TrackerTargets.Provider value={{host,sheet:dialog,set:setTargeting}}>{sheet && (modal
        ? <dialog ref={dialog} id={regionId} className="combat-mechanics-dialog"
            aria-label={`Projected statblock for ${selected?.name}`}
            onKeyDown={event => {if (event.key === "Escape") event.stopPropagation();}}
            onCancel={event => {event.preventDefault(); close();}}>
            {sheet}
          </dialog>
        : <aside ref={panel} tabIndex={-1} id={regionId} className="combat-statblock-projection"
            aria-label={`Projected statblock for ${selected?.name}`}>
            {sheet}
          </aside>)}</TrackerTargets.Provider>
      <CombatRosterTable visibilityKey={visibilityKey} undo={aiming?null:undo} footer={aiming?null:footer} draft={draft}
        renderRow={(entity, hidden) => {
          if(targeting)return <TargetRow key={entity.id} entity={entity} mode={targeting} hidden={hidden}/>;
          const rendered=renderRow(entity, {
            hidden,
            available: Boolean(entity.rule_actor || entity.companion_card || (playerWorld && entity.player_sheet) || entity.mechanics_snapshot || (corpusScope && hasCorpusSheet(entity))),
            selected: entity.id === selected?.id && hasSource, regionId,
            open: trigger => {
              setSelection({id: entity.id, trigger, turn});
            },
          });
          if(hidden||!casting||entity.rule_actor||entity.player_sheet||entity.defeated||entity.waiting_to_enter||
              entity.id!==draft.active_turn_entity_id||!entity.hp)return rendered;
          const rule=posture(draft,entity.id,rules?.value);
          return rule?<Fragment key={entity.id}>{rendered}
            <tr><td colSpan={8}><PostureActions actor={entity} draft={draft} rule={rule} casting={casting}
              key={casting.key} waiting={!!turnPending}/></td></tr>
          </Fragment>:rendered;
        }}/>
    </div>
  </div>;
}

function hasCorpusSheet(entity: CombatEntity): boolean {
  return entity.source === 'imported' &&
    Boolean(entity.statblock_artifact_id?.startsWith('artifact:worldbuilding:') && entity.corpus_fingerprint);
}
