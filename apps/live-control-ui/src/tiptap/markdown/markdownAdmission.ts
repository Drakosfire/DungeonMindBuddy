import {parseWorkPlanFence,workPlanIdentity} from "../../surface/workPlans/workPlanReference";
import {parseTableFence} from "../../preparedTables/tableGrammar";
import { webSourceHref, validWebSourceTitle } from "./webSourceHref";
import { mediaAssetId, imagePresentation, STARTER_ILLUSTRATION, starterIllustrationMarkdown } from "../../media/mediaReferences";
import type {
  Blockquote,
  Heading,
  Html,
  Link,
  List,
  ListItem,
  Paragraph,
  PhrasingContent,
  RootContent,
  Table,
  TableRow,
  ThematicBreak,
} from "mdast";

import {
  isSupportedRunbookReference,
  isValidGraphNodeId,
  normalizeRunbookReferenceAttrs,
  normalizeSemanticReferenceLabel,
  type RunbookReferenceAttrs,
} from "../references/runbookReferences";
import {
  duplicatePlayableIds,
  headingLevelForPlayableKind,
  headingLevelForPlayableKindV2,
  parsePlayableHtmlComment,
  PLAYABLE_ELEMENT_DIAGNOSTIC,
  type PlayableElementIdentity,
} from "../playable/playableElementIdentity";
import { isDecisionConsequenceMarker, normalizeCalloutKind } from "./calloutMarkdown";
import { parseMarkdownAst } from "./parseMarkdownAst";

export type MarkdownImportDiagnostic = {
  level: "info" | "warning";
  message: string;
  line?: number;
};

export type MarkdownImportOptions = {
  /** Default true; set false to leave dmb-node links as plain text (emits a warning). */
  parseGraphNodeLinks?: boolean;
};

/**
 * AST admission + projection visitor (handoff §8).
 *
 * One traversal decides BOTH whether a parsed node is supported AND how a
 * supported node projects into TipTap. There is deliberately no second
 * structural walk: a node cannot be projected as supported unless the
 * admission logic for that exact node/context accepted it.
 *
 * The mdast parser owns Markdown structure. DungeonBuddy-owned recognizers
 * are limited to app semantics on parsed structure (handoff §9/§23):
 * classifying a link destination as a typed/graph reference, classifying a
 * blockquote as a canonical callout, and validating serializer-canonical
 * source spellings (ATX heading, `---` thematic break, `-` bullet marker).
 *
 * Contexts:
 * - "document": root level; source lines are free of container prefixes.
 * - "callout":  inside a canonical callout body. Bodies are re-parsed from
 *               dedented source lines, so source-form checks remain valid.
 * - "listItem": direct child of a list item. Span lines carry the item
 *               marker/indent, so only the blunt continuation-indent guard
 *               runs; container-nested structures are diagnosed by type.
 * - "nested":   parsed-children projection of an already-sealed nested
 *               blockquote. Source lines carry container prefixes, so all
 *               source-form checks are skipped; structural diagnostics stay.
 * - "pane":     inside a Decision/Consequence pane body (re-parsed, prefix-free).
 * - "tableCell": synthesized cell paragraphs; no source span of their own.
 */
type AdmissionContext = "document" | "callout" | "listItem" | "tableCell" | "nested" | "pane";

type VisitorState = {
  /** Source lines of the current parse space (document body or a dedented callout segment). */
  lines: string[];
  /** Added to AST line numbers so diagnostics point at the original document (frontmatter offset). */
  lineOffset: number;
  options: MarkdownImportOptions;
  diagnostics: MarkdownImportDiagnostic[];
  inTableCell?: boolean;
};

type TiptapMark = { type: string; attrs?: Record<string, unknown> };
type TiptapNode = {
  type: string;
  attrs?: Record<string, unknown>;
  content?: unknown[];
  text?: string;
  marks?: TiptapMark[];
};

const SUPPORTED_CALLOUT_MARKERS = new Set(["READ-ALOUD", "GM-NOTE", "RULES", "WARNING"]);
const DMB_REFERENCE_URL_PATTERN = /^#dmb-(ref|action):([a-z][a-z0-9-]*):([a-z0-9][a-z0-9_.:-]*)$/;
const GRAPH_NODE_URL_PREFIX = "dmb-node:";
const CALLOUT_MARKER_LINE_PATTERN = /^\s{0,3}\[!([^\]]+)\]\s*(.*)$/;
const LEADING_INDENT_PATTERN = /^(?:\t| {2,})\S/;
/**
 * Fail-closed detector for source that LOOKS like a GFM table but did not
 * parse as one (e.g. an unescaped pipe inside a header code span makes the
 * header/delimiter widths disagree, so micromark falls back to a paragraph).
 * This never builds structure; it only refuses to silently flatten.
 */
const TABLE_DELIMITER_ROW_PATTERN = /^\s{0,3}\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)+\|?\s*$/;

function shouldParseGraphNodeLinks(options: MarkdownImportOptions): boolean {
  return options.parseGraphNodeLinks !== false;
}

/** True when the context's source lines are free of container prefixes. */
function allowsSourceFormChecks(context: AdmissionContext): boolean {
  return context === "document" || context === "callout" || context === "pane";
}

function warn(state: VisitorState, message: string, line: number): void {
  state.diagnostics.push({ level: "warning", message, line: line + state.lineOffset });
}

function nodeStartLine(node: RootContent | PhrasingContent | ListItem | TableRow): number {
  return node.position?.start.line ?? 1;
}

function nodeEndLine(node: RootContent | PhrasingContent | ListItem | TableRow): number {
  return node.position?.end.line ?? nodeStartLine(node);
}

/** Full source lines covered by a parsed node (positions come from the parser). */
function spanLines(
  node: RootContent | PhrasingContent | ListItem | TableRow | Blockquote,
  state: VisitorState,
): string[] {
  const start = nodeStartLine(node) - 1;
  return state.lines.slice(start, nodeEndLine(node));
}

/** Raw source text of a parsed node — used for provenance checks and sealed-view projections. */
function sourceSlice(node: RootContent | PhrasingContent, state: VisitorState): string {
  const position = node.position;
  if (!position) return "";
  if (position.start.line === position.end.line) {
    return (state.lines[position.start.line - 1] ?? "").slice(position.start.column - 1, position.end.column - 1);
  }
  const parts: string[] = [];
  for (let line = position.start.line; line <= position.end.line; line += 1) {
    const text = state.lines[line - 1] ?? "";
    if (line === position.start.line) parts.push(text.slice(position.start.column - 1));
    else if (line === position.end.line) parts.push(text.slice(0, position.end.column - 1));
    else parts.push(text);
  }
  return parts.join("\n");
}

function textNode(text: string, marks?: TiptapMark[]): TiptapNode | null {
  if (!text) return null;
  return marks && marks.length > 0 ? { type: "text", text, marks } : { type: "text", text };
}

