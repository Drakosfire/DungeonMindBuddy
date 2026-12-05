import type { Node as ProseMirrorNode } from "@tiptap/pm/model";
import { Decoration } from "@tiptap/pm/view";
import { createRoot, type Root } from "react-dom/client";
import { InlineSavedStatblock } from "../statblocks/InlineSavedStatblock";
import { admittedSavedStatblockTarget } from "../statblocks/savedStatblockLocation";

export function sceneStatblockWidget(node: ProseMirrorNode, pos: number, worldId: string): Decoration | null {
  const link = node.isTextblock && node.type.name === "paragraph" && node.childCount === 1 ? node.firstChild : null;
  const href = link?.isText && link.marks.length === 1 ? link.marks[0]?.attrs.href : null;
  const target = typeof href === "string" ? admittedSavedStatblockTarget(href) : null;
  if (!target || !link?.text) return null;
  const label = link.text;
  return Decoration.widget(pos + node.nodeSize, () => {
    const element = document.createElement("div");
    element.contentEditable = "false";
    const root = createRoot(element);
    roots.set(element, root);
    root.render(<InlineSavedStatblock target={target} label={label} worldId={worldId} />);
    return element;
  }, {
    side: -1,
    key: JSON.stringify([pos, worldId, href, label]),
    ignoreSelection: true,
    stopEvent: () => true,
    destroy(element) {
      const root = roots.get(element);
      roots.delete(element);
      if (root) queueMicrotask(() => root.unmount());
    },
  });
}

const roots = new WeakMap<globalThis.Node, Root>();
