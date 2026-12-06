import { useEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import type { Editor } from "@tiptap/core";
import type { Node as EditorDocument } from "@tiptap/pm/model";
import { CALLOUT_KINDS, defaultCalloutLabel } from "./markdown/calloutMarkdown";
import "./editorBlockContextMenu.css";

type MenuAnchor = { x: number; y: number; position: number; document: EditorDocument };

export function EditorBlockContextMenu({ editor, editable, children }: {
  editor: Editor;
  editable: boolean;
  children: ReactNode;
}) {
  const [anchor, setAnchor] = useState<MenuAnchor | null>(null);
  const open = editable && anchor !== null;
  const [expanded, setExpanded] = useState(false);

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
    setExpanded(false);
    setAnchor({
      x: Math.max(4, Math.min(x, window.innerWidth - 220)),
      y: Math.max(4, Math.min(y, window.innerHeight - 244)),
      position,
      document: editor.state.doc,
    });
  }

  return (
    <div className="editor-block-context-target"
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
        <div role="menu" aria-label="Insert editor block" className="editor-block-context-menu"
          style={{ left: anchor.x, top: anchor.y }}
          onPointerDown={event => event.stopPropagation()}
          onBlur={event => {
            if (!event.currentTarget.contains(event.relatedTarget)) setAnchor(null);
          }}
          onKeyDown={event => {
            const items = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>('[role="menuitem"]'));
            const trigger = items[0];
            if (event.key === "Escape") {
              event.preventDefault();
              event.stopPropagation();
              setAnchor(null);
              editor.commands.focus();
            } else if (event.key === "ArrowLeft" && expanded) {
              event.preventDefault();
              setExpanded(false);
              trigger?.focus();
            } else if (event.key === "ArrowRight" && event.target === trigger) {
              event.preventDefault();
              if (expanded) items[1]?.focus();
              else setExpanded(true);
            } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
              event.preventDefault();
              const direction = event.key === "ArrowDown" ? 1 : -1;
              const index = items.findIndex(item => item === event.target);
              items[(index + direction + items.length) % items.length]?.focus();
            }
          }}>
          <button type="button" role="menuitem" aria-expanded={expanded} autoFocus
            onClick={() => setExpanded(value => !value)}>Blocks {expanded ? "▾" : "▸"}</button>
          {expanded && <div role="group" aria-label="Block types">
            {CALLOUT_KINDS.map((kind, index) => (
              <button key={kind} type="button" role="menuitem" autoFocus={index === 0} onClick={() => {
                setAnchor(null);
                if (editor.isDestroyed || !editor.isEditable || !editor.state.doc.eq(anchor.document)) return;
                editor.chain().setTextSelection(anchor.position).insertCallout({ kind }).focus().run();
              }}>Insert {defaultCalloutLabel(kind)} block</button>
            ))}
          </div>}
        </div>,
        document.body,
      )}
    </div>
  );
}
