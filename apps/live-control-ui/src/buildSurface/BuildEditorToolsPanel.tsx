import {useContext,useEffect,useLayoutEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import {TextSelection} from '@tiptap/pm/state';
import {isSelectedPassage,type SelectedPassage} from '../api/selectedPassage';
import {SelectionDiscussion} from '../agentInteraction/SelectionDiscussion';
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


type Anchor = {left:number; top:number};
type Capture = {passage:SelectedPassage; range?:Range};
type Composer = Capture & {anchor:Anchor};

export function captureBuildPassage(editor:Editor,title:string):SelectedPassage|null {
  const {doc,selection}=editor.state;
  if (!(selection instanceof TextSelection) || selection.empty) return null;
  const text=doc.textBetween(selection.from,selection.to,"\n",node=>node.type.name==="hardBreak" ? "\n" : "");
  return text.trim() ? {title,text} : null;
}

export function BuildSelectionTools({editor,title,world,formatting=true}:{
  editor:Editor;title:string;world:string|null;formatting?:boolean;
}) {
  const host=useContext(SelectionDiscussion);
  const canDiscuss=!!(host && world);
  const [point,setPoint]=useState<Anchor|null>(null);
  const [menu,setMenu]=useState<(Capture & {anchor:Anchor})|null>(null);
  const [composer,setComposer]=useState<Composer|null>(null);
  const toolbar=useRef<HTMLDivElement>(null);
  const chatButton=useRef<HTMLButtonElement>(null);

  function read():Capture|null {
    const passage=captureBuildPassage(editor,title);
    if (!passage) return null;
    const selection=window.getSelection();
    const range=selection?.rangeCount && editor.view.dom.contains(selection.anchorNode)
      && editor.view.dom.contains(selection.focusNode) ? selection.getRangeAt(0).cloneRange() : undefined;
    return {passage,range};
  }

  useEffect(() => {
    const close = () => setPoint(null);
    let frame=0;
    const update=()=>{
      cancelAnimationFrame(frame);
      frame=requestAnimationFrame(()=>{
        if (editor.isDestroyed || !editor.isEditable || !editor.isFocused || editor.state.selection.empty) return close();
        const selection=window.getSelection();
        if (!selection?.rangeCount || selection.isCollapsed || !editor.view.dom.contains(selection.anchorNode)
            || !editor.view.dom.contains(selection.focusNode)) return close();
        const rect=selection.getRangeAt(0).getBoundingClientRect();
        setPoint({left:rect.left,top:rect.top>58 ? rect.top-50 : rect.bottom+6});
      });
    };
    const blur=({event}:{event:FocusEvent})=>{
      if (!(event.relatedTarget instanceof Node) || !toolbar.current?.contains(event.relatedTarget)) close();
    };
    const escape=(event:KeyboardEvent)=>{if (event.key==="Escape") close();};
    document.addEventListener("selectionchange",update);
    document.addEventListener("keydown",escape);
    const dismiss=()=>{close();setMenu(null);};
    window.addEventListener("scroll",dismiss,true);
    window.addEventListener("resize",dismiss);
    editor.on("selectionUpdate",update);
    editor.on("blur",blur);
    return ()=>{
      cancelAnimationFrame(frame);
      document.removeEventListener("selectionchange",update);
      document.removeEventListener("keydown",escape);
      window.removeEventListener("scroll",dismiss,true);
      window.removeEventListener("resize",dismiss);
      editor.off("selectionUpdate",update);
      editor.off("blur",blur);
    };
  },[editor]);

  useEffect(()=>{
    if (!canDiscuss) return;
    const dom=editor.view.dom;
    const show=(event:MouseEvent|KeyboardEvent,anchor:Anchor)=>{
      if (event.defaultPrevented || editor.isDestroyed || !editor.isEditable) return;
      const captured=read();
      if (!captured) return;
      event.preventDefault();
      event.stopPropagation();
      setPoint(null);
      setMenu({...captured,anchor});
    };
    const contextMenu=(event:MouseEvent)=>{
      if (event.shiftKey) return;
      const hit=editor.view.posAtCoords({left:event.clientX,top:event.clientY});
      const selection=editor.state.selection;
      if (hit && hit.pos>=selection.from && hit.pos<=selection.to)
        show(event,{left:event.clientX,top:event.clientY});
    };
    const keyboard=(event:KeyboardEvent)=>{
      if (event.key!=="ContextMenu" && !(event.shiftKey && event.key==="F10")) return;
      const rect=editor.view.coordsAtPos(editor.state.selection.from);
      show(event,{left:rect.left,top:rect.bottom+6});
    };
    dom.addEventListener("contextmenu",contextMenu);
    dom.addEventListener("keydown",keyboard);
    return ()=>{
      dom.removeEventListener("contextmenu",contextMenu);
      dom.removeEventListener("keydown",keyboard);
    };
  },[editor,canDiscuss,title]);

  useLayoutEffect(()=>{
    if (menu) chatButton.current?.focus({preventScroll:true});
  },[menu]);

  if ((!point && !menu && !composer) || (!formatting && !canDiscuss)) return null;
  const anchor=menu?.anchor ?? point;
  const chatLabel="Chat about selection";
  const finish=()=>{setComposer(null);setMenu(null);setPoint(null);};
  const cancel=()=>{
    if (!editor.isDestroyed) editor.commands.focus(undefined,{scrollIntoView:false});
    finish();
  };
  return <>
    {!composer && anchor && <div ref={toolbar} className="build-selection-tools"
      style={{left:menu ? Math.max(6,Math.min(anchor.left,window.innerWidth-178))
        : Math.max(6,Math.min(anchor.left,window.innerWidth-(formatting ? 365 : 44))),
        top:Math.max(6,Math.min(anchor.top,window.innerHeight-52))}}
      role={menu ? "menu" : undefined} aria-label={menu ? "Selection actions" : undefined}
      onMouseDown={event=>event.preventDefault()}
      onBlur={event=>{if (!event.currentTarget.contains(event.relatedTarget)) setMenu(null);}}
      onKeyDown={event=>{
        if (event.key==="Escape") {event.preventDefault();cancel();}
      }}>
      {formatting && !menu && <BuildEditorToolsPanel editor={editor} selectionOnly/>}
      {canDiscuss && <button ref={chatButton} type="button" role={menu ? "menuitem" : undefined}
        className="build-selection-chat-action" aria-label={chatLabel} title={chatLabel}
        onClick={()=>{
          const captured=menu ?? read();
          if (captured) {
            const rect=captured.range?.getBoundingClientRect();
            setComposer({...captured,anchor:rect ? {left:rect.left,top:rect.bottom+8} : anchor});
          }
          setMenu(null);
          setPoint(null);
        }}>
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.7"
          strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M5 4h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-8l-5 4v-4H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z"/>
          <path d="M8 9h8m-8 4h5"/>
        </svg>
        {menu && chatLabel}
      </button>}
    </div>}
    {composer && host && world && createPortal(<SelectionComposer captured={composer} cancel={cancel}
      send={question=>!editor.isDestroyed && host.send(world,question,composer.passage)} finish={finish}/>,document.body)}
  </>;
}

function SelectionComposer({captured,cancel,send,finish}:{
  captured:Composer;cancel:()=>void;send:(question:string)=>boolean;finish:()=>void;
}) {
  const [question,setQuestion]=useState("");
  const [refused,setRefused]=useState(false);
  const input=useRef<HTMLTextAreaElement>(null);
  const valid=isSelectedPassage(captured.passage);
  useLayoutEffect(()=>{input.current?.focus();},[]);
  useLayoutEffect(()=>{
    if (!captured.range || !globalThis.CSS?.highlights || !globalThis.Highlight) return;
    CSS.highlights.set("build-discussion-selection",new Highlight(captured.range));
    return ()=>{CSS.highlights.delete("build-discussion-selection");};
  },[captured.range]);
  return <form className="build-selection-composer" aria-label="Chat about selection"
    style={{left:Math.max(8,Math.min(captured.anchor.left,window.innerWidth-356)),
      top:Math.max(8,Math.min(captured.anchor.top,window.innerHeight-278))}}
    onKeyDown={event=>{if (event.key==="Escape") {event.stopPropagation();cancel();}}}
    onSubmit={event=>{
      event.preventDefault();
      if (!valid || !question.trim()) return;
      if (send(question)) finish();
      else setRefused(true);
    }}>
    <label htmlFor="build-selection-question">Chat about selection</label>
    <blockquote aria-label="Attached selection">{captured.passage.text}</blockquote>
    {!valid && <p role="alert">{[...captured.passage.text].length>4000
      ? "Select up to 4,000 characters to attach the entire excerpt."
      : "Buddy couldn’t attach this selection. Try selecting the text again."}</p>}
    <textarea ref={input} id="build-selection-question" placeholder="What do you want to explore?"
      rows={2} value={question} onChange={event=>{setQuestion(event.target.value);setRefused(false);}}/>
    {refused && <p role="status">The World conversation isn’t ready. Try Send again in a moment.</p>}
    <div className="build-selection-composer__actions">
      <button type="button" onClick={cancel}>Cancel</button>
      <button type="submit" disabled={!valid || !question.trim()}>Send</button>
    </div>
  </form>;
}
