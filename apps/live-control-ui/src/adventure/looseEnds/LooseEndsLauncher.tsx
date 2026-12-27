import { useRef, useState } from "react";

import { useHostedAuthStatus } from "../../auth/HostedAuthGate";
import { WorkspaceToolbox } from "../../chrome/WorkspacePrimaryNavigation";
import { guestBuildActive } from "../../guestWorld/guestBuildSession";
import { useSelectedWorld } from "../../selectedWorld/SelectedWorldContext";
import { SurfaceNavbarIconButton } from "../../surfaceInteraction/contextHost/SurfaceNavbarIconButton";
import { deferredComponent } from "../../ui/deferredComponent";

const LooseEndsDialog = deferredComponent(() => import("./LooseEndsDialog"), "Loose ends");

function WorldLedgerLauncher({ worldId, name }: { worldId: string; name: string }) {
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  return <>
    <WorkspaceToolbox>
      <SurfaceNavbarIconButton ref={button} icon="outline" label="Loose ends"
        aria-haspopup="dialog" aria-expanded={open} onClick={() => setOpen(true)} />
    </WorkspaceToolbox>
    {open && <LooseEndsDialog worldId={worldId} worldName={name} onClose={() => {
      setOpen(false);
      requestAnimationFrame(() => button.current?.focus());
    }} />}
  </>;
}

export function LooseEndsLauncher() {
  const world = useSelectedWorld();
  const auth = useHostedAuthStatus();
  if (world.kind !== "managed" || guestBuildActive() ||
    (auth.status !== "authenticated" && auth.status !== "local_operator")) return null;
  return <WorldLedgerLauncher key={JSON.stringify([world.worldId, auth.subject])} worldId={world.worldId} name={world.name} />;
}
