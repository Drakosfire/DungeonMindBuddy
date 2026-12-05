import {parseWorkPlanFence,workPlanFence,workPlanIdentity} from "../../surface/workPlans/workPlanReference";
import {parseTableFence} from "../../preparedTables/tableGrammar";
import { webSourceHref, validWebSourceTitle } from "./webSourceHref";
import { mediaMarkdown, starterIllustrationMarkdown } from "../../media/mediaReferences";
import {
  normalizeRunbookReferenceAttrs,
  runbookReferenceHref,
} from "../references/runbookReferences";
import {
  formatPlayableElementMarker,
  PlayableIdentitySerializationError,
  playableSerializationFailures,
  validatePlayableHeadingAttrs,
} from "../playable/playableElementIdentity";
import { formatPlayableOptionListItemMarker } from "./playableOptionMarker";

export const CALLOUT_KINDS = ["read-aloud", "gm-note", "rules", "warning"] as const;

export type CalloutKind = (typeof CALLOUT_KINDS)[number];

export interface CalloutAttrs {
  kind: CalloutKind;
  label?: string | null;
}

type JsonNode = {
  type?: unknown;
  attrs?: Record<string, unknown> | null;
  content?: unknown;
  marks?: unknown;
  text?: unknown;
};

type JsonMark = {
  type?: unknown;
  attrs?: Record<string, unknown> | null;
};

const KIND_ALIASES: Record<string, CalloutKind> = {
  "read-aloud": "read-aloud",
  "read-aloud-text": "read-aloud",
  readaloud: "read-aloud",
  read: "read-aloud",
  "gm-note": "gm-note",
  gmnote: "gm-note",
  gm: "gm-note",
  dm: "gm-note",
  "dm-note": "gm-note",
  rules: "rules",
  "rules-note": "rules",
  rule: "rules",
  warning: "warning",
  warn: "warning",
  danger: "warning",
  caution: "warning",
};

export function normalizeCalloutKind(input: unknown): CalloutKind {
  if (typeof input !== "string") return "warning";
  const key = input.trim().toLowerCase().replace(/[\s_]+/g, "-");
  return KIND_ALIASES[key] ?? "warning";
}

/** Canonical marker spelling for Decision/Consequence blockquotes (trim, lower, spaces/underscores → hyphens). */
export function normalizeDecisionConsequenceMarker(input: unknown): string {
  if (typeof input !== "string") return "";
  return input.trim().toLowerCase().replace(/[\s_]+/g, "-");
}

export function isDecisionConsequenceMarker(input: unknown): boolean {
  return normalizeDecisionConsequenceMarker(input) === "decision-consequence";
}

export function defaultCalloutLabel(kind: CalloutKind): string {
  return {
    "read-aloud": "Read aloud",
    "gm-note": "GM note",
    rules: "Rules",
    warning: "Warning",
  }[kind];
}

export function calloutKindToMarkdownMarker(kind: CalloutKind): string {
  return kind.toUpperCase();
}

function asNode(value: unknown): JsonNode | null {
  return value !== null && typeof value === "object" ? (value as JsonNode) : null;
}

function childNodes(node: JsonNode): JsonNode[] {
  if (!Array.isArray(node.content)) return [];
  return node.content.map(asNode).filter((child): child is JsonNode => child !== null);
}

function markdownMarks(value: unknown): JsonMark[] {
  if (!Array.isArray(value)) return [];
  return value.map(asNode).filter((mark): mark is JsonMark => mark !== null);
}

