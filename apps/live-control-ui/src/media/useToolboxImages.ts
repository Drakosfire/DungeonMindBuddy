import { useEffect, useRef } from "react";

export const resumeLibrary = 'dmb:resume-image-library';

export function resumeImageLibrary() {
  return !window.dispatchEvent(new Event(resumeLibrary, {cancelable: true}));
}

const request = 'dmb:open-image-library';

// Let the active editor provide its placement target. Otherwise the navbar
// can show the same library without document insertion controls.
export function requestImageLibrary() {
  return !resumeImageLibrary() && window.dispatchEvent(new Event(request, {cancelable: true}));
}

export function useImageLibraryTarget(ready: boolean, open: () => void) {
  useEffect(() => {
    if (!ready) return;
    const handle = (event: Event) => {
      if (event.defaultPrevented) return;
      event.preventDefault();
      open();
    };
    window.addEventListener(request, handle);
    return () => window.removeEventListener(request, handle);
  }, [ready, open]);
}

// Each mounted Images projection represents one user selection. Wait for the
// editor, then consume it once, even if the drawer lingers during dismissal.
export function useToolboxImages(slot: HTMLElement | null, ready: boolean, open: () => void) {
  useImageLibraryTarget(ready, open);
  const consumed = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (!slot) consumed.current = null;
    else if (ready && slot !== consumed.current) {
      consumed.current = slot;
      if (!resumeImageLibrary()) open();
    }
  }, [slot, ready, open]);
}
