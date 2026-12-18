import type {SavedConversationVariantTarget} from '../statblocks/savedStatblockLocation';
import {creatureAssociation, worldCreatureChoiceKey} from '../api/worldMechanicsTypes';
import { useEffect, useRef, useState } from 'react';
import { listWorldMechanicsAssociations, listWorldCreatures } from '../api/liveApi';
import { listAcceptedCombatMechanics, previewAcceptedCombatMechanics, previewConversationVariantMechanics, previewWorldCombatMechanics } from './combatApi';
import { CombatMechanicsInspection } from './CombatMechanicsInspection';
import type { WorldMechanicsAssociation, WorldCreatureCatalog } from '../api/worldMechanicsTypes';
import type { AcceptedCombatMechanicsChoice, CombatMechanicsSnapshot, CombatEntity, CombatGroup, CombatWorldIdentity } from './combatTypes';
import './combatAssembly.css';

/** A Surface-owned draft editor. Loading identity never invents or loads mechanics. */
type AssemblyProps = {
  worldId: string; disabled: boolean; remainingSlots: number; variant?: SavedConversationVariantTarget;
  disclosureGroup?: string;
  onAdd: (entities: CombatEntity[], group: CombatGroup | null) => string | void;
};
export function CombatEncounterAssembly(props:AssemblyProps) {
  const targetKey = props.variant ? [props.variant.conversationId, props.variant.turnId, props.variant.reviewId] : [];
  return <Assembly key={JSON.stringify([props.worldId, ...targetKey])} {...props}/>;
}
function Assembly({worldId,disabled,remainingSlots,onAdd,variant,disclosureGroup}:AssemblyProps) {
  const [world, setWorld] = useState<WorldCreatureCatalog | null>(null);
  const [loading, setLoading] = useState(false);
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
  // Undefined follows the preview. Clearing a field is an explicit override.
  const definition = snapshot?.resource.definition;
  const profiles = definition?.defenses?.armor_classes ?? [];
  const armor = (profiles.find(profile => profile.default) ?? profiles[0])?.value;
  const points = definition?.vitality?.hit_points;
  const formula = points?.formula;
  const maximum = points?.method === 'fixed' ? points.fixed_value
    : points?.method === 'formula' && formula
      ? Math.floor(formula.count * (formula.die + 1) / 2) + (formula.modifier ?? 0)
      : undefined;
  const ac = acOverride ?? String(armor ?? '');
  const hp = hpOverride ?? String(maximum ?? '');
  const [previewing, setPreviewing] = useState(false);
  const [acceptedChoices, setAcceptedChoices] = useState<AcceptedCombatMechanicsChoice[]>([]);
  const [acceptedLoaded, setAcceptedLoaded] = useState(false);
  const [nextOffset, setNextOffset] = useState<number | null>(null);
  const selectionGeneration = useRef(0);
  const alive = useRef(true);
  function discardPreview() { selectionGeneration.current++; setSnapshot(null); setPreviewing(false); setLoading(false); }
  const association = creatureAssociation(associations, selected);
  async function loadMechanics() {
    if (!selected || !association || previewing) return;
    const generation = ++selectionGeneration.current;
    setPreviewing(true); setError(null); setSnapshot(null);
    try {
      const result = await previewWorldCombatMechanics(worldId, {association_id: association.association_id,
        association_version: association.version, target: selected});
      if (!alive.current || selectionGeneration.current !== generation) return;
      if (result.association_id !== association.association_id || result.association_version !== association.version
          || !Object.entries(selected).every(([field,value]) => result.target[field as keyof CombatWorldIdentity] === value)) {
        throw new Error('Mechanics preview did not match the selected creature.');
      }
      setSnapshot(result);
    } catch (caught) { if (alive.current && selectionGeneration.current === generation) setError(String(caught)); }
    finally { if (alive.current && selectionGeneration.current === generation) setPreviewing(false); }
  }
  async function loadAccepted(offset = 0) {
    const generation = ++selectionGeneration.current;
    setLoading(true); setError(null); setSnapshot(null); setPreviewing(false);
    try {
      const page = await listAcceptedCombatMechanics(worldId, offset);
      if (!alive.current || selectionGeneration.current !== generation) return;
      setAcceptedChoices(prior => offset === 0 ? page.choices : [...prior, ...page.choices]);
      setNextOffset(page.nextOffset); setAcceptedLoaded(true);
    } catch (caught) { if (alive.current && selectionGeneration.current === generation) setError(String(caught)); }
    finally { if (alive.current && selectionGeneration.current === generation) setLoading(false); }
  }
  async function selectAccepted(choice: AcceptedCombatMechanicsChoice) {
    const generation = ++selectionGeneration.current;
    setPreviewing(true); setSnapshot(null); setError(null);
    try {
      const result = await previewAcceptedCombatMechanics(worldId, {draft_id:choice.draft_id, draft_version:choice.draft_version});
      if (!alive.current || selectionGeneration.current !== generation) return;
      if (result.origin !== 'world_accepted_mechanics_v1' || result.managed_world_id !== worldId
        || result.draft_id !== choice.draft_id || result.draft_version !== choice.draft_version) {
        throw new Error('Mechanics preview did not match the selected saved draft.');
      }
      setSnapshot(result); setName(choice.name);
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

  async function loadWorld() {
    discardPreview(); const generation = selectionGeneration.current; setLoading(true); setError(null); setSelected(null); setWorld(null); setAssociations([]);
    try {
      const [result, records] = await Promise.all([listWorldCreatures(worldId), listWorldMechanicsAssociations(worldId)]);
      if (!alive.current || selectionGeneration.current !== generation) return;
      if (records.some(record => record.request.target.managed_world_id !== worldId)) throw new Error('Foreign mechanics associations.');
      setWorld(result); setAssociations(records); setSelected(null);
    } catch (caught) {
      if (alive.current && selectionGeneration.current === generation) setError(caught instanceof Error ? caught.message : String(caught));
    } finally { if (alive.current && selectionGeneration.current === generation) setLoading(false); }
  }
  const candidates = world?.targets.filter(node => node.label.toLowerCase().includes(query.trim().toLowerCase())) ?? [];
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
  const canAdd = !disabled && !loading && !previewing && name.trim() !== '' && validationError === null;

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
    const refusal = onAdd(entities, copies > 1 ? {group_key: crypto.randomUUID(), label: name.trim(),
      statblock_path: null, member_ids: entities.map(entity => entity.id), collapsed: false} : null);
    if (refusal) {setError(refusal); return;}
    setAc(undefined); setHp(undefined);
    setError(null); setName(''); setSelected(null); discardPreview();
  }
  return <details className="combat-assembly" name={disclosureGroup}><summary>Add combatants</summary>
    <div className="combat-assembly-content">
    <p>Choose a World creature, load saved mechanics, or enter a name. Enter the stats you want to track; World identity alone supplies no mechanics.</p>
    {variant && <button type="button" disabled={disabled || previewing} onClick={() => void loadVariant()}>
      Load saved statblock variant
    </button>}
    <div className="combat-assembly__world">
      <button type="button" disabled={disabled || loading} onClick={() => void loadWorld()}>{loading ? 'Loading creatures…' : world ? 'Refresh World creatures' : 'Find World creatures'}</button>
      {world && <>
        {world.completeness === 'partial' && <p>Some creature records are unavailable in this view.</p>}
        <label>Search creatures<input aria-label="Search World creatures" value={query} disabled={disabled} onChange={event => setQuery(event.target.value)} /></label>
        <ul aria-label="World creatures" className="combat-assembly__candidates">{candidates.map(node => <li key={worldCreatureChoiceKey(node)}>
          <button type="button" disabled={disabled} aria-pressed={selected !== null && worldCreatureChoiceKey(selected) === worldCreatureChoiceKey(node)} onClick={() => {
            discardPreview(); setError(null);
            setSelected({...node});
            setName(node.label);
          }}>{node.label} <small>{node.kind} · {node.campaign_scope || 'World'} · {node.node_id}</small></button>
        </li>)}</ul>
        {candidates.length === 0 && <p>No matching creatures. You can enter a manual combatant below.</p>}
      </>}
      {error && <p role="alert">{error}</p>}
    </div>
    <div className="combat-assembly__world">
      <button type="button" disabled={disabled || loading || previewing} onClick={() => void loadAccepted()}>
        {acceptedLoaded ? 'Refresh saved mechanics' : 'Find saved mechanics'}</button>
      {acceptedLoaded && <>
        <ul aria-label="Saved mechanics" className="combat-assembly__candidates">{acceptedChoices.map(choice =>
          <li key={choice.draft_id}><button type="button" disabled={disabled || loading || previewing}
            onClick={() => void selectAccepted(choice)}>{choice.name} <small>Saved mechanics · draft {choice.draft_version}</small></button></li>)}</ul>
        {acceptedChoices.length === 0 && <p>No accepted mechanics on this page. Save mechanics in Build Tools to use them here.</p>}
        {nextOffset !== null && <button type="button" disabled={disabled || loading || previewing}
          onClick={() => void loadAccepted(nextOffset)}>More saved drafts</button>}
      </>}
    </div>
    {selected && <p>World identity: {selected.label} · Manual stats <button type="button" disabled={disabled} onClick={() => {setSelected(null); discardPreview();}}>Use name only</button></p>}
    {selected && association && <button type="button" disabled={disabled || previewing || loading}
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
      <button type="button" disabled={!canAdd} onClick={add}>Add to encounter draft</button>
    </div>
    {validationError && <p role="status">{validationError}</p>}
    <p className="module-muted">Save the encounter to keep these combatants.</p>
    </div>
  </details>;
}
