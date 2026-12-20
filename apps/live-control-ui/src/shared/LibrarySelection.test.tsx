import { useState } from 'react';
import { act, renderHook } from '@testing-library/react';
import { expect, it } from 'vitest';
import { useLibrarySelection } from './LibrarySelection';

const adapter = { id: (row: string[]) => row[0], label: (row: string[]) => row[1] };
const rows = [['a','North'],['b','North'],['c','South']];

it('selects duplicate names by ID, preserves hidden rows and reports missing records', () => {
  const {result, rerender} = renderHook(({items, query}) => {
    const [selected, setSelected] = useState(new Map<string,string>());
    return {selected, ...useLibrarySelection(items, query, adapter, selected, setSelected)};
  }, {initialProps: {items: rows, query: ' NOR '}});
  act(() => result.current.actions.toggleShown());
  expect([...result.current.selected.keys()]).toEqual(['a','b']);
  rerender({items: rows, query: 'South'});
  expect(result.current.hidden).toBe(2);
  act(() => result.current.toggle(rows[2]));
  expect(result.current.actions.allShown).toBe(true);
  act(() => result.current.actions.toggleShown());
  expect([...result.current.selected.keys()]).toEqual(['a','b']);
  rerender({items: rows.slice(1), query: ''});
  expect(result.current.hidden).toBe(1);
  rerender({items: rows, query: 'missing'});
  expect(result.current.actions.empty).toBe(true);
  expect(result.current.actions.allShown).toBe(false);
  act(() => result.current.actions.clear());
  expect(result.current.selected.size).toBe(0);
});
