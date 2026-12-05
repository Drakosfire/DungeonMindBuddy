export const RUNBOOK_REF_TYPES = [
  "npc",
  "location",
  "statblock",
  "roll-table",
  "citation",
  "graph-node",
] as const;
export const RUNBOOK_ACTION_TYPES = ["combat"] as const;

export type RunbookRefKind = "ref" | "action";
export type RunbookRefType = (typeof RUNBOOK_REF_TYPES)[number];
export type RunbookActionType = (typeof RUNBOOK_ACTION_TYPES)[number];

export interface RunbookReferenceAttrs {
  kind: RunbookRefKind;
  refType: string;
  refId: string;
  label: string;
}

/** Corpus and action chip types use hyphenated slugs without colons. */
const TYPE_PATTERN = /^[a-z][a-z0-9-]*$/;
const CORPUS_ID_PATTERN = /^[a-z0-9][a-z0-9_-]*$/;
/**
 * Graph-native durable node IDs (e.g. `threat:tripod-null-calf`).
 * Colons are part of the identity and must round-trip through Markdown.
 */
const GRAPH_NODE_ID_PATTERN = /^[a-z0-9][a-z0-9_.:-]*$/i;

export const GRAPH_NODE_REF_TYPE: RunbookRefType = "graph-node";

/** Validity boundary for `dmb-node:` link targets and `graph-node` typed refs. */
export function isValidGraphNodeId(nodeId: string): boolean {
  return GRAPH_NODE_ID_PATTERN.test(nodeId);
}

function normalizedString(value: unknown): string {
  return typeof value === "string" ? value.replace(/\s+/g, " ").trim() : "";
}

