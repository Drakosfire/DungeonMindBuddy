/** A full cycle returns to the source position, even when that turn is
 * skipped. Only a newly processed forward step can advance this clock.
 * Persist it on the effect so a history checkpoint cannot reset it. */
export interface CycleClock {
  remaining_cycles: number;
  awaiting_source: boolean;
}

export function advanceCycle(clock: CycleClock, order: readonly string[], from: string,
  to: string, source: string, wrapped: boolean): CycleClock | null {
  const start = order.indexOf(from);
  const end = order.indexOf(to);
  const at = order.indexOf(source);
  if (start < 0 || end < 0 || at < 0) return clock;
  const crossed = start < end ? start < at && at <= end : start < at || at <= end;
  // An initiative correction can skip an armed position for a whole
  // round. Settle it before opening the next one.
  const due = Number(wrapped && clock.awaiting_source)
    + Number((wrapped || clock.awaiting_source) && crossed);
  if (due >= clock.remaining_cycles) return null;
  return {
    remaining_cycles: clock.remaining_cycles - due,
    awaiting_source: (wrapped || clock.awaiting_source) && !crossed,
  };
}