/** Soft-wrapped source lines join with a single space, matching the legacy importer. */
function normalizeWrappedText(text: string): string {
  return text.replace(/\s*\n\s*/g, " ");
}

function paragraphFromText(text: string): TiptapNode {
  const node = textNode(normalizeWrappedText(text).trim());
  return { type: "paragraph", content: node ? [node] : [] };
}

/** Best-effort sealed-view projection for unsupported inline constructs: the source spelling as text. */
function sourceTextNodes(node: RootContent | PhrasingContent, state: VisitorState): TiptapNode[] {
  const nodeText = textNode(normalizeWrappedText(sourceSlice(node, state)).trim());
  return nodeText ? [nodeText] : [];
}

function withMark(nodes: TiptapNode[], mark: TiptapMark): TiptapNode[] {
  return nodes.map((node) => (node.type === "text"
    ? { ...node, marks: [...(node.marks ?? []), mark] }
    : node));
}

function sameMarks(left: TiptapNode, right: TiptapNode): boolean {
  return JSON.stringify(left.marks ?? null) === JSON.stringify(right.marks ?? null);
}

/** Merge adjacent text runs with identical marks (the legacy regex importer emitted single runs). */
function mergeAdjacentText(nodes: TiptapNode[]): TiptapNode[] {
  const merged: TiptapNode[] = [];
  for (const node of nodes) {
    const previous = merged.at(-1);
    if (node.type === "text" && previous?.type === "text" && sameMarks(previous, node)) {
      merged[merged.length - 1] = { ...previous, text: `${previous.text ?? ""}${node.text ?? ""}` };
    } else {
      merged.push(node);
    }
  }
  return merged;
}

function collectLabelText(children: PhrasingContent[]): string {
  const parts: string[] = [];
  for (const child of children) {
    if (child.type === "text" || child.type === "inlineCode") {
      parts.push(child.value);
    } else if ("children" in child && Array.isArray(child.children)) {
      parts.push(collectLabelText(child.children as PhrasingContent[]));
    }
  }
  return parts.join("");
}

/**
 * Opaque reference nodes store a plain-text label only. Admission requires:
 *   1. every parsed label child is plain text (no marks/code/structure), and
 *   2. the semantic (parser-decoded) label is non-empty.
 * Otherwise serialization would invent a label from nodeId/refId (empty
 * source → `[id](...)`) or flatten formatting — both durable rewrites.
 *
 * Labels come from MDAST as already-decoded semantic text. Do not run the
 * legacy {@link healRunbookReferenceLabel} repair here: that path strips
 * wrapping `**`/`__` that the parser intentionally produced from `\*\*`/`\_\_`.
 */
function referenceLabelAdmissionIssue(node: Link, label: string): string | null {
  if (!node.children.every((child) => child.type === "text")) {
    return "Formatted link labels are not represented by DungeonBuddy reference nodes.";
  }
  if (!label) {
    return "Empty reference labels are not preserved by DungeonBuddy reference nodes.";
  }
  return null;
}

function visitLink(node: Link, state: VisitorState): TiptapNode[] {
  const url = node.url ?? "";
  // Parser-decoded semantic text only — never re-interpret as Markdown source.
  const label = normalizeSemanticReferenceLabel(collectLabelText(node.children));

  if (url.startsWith(GRAPH_NODE_URL_PREFIX)) {
    if (node.title != null) {
      warn(state, "Link titles are not represented by DungeonBuddy reference nodes.", nodeStartLine(node));
      return sourceTextNodes(node, state);
    }
    if (!shouldParseGraphNodeLinks(state.options)) {
      warn(
        state,
        "Graph node links (dmb-node:) cannot be preserved safely when graph link parsing is disabled.",
        nodeStartLine(node),
      );
      return sourceTextNodes(node, state);
    }
    const nodeId = url.slice(GRAPH_NODE_URL_PREFIX.length);
    if (!isValidGraphNodeId(nodeId)) {
      // An empty/invalid id serializes as bare label text: the link disappears.
      warn(state, "Graph node links must target a valid, non-empty node id.", nodeStartLine(node));
      return sourceTextNodes(node, state);
    }
    const labelIssue = referenceLabelAdmissionIssue(node, label);
    if (labelIssue) {
      warn(state, labelIssue, nodeStartLine(node));
      return sourceTextNodes(node, state);
    }
    return [{ type: "graphNodeReference", attrs: { nodeId, label } }];
  }

  const referenceMatch = url.match(DMB_REFERENCE_URL_PATTERN);
  if (referenceMatch && node.title == null) {
    const [, kind, refType, refId] = referenceMatch;
    const labelIssue = referenceLabelAdmissionIssue(node, label);
    if (labelIssue) {
      // Reject before normalizeRunbookReferenceAttrs substitutes refId for "".
      warn(state, labelIssue, nodeStartLine(node));
      return sourceTextNodes(node, state);
    }
    const attrs: RunbookReferenceAttrs = normalizeRunbookReferenceAttrs(
      {
        kind,
        refType,
        refId,
        label,
      } as RunbookReferenceAttrs,
      { labelSource: "semantic" },
    );
    if (isSupportedRunbookReference(attrs)) {
      return [{ type: "runbookReference", attrs: { ...attrs } }];
    }
  }
  if (url.startsWith("#dmb-")) {
    warn(
      state,
      node.title != null
        ? "Link titles are not represented by DungeonBuddy reference nodes."
        : `DungeonBuddy reference ${url} is not supported by the mounted editor schema.`,
      nodeStartLine(node),
    );
    return sourceTextNodes(node, state);
  }

  const href = webSourceHref(url);
  if (href && validWebSourceTitle(node.title)) {
    const children = visitInlineChildren(node.children, state);
    if (children.length > 0 && children.every(child => child.type === "text")) {
      return withMark(children, { type: "link", attrs: { href, ...(node.title == null ? {} : {title: node.title}) } });
    }
  }
  warn(state, "Ordinary Markdown links require an admitted URL, text label, and a plain-text optional title.", nodeStartLine(node));
  return sourceTextNodes(node, state);
}

