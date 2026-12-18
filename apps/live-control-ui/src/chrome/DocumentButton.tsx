import { createPortal } from "react-dom";
import { lazy, Suspense, useEffect, useRef, useState } from "react";

const Picker = lazy(() => import("./WorkspaceDocumentPicker"));

export function DocumentButton({ disabled, onOpen, build = false }: {
  disabled?: boolean;
  onOpen: (button: HTMLButtonElement) => void;
  build?: boolean;
}) {
  const trigger = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const shortcut = (event: KeyboardEvent) => {
      if (event.defaultPrevented || event.repeat || event.isComposing || event.code !== "KeyO"
        || !event.altKey || !event.shiftKey || event.ctrlKey || event.metaKey || document.querySelector("dialog[open]")) return;
      if (event.target instanceof Element && event.target.closest('input, textarea, select, [contenteditable="true"]')) return;
      event.preventDefault();
      trigger.current?.click();
    };
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);
  return <button ref={trigger} type="button" className="document-window-open surface-context-action surface-navbar-icon"
    data-testid="build-document-select" data-guided-control={build ? "source" : undefined}
    aria-label={build ? "Open Build document" : "Open document"} title="Open Build document (Alt+Shift+O)"
    aria-keyshortcuts="Alt+Shift+O" aria-haspopup="dialog" disabled={disabled}
    onClick={event => onOpen(event.currentTarget)}>
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M3 18V6a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v2M3 18l2-7h17l-2 7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z" />
        </svg>
  </button>;
}

export function WorkspaceDocumentButton({ worldId, disabled }: { worldId: string | null; disabled?: boolean }) {
  const [opener, setOpener] = useState<HTMLButtonElement | null>(null);
  return <>
    <DocumentButton disabled={disabled} onOpen={setOpener} />
    {opener && createPortal(<Suspense fallback={<span role="status">Opening…</span>}>
      <Picker worldId={worldId} opener={opener} onClose={() => { setOpener(null); opener.focus(); }} />
    </Suspense>, document.body)}
  </>;
}
