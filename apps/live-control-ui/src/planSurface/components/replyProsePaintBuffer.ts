type ReplyDelta = { text: string; sequence: number };

/** Publish the first readable delta promptly, then combine deltas before each paint. */
export function createReplyProsePaintBuffer(publish: (delta: ReplyDelta) => void) {
  let pending: ReplyDelta | null = null;
  let frame: number | null = null;
  let started = false;
  let closed = false;

  function flush() {
    frame = null;
    if (!pending) return;
    const delta = pending;
    pending = null;
    publish(delta);
  }

  return {
    append(delta: ReplyDelta) {
      if (closed) return;
      pending = { text: (pending?.text ?? "") + delta.text, sequence: delta.sequence };
      if (!started) {
        if (!pending.text.trim()) return;
        started = true;
        flush();
      } else if (frame === null) {
        frame = requestAnimationFrame(flush);
      }
    },
    close(keepPreview: boolean) {
      closed = true;
      if (frame !== null) cancelAnimationFrame(frame);
      if (keepPreview && started) flush();
      pending = null;
      frame = null;
    },
  };
}