function escapeMarkdownLineStart(line: string): string {
  return line
    .replace(/^(\s{0,3})(#{1,6})(\s|$)/, "$1\\$2$3")
    .replace(/^(\s{0,3})(>)/, "$1\\$2")
    .replace(/^(\s{0,3})(-{3,})(\s*)$/, "$1\\$2$3")
    .replace(/^(\s{0,3})(=+)(\s*)$/, "$1\\$2$3")
    .replace(/^(\s{0,3})([-+=])(\s|$)/, "$1\\$2$3")
    .replace(/^(\s{0,3})(\d+)([.)])(\s|$)/, "$1$2\\$3$4");
}

function escapeMarkdownText(text: string): string {
  // Escape _ and ~ as well as emphasis/link controls. Unmarked TipTap text must
  // reimport as unmarked text: \_literal\_ / \~\~literal\~\~ stay stable across
  // import → serialize → reimport (italic/strike emit *…* / ~~…~~, not raw delimiters).
  return text
    .replace(/[\\`*_~[\]()]/g, "\\$&")
    .split("\n")
    .map(escapeMarkdownLineStart)
    .join("\n");
}

function normalizeSingleLineText(value: string): string {
  return value.replace(/\s+/g, " ").trim();
}

function calloutLabel(value: unknown): string {
  if (typeof value !== "string") return "";
  return escapeMarkdownText(normalizeSingleLineText(value)).replace(/>/g, "\\>");
}

function codeSpan(text: string): string {
  const longestBacktickRun = Math.max(0, ...Array.from(text.matchAll(/`+/g), (match) => match[0].length));
  const delimiter = "`".repeat(longestBacktickRun + 1);
  const padding = text.startsWith("`") || text.endsWith("`") ? " " : "";
  return `${delimiter}${padding}${text}${padding}${delimiter}`;
}

function escapeMarkdownHref(href: string): string {
  return href.replace(/ /g, "%20").replace(/[()]/g, "\\$&");
}

function safeMarkdownHref(value: unknown): string | null {
  if (typeof value !== "string") return null;

  const href = value.trim();
  if (!href || /[\u0000-\u001F\u007F]/.test(href) || href.startsWith("//")) return null;

  const schemeMatch = href.match(/^([a-z][a-z0-9+.-]*):/i);
  if (schemeMatch && !["http", "https", "mailto"].includes(schemeMatch[1].toLowerCase())) {
    return null;
  }

  if (/^https?:/i.test(href) && !webSourceHref(href)) return null;
  return escapeMarkdownHref(href);
}

