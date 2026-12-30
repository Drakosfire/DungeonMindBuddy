// One in-memory clock per locally accepted message. Never attach timings to a
// wire request, saved transcript, provider trace or recovery envelope.
export class WorldReplyTiming {
  private readonly start = performance.now();
  readonly elapsed: Partial<Record<"submit" | "preview" | "first" | "completed" | "saved", number>> = {};

  mark(phase: keyof WorldReplyTiming["elapsed"]) {
    this.elapsed[phase] ??= performance.now() - this.start;
  }
}
