import { useCallback, useState } from "react";

import { useHostedAuthStatus } from "../../auth/HostedAuthGate";
import { guestBuildActive } from "../../guestWorld/guestBuildSession";
import { useSelectedWorld } from "../../selectedWorld/SelectedWorldContext";
import { deferredComponent } from "../../ui/deferredComponent";

export const LOOSE_ENDS_TOOLBOX_ITEM = { id: "world-loose-ends", label: "Loose ends" };
const LooseEndsDialog = deferredComponent(() => import("./LooseEndsDialog"), LOOSE_ENDS_TOOLBOX_ITEM.label);

export function useLooseEndsToolbox() {
  const world = useSelectedWorld();
  const auth = useHostedAuthStatus();
  const scope = world.kind === "managed" && !guestBuildActive() &&
    (auth.status === "authenticated" || auth.status === "local_operator")
    ? JSON.stringify([world.worldId, auth.subject]) : null;
  const [openedScope, setOpenedScope] = useState<string | null>(null);
  if (openedScope !== null && openedScope !== scope) setOpenedScope(null);

  const openLedger = useCallback(() => setOpenedScope(scope), [scope]);
  const closeLedger = useCallback(() => setOpenedScope(null), []);
  return {
    openLedger: scope ? openLedger : undefined,
    ledger: scope && openedScope === scope && world.kind === "managed"
      ? <LooseEndsDialog worldId={world.worldId} worldName={world.name} onClose={closeLedger} /> : null,
  };
}
