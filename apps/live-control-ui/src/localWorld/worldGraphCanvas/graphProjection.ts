import type {
  LocalObjectId,
  LocalWorldObject,
  LocalWorldRecord,
  LocalWorldRelationship,
} from "../localWorldRepository";

export const DEFAULT_GRAPH_LIMITS = Object.freeze({ nodes: 48, edges: 96 });
export const MAX_GRAPH_LIMITS = Object.freeze({ nodes: 512, edges: 1024 });
const MAX_GRAPH_COORDINATE = 6000;
const MAX_ENDPOINT_DIAGNOSTICS = 12;

export interface ProjectedGraphNode {
  readonly id: LocalWorldObject["id"];
  readonly name: string;
  readonly kind: string;
  readonly x: number;
  readonly y: number;
  readonly object: LocalWorldObject;
  readonly relationshipCount: number;
}

export interface ProjectedGraphEdge {
  readonly id: LocalWorldRelationship["id"];
  readonly fromObjectId: LocalWorldObject["id"];
  readonly toObjectId: LocalWorldObject["id"];
  readonly kind: string;
  readonly relationship: LocalWorldRelationship;
}

export interface GraphProjection {
  readonly nodes: readonly ProjectedGraphNode[];
  readonly edges: readonly ProjectedGraphEdge[];
  readonly diagnostics: readonly string[];
  readonly omittedNodes: number;
  readonly hiddenUnconnectedNodes: number;
  readonly omittedEdges: number;
  readonly hiddenRelationships: number;
  readonly invalidRelationships: number;
  readonly omittedDiagnostics: number;
}

export interface GraphProjectionOptions {
  /** Overview ignores budgets; an explicit focus still uses bounded exploration. */
  readonly fullCorpus?: boolean;
  /** Explicit compact overview. Focus continues to use its own neighborhood budget. */
  readonly compactOverview?: boolean;
  /** Hide zero-degree objects except explicit focus/reveal IDs. */
  readonly showUnconnected?: boolean;
  readonly revealObjectIds?: readonly LocalWorldObject["id"][];
  /** World-local fallbacks; persisted positions always win. */
  readonly fallbackPositions?: GraphFallbackPositions;
  readonly maxNodes?: number;
  readonly maxEdges?: number;
  readonly focusObjectId?: LocalWorldObject["id"] | null;
  /** The caller will arrange the visible neighborhood without overview coordinates. */
  readonly useRadialFocusLayout?: boolean;
  readonly neighborhoodDepth?: number;
  readonly hiddenKinds?: ReadonlySet<string>;
  readonly retainedSelectionId?: LocalObjectId;
  readonly previewObjectId?: LocalObjectId;
}

function boundedLimit(value: number | undefined, ceiling: number): number {
  if (value === undefined || !Number.isFinite(value)) return ceiling;
  return Math.max(0, Math.min(ceiling, Math.floor(value)));
}

function initialPosition(index: number, total: number): { x: number; y: number } {
  const columns = total <= 4 ? 2 : Math.ceil(Math.sqrt(total));
  return { x: 80 + (index % columns) * 520, y: 80 + Math.floor(index / columns) * 300 };
}

/** Full loaded-snapshot index. Visibility is not endpoint integrity. */
export interface LocalWorldGraphIndex {
  readonly snapshot: LocalWorldRecord["snapshot"];
  readonly objects: ReadonlyMap<LocalWorldObject["id"], LocalWorldObject>;
  readonly neighbors: ReadonlyMap<LocalWorldObject["id"], readonly LocalWorldObject["id"][]>;
  readonly outgoingRelationshipOffsets: ReadonlyMap<LocalWorldObject["id"], readonly number[]>;
  readonly validRelationships: readonly LocalWorldRelationship[];
  readonly relationshipCounts: ReadonlyMap<LocalWorldObject["id"], number>;
  readonly diagnostics: readonly string[];
  readonly invalidRelationships: number;
}

const orderedNeighbors = new WeakMap<readonly LocalWorldObject["id"][], readonly LocalWorldObject["id"][]>();

