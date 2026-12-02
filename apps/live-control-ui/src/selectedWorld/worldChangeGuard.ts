/** Active, volatile editors can require a save before a World change. */
const guards = new Set<() => boolean>();

export function registerWorldChangeGuard(guard: () => boolean): () => void {
  guards.add(guard);
  return () => { guards.delete(guard); };
}

export function canChangeWorld(): boolean {
  return [...guards].every((guard) => guard());
}
