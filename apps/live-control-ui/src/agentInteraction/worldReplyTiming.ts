// One in-memory clock per locally accepted message. Never attach timings to a
// wire request, saved transcript, provider trace or recovery envelope.
export class WorldReplyTiming {
  private readonly start = performance.now();
  private readonly listeners = new Set<() => void>();
  subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => { this.listeners.delete(listener); };
  };
  snapshot = () => this.elapsed;
  elapsed: Partial<Record<"submit" | "preview" | "first" | "completed" | "saved", number>> = {};

  mark(phase: keyof WorldReplyTiming["elapsed"]) {
    if (this.elapsed[phase] !== undefined) return;
    this.elapsed = {...this.elapsed, [phase]:performance.now() - this.start};
    this.listeners.forEach(listener => listener());
  }
}