function lexicographicNeighbors(neighbors: readonly LocalWorldObject["id"][]): readonly LocalWorldObject["id"][] {
  const cached = orderedNeighbors.get(neighbors);
  if (cached) return cached;
  const sorted = [...neighbors].sort();
  orderedNeighbors.set(neighbors, sorted);
  return sorted;
}

function endpointsStillPresent(index: LocalWorldGraphIndex, objects: LocalWorldGraphIndex["objects"]): boolean {
  if (objects === index.objects) return true;
  // An earlier invalid edge might become valid when an object is added.
  if (index.invalidRelationships) return false;
  for (const id of index.neighbors.keys()) {
    if (!objects.has(id)) return false;
  }
  return true;
}

export function indexLocalWorldGraph(
  snapshot: LocalWorldRecord["snapshot"],
  previous?: LocalWorldGraphIndex,
): LocalWorldGraphIndex {
  const prior = previous?.snapshot.worldId === snapshot.worldId ? previous : undefined;
  const objects = prior?.snapshot.objects === snapshot.objects
    ? prior.objects : new Map(snapshot.objects.map(object => [object.id, object]));
  if (prior?.snapshot.relationships === snapshot.relationships && endpointsStillPresent(prior, objects)) {
    const relationshipCounts = objects === prior.objects ? prior.relationshipCounts
      : new Map([...objects.keys()].map(id => [id, prior.relationshipCounts.get(id) ?? 0]));
    return { ...prior, snapshot, objects, relationshipCounts };
  }
  const neighbors = new Map<LocalWorldObject["id"], LocalWorldObject["id"][]>();
  const outgoingRelationshipOffsets = new Map<LocalWorldObject["id"], number[]>();
  const validRelationships: LocalWorldRelationship[] = [];
  const incidentIds = new Map([...objects.keys()].map(id => [id, new Set<LocalWorldRelationship["id"]>()]));
  const diagnostics: string[] = [];
  let invalidRelationships = 0;
  for (const relationship of snapshot.relationships) {
    if (!objects.has(relationship.fromObjectId) || !objects.has(relationship.toObjectId)) {
      invalidRelationships += 1;
      if (diagnostics.length < MAX_ENDPOINT_DIAGNOSTICS) {
        diagnostics.push(`Relationship ${relationship.id} refers to an object absent from the loaded graph and was not rendered.`);
      }
      continue;
    }
    const outgoing = outgoingRelationshipOffsets.get(relationship.fromObjectId);
    if (outgoing) outgoing.push(validRelationships.length);
    else outgoingRelationshipOffsets.set(relationship.fromObjectId, [validRelationships.length]);
    validRelationships.push(relationship);
    incidentIds.get(relationship.fromObjectId)!.add(relationship.id);
    incidentIds.get(relationship.toObjectId)!.add(relationship.id);
    for (const [source, target] of [[relationship.fromObjectId, relationship.toObjectId], [relationship.toObjectId, relationship.fromObjectId]]) {
      const adjacent = neighbors.get(source);
      if (adjacent) adjacent.push(target);
      else neighbors.set(source, [target]);
    }
  }
  const relationshipCounts = new Map([...incidentIds].map(([id, incident]) => [id, incident.size]));
  return { snapshot, objects, neighbors, outgoingRelationshipOffsets, validRelationships, relationshipCounts, diagnostics, invalidRelationships };
}

export type GraphFallbackPositions = ReadonlyMap<LocalWorldObject["id"], Readonly<{ x: number; y: number }>>;

function coordinate(value: number): number {
  return Math.max(0, Math.min(MAX_GRAPH_COORDINATE, value));
}

export function graphBubbleRadius(count: number): number {
  const degree = Number.isFinite(count) ? Math.max(0, count) : count === Infinity ? 40 : 0;
  return degree === 0 ? 18 : 24 * Math.sqrt(Math.min(degree, 40));
}

export interface GraphFallbackOptions {
  readonly savedPositions?: Readonly<Record<string, Readonly<{ x: number; y: number }>>>;
  readonly reuseConnected?: { readonly previous?: GraphFallbackPositions };
}