function visitInlineNode(node: PhrasingContent, state: VisitorState): TiptapNode[] {
  switch (node.type) {
    case "text": {
      const text = textNode(normalizeWrappedText(node.value));
      return text ? [text] : [];
    }
    case "inlineCode": {
      const text = textNode(normalizeWrappedText(node.value), [{ type: "code" }]);
      return text ? [text] : [];
    }
    case "emphasis":
      return withMark(visitInlineChildren(node.children, state), { type: "italic" });
    case "strong":
      return withMark(visitInlineChildren(node.children, state), { type: "bold" });
    case "delete":
      return withMark(visitInlineChildren(node.children, state), { type: "strike" });
    case "break": {
      return [{ type: "hardBreak" }];
    }
    case "link":
      return visitLink(node, state);
    case "linkReference": {
      warn(state, "Ordinary Markdown links are not supported by the mounted editor schema.", nodeStartLine(node));
      return sourceTextNodes(node, state);
    }
    case "image": {
      if (node.url === STARTER_ILLUSTRATION && !node.title && starterIllustrationMarkdown(node.alt)) {
        return [{ type: "starterIllustration", attrs: { alt: node.alt } }];
      }
      const assetId = mediaAssetId(node.url);
      const presentation = imagePresentation(node.title);
      if (assetId && (!node.title || presentation) && node.alt?.trim() && !/[\r\n]/.test(node.alt)) return [{type:"mediaImage",attrs:{assetId,alt:node.alt,...(presentation ?? {})}}];
      warn(state, "Only saved Buddy image references are supported.", nodeStartLine(node));
      return sourceTextNodes(node,state);
    }
    case "imageReference": {
      warn(state, "Markdown images are not supported yet.", nodeStartLine(node));
      return sourceTextNodes(node, state);
    }
    case "html": {
      if (state.inTableCell && /^<br\s*\/?>$/i.test(node.value)) return [{ type: "hardBreak" }];
      warn(state, "Raw HTML is not supported yet.", nodeStartLine(node));
      return sourceTextNodes(node, state);
    }
    default: {
      warn(state, `Unsupported Markdown inline node ${String(node.type)}.`, nodeStartLine(node));
      return sourceTextNodes(node, state);
    }
  }
}

function visitInlineChildren(nodes: PhrasingContent[], state: VisitorState): TiptapNode[] {
  return mergeAdjacentText(nodes.flatMap((node) => visitInlineNode(node, state)));
}

/** Parse an isolated inline fragment (a repaired table cell) with the same parser. */
function visitInlineFragment(text: string, state: VisitorState): TiptapNode[] {
  const fragment = parseMarkdownAst(text);
  const only = fragment.children[0];
  if (fragment.children.length !== 1 || only?.type !== "paragraph") {
    const node = textNode(text.trim());
    return node ? [node] : [];
  }
  return visitInlineChildren(only.children, state);
}

function visitParagraph(
  node: RootContent & { type: "paragraph" },
  context: AdmissionContext,
  state: VisitorState,
): TiptapNode {
  if (context !== "nested" && context !== "tableCell" && context !== "listItem") {
    // Blunt indent guard carried over from the line grammar: any span line that
    // begins with a tab or 2+ spaces is source the serializer would normalize.
    // Skip inside listItem: the parser owns nested list/callout structure and
    // span lines carry item-marker indentation.
    spanLines(node, state).forEach((line, index) => {
      if (LEADING_INDENT_PATTERN.test(line)) {
        warn(
          state,
          "Indented Markdown blocks and list continuations are not supported yet.",
          nodeStartLine(node) + index,
        );
      }
    });
  }
  if (allowsSourceFormChecks(context)) {
    spanLines(node, state).forEach((line, index) => {
      if (TABLE_DELIMITER_ROW_PATTERN.test(line)) {
        warn(
          state,
          "This source looks like a GFM table but did not parse as one (check for unescaped pipes inside code spans); it cannot be imported safely.",
          nodeStartLine(node) + index,
        );
      }
    });
  }
  return { type: "paragraph", content: visitInlineChildren(node.children, state) };
}

function visitHeading(node: Heading, context: AdmissionContext, state: VisitorState): TiptapNode {
  if (context === "listItem" || context === "tableCell") {
    warn(state, "Headings nested inside list items or table cells are not supported yet.", nodeStartLine(node));
  }
  if (allowsSourceFormChecks(context)) {
    const firstLine = spanLines(node, state)[0] ?? "";
    if (/^\s{1,3}#/.test(firstLine)) {
      warn(state, "Indented Markdown blocks and list continuations are not supported yet.", nodeStartLine(node));
    }
    // The AST already identifies Setext headings; export uses canonical ATX spelling.
  }
  return { type: "heading", attrs: { level: node.depth }, content: visitInlineChildren(node.children, state) };
}

function visitPlayableHeading(
  node: Heading,
  identity: PlayableElementIdentity,
  context: AdmissionContext,
  state: VisitorState,
): TiptapNode {
  const heading = visitHeading(node, context, state);
  if (identity.version === "v2") {
    const level = headingLevelForPlayableKindV2(identity.kind);
    return {
      ...heading,
      attrs: {
        ...heading.attrs,
        level: level ?? heading.attrs?.level,
        playableElementKind: identity.kind,
        playableElementId: identity.id,
        playableElementVersion: "v2",
        ...(identity.beatKind ? { playableBeatKind: identity.beatKind } : {}),
        ...(identity.sceneId ? { playableSceneId: identity.sceneId } : {}),
      },
    };
  }
  return {
    ...heading,
    attrs: {
      ...heading.attrs,
      level: headingLevelForPlayableKind(identity.kind),
      playableElementKind: identity.kind,
      playableElementId: identity.id,
    },
  };
}

/** Attach a v2 Option identity to the first item of the following list. */
function visitPlayableOptionList(
  node: List,
  identity: PlayableElementIdentity,
  state: VisitorState,
): TiptapNode[] {
  const projected = visitList(node, "document", state);
  const firstList = projected[0];
  const firstItem = firstList?.content?.[0] as TiptapNode | undefined;
  if (firstList && firstItem && typeof firstItem === "object") {
    firstItem.attrs = {
      ...(firstItem.attrs ?? {}),
      playableElementKind: "option",
      playableElementId: identity.id,
      playableElementVersion: "v2",
      ...(identity.activates?.length ? { playableActivates: [...identity.activates] } : {}),
      ...(identity.suppresses?.length ? { playableSuppresses: [...identity.suppresses] } : {}),
    };
  }
  return projected;
}

function htmlImmediatelyPrecedesHeading(html: Html, heading: Heading): boolean {
  return htmlImmediatelyPrecedesBlock(html, heading);
}

function htmlImmediatelyPrecedesBlock(html: Html, block: RootContent): boolean {
  const htmlEnd = nodeEndLine(html);
  const blockStart = nodeStartLine(block);
  if (blockStart === htmlEnd + 1) return true;
  return blockStart === htmlEnd && (html.position?.end.column ?? 1) <= 1;
}

