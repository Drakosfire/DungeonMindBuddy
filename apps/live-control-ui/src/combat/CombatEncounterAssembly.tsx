import {stats, linkedSheet, savedSheet, savedChoices} from './combatPickerSources';
import type {SavedConversationVariantTarget} from '../statblocks/savedStatblockLocation';
import {creatureAssociation, worldCreatureChoiceKey} from '../api/worldMechanicsTypes';
import { useEffect, useRef, useState } from 'react';
import { listWorldMechanicsAssociations, listWorldCreatures } from '../api/liveApi';
import { previewConversationVariantMechanics } from './combatApi';
import { CombatMechanicsInspection } from './CombatMechanicsInspection';
import type { WorldMechanicsAssociation, WorldCreatureCatalog } from '../api/worldMechanicsTypes';
import type { AcceptedCombatMechanicsChoice, CombatMechanicsSnapshot, CombatEntity, CombatWorldIdentity } from './combatTypes';
import './combatAssembly.css';

/** A Surface-owned draft editor. Loading identity never invents or loads mechanics. */
export type AssemblyProps = {
  worldId: string; disabled: boolean; remainingSlots: number; variant?: SavedConversationVariantTarget;
  disclosureGroup?: string;
  onAdd: (entities: CombatEntity[]) => string | void;
};
export function CombatEncounterAssembly(props:AssemblyProps) {
  const targetKey = props.variant ? [props.variant.conversationId, props.variant.turnId, props.variant.reviewId] : [];
  return <Assembly key={JSON.stringify([props.worldId, ...targetKey])} {...props}/>;
}
function Assembly({worldId,disabled,remainingSlots,onAdd,variant,disclosureGroup}:AssemblyProps) {
  const [world, setWorld] = useState<WorldCreatureCatalog | null>(null);
  const [worldError, setWorldError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState<CombatWorldIdentity | null>(null);
  const [name, setName] = useState('');
  const [team, setTeam] = useState<CombatEntity['team']>('enemy');
  const [count, setCount] = useState('1');
  const [initiative, setInitiative] = useState('');
  const [acOverride, setAc] = useState<string>();
  const [hpOverride, setHp] = useState<string>();
  const [associations, setAssociations] = useState<WorldMechanicsAssociation[]>([]);
  const [snapshot, setSnapshot] = useState<CombatMechanicsSnapshot | null>(null);
  const {armor,maximum} = stats(snapshot);
  const ac = acOverride ?? String(armor ?? '');
  const hp = hpOverride ?? String(maximum ?? '');
  const [previewing, setPreviewing] = useState(false);
  const [acceptedChoices, setAcceptedChoices] = useState<AcceptedCombatMechanicsChoice[]>([]);
  const [acceptedLoaded, setAcceptedLoaded] = useState(false);
  const [includeWorld, setIncludeWorld] = useState(false);
  const [catalogLoading, setCatalogLoading] = useState(false);
  const [catalogError, setCatalogError] = useState(false);
  const catalogGeneration = useRef(0);
  const selectionGeneration = useRef(0);
  const alive = useRef(true);
  function discardPreview() { selectionGeneration.current++; setSnapshot(null); setPreviewing(false); }
  const association = creatureAssociation(associations, selected);
  async function loadMechanics() {
    if (!selected || !association || previewing) return;
    const generation = ++selectionGeneration.current;
    setPreviewing(true); setError(null); setSnapshot(null);
    try {
      const result = await linkedSheet(worldId,selected,association);
      if (!alive.current || selectionGeneration.current !== generation) return;
      setSnapshot(result);
    } catch (caught) { if (alive.current && selectionGeneration.current === generation) setError(String(caught)); }
    finally { if (alive.current && selectionGeneration.current === generation) setPreviewing(false); }
  }
  async function loadAccepted() {
    const generation = ++catalogGeneration.current;
    setCatalogLoading(true); setCatalogError(false);
    try {
      const choices = await savedChoices(worldId, () => alive.current && catalogGeneration.current === generation);
      if (!choices) return;
      setAcceptedChoices(choices);
      setAcceptedLoaded(true);
    } catch {
      if (alive.current && catalogGeneration.current === generation) {
        setAcceptedChoices([]); setAcceptedLoaded(false); setCatalogError(true);
      }
    } finally {
      if (alive.current && catalogGeneration.current === generation) setCatalogLoading(false);
    }
  }
  async function selectAccepted(choice: AcceptedCombatMechanicsChoice) {
    const generation = ++selectionGeneration.current;
    setPreviewing(true); setError(null);
    try {
      const result = await savedSheet(worldId,choice);
      if (!alive.current || selectionGeneration.current !== generation) return;
      setSelected(null); setSnapshot(result); setName(choice.name);
    } catch (caught) { if (alive.current && selectionGeneration.current === generation) setError(String(caught)); }
    finally { if (alive.current && selectionGeneration.current === generation) setPreviewing(false); }
  }
  async function loadVariant() {
    if (!variant || variant.worldId !== worldId) return;
    discardPreview();
    const generation = selectionGeneration.current;
    setPreviewing(true); setError(null); setSelected(null); setName('');
    try {
      const result = await previewConversationVariantMechanics(worldId, {
        conversation_id: variant.conversationId, turn_id: variant.turnId, review_id: variant.reviewId,
      });
      if (!alive.current || selectionGeneration.current !== generation) return;
      if (result.origin !== 'conversation_variant_mechanics_v1' || result.managed_world_id !== worldId
        || result.conversation_id !== variant.conversationId || result.turn_id !== variant.turnId
        || result.review_id !== variant.reviewId) throw new Error('The preview differs from the selected saved variant.');
      setSnapshot(result); setName(result.resource.definition.identity.name);
    } catch (caught) { if (alive.current && selectionGeneration.current === generation) setError(String(caught)); }
    finally { if (alive.current && selectionGeneration.current === generation) setPreviewing(false); }
  }
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);

  // Expanding search must never cancel or replace a statblock preview.
  useEffect(() => {
    if (!includeWorld) return;
    let cancelled = false;
    setWorldError(null);
    setWorld(null);
    Promise.all([listWorldCreatures(worldId), listWorldMechanicsAssociations(worldId)])
      .then(([result, records]) => {
        if (cancelled) return;
        if (result.managed_world_id !== worldId || records.some(record => record.request.target.managed_world_id !== worldId)) {
          throw new Error('Foreign mechanics associations.');
        }
        setWorld(result);
        setAssociations(records);
      })
      .catch(caught => {
        if (!cancelled) setWorldError(caught instanceof Error ? caught.message : String(caught));
      });
    return () => { cancelled = true; };
  }, [includeWorld, worldId]);

  const search = query.trim().toLowerCase();
  const matches = acceptedChoices.filter(choice => choice.name.toLowerCase().includes(search));
  const candidates = world?.targets.filter(node => node.label.toLowerCase().includes(search)) ?? [];
  const copies = Number(count);
  const optionalNumber = (value: string) => value.trim() === '' ? null : Number(value);
  const numeric = [initiative, ac, hp].every(value => value.trim() === '' || Number.isSafeInteger(Number(value)));
  // Mirror the existing owning draft/entity bounds; never append an unsaveable actor.
  const validationError = remainingSlots === 0 ? 'This encounter is full (100 combatants).'
    : !Number.isSafeInteger(copies) || copies < 1 || copies > Math.min(20, remainingSlots)
      ? `Choose between 1 and ${Math.min(20, remainingSlots)} copies.`
    : !numeric ? 'Use whole numbers for initiative, AC and HP.'
    : Math.abs(optionalNumber(initiative) ?? 0) > 999 ? 'Initiative must be between -999 and 999.'
    : Math.abs(optionalNumber(ac) ?? 0) > 999999 ? 'AC must be between -999999 and 999999.'
    : (optionalNumber(hp) ?? 0) < 0 || (optionalNumber(hp) ?? 0) > 999999 ? 'HP must be between 0 and 999999.'
    : name.trim().length + (copies > 1 ? ` ${copies}`.length : 0) > 160 ? 'The name, including any copy number, must fit within 160 characters.'
    : null;
  const canAdd = !disabled && !previewing && name.trim() !== '' && validationError === null;

  function add() {
    if (!canAdd) return;
    const entities: CombatEntity[] = Array.from({ length: copies }, (_, index) => ({
      id: crypto.randomUUID(), name: copies === 1 ? name.trim() : `${name.trim()} ${index + 1}`,
      team, order: index + 1, init: optionalNumber(initiative), ac: optionalNumber(ac),
      hp: optionalNumber(hp), max_hp: optionalNumber(hp), temp_hp: 0, defeated: false,
      conditions: [], notes: '', tags: [], source: 'manual', provenance: [],
      statblock_path: null, statblock_artifact_id: null, statblock_title: null, corpus_fingerprint: null,
      world_identity: selected, mechanics_snapshot: snapshot,
    }));
    const refusal = onAdd(entities);
    if (refusal) {setError(refusal); return;}
    setAc(undefined); setHp(undefined);
    setError(null); setName(''); setSelected(null); discardPreview();
  }
  return <details  className="combat-assembly" name={disclosureGroup} onToggle={event => {
    if (event.currentTarget.open) void loadAccepted();
  }}><summary>Configure before adding</summary>
    <div className="combat-assembly-content">

    {variant && <button type="button" disabled={disabled || previewing} onClick={() => void loadVariant()}>
      Load saved statblock variant
    </button>}
    <div className="combat-assembly__world">
      <label>Search statblocks
        <input type="search" placeholder="Search by name" value={query} disabled={disabled} onChange={event => setQuery(event.target.value)} />
      </label>
      <label className="combat-assembly__include">
        <input type="checkbox" checked={includeWorld} disabled={disabled}
          onChange={event => setIncludeWorld(event.target.checked)} />
        Include other World creatures
      </label>
      {catalogLoading && <p>Loading statblocks…</p>}
      {catalogError && <p role="alert">Could not load statblocks. <button type="button" disabled={disabled} onClick={() => void loadAccepted()}>Retry</button></p>}
      {acceptedLoaded && <>
        <ul aria-label="Saved statblocks" className="combat-assembly__candidates">{matches.map(choice =>
          <li key={choice.draft_id}><button type="button" disabled={disabled || previewing || catalogLoading}
            onClick={() => void selectAccepted(choice)}>{choice.name}
            <small>Statblock{choice.updated_at && <> · Updated <time dateTime={choice.updated_at}>{new Date(choice.updated_at).toLocaleString()}</time></>}</small>
          </button></li>)}</ul>
        {!catalogLoading && matches.length === 0 && <p>{search ? 'No matching statblocks.' : 'No saved statblocks in this World.'}</p>}
      </>}
      {includeWorld && worldError && <p role="alert">{worldError}</p>}
      {includeWorld && !world && !worldError && <p>Loading World creatures…</p>}
      {includeWorld && world && <>
        <p>World creatures · Select a creature to check for linked mechanics.</p>
        {world.completeness === 'partial' && <p>Some creature records are unavailable in this view.</p>}
        <ul aria-label="World creatures" className="combat-assembly__candidates">{candidates.map(node => <li key={worldCreatureChoiceKey(node)}>
          <button type="button" disabled={disabled} aria-pressed={selected !== null && worldCreatureChoiceKey(selected) === worldCreatureChoiceKey(node)} onClick={() => {
            discardPreview(); setError(null);
            setSelected({...node});
            setName(node.label);
          }}>{node.label} <small>{node.kind} · {node.campaign_scope || 'World'} · {node.node_id}</small></button>
        </li>)}</ul>
        {candidates.length === 0 && <p>No matching World creatures.</p>}
      </>}
      {error && <p role="alert">{error}</p>}
    </div>
    {selected && <p>World identity: {selected.label} · Manual stats <button type="button" disabled={disabled} onClick={() => {setSelected(null); discardPreview();}}>Use name only</button></p>}
    {selected && association && <button type="button" disabled={disabled || previewing}
      onClick={() => void loadMechanics()}>{previewing ? 'Loading exact mechanics…' : 'Load associated mechanics'}</button>}
    {snapshot && <>
      <p>Exact saved mechanics loaded. You can edit AC and HP before adding.</p>
      <CombatMechanicsInspection snapshot={snapshot} />
      <button type="button" disabled={disabled} onClick={discardPreview}>Remove loaded mechanics</button>
    </>}
    <div className="combat-assembly__fields">
      <label>Name<input aria-label="Combatant name" value={name} disabled={disabled} onChange={event => setName(event.target.value)} /></label>
      <label>Team<select aria-label="Combatant team" value={team} disabled={disabled} onChange={event => setTeam(event.target.value as CombatEntity['team'])}>
        <option value="pc">PC</option><option value="ally">Ally</option><option value="enemy">Enemy</option><option value="neutral">Neutral</option>
      </select></label>
      <label>Copies<input aria-label="Combatant copies" type="number" min="1" max={Math.min(20, remainingSlots)} value={count} disabled={disabled} onChange={event => setCount(event.target.value)} /></label>
      <label>Initiative<input aria-label="Combatant initiative" type="number" value={initiative} disabled={disabled} onChange={event => setInitiative(event.target.value)} /></label>
      <label>AC<input aria-label="Combatant AC" type="number" value={ac} disabled={disabled} onChange={event => setAc(event.target.value)} /></label>
      <label>Max HP (starts full)<input aria-label="Combatant HP" type="number" min="0" value={hp} disabled={disabled} onChange={event => setHp(event.target.value)} /></label>
      <button type="button" disabled={!canAdd} onClick={add}>Add</button>
    </div>
    {validationError && <p role="status">{validationError}</p>}

    </div>
  </details>;
}
