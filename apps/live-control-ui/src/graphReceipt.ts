// The conversation and Graph are sibling hosts. Share only a freshness signal.
const changes = new EventTarget();

export function observeGraphReceipt(world: string, turn: string, undone: boolean | undefined) {
  changes.dispatchEvent(new CustomEvent("change", { detail: { world, turn, undone } }));
}

export function watchGraphReceipts(world: string, invalidate: () => void) {
  const seen = new Map<string, boolean>();
  function changed(event: Event) {
    const receipt = (event as CustomEvent<{ world: string; turn: string; undone: boolean | undefined }>).detail;
    if (receipt.world !== world) return;
    if (receipt.undone !== undefined) {
      const previous = seen.get(receipt.turn);
      if (previous || previous === receipt.undone) return;
      seen.set(receipt.turn, receipt.undone);
    }
    invalidate();
  }
  changes.addEventListener("change", changed);
  return () => changes.removeEventListener("change", changed);
}
