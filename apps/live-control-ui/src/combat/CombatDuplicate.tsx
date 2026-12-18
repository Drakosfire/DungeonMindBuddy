import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import type { CombatEntity } from './combatTypes';

// These references are either unique to a player or managed only by the server.
function customCopy(actor: CombatEntity) {
  const sheet = actor.mechanics_snapshot;
  return Boolean(
    actor.player_sheet ||
      actor.deleted_mechanics ||
      (sheet && 'origin' in sheet && sheet.origin === 'buddy_saved_mechanics_override_v1'),
  );
}

export function duplicateCombatant(actor: CombatEntity, roster: CombatEntity[]): CombatEntity {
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
  if (customCopy(actor)) {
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

export type MenuPosition = { x: number; y: number; trigger: HTMLElement };
export function CombatDuplicateMenu({
  actor,
  position,
  close,
  duplicate,
}: {
  actor: CombatEntity;
  position: MenuPosition;
  close: () => void;
  duplicate: () => string | void;
}) {
  const panel = useRef<HTMLDivElement>(null);
  const [error, setError] = useState('');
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
      <button
        type="button"
        role="menuitem"
        onClick={() => {
          const refusal = duplicate();
          if (refusal) setError(refusal);
          else dismiss();
        }}
      >
        {customCopy(actor) ? 'Duplicate as custom' : 'Duplicate'}
      </button>
      {error && <div role="alert">{error}</div>}
    </div>,
    position.trigger.closest('dialog') ?? document.body,
  );
}
