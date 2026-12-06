import { parseMarkdownAst } from "../../tiptap/markdown/parseMarkdownAst";
import { markdownToTiptapDoc } from "../../tiptap/markdown/markdownToTiptap";
import { parsePlayableHtmlComment } from "../../tiptap/playable/playableElementIdentity";
import { explicitWorldContextEntry } from "../../worldContext/worldContextReferences";

export function playInlineSceneBody(markdown: string, sceneId: string) {
  const nodes = parseMarkdownAst(markdown).children;
  let headingIndex = -1;
  for (const [index, node] of nodes.entries()) {
    if (node.type !== "html") continue;
    const marker = parsePlayableHtmlComment(node.value);
    if (marker.status !== "canonical" || marker.identity.kind !== "scene" || marker.identity.id !== sceneId) continue;
    if (headingIndex !== -1) return null;
    headingIndex = index + 1;
  }
  if (headingIndex < 0) return null;
  const heading = nodes[headingIndex];
  if (heading?.type !== "heading" || heading.position?.end.offset == null) return null;
  let start = heading.position.end.offset;
  let end = markdown.length;
  for (const node of nodes.slice(headingIndex + 1)) {
    const offset = node.position?.start.offset;
    if (offset == null) return null;
    if ((node.type === "html" && parsePlayableHtmlComment(node.value).status === "canonical")
      || (node.type === "heading" && node.depth <= heading.depth)) {
      end = offset;
      break;
    }
  }
  // Sidebar references are authored ahead of prose. Keep that prefix byte-for-byte.
  for (const node of nodes.slice(headingIndex + 1)) {
    const from = node.position?.start.offset, to = node.position?.end.offset;
    if (from == null || to == null || from >= end || node.type !== "paragraph") break;
    const entry = markdownToTiptapDoc(markdown.slice(from, to)).doc.content?.[0];
    if (!entry || !explicitWorldContextEntry(entry)) break;
    start = to;
  }
  return { start, end, markdown: markdown.slice(start, end).trim() };
}
