import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { listWorldCreatures, listWorldMechanicsAssociations } from '../api/liveApi';
import { creatureAssociation, worldCreatureChoiceKey } from '../api/worldMechanicsTypes';
import { handoff, playerActor } from '../players/CombatPlayers';
import { roster, type Catalog } from '../players/api';
import { CombatEncounterAssembly, type AssemblyProps } from './CombatEncounterAssembly';
import { CombatSavedStatblock } from './CombatMechanicsInspection';
import { linkedSheet, savedChoices, savedSheet, stats } from './combatPickerSources';
import type { CombatEntity, CombatMechanicsSnapshot, CombatWorldIdentity } from './combatTypes';
import './combatPicker.css';

type Choice = {
  key: string;
  name: string;
  detail: string;
  target?: CombatWorldIdentity;
  rule?: {pin:CombatEntity['rule_actor'];ac:number;hp:number};
  load?: () => Promise<CombatMechanicsSnapshot>;
};
type Props = AssemblyProps & { entities: CombatEntity[]; companions?:boolean; rules?:import('./ruleRoster').RuleSource };

export function CombatPickerPanel({
  anchor,
  close,
  ...props
}: Props & { anchor: HTMLElement; close: () => void }) {
  const panel = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = panel.current!;
    function place() {
      const r = anchor.getBoundingClientRect();
      const above = r.top > innerHeight - r.bottom;
      el.style.left = Math.max(8, Math.min(innerWidth - el.offsetWidth - 8, r.left)) + 'px';
      el.style.maxHeight =
        Math.min(490, innerHeight - 16, Math.max(230, (above ? r.top : innerHeight - r.bottom) - 16)) + 'px';
      el.style.top =
        Math.max(
          8,
          Math.min(innerHeight - el.offsetHeight - 8, above ? r.top - el.offsetHeight - 5 : r.bottom + 5),
        ) + 'px';
    }
    place();
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(place);
    observer?.observe(el);
    window.addEventListener('resize', place);
    window.addEventListener('scroll', place, true);
    return () => {
      observer?.disconnect();
      window.removeEventListener('resize', place);
      window.removeEventListener('scroll', place, true);
    };
  }, [anchor]);
  useEffect(() => {
    function outside(e: PointerEvent) {
      if (!panel.current?.contains(e.target as Node) && !anchor.contains(e.target as Node)) close();
    }
    document.addEventListener('pointerdown', outside);
    return () => document.removeEventListener('pointerdown', outside);
  }, [anchor, close]);
  return createPortal(
    <div
      ref={panel}
      className="combat-picker"
      role="dialog"
      aria-label="Add combatants"
      onKeyDown={(e) => {
        if (e.key === 'Escape') {
          e.preventDefault();
          e.stopPropagation();
          close();
          anchor.focus({ preventScroll: true });
        }
      }}
    >
      <CombatPicker {...props} />
    </div>,
    anchor.closest('dialog') ?? document.body,
  );
}

export function creature(choice: Choice, sheet: CombatMechanicsSnapshot | null, count: number): CombatEntity[] {
  const { armor, maximum } = stats(sheet);
  if (!choice.name.trim() || [...choice.name.trim()].length + (count > 1 ? String(count).length + 1 : 0) > 160)
    throw Error('Use a shorter name including copy numbers (160 characters maximum).');
  if (
    [armor, maximum].some((n) => n != null && (!Number.isSafeInteger(n) || Math.abs(n) > 999999)) ||
    (maximum ?? 0) < 0
  )
    throw Error('Configure valid AC and HP before adding.');
  return Array.from({ length: count }, (_, i) => ({
    id: crypto.randomUUID(),
    name: choice.name.trim() + (count > 1 ? ' ' + (i + 1) : ''),
    team: 'enemy',
    order: i + 1,
    init: null,
    ...(choice.rule ? {rule_actor:choice.rule.pin}:{}),
    ac: choice.rule?.ac ?? armor ?? null,
    hp: choice.rule?.hp ?? maximum ?? null,
    max_hp: choice.rule?.hp ?? maximum ?? null,
    temp_hp: 0,
    defeated: false,
    conditions: [],
    notes: '',
    tags: [],
    source: 'manual',
    provenance: [],
    statblock_path: null,
    statblock_artifact_id: null,
    statblock_title: null,
    corpus_fingerprint: null,
    world_identity: choice.target ?? null,
    mechanics_snapshot: sheet,
  }));
}