function visitDocumentBlocks(nodes: RootContent[], state: VisitorState): TiptapNode[] {
  const canonicalByIndex = new Map<number, PlayableElementIdentity>();
  nodes.forEach((node, index) => {
    if (node.type !== "html") return;
    const parsed = parsePlayableHtmlComment(node.value);
    if (parsed.status === "canonical") canonicalByIndex.set(index, parsed.identity);
  });
  const duplicates = duplicatePlayableIds(canonicalByIndex.values());
  const versionsPresent = new Set(
    [...canonicalByIndex.values()].map((identity) => identity.version ?? "v1"),
  );
  const mixedVersions = versionsPresent.size > 1;

  const projected: TiptapNode[] = [];
  for (let index = 0; index < nodes.length; index += 1) {
    const node = nodes[index]!;
    if (node.type !== "html") {
      projected.push(...visitBlockNode(node, "document", state));
      continue;
    }

    const parsed = parsePlayableHtmlComment(node.value);
    if (parsed.status === "not-marker") {
      projected.push(...visitBlockNode(node, "document", state));
      continue;
    }
    if (parsed.status === "malformed") {
      warn(state, parsed.reason, nodeStartLine(node));
      projected.push(paragraphFromText(sourceSlice(node, state)));
      continue;
    }

    const identity = parsed.identity;
    const next = nodes[index + 1];
    const duplicate = duplicates.has(identity.id);
    if (duplicate) {
      warn(state, PLAYABLE_ELEMENT_DIAGNOSTIC.duplicate, nodeStartLine(node));
    }
    if (mixedVersions) {
      // Mixed v1/v2 structural directives fail closed: no identity attaches.
      warn(state, PLAYABLE_ELEMENT_DIAGNOSTIC.mixedVersions, nodeStartLine(node));
      projected.push(paragraphFromText(sourceSlice(node, state)));
      continue;
    }

    if (identity.version === "v2" && identity.kind === "option") {
      if (!next || next.type !== "list" || !htmlImmediatelyPrecedesBlock(node, next)) {
        if (!duplicate) warn(state, PLAYABLE_ELEMENT_DIAGNOSTIC.orphanOption, nodeStartLine(node));
        projected.push(paragraphFromText(sourceSlice(node, state)));
        continue;
      }
      if (duplicate) {
        projected.push(paragraphFromText(sourceSlice(node, state)));
        continue;
      }
      projected.push(...visitPlayableOptionList(next, identity, state));
      index += 1;
      continue;
    }

    const expectedLevel = identity.version === "v2"
      ? headingLevelForPlayableKindV2(identity.kind)
      : headingLevelForPlayableKind(identity.kind);
    if (!next || next.type !== "heading" || !htmlImmediatelyPrecedesHeading(node, next)) {
      if (!duplicate) warn(state, PLAYABLE_ELEMENT_DIAGNOSTIC.orphan, nodeStartLine(node));
      projected.push(paragraphFromText(sourceSlice(node, state)));
      continue;
    }
    if (expectedLevel === null || next.depth !== expectedLevel) {
      if (!duplicate) warn(state, PLAYABLE_ELEMENT_DIAGNOSTIC.levelMismatch, nodeStartLine(node));
      projected.push(paragraphFromText(sourceSlice(node, state)));
      continue;
    }
    if (duplicate) {
      projected.push(paragraphFromText(sourceSlice(node, state)));
      continue;
    }

    projected.push(visitPlayableHeading(next, identity, "document", state));
    index += 1;
  }
  return projected;
}

function visitThematicBreak(node: ThematicBreak, context: AdmissionContext, state: VisitorState): TiptapNode[] {
  if (allowsSourceFormChecks(context)) {
    const firstLine = spanLines(node, state)[0] ?? "";
    if (/^---[ \t]*$/.test(firstLine)) {
      return [{ type: "horizontalRule" }];
    }
    if (/^\s+---[ \t]*$/.test(firstLine)) {
      warn(state, "Indented Markdown blocks and list continuations are not supported yet.", nodeStartLine(node));
      return [{ type: "horizontalRule" }];
    }
    // The parser established a thematic break; only canonical `---` is
    // admitted. Reinterpreting *** / ___ / - - - as literal prose would
    // silently change the source's meaning, so non-canonical spellings seal.
    warn(state, "Only --- thematic breaks are supported by this editor slice.", nodeStartLine(node));
    return [paragraphFromText(sourceSlice(node, state))];
  }
  if (context === "listItem" || context === "tableCell") {
    warn(state, "Thematic breaks nested inside list items or table cells are not supported yet.", nodeStartLine(node));
  }
  return [paragraphFromText(sourceSlice(node, state))];
}

type CalloutSegment = {
  marker: string;
  label: string;
  markerLine: number;
  bodyLines: string[];
  bodyStartLine: number;
};

/**
 * Classify a parser-established root blockquote as DungeonBuddy callout
 * segment(s). A marker line starts a new sibling segment (stacked sibling
 * callouts are existing clean behavior). A blockquote with no marker returns
 * no segments for the root plain-quote path; content before a later marker
 * makes the whole blockquote an unsupported mixed callout.
 */
function splitCalloutSegments(node: Blockquote, state: VisitorState): CalloutSegment[] | null {
  const stripped = spanLines(node, state).map((line) => line.replace(/^\s{0,3}> ?/, ""));
  const segments: CalloutSegment[] = [];
  let current: CalloutSegment | null = null;
  let sawOrphanContent = false;
  stripped.forEach((line, index) => {
    const markerMatch = line.match(CALLOUT_MARKER_LINE_PATTERN);
    if (markerMatch) {
      current = {
        marker: markerMatch[1].trim(),
        label: (markerMatch[2] ?? "").trim(),
        markerLine: nodeStartLine(node) + index,
        bodyLines: [],
        bodyStartLine: nodeStartLine(node) + index + 1,
      };
      segments.push(current);
      return;
    }
    if (current) {
      current.bodyLines.push(line);
    } else if (line.trim() !== "") {
      sawOrphanContent = true;
    }
  });
  // A plain quote has no markers at all. Orphan content is only a mixed
  // callout classification failure when a later marker is present.
  return sawOrphanContent && segments.length > 0 ? null : segments;
}

/** Marker classification for a nested blockquote, read from its parsed first paragraph. */
function leadingCalloutMarker(node: Blockquote): string | null {
  const first = node.children?.[0];
  if (first?.type !== "paragraph") return null;
  const firstChild = first.children?.[0];
  if (firstChild?.type !== "text") return null;
  const match = firstChild.value.match(/^\s{0,3}\[!([^\]]+)\]/);
  return match?.[1] ?? null;
}

function headingSemanticText(node: Heading): string {
  return collectLabelText(node.children as PhrasingContent[]).trim();
}

/** Pane delimiters are structural syntax; only plain text is representable. */
function isPlainTextHeadingChildren(node: Heading): boolean {
  return (node.children as PhrasingContent[]).every((child) => child.type === "text");
}

function isExactPaneHeading(node: Heading, label: "Decision" | "Consequence"): boolean {
  if (node.depth !== 3 || !isPlainTextHeadingChildren(node)) return false;
  return headingSemanticText(node).toLowerCase() === label.toLowerCase();
}

/**
 * Flattened text looks like a pane delimiter, but the heading AST is not the
 * plain-text shape we can serialize losslessly (marks, links, code, HTML).
 */
function isFormattedPaneDelimiterHeading(node: Heading): boolean {
  if (node.depth !== 3 || isPlainTextHeadingChildren(node)) return false;
  const text = headingSemanticText(node).toLowerCase();
  return text === "decision" || text === "consequence";
}

function isNearMissPaneHeading(node: Heading): boolean {
  const text = headingSemanticText(node).toLowerCase();
  if (text === "decision" || text === "consequence") {
    return node.depth !== 3;
  }
  if (/^decision/.test(text) && text !== "decision") return true;
  if (/^consequence/.test(text) && text !== "consequence") return true;
  return false;
}

