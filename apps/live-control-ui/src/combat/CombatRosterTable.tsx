import {isCombatantInAction} from "./combatTurn";
import {useState, type ReactNode} from 'react';
import type {CombatEncounterDraft, CombatEntity} from './combatTypes';

export function CombatRosterTable({draft, renderRow, footer, visibilityKey, undo}: {
  visibilityKey?: string;
  undo?: ReactNode;
  footer?: ReactNode;
  draft: CombatEncounterDraft;
  renderRow: (entity: CombatEntity, hidden: boolean) => ReactNode;
}) {
  const [expanded, setExpanded] = useState(() => {
    if (!visibilityKey) return true;
    try { return localStorage.getItem(visibilityKey) === 'expanded'; }
    catch { return false; }
  });
  function toggle() {
    setExpanded(!expanded);
    if (visibilityKey) {
      try { localStorage.setItem(visibilityKey, expanded ? 'collapsed' : 'expanded'); }
      catch { /* Keep this view usable with browser storage disabled. */ }
    }
  }
  const participating = draft.entities.filter(isCombatantInAction);
  const waiting = draft.entities.filter(entity => entity.waiting_to_enter && !entity.defeated);
  const defeated = draft.entities.filter(entity => entity.defeated);
  return <div className="combat-roster-table-wrap" tabIndex={0} role="region" aria-label="Encounter roster">
    <table role="table" className="combat-roster-table">
      <caption className="combat-roster-caption">{participating.length} in action · {defeated.length} defeated{waiting.length ? ` · ${waiting.length} waiting` : ""}</caption>
      <thead><tr><th scope="col"><span className="sr-only">Order</span></th><th scope="col">Init</th><th scope="col">Participant</th><th scope="col">AC</th><th scope="col">HP</th><th scope="col">Conditions</th><th scope="col">Notes</th><th scope="col"><span className="sr-only">Actions</span></th></tr></thead>
      <tbody role="rowgroup">
      {[
        ...[...participating, ...waiting].map(entity => renderRow(entity, false)),
        visibilityKey && defeated.length > 0 && <tr aria-label="Defeated combatants" key="defeated-heading" className="combat-defeated-heading">
          <td colSpan={8}>
            <button type="button" aria-expanded={expanded} onClick={toggle}>
              <span aria-hidden="true">{expanded ? '▾' : '▸'}</span> Defeated ({defeated.length})
            </button>
            {undo}
          </td>
        </tr>,
        ...defeated.map(entity => renderRow(entity, !expanded)),
      ]}
      </tbody>
    </table>
    {footer}
  </div>;
}