type ConnectedPlacement = {
  readonly worldId: LocalWorldGraphIndex["snapshot"]["worldId"];
  readonly neighbors: LocalWorldGraphIndex["neighbors"];
  readonly relationshipCounts: LocalWorldGraphIndex["relationshipCounts"];
  readonly count: number;
  readonly pins: GraphFallbackPositions;
  readonly positions: GraphFallbackPositions;
};

const connectedPlacements = new WeakMap<GraphFallbackPositions, ConnectedPlacement>();

function samePins(previous: GraphFallbackPositions, current: GraphFallbackPositions): boolean {
  if (previous.size !== current.size) return false;
  for (const [id, point] of current) {
    const prior = previous.get(id);
    if (prior?.x !== point.x || prior.y !== point.y) return false;
  }
  return true;
}

/** Packing uses undirected adjacency, distinct relationship counts and saved coordinates.
 * Keep only those inputs, so comparisons never retain an old snapshot or serialize edges.
 */
export type PackingInputs = Pick<LocalWorldGraphIndex, "neighbors" | "relationshipCounts"> & {
  worldId: LocalWorldRecord["snapshot"]["worldId"];
  pins: LocalWorldRecord["layout"]["positions"];
};

export function samePackingInputs(a: PackingInputs, b: PackingInputs): boolean {
  if (a.worldId !== b.worldId || a.relationshipCounts.size !== b.relationshipCounts.size) return false;
  for (const [id, count] of a.relationshipCounts) {
    if (b.relationshipCounts.get(id) !== count) return false;
    if (a.pins !== b.pins && (a.pins[id]?.x !== b.pins[id]?.x || a.pins[id]?.y !== b.pins[id]?.y)) return false;
    const left = a.neighbors.get(id), right = b.neighbors.get(id);
    if (left === right) continue;
    if (!left || !right || left.length !== right.length) return false;
    if (left.every((neighbor, i) => neighbor === right[i])) continue;
    const sorted = lexicographicNeighbors(right);
    if (!lexicographicNeighbors(left).every((neighbor, i) => neighbor === sorted[i])) return false;
  }
  return true;
}

/**
 * Deterministic, one-shot packing around real hubs. Pins are fixed obstacles;
 * unpinned objects adapt to topology/radius/pin changes, not previous animation
 * state. The caller caches by those inputs, independently of camera/selection.
 * Candidate work is bounded. At extreme density or conflicting pins, finite
 * coordinates/identity take precedence over an impossible separation guarantee.
 */