function CreatureOption({
  item,
  quantity,
  setQuantity,
  disabled,
  limit,
  read,
  act,
}: {
  item: Choice;
  quantity: string;
  setQuantity: (value: string) => void;
  disabled: boolean;
  limit: number;
  read: (item: Choice) => Promise<CombatMechanicsSnapshot>;
  act: (item: Choice, count: number, inspect: boolean) => void;
}) {
  const [sheet, setSheet] = useState<CombatMechanicsSnapshot>();
  const row = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!item.load || typeof IntersectionObserver === 'undefined') return;
    let live = true;
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        observer.disconnect();
        void read(item)
          .then((value) => {
            if (live) setSheet(value);
          })
          .catch(() => {
            /* Retry on explicit add. */
          });
      }
    });
    observer.observe(row.current!);
    return () => {
      live = false;
      observer.disconnect();
    };
  }, [item, read]);
  const { armor, maximum } = stats(sheet);
  const n = Number(quantity);
  const valid = Number.isInteger(n) && n >= 1 && n <= limit;
  return (
    <div className="combat-choice" ref={row}>
      <div>
        <strong>{item.name}</strong>
        <small>{item.detail}</small>
      </div>
      {sheet && (
        <small>
          AC {armor ?? '—'} · HP {maximum ?? '—'}
        </small>
      )}
      {item.load && (
        <button
          type="button"
          disabled={disabled}
          title="View sheet"
          aria-label={'View sheet for ' + item.name}
          onClick={() => act(item, 1, true)}
        >
          <svg
            aria-hidden="true"
            width="16"
            height="16"
            viewBox="0 0 24 24"
            stroke="currentColor"
            strokeWidth="1.6"
            fill="none"
          >
            <path d="M5 2h9l5 5v15H5zM14 2v6h5M8 12h8M8 16h6" />
          </svg>
        </button>
      )}
      <input
        type="number"
        aria-label={'Copies of ' + item.name}
        min={1}
        max={limit}
        value={quantity}
        disabled={disabled}
        onChange={(e) => setQuantity(e.target.value)}
        aria-invalid={!valid}
        title={'Copies (1–' + limit + ')'}
      />
      <button
        type="button"
        aria-label={(item.rule ? 'Add SRD ' : item.key === 'custom' ? 'Add custom ' : 'Add ') + item.name}
        disabled={disabled || !valid}
        onClick={() => act(item, n, false)}
      >
        +
      </button>
    </div>
  );
}

function sheetCache() {
  const promises = new Map<string, Promise<CombatMechanicsSnapshot>>();
  return (item: Choice) => {
    const cached = promises.get(item.key);
    if (cached) return cached;
    const request = item.load!().catch((error) => {
      promises.delete(item.key);
      throw error;
    });
    promises.set(item.key, request);
    return request;
  };
}