function isWhitespaceOnlyBlock(node: RootContent): boolean {
  if (node.type === "paragraph") {
    return node.children.every((child) => child.type === "text" && child.value.trim() === "");
  }
  return false;
}

type DecisionConsequenceClassification =
  | { ok: true; decisionChildren: RootContent[]; consequenceChildren: RootContent[] }
  | { ok: false; message: string };

const DECISION_CONSEQUENCE_MALFORMED =
  "Decision/Consequence blocks must contain exactly one Decision pane and one Consequence pane.";
const DECISION_CONSEQUENCE_FORMATTED_PANE_HEADING =
  "Decision/Consequence pane headings must be plain text without formatting or links.";

function classifyDecisionConsequencePanes(children: RootContent[]): DecisionConsequenceClassification {
  for (const child of children) {
    if (child.type === "heading" && isFormattedPaneDelimiterHeading(child)) {
      return { ok: false, message: DECISION_CONSEQUENCE_FORMATTED_PANE_HEADING };
    }
    if (child.type === "heading" && isNearMissPaneHeading(child)) {
      return {
        ok: false,
        message: "Decision/Consequence pane headings must be level-3 headings with exact labels.",
      };
    }
  }

  let decisionStart = -1;
  let consequenceStart = -1;
  let decisionCount = 0;
  let consequenceCount = 0;

  children.forEach((child, index) => {
    if (child.type !== "heading") return;
    if (isExactPaneHeading(child, "Decision")) {
      decisionCount += 1;
      if (decisionStart === -1) decisionStart = index;
    } else if (isExactPaneHeading(child, "Consequence")) {
      consequenceCount += 1;
      if (consequenceStart === -1) consequenceStart = index;
    }
  });

  if (decisionCount !== 1 || consequenceCount !== 1) {
    return { ok: false, message: DECISION_CONSEQUENCE_MALFORMED };
  }
  if (decisionStart >= consequenceStart) {
    return { ok: false, message: "Decision must precede Consequence in Decision/Consequence blocks." };
  }
  for (let index = 0; index < decisionStart; index += 1) {
    if (!isWhitespaceOnlyBlock(children[index])) {
      return {
        ok: false,
        message: "Decision/Consequence blocks cannot contain content before the Decision pane.",
      };
    }
  }

  return {
    ok: true,
    decisionChildren: children.slice(decisionStart + 1, consequenceStart),
    consequenceChildren: children.slice(consequenceStart + 1),
  };
}

function emptyPaneContent(): TiptapNode[] {
  return [{ type: "paragraph", content: [] }];
}

function visitDecisionConsequenceBody(
  bodyText: string,
  bodyChildren: RootContent[],
  markerLine: number,
  bodyStartLine: number,
  sealedFallback: string,
  state: VisitorState,
): TiptapNode {
  const classification = classifyDecisionConsequencePanes(bodyChildren);
  if (!classification.ok) {
    warn(state, classification.message, markerLine);
    return paragraphFromText(sealedFallback);
  }

  const bodyState: VisitorState = {
    lines: bodyText.split("\n"),
    lineOffset: state.lineOffset + bodyStartLine - 1,
    options: state.options,
    diagnostics: state.diagnostics,
  };
  const decisionContent = visitBlockChildren(classification.decisionChildren, "pane", bodyState);
  const consequenceContent = visitBlockChildren(classification.consequenceChildren, "pane", bodyState);

  return {
    type: "decisionConsequence",
    content: [
      {
        type: "decisionPane",
        content: decisionContent.length > 0 ? decisionContent : emptyPaneContent(),
      },
      {
        type: "consequencePane",
        content: consequenceContent.length > 0 ? consequenceContent : emptyPaneContent(),
      },
    ],
  };
}

function visitCalloutBody(
  bodyText: string,
  kind: ReturnType<typeof normalizeCalloutKind>,
  label: string,
  bodyStartLine: number,
  state: VisitorState,
): TiptapNode {
  const bodyState: VisitorState = {
    lines: bodyText.split("\n"),
    lineOffset: state.lineOffset + bodyStartLine - 1,
    options: state.options,
    diagnostics: state.diagnostics,
  };
  const content = visitBlockChildren(
    bodyText.trim() ? parseMarkdownAst(bodyText).children : [],
    "callout",
    bodyState,
  );
  return {
    type: "callout",
    attrs: { kind, ...(label ? { label } : {}) },
    content: content.length > 0 ? content : [{ type: "paragraph", content: [] }],
  };
}

const DECISION_CONSEQUENCE_LABEL_UNSUPPORTED =
  "Decision/Consequence marker labels are not preserved by this editor slice.";

function visitCalloutSegment(segment: CalloutSegment, state: VisitorState): TiptapNode {
  if (isDecisionConsequenceMarker(segment.marker)) {
    const sealed = [`[!${segment.marker}]${segment.label ? ` ${segment.label}` : ""}`, ...segment.bodyLines].join("\n");
    // Canonical D/C TipTap schema has no label attr; serializer always emits the
    // bare marker. Non-empty trailing marker text would be silently dropped.
    if (segment.label) {
      warn(state, DECISION_CONSEQUENCE_LABEL_UNSUPPORTED, segment.markerLine);
      return paragraphFromText(sealed);
    }
    const bodyText = segment.bodyLines.join("\n");
    const bodyAst = parseMarkdownAst(bodyText);
    return visitDecisionConsequenceBody(
      bodyText,
      bodyAst.children,
      segment.markerLine,
      segment.bodyStartLine,
      sealed,
      state,
    );
  }

  const kind = SUPPORTED_CALLOUT_MARKERS.has(segment.marker.toUpperCase())
    ? normalizeCalloutKind(segment.marker)
    : null;
  if (kind === null) {
    warn(state, `Callout marker ${segment.marker} is not supported by this editor slice.`, segment.markerLine);
    // Handoff §13: never normalize an unknown marker into a WARNING callout.
    return paragraphFromText(
      [`[!${segment.marker}]${segment.label ? ` ${segment.label}` : ""}`, ...segment.bodyLines].join("\n"),
    );
  }

  // The callout body is re-parsed from its dedented source lines so nested
  // blocks (tables, lists, headings) get real structure and source-form
  // checks see prefix-free lines. Diagnostic lines shift by the body offset.
  const bodyText = segment.bodyLines.join("\n");
  const bodyState: VisitorState = {
    lines: bodyText.split("\n"),
    lineOffset: state.lineOffset + segment.bodyStartLine - 1,
    options: state.options,
    diagnostics: state.diagnostics,
  };
  const content = visitBlockChildren(parseMarkdownAst(bodyText).children, "callout", bodyState);
  return {
    type: "callout",
    attrs: { kind, ...(segment.label ? { label: segment.label } : {}) },
    content: content.length > 0 ? content : [{ type: "paragraph", content: [] }],
  };
}

