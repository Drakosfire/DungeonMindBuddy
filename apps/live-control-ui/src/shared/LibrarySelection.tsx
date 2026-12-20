import { useCallback, useMemo, type Dispatch, type SetStateAction } from 'react';

type Selection = Map<string, string>;
type Adapter<T> = { id: (row: T) => string; label: (row: T) => string };

// The caller owns selection lifetime (account, World and collection boundaries).
export function useLibrarySelection<T>(
  rows: readonly T[], search: string, adapter: Adapter<T>,
  selected: ReadonlyMap<string, string>, setSelected: Dispatch<SetStateAction<Selection>>,
) {
  const query = search.trim().toLocaleLowerCase();
  const visible = useMemo(() => query
    ? rows.filter(row => adapter.label(row).toLocaleLowerCase().includes(query))
    : rows, [rows, query, adapter]);
  const shown = visible.reduce((count, row) => count + Number(selected.has(adapter.id(row))), 0);
  const allShown = visible.length > 0 && shown === visible.length;

  function change(targets: readonly T[], remove: boolean) {
    setSelected(previous => {
      const next = new Map(previous);
      for (const row of targets) {
        const id = adapter.id(row);
        if (remove) next.delete(id);
        else next.set(id, adapter.label(row));
      }
      return next;
    });
  }

  const toggle = useCallback((row: T) => {
    setSelected(previous => {
      const id = adapter.id(row);
      const next = new Map(previous);
      if (next.has(id)) next.delete(id);
      else next.set(id, adapter.label(row));
      return next;
    });
  }, [adapter, setSelected]);

  return {
    visible,
    hidden: selected.size - shown,
    toggle,
    settle(applied: ReadonlySet<string>) {
      if (!applied.size) return;
      setSelected(previous => {
        let next: Selection | undefined;
        for (const id of applied) {
          if (!previous.has(id)) continue;
          next ??= new Map(previous);
          next.delete(id);
        }
        return next ?? previous;
      });
    },
    actions: {
      allShown, empty: !visible.length, count: selected.size,
      toggleShown: () => change(visible, allShown),
      clear: () => setSelected(new Map()),
    },
  };
}

export function LibrarySelectionActions({ actions, disabled, complete = false }: {
  actions: { allShown: boolean; empty: boolean; count: number; toggleShown: () => void; clear: () => void };
  disabled: boolean;
  complete?: boolean;
}) {
  return <>
    <button type="button" disabled={disabled || actions.empty} onClick={actions.toggleShown}>
      {actions.allShown ? 'Deselect' : 'Select'} {complete ? 'all matching' : 'shown'}
    </button>
    {actions.count > 0 && <button type="button" disabled={disabled} onClick={actions.clear}>Clear selection</button>}
  </>;
}