/** Undo one CommonMark inline escape pass (`\*` → `*`, `\\` → `\`, …). */
function unescapeMarkdownInline(text: string): string {
  return text.replace(/\\([\\`*_{}[\]()#+.!|>~-])/g, "$1");
}

/**
 * Normalize label text that is already semantic (MDAST-decoded or TipTap attr
 * text). Never re-interprets the string as Markdown source.
 */
export function normalizeSemanticReferenceLabel(label: string): string {
  return normalizedString(label);
}

/**
 * True when a persisted label looks like the runaway Markdown-*source*
 * encoding of a wrapping-emphasis chip (`\*\*...\*\*` / `\_\_...\_\_`,
 * possibly backslash-doubled).
 *
 * Used only by the versioned local-state migration. Schema version alone is
 * not provenance: v4 mixes promoted dirty attrs with native semantic attrs
 * such as `**Meat Mind**` and path-like `C:\*ward`.
 */
export function isLegacyEscapedEmphasisReferenceLabel(label: string): boolean {
  const trimmed = normalizedString(label);
  if (!trimmed.includes("\\")) return false;

  let current = trimmed;
  let unescaped = false;
  for (let pass = 0; pass < 48; pass += 1) {
    const next = unescapeMarkdownInline(current);
    if (next === current) break;
    unescaped = true;
    current = next;
  }
  if (!unescaped) return false;
  return Boolean(
    current.match(/^\*\*(.+)\*\*$/)
    ?? current.match(/^__(.+)__$/),
  );
}

/**
 * Legacy repair for labels persisted as escaped Markdown source (runaway
 * backslash doubling across older save/load cycles). Strips one wrapping
 * emphasis pair after unescaping because those dirty attrs encoded emphasis
 * delimiters rather than literal asterisks/underscores.
 *
 * Invoke only from a versioned persisted-state migration, and only after
 * {@link isLegacyEscapedEmphasisReferenceLabel} confirms the dirty pattern.
 * Never call this on fresh parser-derived text or on in-memory attrs after
 * migration: MDAST has already decoded `\*\*` into literal `**`, and semantic
 * labels may contain legitimate backslashes (e.g. `C:\*ward`).
 */
export function healRunbookReferenceLabel(label: string): string {
  let current = normalizedString(label);
  for (let pass = 0; pass < 48; pass += 1) {
    const next = unescapeMarkdownInline(current);
    if (next === current) break;
    current = next;
  }
  const wrapped =
    current.match(/^\*\*(.+)\*\*$/)?.[1]
    ?? current.match(/^__(.+)__$/)?.[1];
  if (wrapped) {
    current = normalizedString(wrapped);
  }
  return current;
}

export type NormalizeRunbookReferenceOptions = {
  /**
   * `semantic` (default): treat `label` as already-decoded chip text.
   * `legacy`: run {@link healRunbookReferenceLabel} — only for versioned
   * persisted-state migration, never for render/serialize/authoring.
   */
  labelSource?: "semantic" | "legacy";
};

export function normalizeRunbookReferenceAttrs(
  input: Partial<RunbookReferenceAttrs>,
  options: NormalizeRunbookReferenceOptions = {},
): RunbookReferenceAttrs {
  const kind = input.kind === "action" ? "action" : "ref";
  const refType = normalizedString(input.refType);
  const refId = normalizedString(input.refId);
  const rawLabel = normalizeSemanticReferenceLabel(input.label ?? "") || refId;
  const labelSource = options.labelSource ?? "semantic";
  const label = (
    labelSource === "legacy"
      ? healRunbookReferenceLabel(rawLabel)
      : rawLabel
  ) || refId;

  return { kind, refType, refId, label };
}

type TiptapJsonNode = {
  type?: string;
  attrs?: Record<string, unknown>;
  content?: TiptapJsonNode[];
  text?: string;
  marks?: unknown[];
  [key: string]: unknown;
};

function migrateLegacyReferenceNode(node: TiptapJsonNode): TiptapJsonNode {
  const next: TiptapJsonNode = { ...node };
  if (Array.isArray(node.content)) {
    next.content = node.content.map(migrateLegacyReferenceNode);
  }

  if (node.type === "runbookReference") {
    const attrs = (node.attrs ?? {}) as Partial<RunbookReferenceAttrs>;
    const rawLabel = typeof attrs.label === "string" ? attrs.label : "";
    const healed = normalizeRunbookReferenceAttrs(attrs, {
      // Heal only the dirty escaped-emphasis pattern; leave native semantic
      // labels (including literal `**` / `C:\*ward`) untouched.
      labelSource: isLegacyEscapedEmphasisReferenceLabel(rawLabel) ? "legacy" : "semantic",
    });
    next.attrs = { ...healed };
    return next;
  }

  if (node.type === "graphNodeReference" && node.attrs) {
    const nodeId = typeof node.attrs.nodeId === "string" ? node.attrs.nodeId : "";
    const rawLabel = typeof node.attrs.label === "string" ? node.attrs.label : "";
    const label = (
      isLegacyEscapedEmphasisReferenceLabel(rawLabel)
        ? healRunbookReferenceLabel(rawLabel)
        : normalizeSemanticReferenceLabel(rawLabel)
    ) || nodeId;
    next.attrs = { ...node.attrs, nodeId, label };
    return next;
  }

  return next;
}

/**
 * One-time migration for TipTap JSON loaded from pre-v5 workspace local state.
 * Heals only dirty historical labels that match the escaped wrapping-emphasis
 * failure mode. Native semantic attrs in mixed-provenance v4 state are left
 * alone. Do not call from render/serialize/authoring paths.
 */
export function migrateLegacyTiptapReferenceLabels<T>(doc: T): T {
  if (!doc || typeof doc !== "object") {
    return doc;
  }
  return migrateLegacyReferenceNode(doc as TiptapJsonNode) as T;
}

function isValidRefId(refType: string, refId: string): boolean {
  if (refType === GRAPH_NODE_REF_TYPE) {
    return isValidGraphNodeId(refId);
  }
  return CORPUS_ID_PATTERN.test(refId);
}

export function isSupportedRunbookReference(attrs: RunbookReferenceAttrs): boolean {
  if (!TYPE_PATTERN.test(attrs.refType) || !isValidRefId(attrs.refType, attrs.refId)) {
    return false;
  }
  return attrs.kind === "ref"
    ? RUNBOOK_REF_TYPES.includes(attrs.refType as RunbookRefType)
    : RUNBOOK_ACTION_TYPES.includes(attrs.refType as RunbookActionType);
}

export function runbookReferenceHref(attrs: RunbookReferenceAttrs): string | null {
  if (!isSupportedRunbookReference(attrs)) return null;
  return `#dmb-${attrs.kind}:${attrs.refType}:${attrs.refId}`;
}

export function runbookReferenceClasses(attrs: RunbookReferenceAttrs): string {
  return attrs.kind === "action"
    ? `md-ref-chip md-ref-chip-action md-ref-chip-action-${attrs.refType}`
    : `md-ref-chip md-ref-chip-${attrs.refType}`;
}

const ASSERTION_PDF_CITATION_ID = /^pdf_([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})_(0|[1-9][0-9]*)$/;

/** A saved card points to one recorded turn citation. The server resolves its pinned source. */
export function parseAssertionPdfCitationId(refId: string): {turnId: string; citationIndex: number} | null {
  const match = ASSERTION_PDF_CITATION_ID.exec(refId);
  if (!match) return null;
  const citationIndex = Number(match[2]);
  return Number.isSafeInteger(citationIndex) ? {turnId: match[1]!, citationIndex} : null;
}

export function assertionPdfCitationId(turnId: string, citationIndex: number): string {
  const id = `pdf_${turnId}_${citationIndex}`;
  if (!parseAssertionPdfCitationId(id)) throw new Error("Invalid saved PDF citation");
  return id;
}

export function parseSavedTextCitationId(refId: string) {
  const section = /^section_([a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})_([a-f0-9]{64})_(0|[1-9][0-9]*)$/.exec(refId);
  if (section && Number.isSafeInteger(Number(section[3]))) {
    return {kind: 'section' as const, documentId: section[1]!, sha256: section[2]!, index: Number(section[3])};
  }
  const related = /^related_([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})_([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})_(0|[1-9][0-9]{0,4})$/.exec(refId);
  if (related && Number(related[3]) <= 16383) {
    return { kind: "related" as const, turnId: related[1]!, readId: related[2]!, citationIndex: Number(related[3]) };
  }
  const match = /^(passage|excerpt)_([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})_(0|[1-9][0-9]{0,4})$/.exec(refId);
  if (!match || Number(match[3]) > 16383) return null;
  return { kind: match[1] === 'passage' ? 'passage' as const : 'excerpt' as const,
    turnId: match[2]!, citationIndex: Number(match[3]) };
}