function listItemBlockquoteSealedText(node: Blockquote, state: VisitorState): string {
  return spanLines(node, state)
    .map((line) => line.replace(/^\s*(?:[-*+]|\d+[.)])\s+/, "").replace(/\s*>\s?/g, " ").trimEnd())
    .join("\n")
    .trim();
}

/**
 * Strip list-item and blockquote source prefixes so nested callout/D/C bodies
 * can be reparsed as prefix-free Markdown (same contract as top-level segments).
 *
 * List-nested blockquote opening lines often look like `- > [!MARKER]`;
 * continuation lines look like `  > body`. Both must become marker/body text
 * without structural prefixes before `parseMarkdownAst`.
 */
function stripListItemBlockquoteSourceLine(line: string): string {
  return line
    .replace(/^\s*(?:[-*+]|\d+[.)])\s+/, "")
    .replace(/^[\t ]*> ?/, "");
}

type StrippedCalloutSource = {
  marker: string | null;
  label: string;
  bodyText: string;
  bodyStartLine: number;
  /**
   * Nested classification found a marker but cannot admit it without dropping
   * or absorbing surrounding blockquote content (root segmenter seals these).
   */
  classificationBlocked?: string;
};

const NESTED_CALLOUT_ORPHAN_BEFORE_MARKER =
  "Blockquote content before a callout marker is not supported by this editor slice.";
const NESTED_CALLOUT_SIBLING_MARKERS =
  "Stacked sibling callouts are not supported inside list items or Decision/Consequence panes.";

function calloutSourceFromStrippedLines(
  stripped: string[],
  blockStartLine: number,
): StrippedCalloutSource {
  const markerLineIndex = stripped.findIndex((line) => CALLOUT_MARKER_LINE_PATTERN.test(line));
  if (markerLineIndex < 0) {
    return {
      marker: null,
      label: "",
      bodyText: stripped.join("\n"),
      bodyStartLine: blockStartLine,
    };
  }
  // Match root splitCalloutSegments: nonblank content before the first marker
  // must seal — never discard the preface and project only the trailing body.
  if (stripped.slice(0, markerLineIndex).some((line) => line.trim() !== "")) {
    return {
      marker: null,
      label: "",
      bodyText: stripped.join("\n"),
      bodyStartLine: blockStartLine,
      classificationBlocked: NESTED_CALLOUT_ORPHAN_BEFORE_MARKER,
    };
  }
  const bodyLines = stripped.slice(markerLineIndex + 1);
  // Nested path admits one callout/D/C per blockquote; absorbing a later marker
  // into the first body's Markdown would drop or mis-nest sibling segments.
  if (bodyLines.some((line) => CALLOUT_MARKER_LINE_PATTERN.test(line))) {
    return {
      marker: null,
      label: "",
      bodyText: stripped.join("\n"),
      bodyStartLine: blockStartLine,
      classificationBlocked: NESTED_CALLOUT_SIBLING_MARKERS,
    };
  }
  const match = stripped[markerLineIndex]!.match(CALLOUT_MARKER_LINE_PATTERN)!;
  return {
    marker: match[1]!.trim(),
    // Label comes from the marker LINE only. Soft-broken first paragraphs can
    // otherwise pull body prose into the label and duplicate it on serialize.
    label: (match[2] ?? "").trim(),
    bodyText: bodyLines.join("\n"),
    bodyStartLine: blockStartLine + markerLineIndex + 1,
  };
}

function listItemBlockquoteStrippedSource(node: Blockquote, state: VisitorState): StrippedCalloutSource {
  const stripped = spanLines(node, state).map(stripListItemBlockquoteSourceLine);
  return calloutSourceFromStrippedLines(stripped, nodeStartLine(node));
}

function visitListItemBlockquote(node: Blockquote, state: VisitorState): TiptapNode[] {
  const markerLine = nodeStartLine(node);
  const sealed = listItemBlockquoteSealedText(node, state);
  const source = listItemBlockquoteStrippedSource(node, state);
  const { marker, label, bodyText, bodyStartLine, classificationBlocked } = source;

  if (classificationBlocked) {
    warn(state, classificationBlocked, markerLine);
    return [paragraphFromText(sealed)];
  }

  if (marker !== null) {
    if (isDecisionConsequenceMarker(marker)) {
      if (label) {
        warn(state, DECISION_CONSEQUENCE_LABEL_UNSUPPORTED, markerLine);
        return [paragraphFromText(sealed)];
      }
      // Reparse the stripped body so pane children carry relative positions that
      // align with bodyState.lines — same contract as visitCalloutSegment.
      const bodyAst = parseMarkdownAst(bodyText);
      return [visitDecisionConsequenceBody(bodyText, bodyAst.children, markerLine, bodyStartLine, sealed, state)];
    }
    const kind = SUPPORTED_CALLOUT_MARKERS.has(marker.toUpperCase())
      ? normalizeCalloutKind(marker)
      : null;
    if (kind !== null) {
      return [visitCalloutBody(bodyText, kind, label, bodyStartLine, state)];
    }
    warn(state, `Callout marker ${marker} is not supported by this editor slice.`, markerLine);
  } else {
    warn(state, "Plain blockquotes are not supported yet.", markerLine);
  }
  const content = visitBlockChildren(node.children ?? [], "nested", state);
  return content.length > 0 ? content : [{ type: "paragraph", content: [] }];
}

function blockquoteStrippedBody(node: Blockquote, state: VisitorState): StrippedCalloutSource {
  const stripped = spanLines(node, state).map((line) => line.replace(/^\s{0,3}> ?/, ""));
  return calloutSourceFromStrippedLines(stripped, nodeStartLine(node));
}

function visitPaneBlockquote(node: Blockquote, state: VisitorState): TiptapNode[] {
  const markerLine = nodeStartLine(node);
  // Prefer line-split marker/label over AST first-paragraph text so soft-broken
  // body lines never become a spurious callout label.
  const source = blockquoteStrippedBody(node, state);
  const { marker, label, bodyText, bodyStartLine, classificationBlocked } = source;

  if (classificationBlocked) {
    warn(state, classificationBlocked, markerLine);
    const content = visitBlockChildren(node.children ?? [], "nested", state);
    return content.length > 0 ? content : [{ type: "paragraph", content: [] }];
  }

  if (marker !== null) {
    if (isDecisionConsequenceMarker(marker)) {
      warn(state, "Nested Decision/Consequence blocks are not supported yet.", markerLine);
    } else if (SUPPORTED_CALLOUT_MARKERS.has(marker.toUpperCase())) {
      return [visitCalloutBody(bodyText, normalizeCalloutKind(marker), label, bodyStartLine, state)];
    } else {
      warn(state, `Callout marker ${marker} is not supported by this editor slice.`, markerLine);
    }
  } else {
    warn(state, "Plain blockquotes are not supported yet.", markerLine);
  }
  const content = visitBlockChildren(node.children ?? [], "nested", state);
  return content.length > 0 ? content : [{ type: "paragraph", content: [] }];
}

