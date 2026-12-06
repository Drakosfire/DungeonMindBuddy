import { tiptapJsonToSemanticMarkdown } from "../../tiptap/markdown/calloutMarkdown";
import { markdownToTiptapDoc } from "../../tiptap/markdown/markdownToTiptap";
import { stripLeadingYamlFrontmatter } from "../../tiptap/markdown/stripLeadingYamlFrontmatter";
import { isValidGraphNodeId } from "../../tiptap/references/runbookReferences";
import { planContextEntries, worldContextReferences, type WorldContextReference } from "../../worldContext/worldContextReferences";

function references(markdown: string) {
  return worldContextReferences(planContextEntries(markdownToTiptapDoc(markdown).doc.content ?? []));
}

export function addPlayPlanContext(markdown: string, { nodeId, label, role }: WorldContextReference): string {
  if (!isValidGraphNodeId(nodeId) || !label.trim() || /[\r\n]/.test(label)) {
    throw new Error("Choose a valid World reference.");
  }
  if (references(markdown).some(entry => entry.nodeId === nodeId && entry.role === role)) return markdown;
  const row = tiptapJsonToSemanticMarkdown({ type: "doc", content: [{
    type: "paragraph", content: [{ type: "text", text: `${role}: ` }, {
      type: "runbookReference", attrs: { kind: "ref", refType: "graph-node", refId: nodeId, label: label.trim() },
    }],
  }] }).trim();
  const { removedLength } = stripLeadingYamlFrontmatter(markdown);
  const context = row + "\n\n";
  const updated = markdown.slice(0, removedLength) + context + markdown.slice(removedLength);
  if (!references(updated).some(entry => entry.nodeId === nodeId && entry.role === role && entry.label === label.trim())) {
    throw new Error("Could not preserve this World reference.");
  }
  return updated;
}
