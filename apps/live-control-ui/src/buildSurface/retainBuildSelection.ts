import type {Editor} from '@tiptap/core';
import {TextSelection} from '@tiptap/pm/state';

// Chromium can deliver selectionchange after the composer already owns focus.
// Read the outgoing selection while it still belongs to this editor.
export function retainBuildSelection(editor:Editor) {
  const root=editor.view.dom;
  const retain=()=>{
    if(editor.isDestroyed || !editor.isEditable || editor.view.composing) return;
    const selection=root.ownerDocument.getSelection();
    if(!selection || selection.rangeCount!==1) return;
    const {doc,selection:prior,tr}=editor.state;
    if(!(prior instanceof TextSelection)) return;
    function resolve(node:Node|null,offset:number) {
      if(!node || !root.contains(node)) return null;
      const element=node.nodeType===Node.ELEMENT_NODE ? node as Element : node.parentElement;
      if(element?.closest('[contenteditable]')!==root) return null;
      const pos=editor.view.posAtDOM(node,offset);
      if(pos<0 || pos>doc.content.size) return null;
      // Compare the whole text block, including any suffix deleted in the DOM.
      const at=doc.resolve(pos);
      if(!at.depth || !at.parent.isTextblock) return null;
      const block=editor.view.nodeDOM(at.before());
      if(!block?.contains(node) || block.textContent!==at.parent.textContent) return null;
      return pos;
    }
    const anchor=resolve(selection.anchorNode,selection.anchorOffset);
    const head=resolve(selection.focusNode,selection.focusOffset);
    if(anchor===null || head===null || (prior.anchor===anchor && prior.head===head)) return;
    editor.view.dispatch(tr.setSelection(TextSelection.create(doc,anchor,head)).setMeta('addToHistory',false));
  };
  root.addEventListener('blur',retain);
  return ()=>root.removeEventListener('blur',retain);
}