export function CombatPicker(props: Props) {
  const { worldId, remainingSlots, disabled, entities } = props;
  const [browse,setBrowse]=useState(false);
  const [players, setPlayers] = useState<Catalog>();
  const [saved, setSaved] = useState<Choice[]>();
  const [world, setWorld] = useState<Choice[]>();
  const [partial, setPartial] = useState(false);
  const [query, setQuery] = useState('');
  const [errors, setErrors] = useState<string[]>([]);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState<CombatMechanicsSnapshot>();
  const [read] = useState(sheetCache);
  const search = useRef<HTMLInputElement>(null);
  const target = handoff(worldId);
  const recentKey = 'combat.recent.' + worldId;
  const [recent] = useState<string[]>(() => {
    try {
      const keys = JSON.parse(sessionStorage.getItem(recentKey) ?? '[]');
      return Array.isArray(keys) ? keys : [];
    } catch {
      return [];
    }
  });
  const live = useRef(false);
  const latest = useRef(props);
  useLayoutEffect(() => {
    latest.current = props;
  });
  useLayoutEffect(() => {
    live.current = true;
    return () => {
      live.current = false;
    };
  }, []);
  useLayoutEffect(() => {
    if (!preview) search.current?.focus({ preventScroll: true });
  }, [preview]);
  useEffect(() => {
    let current = true;
    const failed = (name: string) => () => {
      if (current) setErrors((old) => [...old, name]);
    };
    void roster(worldId)
      .then((data) => {
        if (current) setPlayers(data);
      })
      .catch(failed('players'));
    void savedChoices(worldId, () => current)
      .then((list) => {
        if (current && list)
          setSaved(
            list.map((c) => ({
              key: 'saved:' + c.draft_id,
              name: c.name,
              detail: 'Statblock' + (c.updated_at ? ' · ' + new Date(c.updated_at).toLocaleString() : ''),
              load: () => savedSheet(worldId, c),
            })),
          );
      })
      .catch(failed('statblocks'));
    void Promise.all([listWorldCreatures(worldId), listWorldMechanicsAssociations(worldId)])
      .then(([view, links]) => {
        if (!current) return;
        if (view.managed_world_id !== worldId || links.some((l) => l.request.target.managed_world_id !== worldId))
          throw Error();
        setPartial(view.completeness === 'partial');
        setWorld(
          view.targets.map((node) => {
            const association = creatureAssociation(links, node);
            return {
              key: 'world:' + worldCreatureChoiceKey(node),
              name: node.label,
              target: node,
              detail: [
                node.kind,
                node.campaign_scope || 'World',
                node.node_id,
                association ? 'Linked' : 'Manual stats',
              ].join(' · '),
              load: association ? () => linkedSheet(worldId, node, association) : undefined,
            };
          }),
        );
      })
      .catch(failed('World creatures'));
    return () => {
      current = false;
    };
  }, [worldId]);
  const [quantities, setQuantities] = useState<Record<string, string>>({});
  const quantity = (item: Choice) => quantities[item.key] ?? '1';
  const locked = disabled || busy || remainingSlots === 0;
  function append(rows: CombatEntity[]) {
    const current = latest.current;
    if (current.disabled || rows.length > current.remainingSlots) {
      setError('Not enough available roster slots.');
      return false;
    }
    const refusal = current.onAdd(rows);
    if (refusal) {
      setError(refusal);
      return false;
    }
    setError('');
    setNotice(rows.length === 1 ? rows[0].name + ' added' : rows.length + ' combatants added');
    search.current?.focus({ preventScroll: true });
    return true;
  }
  async function act(item: Choice, count: number, inspect: boolean) {
    if (locked) return;
    if (!inspect && (!Number.isInteger(count) || count < 1 || count > Math.min(20, remainingSlots))) {
      setError('Choose between 1 and ' + Math.min(20, remainingSlots) + ' copies.');
      return;
    }
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const sheet = item.load ? await read(item) : null;
      if (!live.current) return;
      if (inspect && sheet) {
        setPreview(sheet);
        return;
      }
      if (append(creature(item, sheet, count))) {
        if (item.key === 'custom') {
          setQuery('');
          setQuantities((current) => ({ ...current, custom: '1' }));
        } else
          try {
            const keys = JSON.parse(sessionStorage.getItem(recentKey) ?? '[]') as string[];
            sessionStorage.setItem(
              recentKey,
              JSON.stringify([item.key, ...keys.filter((k) => k !== item.key)].slice(0, 4)),
            );
          } catch {
            /* Recent results are optional. */
          }
      }
    } catch (e) {
      if (live.current) setError(String(e));
    } finally {
      if (live.current) setBusy(false);
    }
  }
  if (preview)
    return (
      <>
        <button autoFocus type="button" onClick={() => setPreview(undefined)}>
          ← Back to results
        </button>
        <div className="combat-picker-results">
          <CombatSavedStatblock revision={preview.resource} chrome="campaign" />
        </div>
      </>
    );
  const term = query.trim().toLowerCase();
  const matches = (name: string) => name.toLowerCase().includes(term);
  const party = (props.companions?[]:players?.sheets ?? [])
    .filter((p) => matches(p.sheet.name))
    .sort((a, b) => Number(b.operation_id === target) - Number(a.operation_id === target));
  const present = (id: string) =>
    entities.some(
      (e) => e.player_sheet?.native_world_id === players?.native_world_id && e.player_sheet?.pc_id === id,
    );
  const missing = party.filter((p) => !present(p.pc_id));
  const rules=props.rules;
  const menu=rules?.value;
  const srd: Choice[] = menu?menu.actors.filter(c=>matches(c.title)).map(c=>({
    key:'rules:'+menu.release+':'+c.definition, name:c.title,
    detail:'SRD · AC '+c.ac+' · HP '+c.hp+' · '+c.actions.map(a=>a.title).join(', '),
    rule:{pin:{release:menu.release,definition:c.definition},ac:c.ac,hp:c.hp},
  })):[];
  const other = [...(saved ?? []), ...(world ?? [])].filter((c) => matches(c.name));
  const all = [...srd,...other];
  const favorites = term ? [] : recent.flatMap((key) => all.filter((c) => c.key === key));
  const custom = { key: 'custom', name: query.trim(), detail: props.companions?'Custom companion':'Custom enemy' };
  const option = (item: Choice) => (
    <CreatureOption
      key={item.key === 'custom' ? item.name : item.key}
      item={item}
      quantity={quantity(item)}
      setQuantity={(value) => setQuantities((current) => ({ ...current, [item.key]: value }))}
      disabled={locked}
      limit={Math.min(20, remainingSlots)}
      act={act}
      read={read}
    />
  );
  return (
    <>
      <input
        ref={search}
        type="search"
        placeholder="Search or enter a name…"
        aria-label="Search combatants"
        value={query}
        onChange={(e) => {
          setQuery(e.target.value);
          setNotice('');
          setError('');
        }}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.nativeEvent.isComposing && term && !locked) {
            e.preventDefault();
            if (!players || !saved || !world || partial || (rules&&!menu)) {
              setError('Search is incomplete. Choose a result or use the custom + to add by name.');
              return;
            }
            const exact = all.filter((c) => c.name.toLowerCase() === term);
            const exactPlayers = party.filter((p) => p.sheet.name.toLowerCase() === term);
            if (!exact.length && !exactPlayers.length) void act(custom, Number(quantity(custom)), false);
            else if (!exact.length && exactPlayers.length === 1 && players && !present(exactPlayers[0].pc_id))
              append([playerActor(exactPlayers[0], players.native_world_id)]);
            else if (exact.length === 1 && !party.some((p) => p.sheet.name.toLowerCase() === term))
              void act(exact[0], Number(quantity(exact[0])), false);
            else setError('Choose the matching entry below.');
          }
        }}
      />
      {error ? (
        <span role="alert">{error}</span>
      ) : (
        <small role="status">
          {remainingSlots === 0 ? 'This encounter is full (100 combatants).' : busy ? 'Loading sheet…' : notice}
        </small>
      )}
      <div className="combat-picker-results">
        {!props.companions && remainingSlots > 0 && <CombatEncounterAssembly {...props} disabled={disabled || busy} />}
        {rules?.error?<button type="button" onClick={rules.retry}>Retry SRD creatures</button>
          : rules&&!menu?<small>Loading SRD creatures…</small>:null}
        {term && srd.map(option)}
        {term && option(custom)}
        {target && players && !players.sheets.some((s) => s.operation_id === target) && (
          <p>That sheet has changed. Choose the current version.</p>
        )}
        {players && party.length > 0 && (
          <>
            <div className="combat-choice">
              <strong>Party</strong>
              {!term && (
                <button
                  type="button"
                  disabled={locked || !missing.length || missing.length > remainingSlots}
                  onClick={() => append(missing.map((p) => playerActor(p, players.native_world_id)))}
                >
                  Add party +
                </button>
              )}
            </div>
            {party.map((p) => (
              <div className="combat-choice" key={p.pc_id}>
                <div>
                  {p.sheet.name}
                  <small>
                    {p.sheet.level != null && 'Level ' + p.sheet.level + ' · '}v{p.revision}
                    {p.operation_id === target ? ' · Selected' : ''}
                  </small>
                </div>
                <small>
                  AC {p.sheet.ac ?? '—'} · HP {p.sheet.current_hp ?? p.sheet.max_hp ?? '—'}
                </small>
                {present(p.pc_id) ? (
                  <small>In roster</small>
                ) : (
                  <button
                    type="button"
                    disabled={locked}
                    aria-label={'Add ' + p.sheet.name}
                    onClick={() => append([playerActor(p, players.native_world_id)])}
                  >
                    +
                  </button>
                )}
              </div>
            ))}
          </>
        )}
        {!!favorites.length && (
          <>
            <h4>Recent</h4>
            {favorites.map(option)}
          </>
        )}
        {!term&&srd.length>0&&<details onToggle={e=>setBrowse(e.currentTarget.open)}>
          <summary>SRD creatures · {srd.length}</summary>
          {browse&&srd.filter(item=>!favorites.includes(item)).map(option)}
        </details>}
        {other.some(item=>!favorites.includes(item)) && (
          <>
            <h4>Creatures</h4>
            {other.filter((item) => !favorites.includes(item)).map(option)}
          </>
        )}
        {partial && <small>Some World creatures are unavailable.</small>}
        {errors.length > 0 && <small>Could not load {errors.join(', ')}. Reopen to retry.</small>}
        {(!players || !world || !saved) && !errors.length && <small>Loading combatants…</small>}
      </div>
    </>
  );
}
