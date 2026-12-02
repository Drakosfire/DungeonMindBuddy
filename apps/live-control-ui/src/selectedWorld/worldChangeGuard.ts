/** Active PDF reviews can require a save before a World or header surface change. */
const guards = new Set<() => boolean>();

export function registerWorldChangeGuard(guard: () => boolean): () => void {
  guards.add(guard);
  return () => { guards.delete(guard); };
}

export function canChangeWorld(): boolean {
  return [...guards].every((guard) => guard());
}
