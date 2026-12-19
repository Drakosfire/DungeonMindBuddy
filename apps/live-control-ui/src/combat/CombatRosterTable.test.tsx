import {cleanup, fireEvent, render, screen} from '@testing-library/react';
import {afterEach, expect, it} from 'vitest';
import {stepCombatTurn} from './combatTurn';
import {CombatRosterTable} from './CombatRosterTable';
import type {CombatEncounterDraft, CombatEntity} from './combatTypes';

afterEach(cleanup);
const actor = (id: string, defeated = false) => ({id, name: id, defeated}) as CombatEntity;
function draft(): CombatEncounterDraft {
  return {schema:'dmb_combat_encounter_draft_v1', title:'Patrol', round:1,
    active_turn_entity_id:'a', round_start_entity_id:'a', queue_model:'circular_barrel_v1',
    entities:[actor('a'),actor('b'),actor('c'),actor('d',true)], provenance:[],
    groups:[{group_key:'patrol',label:'Patrol',statblock_path:null,member_ids:['a','c','d'],collapsed:true}]};
}
const row = (entity: CombatEntity) => <tr key={entity.id}><td colSpan={9}>{entity.name}</td></tr>;

it.each([true, false])('shows one row per actor regardless of saved group state (collapsed=%s)', collapsed => {
  const initial = draft();
  initial.groups[0].collapsed = collapsed;
  const before = structuredClone(initial);
  render(<CombatRosterTable draft={initial} renderRow={row}/>);
  expect(screen.getAllByRole('row').slice(1).map(item => item.textContent)).toEqual(['a','b','c','d']);
  expect(screen.queryByRole('button')).toBeNull();
  expect(screen.getByText('3 in action · 1 defeated')).toBeInTheDocument();
  expect(initial).toEqual(before);
});

it('keeps waiting reinforcements visible but skips them until they enter', () => {
  const initial = draft();
  initial.entities = [actor('a'), {...actor('b'), waiting_to_enter:true}, actor('c')];
  render(<CombatRosterTable draft={initial} renderRow={row}/>);
  expect(screen.getByRole('row',{name:'b'})).toBeVisible();
  expect(screen.getByText('2 in action · 0 defeated · 1 waiting')).toBeInTheDocument();
  const next = stepCombatTurn(initial, 'next');
  expect(next.active_turn_entity_id).toBe('c');
  expect(stepCombatTurn(next, 'next').round).toBe(2);
  const joined = {...next, entities:[actor('a'), actor('b'), actor('c')]};
  expect(stepCombatTurn(joined, 'previous').active_turn_entity_id).toBe('b');
});

it('remembers visibility only for the chosen encounter', () => {
  const board = (key:string) => <CombatRosterTable key={key} visibilityKey={key} draft={draft()}
    renderRow={(actor, hidden) => <tr key={actor.id} hidden={hidden}><td>{actor.name}</td></tr>}/>;
  const view = render(board('encounter-a'));
  expect(screen.queryByRole('row',{name:'d'})).toBeNull();
  fireEvent.click(screen.getByRole('button',{name:'Defeated (1)'}));
  expect(screen.getByRole('row',{name:'d'})).toBeVisible();
  view.rerender(board('encounter-b'));
  expect(screen.queryByRole('row',{name:'d'})).toBeNull();
  view.rerender(board('encounter-a'));
  expect(screen.getByRole('row',{name:'d'})).toBeVisible();
  localStorage.removeItem('encounter-a');
});
