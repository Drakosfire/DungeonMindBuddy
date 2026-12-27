import { useRef, useState } from "react";
import { createPortal } from "react-dom";
import { LOOSE_ENDS_TOOLBOX_ITEM, useLooseEndsToolbox } from "../adventure/looseEnds/useLooseEndsToolbox";
import type { RulesMemory } from "../rulesLookup/RulesLookupTool";
import { SurfaceNavbarIconButton } from "../surfaceInteraction/contextHost/SurfaceNavbarIconButton";
import { deferredComponent } from "../ui/deferredComponent";
import "./RulesToolbox.css";

const Reader = deferredComponent(() => import("../rulesLookup/RulesLookupTool"), "Rules Lawyer");

/** Routes without a surface projection host use the same reader in a native modal. */
export function RulesToolbox({ chooseWorld, requireManagedWorld = false }: {
  chooseWorld?: () => void;
  requireManagedWorld?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const memory = useRef<RulesMemory["current"]>(null);
  const [open, setOpen] = useState(false);
  const { openLedger, ledger } = useLooseEndsToolbox();
  if (requireManagedWorld && !openLedger) return null;
  return <>
    <SurfaceNavbarIconButton icon="toolbox" label="Toolbox" ref={trigger}
      aria-haspopup="dialog" aria-expanded={open} onClick={() => {
        dialog.current?.showModal();
        setOpen(true);
      }} />
    {createPortal(<dialog className="rules-toolbox" aria-label="Toolbox" ref={dialog}
      onClose={() => { setOpen(false); if (!chooseWorld || document.activeElement === document.body) trigger.current?.focus(); }}>
      <header><strong>Rules Lawyer</strong>
        <button type="button" aria-label="Close Toolbox" onClick={() => dialog.current?.close()}>×</button>
      </header>
      {open && openLedger && <nav className="rules-toolbox-tools" aria-label="Toolbox tools">
        <SurfaceNavbarIconButton icon="outline" label={LOOSE_ENDS_TOOLBOX_ITEM.label}
          showLabel aria-haspopup="dialog" onClick={openLedger} />
      </nav>}
      {chooseWorld ? <>
        <p>Choose a World to open its rules and saved rulings.</p>
        <button type="button" onClick={() => { dialog.current?.close(); chooseWorld(); }}>Choose World</button>
      </> : open && <Reader memory={memory} />}
    </dialog>, document.body)}
    {ledger}
  </>;
}
