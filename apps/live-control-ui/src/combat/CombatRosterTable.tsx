import {isCombatantInAction} from "./combatTurn";
import type {ReactNode} from 'react';
import type {CombatEncounterDraft, CombatEntity} from './combatTypes';

export function CombatRosterTable({draft, renderRow}: {
  draft: CombatEncounterDraft;
  renderRow: (entity: CombatEntity) => ReactNode;
}) {
  const participating = draft.entities.filter(isCombatantInAction);
  const waiting = draft.entities.filter(entity => entity.waiting_to_enter && !entity.defeated);
  const defeated = draft.entities.filter(entity => entity.defeated);
  return <div className="combat-roster-table-wrap" tabIndex={0} role="region" aria-label="Encounter roster">
    <table role="table" className="combat-roster-table">
      <caption className="combat-roster-caption">{participating.length} in action · {defeated.length} defeated{waiting.length ? ` · ${waiting.length} waiting` : ""}</caption>
      <thead><tr><th scope="col"><span className="sr-only">Order</span></th><th scope="col">Init</th><th scope="col">Participant</th><th scope="col">AC</th><th scope="col">HP</th><th scope="col"><span className="sr-only">Adjust HP</span></th><th scope="col">Conditions</th><th scope="col">Notes</th><th scope="col"><span className="sr-only">Actions</span></th></tr></thead>
      <tbody role="rowgroup">
      {[...participating, ...waiting, ...defeated].map(entity => renderRow(entity))}
      </tbody>
    </table>
  </div>;
}
