import type { JSONContent } from "@tiptap/core";
import { isValidGraphNodeId } from "../tiptap/references/runbookReferences";

export const WORLD_CONTEXT_ROLES = ["Location", "Present", "Relevant", "Map", "Source"] as const;
export type WorldContextRole = typeof WORLD_CONTEXT_ROLES[number];

export type WorldContextReference = {
  nodeId: string;
  label: string;
  role: WorldContextRole;
  explicit?: boolean;
};

function graphReference(node: JSONContent, role: WorldContextRole): WorldContextReference | undefined {
  const attrs = node.attrs;
  if (node.type !== "runbookReference" || attrs?.refType !== "graph-node"
    || typeof attrs.refId !== "string" || !isValidGraphNodeId(attrs.refId)) return;
  const label = typeof attrs.label === "string" && attrs.label.trim() ? attrs.label : attrs.refId;
  return { nodeId: attrs.refId, label, role };
}

export function explicitWorldContextEntry(node: JSONContent): WorldContextReference | undefined {
  if (node.type !== "paragraph" || node.content?.length !== 2) return;
  const [label, link] = node.content;
  const role = WORLD_CONTEXT_ROLES.find(value => label.type === "text" && !label.marks?.length
    && label.text?.trimEnd() === `${value}:`);
  const reference = role && graphReference(link, role);
  return reference ? { ...reference, explicit: true } : undefined;
}

export function worldContextReferences(content: readonly JSONContent[]): WorldContextReference[] {
  const references = new Map<string, WorldContextReference>();
  function visit(node: JSONContent) {
    const reference = graphReference(node, "Relevant");
    if (reference && !references.has(`Relevant:${reference.nodeId}`)) {
      references.set(`Relevant:${reference.nodeId}`, reference);
    }
    node.content?.forEach(visit);
  }
  function visitEntry(node: JSONContent) {
    if (node.type === "pageRow" || node.type === "pageSlot") {
      node.content?.forEach(visitEntry);
      return;
    }
    const reference = explicitWorldContextEntry(node);
    if (reference) references.set(`${reference.role}:${reference.nodeId}`, reference);
    else visit(node);
  }
  content.forEach(visitEntry);
  return [...references.values()];
}

// Plan-wide references live before the first authored content in the Plan.
export function planContextEntries(content: readonly JSONContent[]): JSONContent[] {
  const firstOther = content.findIndex(node => !explicitWorldContextEntry(node));
  return content.slice(0, firstOther < 0 ? content.length : firstOther);
}

/** Keep context rows in the panel and preserve authored prose and inline links. */
export function sceneProse<T extends { bodyContent?: JSONContent[]; bodyText: string }>(scene: T): T {
  function withoutContext(nodes: JSONContent[]): JSONContent[] {
    let changed = false;
    const result = nodes.flatMap(node => {
      if (explicitWorldContextEntry(node)) {
        changed = true;
        return [];
      }
      if ((node.type === "pageRow" || node.type === "pageSlot") && node.content) {
        const content = withoutContext(node.content);
        if (content !== node.content) {
          changed = true;
          return content.length ? [{ ...node, content }] : [];
        }
      }
      return [node];
    });
    return changed ? result : nodes;
  }
  if (!scene.bodyContent) return scene;
  const bodyContent = withoutContext(scene.bodyContent);
  if (bodyContent === scene.bodyContent) return scene;
  // The flattened text still contains the removed rows and must not be used as fallback.
  return { ...scene, bodyContent, bodyText: "" };
}