function plainBlockquoteFallback(node: Blockquote, state: VisitorState): TiptapNode[] {
  const stripped = spanLines(node, state).map((line) => line.replace(/^\s{0,3}> ?/, ""));
  return [paragraphFromText(stripped.join("\n"))];
}

function visitPlainBlockquote(node: Blockquote, state: VisitorState): TiptapNode[] {
  const children = node.children ?? [];
  const paragraphs = children.filter((child): child is Paragraph => child.type === "paragraph");
  if (paragraphs.length === 0 || paragraphs.length !== children.length) {
    warn(state, "Plain blockquotes only support paragraph children yet.", nodeStartLine(node));
    return plainBlockquoteFallback(node, state);
  }
  if (paragraphs.some((paragraph) => paragraph.children.length === 0
    || paragraph.children.every((child) => child.type === "text" && child.value.trim() === ""))) {
    warn(state, "Plain blockquote paragraphs must contain inline content.", nodeStartLine(node));
    return plainBlockquoteFallback(node, state);
  }

  const diagnosticCount = state.diagnostics.length;
  const content = paragraphs.map((child) => visitParagraph(child, "nested", state));
  if (state.diagnostics.length !== diagnosticCount) {
    // Keep the former sealed projection for unsupported inline constructs. The
    // diagnostics prevent Save, while avoiding a quote node that the semantic
    // serializer cannot faithfully recreate.
    return plainBlockquoteFallback(node, state);
  }
  return [{ type: "blockquote", content }];
}

function visitBlockquote(node: Blockquote, context: AdmissionContext, state: VisitorState): TiptapNode[] {
  if (context === "document") {
    const isRootSourceForm = (node.position?.start.column ?? 1) === 1;
    if (!isRootSourceForm) {
      warn(state, "Indented or list-nested blockquotes/callouts are not supported yet.", nodeStartLine(node));
    }
    const segments = splitCalloutSegments(node, state);
    if (segments === null) {
      warn(state, "Plain blockquotes are not supported yet.", nodeStartLine(node));
      return plainBlockquoteFallback(node, state);
    }
    if (segments.length === 0) {
      return isRootSourceForm ? visitPlainBlockquote(node, state) : plainBlockquoteFallback(node, state);
    }
    return segments.map((segment) => visitCalloutSegment(segment, state));
  }

  if (context === "listItem") {
    return visitListItemBlockquote(node, state);
  }

  if (context === "pane") {
    return visitPaneBlockquote(node, state);
  }

  // Nested container inside callout: the parser already owns the dedented structure.
  const marker = leadingCalloutMarker(node);
  if (context === "callout" || context === "nested") {
    if (marker !== null && isDecisionConsequenceMarker(marker)) {
      warn(state, "Nested Decision/Consequence blocks are not supported yet.", nodeStartLine(node));
    } else {
      warn(state, "Nested callouts are not supported yet.", nodeStartLine(node));
    }
  } else {
    warn(
      state,
      marker !== null
        ? "Callouts nested in list items are not supported yet."
        : "Plain blockquotes are not supported yet.",
      nodeStartLine(node),
    );
  }
  const content = visitBlockChildren(node.children ?? [], "nested", state);
  return content.length > 0 ? content : [{ type: "paragraph", content: [] }];
}

function visitListItem(item: ListItem, list: List, context: AdmissionContext, state: VisitorState): TiptapNode {
  if (context !== "nested" && context !== "tableCell" && context !== "pane" && context !== "callout" && !list.ordered) {
    // Bullet-marker spelling: the parser established the list; only `-` is canonical.
    const marker = (state.lines[nodeStartLine(item) - 1] ?? "").trimStart().charAt(0);
    if (marker !== "-") {
      warn(state, "Only hyphen bullet markers are supported by this editor slice.", nodeStartLine(item));
    }
  }
  if (item.checked !== null && item.checked !== undefined) {
    warn(state, "Task-list items are not supported yet.", nodeStartLine(item));
  }
  const content: unknown[] = [];
  for (const child of item.children ?? []) {
    content.push(...visitBlockNode(child, "listItem", state));
  }
  if (content.length === 0) {
    content.push({ type: "paragraph", content: [] });
  } else if ((content[0] as { type?: string }).type !== "paragraph") {
    // TipTap's ListItem schema is `paragraph block*`; block-first semantic
    // content (callout / D/C / nested list) needs an empty structural paragraph
    // that serialization omits. This keeps Markdown → Editor → Save → reload
    // lossless without widening TipTap's list schema.
    content.unshift({ type: "paragraph", content: [] });
  }
  return { type: "listItem", content };
}

function visitList(node: List, context: AdmissionContext, state: VisitorState): TiptapNode[] {
  // A list nested inside a list item is diagnosed by the owning visitListItem.
  if (context === "document" && (node.position?.start.column ?? 1) !== 1) {
    warn(state, "Indented Markdown blocks and list continuations are not supported yet.", nodeStartLine(node));
  }
  const items = (node.children ?? []).map((item) => visitListItem(item, node, context, state));
  return [{
    type: node.ordered ? "orderedList" : "bulletList",
    ...(node.ordered ? { attrs: { start: node.start ?? 1 } } : {}),
    content: items,
  }];
}

/**
 * Split a table row source line on unescaped pipes outside code spans.
 * GFM requires escaped pipes even inside code spans; DungeonBuddy's admitted
 * subset (pre-rescue executable behavior) also allows raw pipes inside code
 * spans, so rows that mdast over-split get one source-form repair attempt.
 */
function splitTableRowSourcePreservingCodeSpans(line: string): string[] {
  const trimmed = line.trim().replace(/^\|/, "").replace(/\|\s*$/, "");
  const cells: string[] = [];
  let current = "";
  let openTicks = 0;
  let index = 0;
  while (index < trimmed.length) {
    const char = trimmed[index];
    if (char === "\\" && index + 1 < trimmed.length) {
      current += char + trimmed[index + 1];
      index += 2;
      continue;
    }
    if (char === "`") {
      let run = 0;
      while (trimmed[index + run] === "`") run += 1;
      if (openTicks === 0) openTicks = run;
      else if (run === openTicks) openTicks = 0;
      current += "`".repeat(run);
      index += run;
      continue;
    }
    if (char === "|" && openTicks === 0) {
      cells.push(current.trim());
      current = "";
      index += 1;
      continue;
    }
    current += char;
    index += 1;
  }
  cells.push(current.trim());
  return cells;
}

/**
 * Repair a row whose mdast cell count disagrees with the header because GFM
 * split a pipe inside a code span. Returns per-cell inline projections when
 * the code-span-aware source split matches the header width exactly;
 * otherwise null so the caller emits the uneven-row diagnostic.
 */
