import {useEffect,useState} from 'react';
import type {Editor} from '@tiptap/core';

/** Editor state is observed inside the panel, without republishing its host generation. */
export function BuildEditorToolsPanel({editor,outlineOnly=false,selectionOnly=false}:{editor:Editor|null;outlineOnly?:boolean;selectionOnly?:boolean}) {
  const [,refresh]=useState(0);
  useEffect(()=>{
    if(!editor)return;
    const update=()=>refresh(value=>value+1);
    editor.on('transaction',update);
    return()=>{editor.off('transaction',update);};
  },[editor]);
  const headings: { position: number; level: number; text: string }[] = [];
  if (!selectionOnly) editor?.state.doc.descendants((node, position) => {
    if (node.type.name === "heading") headings.push({ position, level: node.attrs.level, text: node.textContent });
  });
  return <>{!outlineOnly && <div className="build-formatting" role="group" aria-label="Text formatting">
          <button type="button" disabled={!editor} aria-pressed={editor?.isActive("bold") ?? false}
            onClick={() => editor?.chain().focus().toggleBold().run()}>Bold</button>
          <button type="button" disabled={!editor} aria-pressed={editor?.isActive("italic") ?? false}
            onClick={() => editor?.chain().focus().toggleItalic().run()}>Italic</button>
          <button type="button" disabled={!editor} onClick={() => editor?.chain().focus().toggleHeading({ level: 2 }).run()}>Heading</button>
          <button type="button" disabled={!editor?.can().undo()} onClick={() => editor?.chain().focus().undo().run()}>Undo</button>
          <button type="button" disabled={!editor?.can().redo()} onClick={() => editor?.chain().focus().redo().run()}>Redo</button>
        </div>}{!!headings.length && <nav className="markdown-document-outline" aria-label="On this page">
          <ol>{headings.map(heading => <li key={heading.position}
            style={{ paddingInlineStart: `${Math.min(heading.level - 1, 2) * 0.75}rem` }}>
            <button type="button" onClick={() => editor?.chain().focus().setTextSelection(heading.position + 1).scrollIntoView().run()}>
              {heading.text || "Untitled section"}
            </button>
          </li>)}</ol>
        </nav>}</>;
}

// Keep the editor selection while using pointer formatting. Keyboard users
// can still invoke the same commands through the editor shortcuts.
export function BuildSelectionTools({editor}:{editor:Editor}) {
  const [point,setPoint] = useState<{left:number;top:number} | null>(null);
  useEffect(() => {
    const close = () => setPoint(null);
    const update = () => {
      if (editor.isDestroyed || !editor.isEditable || !editor.isFocused || editor.state.selection.empty) return close();
      const selection = window.getSelection();
      if (!selection?.rangeCount || !editor.view.dom.contains(selection.anchorNode)) return close();
      const rect = selection.getRangeAt(0).getBoundingClientRect();
      setPoint({left:Math.max(6, Math.min(rect.left, innerWidth - 330)), top:rect.top > 58 ? rect.top - 52 : rect.bottom + 6});
    };
    const escape = (event:KeyboardEvent) => { if (event.key === "Escape") close(); };
    document.addEventListener("selectionchange",update);
    document.addEventListener("keydown",escape);
    window.addEventListener("scroll",close,true);
    window.addEventListener("resize",close);
    editor.on("blur",close);
    return () => {
      document.removeEventListener("selectionchange",update);
      document.removeEventListener("keydown",escape);
      window.removeEventListener("scroll",close,true);
      window.removeEventListener("resize",close);
      editor.off("blur",close);
    };
  },[editor]);
  return point && <div className="build-selection-tools" style={point} onMouseDown={e=>e.preventDefault()}>
    <BuildEditorToolsPanel editor={editor} selectionOnly />
  </div>;
}
