import { startReadWave } from "../api/inFlightReads";
import { WORLD_CATALOG_CHANGED } from "./worldSelectionNavigation";

// One endpoint per tab. BroadcastChannel excludes the sender, including
// when several catalog views in this tab share the same endpoint.
let channel: BroadcastChannel | undefined;
const listeners = new Set<() => void>();

export function watchPeerCatalog(refresh: () => void) {
  try {
    if (!channel) {
      channel = new BroadcastChannel(WORLD_CATALOG_CHANGED);
      channel.onmessage = event => {
        if (event.data !== "refresh") return;
        startReadWave();
        listeners.forEach(listener => listener());
      };
    }
  } catch { return; } // Opening a picker still reads the catalog without channel support.
  listeners.add(refresh);
  return () => {
    listeners.delete(refresh);
    if (!listeners.size) {
      channel?.close();
      channel = undefined;
    }
  };
}

export function watchWorldCatalog(refresh: () => void) {
  const stop = watchPeerCatalog(refresh);
  window.addEventListener(WORLD_CATALOG_CHANGED, refresh);
  return () => {
    stop?.();
    window.removeEventListener(WORLD_CATALOG_CHANGED, refresh);
  };
}

export function announceWorldRemoval() {
  // Only a hint. Each recipient rechecks its own authenticated catalog.
  try { channel?.postMessage("refresh"); } catch { /* Optional peer delivery. */ }
  window.dispatchEvent(new Event(WORLD_CATALOG_CHANGED));
}
