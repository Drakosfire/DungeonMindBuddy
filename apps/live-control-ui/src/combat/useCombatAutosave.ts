import {useLayoutEffect, useRef} from 'react';

// Local recovery is synchronous. Coalesce edits before submitting a revision
// through the editor's existing guarded save and acknowledgement path.
export function useCombatAutosave(draft: object | null, enabled: boolean, save: () => Promise<void>) {
  const latest = useRef(save);
  useLayoutEffect(() => { latest.current = save; });
  useLayoutEffect(() => {
    if (!enabled || !draft) return;
    const timer = window.setTimeout(() => { void latest.current(); }, 650);
    return () => window.clearTimeout(timer);
  }, [draft, enabled]);
}
