import { useEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import type { Editor } from "@tiptap/core";
import type { Node as EditorDocument } from "@tiptap/pm/model";
import { CALLOUT_KINDS, defaultCalloutLabel } from "./markdown/calloutMarkdown";
import type { ImageStudioView } from "../shared/useSurfaceImageStudio";
import "./editorBlockContextMenu.css";

export type OpenContextImage = (view: ImageStudioView, position: number) => void;
type Submenu = "blocks" | "images";

export type SceneActions = { scope: string; actions: { label: string; run: () => void }[] };

type MenuAnchor = { scope?: string; x: number; y: number; position: number; document: EditorDocument };

export function EditorBlockContextMenu({ editor, editable, openImage, addSceneButton, sceneActions, children }: {
  editor: Editor;
  editable: boolean;
  children: ReactNode;
  openImage?: OpenContextImage;
  sceneActions?: SceneActions;
  addSceneButton?: (position: number) => void;
}) {
  const [anchor, setAnchor] = useState<MenuAnchor | null>(null);
  const open = editable && anchor !== null && anchor.scope === sceneActions?.scope;
  const [expanded, setExpanded] = useState<Submenu | null>(null);

  useEffect(() => {
    if (!editable || anchor?.scope !== sceneActions?.scope) setAnchor(null);
  }, [editable, anchor, sceneActions?.scope]);

  useEffect(() => {
    if (!open) return;
    const close = (event: Event) => {
      if (event.target instanceof Element && event.target.closest(".editor-block-context-menu")) return;
      setAnchor(null);
    };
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
    setExpanded(null);
    setAnchor({
      x: Math.max(4, Math.min(x, window.innerWidth - 220)),
      y: Math.max(4, Math.min(y, window.innerHeight - (sceneActions ? 340 : 244))),
      position,
      scope: sceneActions?.scope,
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
          style={{ left: anchor.x, top: anchor.y, maxHeight: window.innerHeight - anchor.y - 4 }}
          onPointerDown={event => event.stopPropagation()}
          onBlur={event => {
            if (!event.currentTarget.contains(event.relatedTarget)) setAnchor(null);
          }}
          onKeyDown={event => {
            const items = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>('[role="menuitem"]'));
            const trigger = event.currentTarget.querySelector<HTMLButtonElement>('[aria-expanded="true"]');
            const target = event.target as HTMLButtonElement;
            if (event.key === "Escape") {
              event.preventDefault();
              event.stopPropagation();
              setAnchor(null);
              editor.commands.focus();
            } else if (event.key === "ArrowLeft" && expanded) {
              event.preventDefault();
              setExpanded(null);
              trigger?.focus();
            } else if (event.key === "ArrowRight" && target.dataset.submenu) {
              event.preventDefault();
              if (target === trigger) target.nextElementSibling?.querySelector("button")?.focus();
              else setExpanded(target.dataset.submenu === "blocks" ? "blocks" : "images");
            } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
              event.preventDefault();
              const direction = event.key === "ArrowDown" ? 1 : -1;
              const index = items.findIndex(item => item === event.target);
              items[(index + direction + items.length) % items.length]?.focus();
            }
          }}>
          {sceneActions?.actions.map(({ label, run }, index) => (
            <button key={label} type="button" role="menuitem" autoFocus={index === 0} onClick={() => {
              setAnchor(null);
              if (!editor.isDestroyed && editor.isEditable && editor.state.doc.eq(anchor.document)) run();
            }}>{label}</button>
          ))}
          <button type="button" role="menuitem" data-submenu="blocks" aria-expanded={expanded === "blocks"} autoFocus={!sceneActions}
            onClick={() => setExpanded(value => value === "blocks" ? null : "blocks")}>Blocks {expanded === "blocks" ? "▾" : "▸"}</button>
          {expanded === "blocks" && <div role="group" aria-label="Block types">
            {CALLOUT_KINDS.map((kind, index) => (
              <button key={kind} type="button" role="menuitem" autoFocus={index === 0} onClick={() => {
                setAnchor(null);
                if (editor.isDestroyed || !editor.isEditable || !editor.state.doc.eq(anchor.document)) return;
                editor.chain().setTextSelection(anchor.position).insertCallout({ kind }).focus().run();
              }}>Insert {defaultCalloutLabel(kind)} block</button>
            ))}
          </div>}
          {openImage && <>
            <button type="button" role="menuitem" data-submenu="images" aria-expanded={expanded === "images"}
              onClick={() => setExpanded(value => value === "images" ? null : "images")}>
              Add image {expanded === "images" ? "▾" : "▸"}
            </button>
            {expanded === "images" && <div role="group" aria-label="Image options">
              {(["library", "create"] as const).map(view => (
                <button key={view} type="button" role="menuitem" autoFocus={view === "library"} onClick={() => {
                  setAnchor(null);
                  if (editor.isDestroyed || !editor.isEditable || !editor.state.doc.eq(anchor.document)) return;
                  openImage(view, anchor.position);
                }}>{view === "library" ? "View image library" : "Generate an image"}</button>
              ))}
            </div>}
          </>}
          {addSceneButton && <button type="button" role="menuitem" onClick={() => {
            setAnchor(null);
            if (!editor.isDestroyed && editor.isEditable && editor.state.doc.eq(anchor.document)) addSceneButton(anchor.position);
          }}>Add scene button</button>}
        </div>,
        document.body,
      )}
    </div>
  );
}
