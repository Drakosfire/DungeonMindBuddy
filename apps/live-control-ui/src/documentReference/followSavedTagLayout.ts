/** Keep a saved tag in view while media above it is loading. */
export function followSavedTagLayout(content: HTMLElement, interaction: HTMLElement, reveal: () => void) {
  if (typeof ResizeObserver === 'undefined') return;
  const observer = new ResizeObserver(reveal);
  observer.observe(content);
  const events = ['wheel', 'pointerdown', 'touchstart', 'keydown'] as const;
  const stop = () => {
    observer.disconnect();
    for (const event of events) interaction.removeEventListener(event, stop);
  };
  for (const event of events) interaction.addEventListener(event, stop, { passive: true });
  return stop;
}
