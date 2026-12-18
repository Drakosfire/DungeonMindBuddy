import { useEffect, useRef } from "react";

// Each mounted Images projection represents one user selection. Wait for the
// editor, then consume it once, even if the drawer lingers during dismissal.
export function useToolboxImages(slot: HTMLElement | null, ready: boolean, open: () => void) {
  const consumed = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (!slot) consumed.current = null;
    else if (ready && slot !== consumed.current) {
      consumed.current = slot;
      open();
    }
  }, [slot, ready, open]);
}
