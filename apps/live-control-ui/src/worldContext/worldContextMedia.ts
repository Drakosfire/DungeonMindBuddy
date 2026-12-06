import type { JSONContent } from "@tiptap/core";

/** Use the document's own media and citations, with its existing World permissions. */
export function worldContextMaterial(content: readonly JSONContent[]) {
  const maps = new Map<string, JSONContent>();
  const sources = new Map<string, JSONContent>();
  function visit(node: JSONContent, labelledMap = false) {
    const attrs = node.attrs;
    if (node.type === "mediaImage" && typeof attrs?.assetId === "string" && typeof attrs.alt === "string"
      && (labelledMap || /\bmap\b/i.test(attrs.alt))) {
      maps.set(attrs.assetId, { type: "paragraph", content: [node] });
    }
    if (node.type === "runbookReference" && attrs?.refType === "citation" && typeof attrs.refId === "string") {
      sources.set(attrs.refId, { type: "paragraph", content: [node] });
    }
    const explicitMap = node.type === "paragraph" && /^Map:\s*$/i.test(node.content?.[0]?.text ?? "");
    node.content?.forEach(child => visit(child, labelledMap || explicitMap));
  }
  content.forEach(node => visit(node));
  return { maps: [...maps.values()], sources: [...sources.values()] };
}
