import {Editor} from '@tiptap/core';
import {expect,it,vi} from 'vitest';
import {DEFAULT_MARKDOWN_EDITOR_EXTENSIONS} from '../tiptap/MarkdownEditorCore';
import {retainBuildSelection} from './retainBuildSelection';

it.each([[5,5],[5,2]])('retains the native selection %i to %i before delayed selectionchange',(anchor,head)=>{
  const mount=document.createElement('div');
  document.body.append(mount);
  const editor=new Editor({element:mount,extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:'<p>Amber.</p>'});
  const root=editor.view.dom;
  const release=retainBuildSelection(editor);
  try {
    const node=root.querySelector('p')!.firstChild!;
    const change=vi.fn();
    editor.on('update',change);
    document.getSelection()!.setBaseAndExtent(node,anchor,node,head);
    root.dispatchEvent(new FocusEvent('blur'));
    expect(editor.state.selection).toMatchObject({anchor:anchor+1,head:head+1});
    expect(editor.getText()).toBe('Amber.');
    expect(change).not.toHaveBeenCalled();
    node.nodeValue='Other.';
    document.getSelection()!.collapse(node,1);
    root.dispatchEvent(new FocusEvent('blur'));
    expect(editor.state.selection).toMatchObject({anchor:anchor+1,head:head+1});
    node.nodeValue='Amber';
    for(const end of [node,node.parentNode!]){
      document.getSelection()!.collapse(end,end===node?5:1);
      root.dispatchEvent(new FocusEvent('blur'));
      expect(editor.state.selection).toMatchObject({anchor:anchor+1,head:head+1});
    }
    node.nodeValue='Amber.';
    const child=document.createElement('div');
    child.setAttribute('contenteditable','false');
    child.textContent='Preview';
    root.append(child);
    document.getSelection()!.collapse(child.firstChild!,1);
    root.dispatchEvent(new FocusEvent('blur'));
    expect(editor.state.selection).toMatchObject({anchor:anchor+1,head:head+1});
    release();
    document.getSelection()!.collapse(node,0);
    root.dispatchEvent(new FocusEvent('blur'));
    expect(editor.state.selection.head).toBe(head+1);
  } finally { release(); editor.destroy(); mount.remove(); }
});