export function createGraphFallbackPositions(
  index: LocalWorldGraphIndex,
  options: GraphFallbackOptions = {},
): GraphFallbackPositions {
  type Id = LocalWorldObject["id"];
  type Point = { x: number; y: number };
  type Bubble = Point & { radius: number; id: Id };
  type Bucket = {
    bubbles: Bubble[];
    maxRadius: number;
    minX: number;
    maxX: number;
    minY: number;
    maxY: number;
  };
  const ids = [...index.objects.keys()].sort();
  const degree = (id: Id) => index.relationshipCounts.get(id) ?? 0;
  const radius = (id: Id) => graphBubbleRadius(degree(id));
  const connected: Id[] = [];
  const isolated: Id[] = [];
  const pins = new Map<Id, Point>();
  for (const id of ids) {
    if (degree(id)) connected.push(id);
    else isolated.push(id);
    const pin = options.savedPositions?.[id];
    if (pin && Number.isFinite(pin.x) && Number.isFinite(pin.y)) {
      pins.set(id, { x: coordinate(pin.x), y: coordinate(pin.y) });
    }
  }
  const previous = options.reuseConnected?.previous;
  const candidate = previous && connectedPlacements.get(previous);
  const retained = candidate
    && candidate.worldId === index.snapshot.worldId
    && candidate.neighbors === index.neighbors
    && candidate.count === connected.length
    && connected.every(id => candidate.relationshipCounts.get(id) === degree(id))
    && samePins(candidate.pins, pins) ? candidate : undefined;
  const result = new Map<Id, Point>();
  const buckets: Array<Bucket | undefined> = [];
  const cell = 96;
  // Keep a conservative maximum while a bubble is temporarily removed during settling.
  let maximumOccupiedRadius = 0;
  const bucketStride = Math.floor(MAX_GRAPH_COORDINATE / cell) + 1;
  const key = (x: number, y: number) => x * bucketStride + y;
  function occupy(id: Id, point: Point) {
    result.set(id, point);
    const k = key(Math.floor(point.x / cell), Math.floor(point.y / cell));
    const r = radius(id);
    maximumOccupiedRadius = Math.max(maximumOccupiedRadius, r);
    const bubble = { ...point, radius: r, id };
    const bucket = buckets[k];
    if (bucket?.bubbles.length) {
      bucket.bubbles.push(bubble);
      bucket.maxRadius = Math.max(bucket.maxRadius, r);
      bucket.minX = Math.min(bucket.minX, point.x);
      bucket.maxX = Math.max(bucket.maxX, point.x);
      bucket.minY = Math.min(bucket.minY, point.y);
      bucket.maxY = Math.max(bucket.maxY, point.y);
    } else {
      buckets[k] = { bubbles: [bubble], maxRadius: r, minX: point.x, maxX: point.x, minY: point.y, maxY: point.y };
    }
  }
  // A short phrase needs 40 units plus endpoint padding. Taper the extra
  // clearance as connected graphs grow, keeping large overviews compact.
  const edgeGap = 4 + Math.min(60, Math.max(0, 32 - connected.length) * 3);
  function overlapsBucket(point: Point, r: number, nearby: Bucket | undefined, neighbors?: readonly Id[]): boolean {
    if (!nearby?.bubbles.length) return false;
    // An enclosing rectangle and the largest occupied radius can only
    // overestimate this bucket's collision reach.
    const dx = Math.max(nearby.minX - point.x, 0, point.x - nearby.maxX);
    const dy = Math.max(nearby.minY - point.y, 0, point.y - nearby.maxY);
    const bound = r + nearby.maxRadius + (neighbors ? edgeGap : 4);
    if (dx * dx + dy * dy >= bound * bound) return false;
    for (const other of nearby.bubbles) {
      const gap = neighbors?.includes(other.id) ? edgeGap : 4;
      if ((point.x - other.x) ** 2 + (point.y - other.y) ** 2 < (r + other.radius + gap) ** 2 - 1e-7) return true;
    }
    return false;
  }
  function available(point: Point, r: number, adjacent?: readonly Id[]): boolean {
    if (point.x < 0 || point.y < 0 || point.x > MAX_GRAPH_COORDINATE || point.y > MAX_GRAPH_COORDINATE) return false;
    // Dense placements often collide within their own cell.
    const neighbors = edgeGap > 4 ? adjacent : undefined;
    const center = key(Math.floor(point.x / cell), Math.floor(point.y / cell));
    if (overlapsBucket(point, r, buckets[center], neighbors)) return false;
    const reach = r + maximumOccupiedRadius + (neighbors ? edgeGap : 4);
    const minX = Math.floor(Math.max(0, point.x - reach) / cell);
    const maxX = Math.floor(Math.min(MAX_GRAPH_COORDINATE, point.x + reach) / cell);
    const minY = Math.floor(Math.max(0, point.y - reach) / cell);
    const maxY = Math.floor(Math.min(MAX_GRAPH_COORDINATE, point.y + reach) / cell);
    for (let x = minX; x <= maxX; x += 1) {
      for (let y = minY; y <= maxY; y += 1) {
        const cellKey = key(x, y);
        if (cellKey !== center && overlapsBucket(point, r, buckets[cellKey], neighbors)) return false;
      }
    }
    return true;
  }
  // A separate monotonic emergency grid bounds work even for exhausted domains.
  let emergencyCursor = 0;
  const emergencyColumns = Math.max(2, Math.ceil(Math.sqrt(ids.length)));
  function emergency(): Point {
    const slot = emergencyCursor++;
    return { x: 40 + (slot % emergencyColumns) * 5920 / emergencyColumns,
      y: 40 + Math.floor(slot / emergencyColumns) * 5920 / emergencyColumns };
  }
  function packConnected() {
    const rank = (a: Id, b: Id) => degree(b) - degree(a) || (a < b ? -1 : a > b ? 1 : 0);
    const adjacency = new Map(connected.map(id => [id, [...new Set(index.neighbors.get(id) ?? [])].filter(other => other !== id).sort(rank)]));
    const visited = new Set<Id>();
    const groups: Id[][] = [];
    for (const id of connected) {
      if (visited.has(id)) continue;
      const component = [id];
      visited.add(id);
      for (let cursor = 0; cursor < component.length; cursor += 1) {
        for (const neighbor of adjacency.get(component[cursor])!) {
          if (!visited.has(neighbor)) { visited.add(neighbor); component.push(neighbor); }
        }
      }
      component.sort(rank);
      const ordered = [component[0]];
      const discovered = new Set(ordered);
      for (let cursor = 0; cursor < ordered.length; cursor += 1) {
        for (const neighbor of adjacency.get(ordered[cursor])!) {
          if (!discovered.has(neighbor)) { discovered.add(neighbor); ordered.push(neighbor); }
        }
      }
      groups.push(ordered);
    }
    groups.sort((a, b) => b.length - a.length || rank(a[0], b[0]));
    let rootCursor = 0;
    const origin = { x: 640, y: 640 };
    const maximumRootDistance = Math.hypot(
      Math.max(origin.x, MAX_GRAPH_COORDINATE - origin.x),
      Math.max(origin.y, MAX_GRAPH_COORDINATE - origin.y),
    );
    function placeRoot(id: Id): Point {
      const r = radius(id);
      const adjacent = adjacency.get(id);
      for (let attempt = 0; attempt < 2048; attempt += 1) {
        const slot = rootCursor++;
        const distance = 70 * Math.sqrt(slot);
        // Beyond the furthest corner, every subsequent point is outside the domain.
        // Leave one coordinate unit for floating-point rounding.
        if (distance > maximumRootDistance + 1) break;
        const angle = slot * 2.399963229728653;
        const point = { x: origin.x + distance * Math.cos(angle), y: origin.y + distance * Math.sin(angle) };
        if (available(point, r, adjacent)) return point;
      }
      return emergency();
    }
    const cosine = new Float64Array(48);
    const sine = new Float64Array(48);
    for (const group of groups) {
      const rootId = group[0];
      if (!result.has(rootId)) occupy(rootId, placeRoot(rootId));
      const root = result.get(rootId)!;
      for (const id of group.slice(1)) {
        if (result.has(id)) continue;
        const adjacent = adjacency.get(id)!;
        const neighbors = adjacent.filter(other => result.has(other));
        const scoringPoints = neighbors.slice(0, 32).map(other => result.get(other)!);
        const anchorId = neighbors[0] ?? rootId;
        const anchor = result.get(anchorId)!;
        const r = radius(id);
        const anchorRadius = radius(anchorId);
        const outward = Math.atan2(anchor.y - root.y, anchor.x - root.x);
        let chosen: Point | undefined;
        for (let shell = 0; shell < 16 && !chosen; shell += 1) {
          const distance = r + anchorRadius + (edgeGap + 0.1) + shell * 12;
          let best = Infinity;
          for (let step = 0; step < 48; step += 1) {
            if (shell === 0) {
              const angle = outward + step * 2 * Math.PI / 48;
              cosine[step] = Math.cos(angle);
              sine[step] = Math.sin(angle);
            }
            const point = { x: anchor.x + distance * cosine[step], y: anchor.y + distance * sine[step] };
            if (!available(point, r, adjacent)) continue;
            // All admitted neighbors contribute, with bounded work for dense hubs.
            let score = 0;
            for (const other of scoringPoints) {
              score += (point.x - other.x) ** 2 + (point.y - other.y) ** 2;
            }
            score += 0.02 * ((point.x - root.x) ** 2 + (point.y - root.y) ** 2);
            if (score < best) { best = score; chosen = point; }
          }
        }
        occupy(id, chosen ?? placeRoot(id));
      }
    }
    // Bounded settling pulls each real component inward without moving pins or
    // sacrificing radius separation. Rebuild only affected spatial-hash buckets.
    for (let pass = 0; pass < 24; pass += 1) {
      let moved = false;
      for (const group of groups) {
        const root = result.get(group[0])!;
        for (const id of group.slice(1).reverse()) {
          if (pins.has(id)) continue;
          const point = result.get(id)!;
          const distance = Math.hypot(point.x - root.x, point.y - root.y);
          if (distance < 1) continue;
          const oldKey = key(Math.floor(point.x / cell), Math.floor(point.y / cell));
          const previousBucket = buckets[oldKey]!;
          // Bounds can remain wider after a move. Exact tests use the live bubbles.
          previousBucket.bubbles = previousBucket.bubbles.filter(bubble => bubble.id !== id);
          let settled = point;
          const adjacent = adjacency.get(id);
          for (const step of [32, 16, 8, 4]) {
            if (step >= distance) continue;
            const candidate = { x: point.x + (root.x - point.x) * step / distance, y: point.y + (root.y - point.y) * step / distance };
            if (available(candidate, radius(id), adjacent)) { settled = candidate; moved = true; break; }
          }
          occupy(id, settled);
        }
      }
      if (!moved) break;
    }
  }

  if (retained) {
    for (const [id, point] of retained.positions) occupy(id, point);
  } else {
    for (const [id, point] of pins) occupy(id, point);
    packConnected();
  }
  // The emergency grid depends on total graph size. Capture only a prefix that
  // never used it, and leave isolate placement to the current snapshot.
  if (options.reuseConnected && emergencyCursor === 0) {
    connectedPlacements.set(result, retained ?? {
      worldId: index.snapshot.worldId, neighbors: index.neighbors,
      relationshipCounts: index.relationshipCounts, count: connected.length,
      pins, positions: new Map(result),
    });
  }

  // Isolates do not set connected-component spacing or placement. Their own
  // revealable band follows the connected bubbles; extreme counts shrink it.
  if (!isolated.length) return result;
  let connectedBottom = 0, left = Infinity, right = -Infinity;
  let remaining = isolated.length;
  for (const [id, point] of result) {
    if (!degree(id)) {
      remaining--;
      continue;
    }
    const r = radius(id);
    connectedBottom = Math.max(connectedBottom, point.y + r);
    left = Math.min(left, point.x - r);
    right = Math.max(right, point.x + r);
  }
  if (!remaining) return result;
  const top = connectedBottom ? Math.min(5700, connectedBottom + 56) : 100;
  const height = MAX_GRAPH_COORDINATE - top - 40;
  const count = connectedBottom ? remaining : isolated.length;
  // The connected graph already occupies the upper part of the viewport.
  // Prefer a wide band below it, but never shrink spacing to gain width.
  const domainColumns = Math.ceil(Math.sqrt(count * 5920 / height));
  const bandColumns = connectedBottom ? Math.min(Math.floor(5920 / 42), Math.ceil(Math.sqrt(count * 3))) : 0;
  const columns = Math.min(count, Math.max(domainColumns, bandColumns));
  const rows = Math.ceil(count / columns);
  const spacing = Math.min(42, 5920 / columns, height / rows);
  // Align the band with the connected graph while retaining the canvas margins.
  const width = (columns - 1) * spacing;
  const startX = connectedBottom
    ? Math.max(40, Math.min(MAX_GRAPH_COORDINATE - 40 - width, (left + right - width) / 2))
    : 40;
  let isolateCursor = 0;
  for (const id of isolated) {
    if (result.has(id)) continue;
    let point: Point = emergency();
    for (let attempt = 0; attempt < 64; attempt += 1) {
      const slot = isolateCursor++;
      const candidate = { x: startX + (slot % columns) * spacing, y: top + Math.floor(slot / columns) * spacing };
      if (candidate.y > MAX_GRAPH_COORDINATE) break;
      point = candidate;
      if (spacing < 40 || available(candidate, radius(id))) break;
    }
    occupy(id, point);
  }
  return result;
}

