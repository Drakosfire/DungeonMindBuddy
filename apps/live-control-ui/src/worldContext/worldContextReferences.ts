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

export function worldContextEntryRole(node: JSONContent): WorldContextRole | undefined {
  const prefix = node.type === "paragraph" ? node.content?.[0]?.text?.trimEnd() : undefined;
  return WORLD_CONTEXT_ROLES.find(value => prefix === `${value}:`);
}

export function worldContextReferences(content: readonly JSONContent[]): WorldContextReference[] {
  const references = new Map<string, WorldContextReference>();
  function visit(node: JSONContent, role: WorldContextRole, explicit = false) {
    const attrs = node.attrs;
    if (node.type === "runbookReference" && attrs?.refType === "graph-node"
      && typeof attrs.refId === "string" && isValidGraphNodeId(attrs.refId)) {
      const label = typeof attrs.label === "string" && attrs.label.trim() ? attrs.label : attrs.refId;
      references.set(`${role}:${attrs.refId}`, { nodeId: attrs.refId, label, role, ...(explicit ? { explicit } : {}) });
    }
    const entryRole = worldContextEntryRole(node);
    node.content?.forEach(child => visit(child, entryRole ?? role, entryRole !== undefined));
  }
  content.forEach(node => visit(node, "Relevant"));
  return [...references.values()];
}
