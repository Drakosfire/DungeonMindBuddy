import type { Editor } from "@tiptap/core";
import type { InspectionPin } from "../api/nativeGraphInspection";
import { isValidGraphNodeId } from "../tiptap/references/runbookReferences";
import { explicitWorldContextEntry, worldContextReferences, type WorldContextReference, type WorldContextRole } from "./worldContextReferences";

export function addDocumentWorldReference(editor: Editor, worldId: string, pin: InspectionPin,
  nodeId: string, label: string, role: WorldContextRole) {
  if (editor.isDestroyed || !editor.isEditable || worldId !== pin.managed_world_id
    || pin.scope_mode !== "world" || pin.campaign_id !== null || !isValidGraphNodeId(nodeId) || !label.trim()) {
    throw new Error("Choose an object from this World.");
  }
  const { doc, schema } = editor.state;
  if (worldContextReferences(doc.toJSON().content ?? [])
    .some(reference => reference.explicit && reference.nodeId === nodeId && reference.role === role)) return;
  const reference = schema.nodes.runbookReference.create({
    kind: "ref", refType: "graph-node", refId: nodeId, label: label.trim(),
  });
  const paragraph = schema.nodes.paragraph.create(null, [schema.text(`${role}: `), reference]);
  const transaction = editor.state.tr.insert(doc.content.size, paragraph);
  editor.view.dispatch(transaction);
  if (!worldContextReferences(editor.getJSON().content ?? [])
    .some(entry => entry.explicit && entry.nodeId === nodeId && entry.role === role)) {
    throw new Error("Could not add the reference to this document.");
  }
}

export function removeDocumentWorldReference(editor: Editor, reference: WorldContextReference) {
  if (editor.isDestroyed || !editor.isEditable) throw new Error("Reopen the editable document.");
  const transaction = editor.state.tr;
  const changedRows = new Set<number>();
  editor.state.doc.descendants((node, position, parent) => {
    if (node.type.name === "pageRow" || node.type.name === "pageSlot") return true;
    if (parent?.type.name !== "doc" && parent?.type.name !== "pageSlot") return false;
    const entry = explicitWorldContextEntry(node.toJSON());
    if (entry?.nodeId !== reference.nodeId || entry.role !== reference.role) return false;
    if (parent?.type.name === "pageSlot") {
      const resolved = editor.state.doc.resolve(position);
      for (let depth = resolved.depth; depth > 0; depth--) {
        if (resolved.node(depth).type.name === "pageRow") {
          changedRows.add(resolved.before(depth));
          break;
        }
      }
    }
    transaction.delete(transaction.mapping.map(position), transaction.mapping.map(position + node.nodeSize));
    return false;
  });
  for (const originalPosition of changedRows) {
    const position = transaction.mapping.map(originalPosition);
    const row = transaction.doc.nodeAt(position);
    if (row?.type.name === "pageRow" && [...Array(row.childCount).keys()].every(index => row.child(index).childCount === 0)) {
      transaction.delete(position, position + row.nodeSize);
    }
  }
  if (!transaction.docChanged) throw new Error("That reference is no longer in this document.");
  editor.view.dispatch(transaction);
  if (worldContextReferences(editor.getJSON().content ?? [])
    .some(entry => entry.explicit && entry.nodeId === reference.nodeId && entry.role === reference.role)) {
    throw new Error("Could not remove the reference from this document.");
  }
}
