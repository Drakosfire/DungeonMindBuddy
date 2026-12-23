/** A full cycle returns to the source position, even when that turn is
 * skipped. Only a newly processed forward step can advance this clock.
 * Persist it on the effect so a history checkpoint cannot reset it. */
export interface CycleClock {
  remaining_cycles: number;
  awaiting_source: boolean;
}

export function advanceCycle(clock: CycleClock, order: readonly string[], from: string,
  to: string, source: string, wrapped: boolean, anchor: string | null): CycleClock | null {
  const start = order.indexOf(from);
  const end = order.indexOf(to);
  const at = order.indexOf(source);
  if (start < 0 || end < 0 || at < 0) return clock;
  const crossed = start < end ? start < at && at <= end : start < at || at <= end;
  // A skip can cross the source *before* crossing the round anchor.
  // In that case the old cycle settles and the new one stays armed.
  const anchorAt = anchor === null ? -1 : order.indexOf(anchor);
  const distance = (i: number) => (i - start + order.length) % order.length || order.length;
  const newCycleCrossing = crossed && wrapped && anchorAt >= 0 && distance(at) >= distance(anchorAt);
  const due = newCycleCrossing || (clock.awaiting_source && (crossed || wrapped));
  if (due && clock.remaining_cycles === 1) return null;
  return {
    remaining_cycles: clock.remaining_cycles - Number(due),
    awaiting_source: wrapped ? !newCycleCrossing : clock.awaiting_source && !crossed,
  };
}
