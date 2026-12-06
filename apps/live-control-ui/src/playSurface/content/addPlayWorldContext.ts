import { tiptapJsonToSemanticMarkdown } from "../../tiptap/markdown/calloutMarkdown";
import { markdownToTiptapDoc } from "../../tiptap/markdown/markdownToTiptap";
import { stripLeadingYamlFrontmatter } from "../../tiptap/markdown/stripLeadingYamlFrontmatter";
import { isValidGraphNodeId } from "../../tiptap/references/runbookReferences";
import { planContextEntries, worldContextReferences, type WorldContextReference } from "../../worldContext/worldContextReferences";

import { playInlineSceneBody } from "./playInlineSceneBody";

function insertion(markdown: string, sceneId?: string) {
  if (sceneId) {
    const scene = playInlineSceneBody(markdown, sceneId);
    if (!scene) throw new Error("Open an authored scene to add context.");
    return {
      offset: scene.contextStart,
      entries: markdownToTiptapDoc(markdown.slice(scene.contextStart, scene.end)).doc.content ?? [],
      separator: "\n\n",
    };
  }
  const { removedLength } = stripLeadingYamlFrontmatter(markdown);
  return {
    offset: removedLength,
    entries: planContextEntries(markdownToTiptapDoc(markdown).doc.content ?? []),
    separator: "",
  };
}

export function addPlayWorldContext(markdown: string, { nodeId, label, role }: WorldContextReference, sceneId?: string): string {
  if (!isValidGraphNodeId(nodeId) || !label.trim() || /[\r\n]/.test(label)) {
    throw new Error("Choose a valid World reference.");
  }
  const target = insertion(markdown, sceneId);
  const matches = (entry: WorldContextReference) => entry.explicit && entry.nodeId === nodeId && entry.role === role;
  if (worldContextReferences(target.entries).some(matches)) return markdown;
  const row = tiptapJsonToSemanticMarkdown({ type: "doc", content: [{
    type: "paragraph", content: [{ type: "text", text: `${role}: ` }, {
      type: "runbookReference", attrs: { kind: "ref", refType: "graph-node", refId: nodeId, label: label.trim() },
    }],
  }] }).trim();
  const suffix = markdown.slice(target.offset);
  const separatorAfter = /^\r?\n\r?\n/.test(suffix) ? "" : "\n\n";
  const updated = markdown.slice(0, target.offset) + target.separator + row + separatorAfter + suffix;
  if (!worldContextReferences(insertion(updated, sceneId).entries).some(entry => matches(entry) && entry.label === label.trim())) {
    throw new Error("Could not preserve this World reference.");
  }
  return updated;
}
