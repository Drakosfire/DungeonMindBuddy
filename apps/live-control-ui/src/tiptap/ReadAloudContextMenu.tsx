import { useEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import type { Editor } from "@tiptap/core";
import type { Node as EditorDocument } from "@tiptap/pm/model";
import "./readAloudContextMenu.css";

type MenuAnchor = { x: number; y: number; position: number; document: EditorDocument };

export function ReadAloudContextMenu({ editor, editable, children }: {
  editor: Editor;
  editable: boolean;
  children: ReactNode;
}) {
  const [anchor, setAnchor] = useState<MenuAnchor | null>(null);
  const open = editable && anchor !== null;

  useEffect(() => {
    if (!editable) setAnchor(null);
  }, [editable]);

  useEffect(() => {
    if (!open) return;
    const close = () => setAnchor(null);
    document.addEventListener("pointerdown", close);
    window.addEventListener("resize", close);
    document.addEventListener("scroll", close, true);
    return () => {
      document.removeEventListener("pointerdown", close);
      window.removeEventListener("resize", close);
      document.removeEventListener("scroll", close, true);
    };
  }, [open]);

  function show(x: number, y: number, position: number) {
    setAnchor({
      x: Math.max(4, Math.min(x, window.innerWidth - 220)),
      y: Math.max(4, Math.min(y, window.innerHeight - 56)),
      position,
      document: editor.state.doc,
    });
  }

  return (
    <div className="read-aloud-context-target"
      onContextMenu={event => {
        if (!editable || !editor.isEditable || event.shiftKey || !editor.view.dom.contains(event.target as Node)) return;
        const hit = editor.view.posAtCoords({ left: event.clientX, top: event.clientY });
        if (!hit) return;
        event.preventDefault();
        show(event.clientX, event.clientY, hit.pos);
      }}
      onKeyDown={event => {
        if (!editable || !editor.isEditable || !editor.view.dom.contains(event.target as Node)
          || (event.key !== "ContextMenu" && !(event.shiftKey && event.key === "F10"))) return;
        event.preventDefault();
        const position = editor.state.selection.from;
        const rect = editor.view.coordsAtPos(position);
        show(rect.left, rect.bottom, position);
      }}
    >
      {children}
      {open && createPortal(
        <div role="menu" aria-label="Insert editor block" className="read-aloud-context-menu"
          style={{ left: anchor.x, top: anchor.y }}
          onPointerDown={event => event.stopPropagation()}
          onBlur={event => {
            if (!event.currentTarget.contains(event.relatedTarget)) setAnchor(null);
          }}
          onKeyDown={event => {
            if (event.key !== "Escape") return;
            event.preventDefault();
            event.stopPropagation();
            setAnchor(null);
            editor.commands.focus();
          }}>
          <button type="button" role="menuitem" autoFocus onClick={() => {
            setAnchor(null);
            if (editor.isDestroyed || !editor.isEditable || !editor.state.doc.eq(anchor.document)) return;
            editor.chain().setTextSelection(anchor.position).insertCallout({ kind: "read-aloud" }).focus().run();
          }}>Insert Read Aloud block</button>
        </div>,
        document.body,
      )}
    </div>
  );
}
