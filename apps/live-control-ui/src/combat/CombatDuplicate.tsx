import {listWorldCreatures} from '../api/liveApi';
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import {
  previewAcceptedCombatMechanics,
  previewConversationVariantMechanics,
  previewWorldCombatMechanics,
} from './combatApi';
import { combatDraftEqual } from './combatRecovery';
import type { CombatEntity } from './combatTypes';

// These references are either unique to a player or managed only by the server.
function customCopy(actor: CombatEntity) {
  const sheet = actor.mechanics_snapshot;
  return Boolean(
    actor.player_sheet ||
      actor.deleted_mechanics ||
      actor.statblock_artifact_id?.startsWith("artifact:worldbuilding:") ||
      (sheet && 'origin' in sheet && sheet.origin === 'buddy_saved_mechanics_override_v1'),
  );
}

export function duplicateCombatant(actor: CombatEntity, roster: CombatEntity[], unlinked = false): CombatEntity {
  const names = new Set(roster.map((e) => e.name));
  const base = actor.name.replace(/\s+\d+$/, '');
  let n = 2,
    name: string;
  do {
    const suffix = ' ' + n++;
    name =
      Array.from(base)
        .slice(0, 160 - suffix.length)
        .join('')
        .trimEnd() + suffix;
  } while (names.has(name));
  const copy: CombatEntity = {
    ...structuredClone(actor),
    id: crypto.randomUUID(),
    name,
    order: roster.length + 1,
    hp: actor.max_hp ?? actor.hp,
    temp_hp: 0,
    defeated: false,
    conditions: [],
    notes: '',
    init: null,
  };
  delete copy.waiting_to_enter;
  delete copy.companion_card;
  if (unlinked || customCopy(actor)) {
    delete copy.player_sheet;
    delete copy.deleted_mechanics;
    Object.assign(copy, {
      source: 'manual',
      tags: [],
      provenance: [],
      mechanics_snapshot: null,
      world_identity: null,
      statblock_path: null,
      statblock_artifact_id: null,
      statblock_title: null,
      corpus_fingerprint: null,
    });
  }
  return copy;
}

async function verifySheet(sheet: NonNullable<CombatEntity['mechanics_snapshot']>) {
  if ('association_id' in sheet) {
    const { association_id, association_version, target } = sheet;
    return previewWorldCombatMechanics(target.managed_world_id, { association_id, association_version, target });
  }
  if (sheet.origin === 'world_accepted_mechanics_v1') {
    const { draft_id, draft_version } = sheet;
    return previewAcceptedCombatMechanics(sheet.managed_world_id, { draft_id, draft_version });
  }
  if (sheet.origin === 'conversation_variant_mechanics_v1') {
    const { conversation_id, turn_id, review_id } = sheet;
    return previewConversationVariantMechanics(sheet.managed_world_id, { conversation_id, turn_id, review_id });
  }
  throw Error('This sheet is managed by the server.');
}

export type MenuPosition = { x: number; y: number; trigger: HTMLElement };
export function CombatDuplicateMenu({
  actor,
  position,
  close,
  duplicate,companion,
}: {
  actor: CombatEntity;
  position: MenuPosition;
  close: () => void;
  companion?:()=>void;
  duplicate: (unlinked: boolean) => string | void;
}) {
  const panel = useRef<HTMLDivElement>(null);
  const [error, setError] = useState('');
  const [checking, setChecking] = useState(false);
  const [unlinked, setUnlinked] = useState(customCopy(actor));
  const request = useRef(0);
  useLayoutEffect(() => {
    setChecking(false);
    setError('');
    setUnlinked(customCopy(actor));
    return () => { request.current++; };
  }, [actor, position]);
  async function add() {
    if (checking) return;
    if (!unlinked && (actor.mechanics_snapshot || actor.world_identity)) {
      const id = ++request.current;
      setChecking(true);
      try {
        if(actor.mechanics_snapshot){
          const verified = await verifySheet(actor.mechanics_snapshot);
          if (!combatDraftEqual(verified, actor.mechanics_snapshot)) throw Error('Sheet changed');
        } else if(actor.world_identity) {
          const catalog=await listWorldCreatures(actor.world_identity.managed_world_id);
          if(!catalog.targets.some(target=>combatDraftEqual(target,actor.world_identity)))throw Error('World changed');
        }
        if (id !== request.current) return;
      } catch {
        if (id === request.current) {
          setError('Could not verify the original source. Duplicate without a link or reopen to retry.');
          setUnlinked(true);
        }
        return;
      } finally {
        if (id === request.current) setChecking(false);
      }
    }
    const refusal = duplicate(unlinked);
    if (refusal) setError(refusal);
    else dismiss();
  }
  useLayoutEffect(() => {
    const el = panel.current!;
    el.style.left = Math.max(6, Math.min(position.x, innerWidth - el.offsetWidth - 6)) + 'px';
    el.style.top = Math.max(6, Math.min(position.y, innerHeight - el.offsetHeight - 6)) + 'px';
    el.querySelector('button')?.focus({ preventScroll: true });
  }, [position, error]);
  useEffect(() => {
    function outside(event: Event) {
      if (!panel.current?.contains(event.target as Node)) close();
    }
    document.addEventListener('pointerdown', outside);
    document.addEventListener('focusin', outside);
    return () => {
      document.removeEventListener('pointerdown', outside);
      document.removeEventListener('focusin', outside);
    };
  }, [close]);
  function dismiss() {
    close();
    position.trigger.focus({ preventScroll: true });
  }
  return createPortal(
    <div
      className="combat-duplicate"
      role="menu"
      aria-label={actor.name}
      ref={panel}
      onContextMenu={(event) => event.preventDefault()}
      onKeyDown={(event) => {
        if (event.key === 'Escape') {
          event.preventDefault();
          event.stopPropagation();
          dismiss();
        }
      }}
    >
      <button type="button" role="menuitem" aria-disabled={checking} onClick={() => void add()}>
        {checking ? 'Checking sheet…' : unlinked ? 'Duplicate as custom' : 'Duplicate'}
      </button>
      {companion&&<button type="button" role="menuitem" disabled={checking} onClick={()=>{dismiss();companion();}}>
        {actor.companion?'Manage companion':'Add companion'}
      </button>}
      {error && <div role="alert">{error}</div>}
    </div>,
    position.trigger.closest('dialog') ?? document.body,
  );
}