function serializeTextWithMarks(text: string, marks: JsonMark[], heading = false): string {
  const markTypes = new Set(marks.map((mark) => mark.type).filter((type): type is string => typeof type === "string"));
  let result = markTypes.has("code") ? codeSpan(text) : escapeMarkdownText(text);

  if (!markTypes.has("code")) {
    if (heading) result = result.replace(/&(?=(?:#[\da-fx]+|[a-z][a-z\d]*);)/gi, "\\&")
      .replace(/</g, "\\<")
      .replace(/(^|\s)(#+)(?=\s*$)/g, "$1\\$2")
      .replace(/dmb-playable-element:/g, "dmb-playable-element\\:");
    if (markTypes.has("bold")) result = `**${result}**`;
    if (markTypes.has("italic")) result = `*${result}*`;
    if (markTypes.has("strike")) result = `~~${result}~~`;
  }

  const link = marks.find((mark) => mark.type === "link");
  const href = safeMarkdownHref(link?.attrs?.href);
  const title = link?.attrs?.title;
  const suffix = typeof title === "string" ? ` "${title.replaceAll('\\', '\\\\').replaceAll('"', '\\"')}"` : "";
  return href && validWebSourceTitle(title) ? `[${result}](${href}${suffix})` : result;
}

function inlineMarkdown(node: JsonNode): string {
  if (node.type === "text") {
    return serializeTextWithMarks(
      typeof node.text === "string" ? node.text : "",
      markdownMarks(node.marks),
    );
  }
  if (node.type === "mediaImage") return mediaMarkdown(String(node.attrs?.assetId ?? ''), String(node.attrs?.alt ?? ''), node.attrs?.width, node.attrs?.collapsed);
  if (node.type === "starterIllustration") return starterIllustrationMarkdown(node.attrs?.alt) ?? "";
  if (node.type === "hardBreak") return "\\\n";
  if (node.type === "runbookReference") {
    // In-memory attrs are semantic after versioned load migration.
    const attrs = normalizeRunbookReferenceAttrs(node.attrs ?? {}, { labelSource: "semantic" });
    const label = escapeMarkdownText(attrs.label);
    const hasKnownKind = node.attrs?.kind === "ref" || node.attrs?.kind === "action";
    const href = hasKnownKind ? runbookReferenceHref(attrs) : null;
    return href ? `[${label}](${href})` : label;
  }
  if (node.type === "graphNodeReference") {
    const nodeId = typeof node.attrs?.nodeId === "string" ? node.attrs.nodeId : "";
    const label = escapeMarkdownText(
      typeof node.attrs?.label === "string" && node.attrs.label.trim()
        ? node.attrs.label
        : nodeId,
    );
    return nodeId ? `[${label}](dmb-node:${nodeId})` : label;
  }
  return childNodes(node).map(inlineMarkdown).join("");
}

function indentLines(value: string, prefix: string): string {
  return value
    .split("\n")
    .map((line) => `${prefix}${line}`)
    .join("\n");
}

function serializeListItem(node: JsonNode, marker: string): string {
  const blocks = childNodes(node)
    .map((child) => ({ child, markdown: serializeNode(child) }))
    .filter((block) => Boolean(block.markdown));
  if (blocks.length === 0) return marker.trimEnd();
  const indent = " ".repeat(marker.length);
  const serializeFirst = (text: string): string => {
    const lines = text.split("\n");
    if (lines.length <= 1) return `${marker}${text}`;
    return `${marker}${lines[0]}\n${indentLines(lines.slice(1).join("\n"), indent)}`;
  };
  const [first, ...rest] = blocks;
  const head = serializeFirst(first!.markdown);
  // Two paragraphs need a blank line here or Markdown joins the continuation
  // into the first paragraph. Other first continuations (such as nested lists
  // and callouts) remain on the existing single-line boundary.
  const firstContinuationSeparator = first!.child.type === "paragraph" && rest[0]?.child.type === "paragraph"
    ? "\n\n"
    : "\n";
  // Later sibling blocks need a true blank line so MDAST keeps callouts/D/C
  // separate. Indent each block first, then join blank lines to avoid spaces on
  // otherwise empty separators.
  const continuation = rest.length > 0
    ? `${firstContinuationSeparator}${rest.map((part) => indentLines(part.markdown, indent)).join("\n\n")}`
    : "";
  return `${head}${continuation}`;
}

function serializeTableCell(node: JsonNode): string {
  const text = childNodes(node)
    .map((child) => child.type === "paragraph"
      ? childNodes(child).map((inline) => inline.type === "hardBreak" ? "<br>" : inlineMarkdown(inline)).join("")
      : serializeNode(child))
    .filter(Boolean)
    .join(" ")
    .replace(/\s*\n\s*/g, " ")
    .trim();
  return text.replace(/\|/g, "\\|");
}

function serializeTable(node: JsonNode): string {
  const rows = childNodes(node);
  if (rows.length === 0) return "";

  const width = Math.max(1, ...rows.map((row) => childNodes(row).length));
  const serializedRows = rows.map((row) => {
    const cells = childNodes(row).map(serializeTableCell);
    while (cells.length < width) cells.push("");
    return `| ${cells.join(" | ")} |`;
  });
  const separator = `| ${Array.from({ length: width }, () => "---").join(" | ")} |`;
  return [serializedRows[0], separator, ...serializedRows.slice(1)].join("\n");
}

function serializeCallout(node: JsonNode): string {
  const kind = normalizeCalloutKind(node.attrs?.kind);
  const label = calloutLabel(node.attrs?.label);
  const marker = `> [!${calloutKindToMarkdownMarker(kind)}]${label ? ` ${label}` : ""}`;
  const body = childNodes(node).map(serializeNode).filter(Boolean).join("\n\n");
  return body ? `${marker}\n${indentLines(body, "> ")}` : marker;
}

function serializeBlockquote(node: JsonNode): string {
  const body = childNodes(node).map(serializeNode).filter(Boolean).join("\n\n");
  if (!body) return ">";
  return body
    .split("\n")
    .map((line) => (line === "" ? ">" : `> ${line}`))
    .join("\n");
}

function paneBodyMarkdown(pane: JsonNode): string {
  return childNodes(pane).map(serializeNode).filter(Boolean).join("\n\n");
}

/** Semantic Markdown for the paired Decision / Consequence prep block. */
export function serializeDecisionConsequence(node: JsonNode): string {
  const panes = childNodes(node);
  const decision = panes.find((child) => child.type === "decisionPane") ?? null;
  const consequence = panes.find((child) => child.type === "consequencePane") ?? null;
  const decisionBody = decision ? paneBodyMarkdown(decision) : "";
  const consequenceBody = consequence ? paneBodyMarkdown(consequence) : "";
  const decisionSection = decisionBody ? `### Decision\n${decisionBody}` : "### Decision";
  const consequenceSection = consequenceBody ? `### Consequence\n${consequenceBody}` : "### Consequence";
  const sections = `${decisionSection}\n\n${consequenceSection}`;
  const body = sections
    .split("\n")
    .map((line) => (line === "" ? ">" : `> ${line}`))
    .join("\n");
  return `> [!DECISION-CONSEQUENCE]\n${body}`;
}

function serializeNode(node: JsonNode): string {
  switch (node.type) {
    case "surfaceWorkPlan": return workPlanFence(parseWorkPlanFence(String(node.attrs?.source??'')));
    case "preparedTable": {
      const source=String(node.attrs?.source ?? '');
      parseTableFence(source);
      return source;
    }
    case "doc": {
      const seen=new Set<string>();
      for(const child of childNodes(node)){if(child.type==='surfaceWorkPlan'){
        const key=workPlanIdentity(parseWorkPlanFence(String(child.attrs?.source??'')));
        if(seen.has(key))throw new Error('Duplicate work-plan reference.');seen.add(key);
      }}
      return childNodes(node).map(serializeNode).filter(Boolean).join("\n\n");
    }
    case "text":
      return inlineMarkdown(node);
    case "hardBreak":
      return "\\\n";
    case "mediaImage":
    case "starterIllustration":
    case "runbookReference":
    case "graphNodeReference":
      return inlineMarkdown(node);
    case "paragraph":
      return childNodes(node).map(inlineMarkdown).join("");
    case "heading": {
      const playable = validatePlayableHeadingAttrs(node.attrs);
      const requestedLevel = Number(node.attrs?.level);
      const level = playable.status === "canonical"
        ? playable.level
        : (Number.isInteger(requestedLevel) ? Math.min(6, Math.max(1, requestedLevel)) : 2);
      const text = childNodes(node).map(child => child.type === "text"
        ? serializeTextWithMarks(String(child.text ?? ""), markdownMarks(child.marks), true)
        : inlineMarkdown(child)).join("");
      const headingLine = `${"#".repeat(level)} ${text}`;
      if (playable.status !== "canonical") return headingLine;
      return `${formatPlayableElementMarker(playable.identity)}\n${headingLine}`;
    }
    case "horizontalRule":
      return "---";
    case "bulletList":
      return childNodes(node).map((child) => {
        const optionMarker = formatPlayableOptionListItemMarker(child);
        const item = serializeListItem(child, "- ");
        return optionMarker ? `${optionMarker}\n${item}` : item;
      }).join("\n");
    case "orderedList": {
      const start = Number(node.attrs?.start);
      const first = Number.isInteger(start) ? start : 1;
      return childNodes(node)
        .map((child, index) => {
          const optionMarker = formatPlayableOptionListItemMarker(child);
          const item = serializeListItem(child, `${first + index}. `);
          return optionMarker ? `${optionMarker}\n${item}` : item;
        })
        .join("\n");
    }
    case "listItem":
      return childNodes(node).map(serializeNode).filter(Boolean).join("\n");
    case "table":
      return serializeTable(node);
    case "tableRow":
    case "tableHeader":
    case "tableCell":
      return childNodes(node).map(serializeNode).filter(Boolean).join(" ");
    case "callout":
      return serializeCallout(node);
    case "blockquote":
      return serializeBlockquote(node);
    case "decisionConsequence":
      return serializeDecisionConsequence(node);
    case "decisionPane":
    case "consequencePane":
      return paneBodyMarkdown(node);
    default: {
      const text = inlineMarkdown(node);
      return text || `[Unsupported ${typeof node.type === "string" ? node.type : "node"}]`;
    }
  }
}

export function tiptapJsonToSemanticMarkdown(doc: unknown): string {
  const node = asNode(doc);
  if (!node) return "";
  const failures = playableSerializationFailures(doc);
  if (failures.length > 0) {
    throw new PlayableIdentitySerializationError(failures);
  }
  return `${serializeNode(node).trim()}\n`;
}
