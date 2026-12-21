/** Local fictional order. An insertion occupies the gap following a recorded
 * event. Its id survives a correction to its order within that gap. */
export interface Position {
  stream_id?: string;
  tick_id: string;
  position: number;
  insertion?: {id: string; order: number};
}
export interface Anchor {
  stream_id: string;
  parent?: string;
  start: Position;
  kind: 'point' | 'interval';
  stop?: Position;
}
export interface Tick {
  stream_id: string;
  tick_id: string;
  position: number;
  cause_id: string;
  kind: string;
  subject_id?: string;
  context?: {turn_id?: string; round_id?: number};
}
export interface Subscription {
  step_id: string;
  kind: string;
  selector: 'affected' | 'source' | 'all' | 'instance';
  first: 'next_match' | 'also_now';
  mode: 'passive' | 'optional' | 'advisory' | 'required';
  termination: 'none' | 'recipient' | 'instance';
}
export type OccurrenceKey = readonly [string, string, string, string, string];
export type Occurrence = {
  key: OccurrenceKey;
  status: 'pending' | 'resolved' | 'cancelled' | 'assumed' | 'skipped';
};

function identifier(id: string) {
  if (!id.trim()) throw new Error('Missing mechanical identity.');
  return id;
}

function index(n: number) {
  if (!Number.isSafeInteger(n) || n < 1) throw new Error('Invalid mechanical position.');
  return n;
}

function compare(a: Position, b: Position) {
  for (const p of [a,b]) {
    identifier(p.tick_id);
    index(p.position);
    if (p.insertion) {
      identifier(p.insertion.id);
      index(p.insertion.order);
    }
  }
  if ((a.position === b.position) !== (a.tick_id === b.tick_id))
    throw new Error('Conflicting mechanical positions.');
  if (a.position !== b.position) return a.position - b.position;
  const offset = (a.insertion?.order ?? 0) - (b.insertion?.order ?? 0);
  if ((offset === 0) !== (a.insertion?.id === b.insertion?.id))
    throw new Error('Conflicting insertion order.');
  return offset;
}

export function contains(anchor: Anchor, stream: string, at: Position) {
  if (identifier(anchor.stream_id) !== identifier(stream))
    throw new Error('Unrelated fictional timelines.');
  for (const point of [anchor.start, anchor.stop, at]) {
    if (point?.stream_id !== undefined && point.stream_id !== stream)
      throw new Error("Unrelated fictional timelines.");
  }
  const delta = compare(at, anchor.start);
  if (anchor.kind === 'point') {
    if (anchor.stop) throw new Error('A point cannot have an end.');
    return delta === 0;
  }
  if (anchor.stop && compare(anchor.start, anchor.stop) > 0)
    throw new Error('Reversed mechanical interval.');
  return delta >= 0 && (!anchor.stop || compare(at, anchor.stop) < 0);
}

/** A retry must supply the original cause, ordinal and position. Multiple
 * turns by one subject have separate causes, even within one round. */
export function tick(input: Omit<Tick,'tick_id'>, ordinal = 0): Tick {
  index(input.position);
  identifier(input.stream_id);
  index(ordinal + 1);
  return {...input, tick_id: JSON.stringify([identifier(input.cause_id), identifier(input.kind), ordinal])};
}

export function occurrences(event: Tick, interval: Anchor, instance: string,
    step: Subscription, source: string | undefined, recipients: readonly string[]): OccurrenceKey[] {
  if (interval.kind !== 'interval') throw new Error('An effect requires an interval.');
  if (!contains(interval, event.stream_id, event)) return [];
  const applied = event.kind === 'effect.applied';
  if (applied && event.subject_id !== instance) return [];
  if (event.kind !== step.kind && !(applied && step.first === 'also_now')) return [];
  if (!applied && step.selector === 'source' && (!source || source !== event.subject_id)) return [];
  if (!applied && step.selector === 'instance' && instance !== event.subject_id) return [];
  const keys: OccurrenceKey[] = [];
  for (const id of new Set(recipients)) {
    if (!applied && step.selector === 'affected' && id !== event.subject_id) continue;
    keys.push([event.stream_id, identifier(instance), identifier(step.step_id), event.tick_id, identifier(id)]);
  }
  return keys;
}