function repairUnevenTableRow(row: TableRow, width: number, state: VisitorState): TiptapNode[][] | null {
  const line = spanLines(row, state)[0] ?? "";
  const rawCells = splitTableRowSourcePreservingCodeSpans(line);
  if (rawCells.length !== width) return null;
  return rawCells.map((cellText) => {
    const cellState: VisitorState = {
      ...state,
      inTableCell: true,
      lines: [cellText],
      lineOffset: state.lineOffset + nodeStartLine(row) - 1,
    };
    return visitInlineFragment(cellText, cellState);
  });
}

function visitTableRow(
  row: TableRow,
  width: number,
  cellType: "tableHeader" | "tableCell",
  state: VisitorState,
  repairedCells?: TiptapNode[][],
): TiptapNode {
  const cells = row.children ?? [];
  return {
    type: "tableRow",
    content: Array.from({ length: Math.max(1, width) }, (_, index) => ({
      type: cellType,
      content: [{
        type: "paragraph",
        content: repairedCells?.[index] ?? (cells[index] ? visitInlineChildren(cells[index].children, { ...state, inTableCell: true }) : []),
      }],
    })),
  };
}

function visitTable(node: Table, context: AdmissionContext, state: VisitorState): TiptapNode[] {
  if (context === "listItem" || context === "tableCell" || context === "nested") {
    warn(state, "Tables nested inside list items or table cells are not supported yet.", nodeStartLine(node));
  }
  if (context === "document" && (node.position?.start.column ?? 1) !== 1) {
    warn(state, "Indented Markdown blocks and list continuations are not supported yet.", nodeStartLine(node));
  }
  const rows = node.children ?? [];
  const header = rows[0];
  const width = header?.children.length ?? 1;
  if ((node.align ?? []).some((align) => align != null)) {
    // The delimiter row is not an AST node; it is the source line after the header row.
    warn(
      state,
      "GFM table alignment markers are not represented by the current editor table model.",
      (header ? nodeEndLine(header) : nodeStartLine(node)) + 1,
    );
  }
  const repairedRows = new Map<number, TiptapNode[][]>();
  rows.slice(1).forEach((row, index) => {
    if ((row.children ?? []).length === width) return;
    const repaired = repairUnevenTableRow(row, width, state);
    if (repaired) {
      repairedRows.set(index + 1, repaired);
    } else {
      warn(
        state,
        "GFM table rows must have the same number of cells as the header for safe editing.",
        nodeStartLine(row),
      );
    }
  });
  if (!header) return [{ type: "paragraph", content: [] }];
  return [{
    type: "table",
    content: [
      visitTableRow(header, width, "tableHeader", state),
      ...rows.slice(1).map((row, index) => visitTableRow(row, width, "tableCell", state, repairedRows.get(index + 1))),
    ],
  }];
}

function visitBlockNode(node: RootContent, context: AdmissionContext, state: VisitorState): TiptapNode[] {
  switch (node.type) {
    case "paragraph":
      return [visitParagraph(node, context, state)];
    case "heading":
      return [visitHeading(node, context, state)];
    case "thematicBreak":
      return visitThematicBreak(node, context, state);
    case "list":
      return visitList(node, context, state);
    case "blockquote":
      return visitBlockquote(node, context, state);
    case "table":
      return visitTable(node, context, state);
    case "code": {
      if(node.lang==='dmb-work-plan-v1'&&context==='document'){
        const source=spanLines(node,state).join('\n');
        try{parseWorkPlanFence(source);return [{type:'surfaceWorkPlan',attrs:{source}}];}
        catch{warn(state,'Invalid or unclosed work-plan reference.',nodeStartLine(node));return [paragraphFromText(node.value)];}
      }
      if (node.lang === 'dmb-roll-table-v1' && context === 'document') {
        const source=spanLines(node,state).join('\n');
        try {
          parseTableFence(source);
          return [{type:'preparedTable',attrs:{source}}];
        } catch {
          warn(state,'Invalid or unclosed prepared table.',nodeStartLine(node));
          return [paragraphFromText(node.value)];
        }
      }
      const firstLine = spanLines(node, state)[0] ?? "";
      const fenced = node.lang != null || /`{3,}|~{3,}/.test(firstLine);
      warn(
        state,
        fenced
          ? "Fenced code blocks are not supported yet."
          : "Indented Markdown blocks and list continuations are not supported yet.",
        nodeStartLine(node),
      );
      return [paragraphFromText(node.value)];
    }
    case "html": {
      warn(state, "Raw HTML blocks are not supported yet.", nodeStartLine(node));
      return [paragraphFromText(sourceSlice(node, state))];
    }
    case "definition": {
      // Every spelling — zero-space, split destination, escaped label — arrives
      // here as a parsed node. No DungeonBuddy regex recognizes definitions.
      warn(state, "Reference-style link definitions are not supported yet.", nodeStartLine(node));
      return [paragraphFromText(sourceSlice(node, state))];
    }
    default: {
      warn(state, `Unsupported Markdown block node ${String(node.type)}.`, nodeStartLine(node));
      return [paragraphFromText(sourceSlice(node, state))];
    }
  }
}

function visitBlockChildren(
  nodes: RootContent[],
  context: AdmissionContext,
  state: VisitorState,
): TiptapNode[] {
  if (context === "document") return visitDocumentBlocks(nodes, state);
  return nodes.flatMap((node) => visitBlockNode(node, context, state));
}

function dedupeDiagnostics(diagnostics: MarkdownImportDiagnostic[]): MarkdownImportDiagnostic[] {
  const seen = new Set<string>();
  return diagnostics.filter((diagnostic) => {
    const key = `${diagnostic.line ?? 0} ${diagnostic.message}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

export type MarkdownAdmissionResult = {
  content: TiptapNode[];
  diagnostics: MarkdownImportDiagnostic[];
};

/**
 * Parse a frontmatter-free, newline-normalized Markdown body with the single
 * structural parser, then admit + project it into TipTap content. `lineOffset`
 * shifts diagnostic line numbers back into original-document coordinates when
 * leading frontmatter was stripped upstream (handoff §7).
 */
export function analyzeMarkdownBody(
  markdownBody: string,
  options: MarkdownImportOptions = {},
  lineOffset = 0,
): MarkdownAdmissionResult {
  const state: VisitorState = {
    lines: markdownBody.split("\n"),
    lineOffset,
    options,
    diagnostics: [],
  };
  const content = visitBlockChildren(parseMarkdownAst(markdownBody).children, "document", state);
  const tableIds=new Set<string>();
  for(const node of content) {
    if(node.type === 'surfaceWorkPlan'){const ref=parseWorkPlanFence(String(node.attrs?.source));const key='work-plan:'+workPlanIdentity(ref);if(tableIds.has(key))warn(state,'Duplicate work-plan reference.',1);tableIds.add(key);continue;}
    if(node.type !== 'preparedTable')continue;
    const table=parseTableFence(String(node.attrs?.source));
    if(tableIds.has(table.table_id))warn(state,'Duplicate prepared table ID.',1);
    tableIds.add(table.table_id);
  }
  return { content, diagnostics: dedupeDiagnostics(state.diagnostics) };
}