export function projectLocalWorldGraph(
  record: Pick<LocalWorldRecord, "snapshot" | "layout">,
  options: GraphProjectionOptions = {},
  suppliedIndex?: LocalWorldGraphIndex,
): GraphProjection {
  const maxNodes = options.maxNodes === undefined ? DEFAULT_GRAPH_LIMITS.nodes : boundedLimit(options.maxNodes, MAX_GRAPH_LIMITS.nodes);
  const maxEdges = options.maxEdges === undefined ? DEFAULT_GRAPH_LIMITS.edges : boundedLimit(options.maxEdges, MAX_GRAPH_LIMITS.edges);
  // Reject an accidentally retained index from an older World/revision.
  const index = suppliedIndex?.snapshot === record.snapshot ? suppliedIndex : indexLocalWorldGraph(record.snapshot);
  const isVisibleKind = (object: LocalWorldObject) =>
    object.id === options.retainedSelectionId || object.id === options.previewObjectId || !options.hiddenKinds?.has(object.kind);
  const objects = options.hiddenKinds?.size ? record.snapshot.objects.filter(isVisibleKind) : record.snapshot.objects;
  const focused = Boolean(options.focusObjectId && index.objects.has(options.focusObjectId));
  const compactOverview = options.compactOverview && !focused;
  const fullOverview = options.fullCorpus && !focused && !compactOverview;
  const useOverviewPositions = options.fullCorpus && !(focused && options.useRadialFocusLayout);
  const retainedPositions = useOverviewPositions ? options.fallbackPositions : undefined;
  let generatedPositions: GraphFallbackPositions | undefined;
  const focusId = options.focusObjectId;
  const useNeighborhood = maxNodes > 0 && focusId && focused;
  const revealedIds = new Set(options.revealObjectIds ?? []);
  const isEligible = (object: LocalWorldObject) =>
    (index.relationshipCounts.get(object.id) ?? 0) > 0 || revealedIds.has(object.id) || (focused && object.id === focusId);
  let eligibleCount: number;
  let visibleObjects: readonly LocalWorldObject[];
  if (useNeighborhood) {
    eligibleCount = options.showUnconnected === false
      ? objects.reduce((count, object) => count + Number(isEligible(object)), 0)
      : objects.length;
    const depthLimit = boundedLimit(options.neighborhoodDepth ?? 1, objects.length);
    const queue = [{ id: focusId, depth: 0 }];
    const visited = new Set([focusId]);
    let visibleCount = Number(isVisibleKind(index.objects.get(focusId)!));
    for (let cursor = 0; cursor < queue.length && visibleCount < maxNodes; cursor += 1) {
      const { id, depth } = queue[cursor];
      if (depth >= depthLimit) continue;
      const neighbors = index.neighbors.get(id);
      if (!neighbors) continue;
      for (const neighbor of options.fullCorpus ? lexicographicNeighbors(neighbors) : neighbors) {
        if (visited.has(neighbor)) continue;
        visited.add(neighbor);
        queue.push({ id: neighbor, depth: depth + 1 });
        if (isVisibleKind(index.objects.get(neighbor)!)) visibleCount += 1;
        if (visibleCount >= maxNodes) break;
      }
    }
    visibleObjects = queue.map(({ id }) => index.objects.get(id)!).filter(isVisibleKind);
  } else {
    const eligibleObjects = options.showUnconnected === false ? objects.filter(isEligible) : objects;
    eligibleCount = eligibleObjects.length;
    if (compactOverview && eligibleObjects.length > 64) {
      type Id = LocalWorldObject["id"];
      const compare = (a: Id, b: Id) =>
        (index.relationshipCounts.get(b) ?? 0) - (index.relationshipCounts.get(a) ?? 0) || a.localeCompare(b);
      const ranked = eligibleObjects.map(({ id }) => id).sort(compare);
      const eligibleIds = new Set(ranked);
      const limit = Math.min(64, maxNodes);
      const picked = new Set([...revealedIds].filter(id => eligibleIds.has(id)).slice(0, limit));
      for (const id of ranked) {
        if (picked.size >= limit) break;
        if (picked.has(id)) continue;
        picked.add(id);
        const neighbors = [...new Set(index.neighbors.get(id) ?? [])].filter(other => eligibleIds.has(other));
        for (const neighbor of neighbors.sort(compare).slice(0, 9)) {
          if (picked.size >= limit) break;
          picked.add(neighbor);
        }
      }
      visibleObjects = [...picked].map(id => index.objects.get(id)!);
    } else {
      visibleObjects = fullOverview ? eligibleObjects : eligibleObjects.slice(0, maxNodes);
    }
  }
  const retainedIds = new Set([options.retainedSelectionId, options.previewObjectId]);
  const visibleObjectIds = new Set(visibleObjects.map(object => object.id));
  const missing = [...retainedIds].flatMap(id => {
    const object = id && index.objects.get(id);
    return object && !visibleObjectIds.has(object.id) ? [object] : [];
  });
  if (missing.length) {
    const limit = fullOverview ? objects.length : compactOverview ? Math.min(64, maxNodes) : maxNodes;
    const kept = [...visibleObjects, ...missing];
    // Make room for the explicit preview and selection within the view budget.
    for (let i = visibleObjects.length - 1; i >= 0 && kept.length > limit; i--) {
      const { id } = kept[i];
      if (id !== focusId && !retainedIds.has(id)) kept.splice(i, 1);
    }
    visibleObjects = kept.slice(0, limit);
  }
  const visibleIds = new Set(visibleObjects.map((object) => object.id));
  const compactPositions = compactOverview ? createGraphFallbackPositions({
    ...index,
    objects: new Map(visibleObjects.map(object => [object.id, object])),
    neighbors: new Map(visibleObjects.map(({ id }) => [
      id, (index.neighbors.get(id) ?? []).filter(other => visibleIds.has(other)),
    ])),
  }, { savedPositions: record.layout.positions }) : undefined;
  const nodes = visibleObjects.map((object, position) => {
    const saved = record.layout.positions[object.id];
    let fallback = (compactPositions ?? retainedPositions)?.get(object.id);
    if (useOverviewPositions && (!fallback || !Number.isFinite(fallback.x) || !Number.isFinite(fallback.y))) {
      generatedPositions ??= createGraphFallbackPositions(index, { savedPositions: record.layout.positions });
      fallback = generatedPositions.get(object.id);
    }
    fallback = fallback ? { x: coordinate(fallback.x), y: coordinate(fallback.y) } : initialPosition(position, visibleObjects.length);
    const x = saved && Number.isFinite(saved.x) ? Math.max(0, Math.min(MAX_GRAPH_COORDINATE, saved.x)) : fallback.x;
    const y = saved && Number.isFinite(saved.y) ? Math.max(0, Math.min(MAX_GRAPH_COORDINATE, saved.y)) : fallback.y;
    return { id: object.id, name: object.name, kind: object.kind, x, y, object, relationshipCount: index.relationshipCounts.get(object.id) ?? 0 };
  });
  const edges: ProjectedGraphEdge[] = [];
  let candidates = index.validRelationships;
  if (focused && maxEdges > 0) {
    const outgoing = visibleObjects.map(({ id }) => index.outgoingRelationshipOffsets.get(id) ?? []);
    const candidateCount = outgoing.reduce((count, offsets) => count + offsets.length, 0);
    // Prefer the snapshot scan when collecting and sorting candidates would cost more.
    if (candidateCount * Math.log2(Math.max(2, candidateCount)) < candidates.length) {
      candidates = outgoing.flat().sort((a, b) => a - b).map(offset => index.validRelationships[offset]);
    }
  }
  for (const relationship of candidates) {
    if (!visibleIds.size || (!fullOverview && edges.length >= maxEdges)) break;
    if (!visibleIds.has(relationship.fromObjectId) || !visibleIds.has(relationship.toObjectId)) continue;
    edges.push({ id: relationship.id, fromObjectId: relationship.fromObjectId,
      toObjectId: relationship.toObjectId, kind: relationship.kind, relationship });
  }
  return {
    nodes, edges,
    diagnostics: index.diagnostics,
    omittedNodes: Math.max(0, eligibleCount - nodes.length),
    hiddenUnconnectedNodes: objects.length - eligibleCount,
    omittedEdges: record.snapshot.relationships.length - edges.length,
    hiddenRelationships: index.validRelationships.length - edges.length,
    invalidRelationships: index.invalidRelationships,
    omittedDiagnostics: Math.max(0, index.invalidRelationships - index.diagnostics.length),
  };
}
