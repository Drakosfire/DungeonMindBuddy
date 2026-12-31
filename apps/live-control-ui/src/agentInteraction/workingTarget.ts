import {conversationAccount} from "./conversationRequestStorage";
import {admitMarkdownInsertion, insertReviewedMarkdownAtAnchor} from "../documentEditing/markdownInsertion";
import {TextSelection} from "@tiptap/pm/state";
import type {Editor} from "@tiptap/core";
import type {WorldQuestionRequest} from "../api/types";
import {useLayoutEffect, useMemo, useRef} from "react";
import {guestBuildActive} from "../guestWorld/guestBuildSession";
import {useHostedAuthStatus} from "../auth/HostedAuthGate";

type Workspace = "build" | "plan";
type WorkingCopy = {
  editor: Editor | null;
  title: string;
  emptyScene?: boolean;
  createBranch?: (editor: Editor, text: string) => boolean;
  titleInput?: React.RefObject<HTMLInputElement | null>;
  surface: Workspace;
  worldId: string | null;
  localId: string;
  generation: number;
  editable: boolean;
  populated: boolean;
  documentId: string | null;
  revision: number | null;
  dirty: boolean;
};

/** Host-only metadata. No editor snapshot or save permission. */
export function workingTarget(copy: WorkingCopy, account: string | null) {
  const {worldId, localId, generation, surface, documentId, revision} = copy;
  if (!copy.editor || !account || !worldId || !localId || !copy.editable || !Number.isSafeInteger(generation) || generation < 0) return null;
  const base = {account, worldId, surface, localId, generation};
  if (documentId === null) return revision === null
    ? {...base, state: copy.populated ? "populated" as const : "empty" as const, documentId, revision} : null;
  return documentId && revision !== null && Number.isSafeInteger(revision) && revision > 0
    ? {...base, state: copy.dirty ? "dirty" as const : "saved" as const, documentId, revision} : null;
}

type Excerpt = NonNullable<WorldQuestionRequest["working_text"]>;
export type ReadWorkingTarget = {
  (): ReturnType<typeof workingTarget>;
  hasTextSelection?(): boolean;
  excerpt(): Excerpt | undefined;
  watchExcerpt?: (invalidate:()=>void, contentOnly?:boolean) => () => void;
  prepare(change: Change): ((text: string) => boolean) | undefined;
};

type Change = NonNullable<Excerpt["requested_change"]>;

export function requestedChange(message: string): Change | undefined {
  const instruction = message.trim().replace(/^please\s+/i, "");
  if (/\?|\b(?:chat|conversation|suggest|brainstorm|options|ideas|instead|without|based on|do not|don['’]t)\b/i.test(instruction)) return;
  if (/^(?:replace|revise|rewrite|shorten|expand) (?:the |this |my )?(?:selection|selected (?:text|passage|paragraph|sentence|words?))\b/i.test(instruction)) return "replace_selection";
  if (/^(?:draft|write|create|add|outline) (?:three|3) (?:branching )?scenes\b/i.test(instruction)
      && /\b(?:this|my) (?:plan|adventure)\b/i.test(instruction) && /\bif\b/i.test(instruction)) return "branch";
  if (/^(?:add|append) (?:a |one )?(?:new )?section .+ to (?:this|the|my) (?:page|draft)[.!]?$/i.test(instruction)) return "section";
  if (/^append (?:to (?:this|the|my) (?:page|draft|plan|adventure)\b|.+ to (?:this|the|my) (?:page|draft|plan|adventure)[.!]?$)/i.test(instruction)) return "append";
  if (/^(?:(?:title|name|call) (?:this|the|my) (?:page|draft|adventure|plan)|set (?:the |this |my )?(?:page |plan )?title to)\b/i.test(instruction)) return "title";
  if (/^(?:start|begin|open) (?:this|the|my) (?:page|draft|adventure|plan) with\b/i.test(instruction)
      || /^(?:(?:put|write|insert) .+ (?:on|into)|add .+ to) (?:this|the|my) (?:page|draft|plan)[.!]?$/i.test(instruction)) return "opening";
}

// Only unambiguous lore questions can omit an open saved document. Leave
// page references, mixed edits and ambiguous follow-ups with its owner.
export function asksWorldOnly(message: string) {
  const question = message.trim();
  if (!/^(?:who|what|when|where|why|which|how|did|does|is|are|tell me about)\b/i.test(question)
      || /\b(?:it|its|that|him|her|them|these|those|this|here|current|open|page|draft|document|plan|adventure|scene|card|selection|selected|passage|paragraph|notes|write|add|edit|create|insert|connect|append|replace|update|rewrite|change|revise|summarize)\b/i.test(question)) return false;
  return /\b(?:world|lore|graph|recaps?|sessions?|campaign|canon)\b/i.test(question)
    || /^(?:what do we know about|who lives in|who rules|where is|tell me about)\s+\S/i.test(question);
}

export function usesLocalSavedEdit(read: ReadWorkingTarget, message: string, surface: Workspace) {
  const change = requestedChange(message);
  if (change === "branch") return surface === "plan" && !!read.prepare(change);
  return change === "append" || change === "replace_selection" || (surface === "build" && change === "section");
}

export function prepareDraftTurn(read: ReadWorkingTarget | undefined, message: string,
  account: string, world: string, surface: Workspace,
  basis?: {documentId: string; revision: number}) {
  const change = requestedChange(message);
  if (change && read) {
    const target = read();
    if (target?.account === account && target.worldId === world && target.surface === surface
        && (basis ? target.documentId === basis.documentId && target.revision === basis.revision
          : target.documentId === null)) {
      const apply = read.prepare(change);
      const content = apply && read.excerpt();
      if (apply && content) return {content:{...content, requested_change:change}, apply};
    }
  }
  return {content:discussionExcerpt(read, message, account, world, surface)};
}

// Only an explicit reference to the open draft opts into sharing editor text.
export function discussionExcerpt(read: ReadWorkingTarget | undefined, message: string,
  account: string, world: string, surface: Workspace) {
  if (/^(?:please )?create .* and connect /i.test(message.trim())) return;
  const draft = /\b(?:this|my|current|unsaved) (?:page|draft|document|selection|passage)\b/i;
  const selected = /\b(?:the selection|selected (?:text|passage|paragraph|lines?))\b/i;
  if (!draft.test(message) && !selected.test(message)) return;
  const target = read?.();
  if (target?.account === account && target.worldId === world && target.surface === surface
      && target.documentId === null) return read?.excerpt();
}

export function watchEditorExcerpt(editor:Editor, invalidate:()=>void) {
  editor.on("update",invalidate);
  editor.on("selectionUpdate",invalidate);
  editor.on("destroy",invalidate);
  return () => {
    editor.off("update",invalidate);
    editor.off("selectionUpdate",invalidate);
    editor.off("destroy",invalidate);
  };
}

export function editorExcerpt(editor: Editor, title: string, range?: {from:number; to:number}): Excerpt {
  const {doc, selection: {from, to}} = editor.state;
  const start = range?.from ?? 0;
  const end = range?.to ?? doc.content.size;
  const selected = from >= start && to <= end;
  // Bound traversal too. A selection outside the opening excerpt remains available.
  const read = (start: number, end: number, limit: number) =>
    doc.textBetween(start, Math.min(start + limit, end), "\n").slice(0, limit).replace(/[\uD800-\uDBFF]$/, "");
  return {
    title: title.slice(0, 512).replace(/[\uD800-\uDBFF]$/, ""),
    text: read(start, end, 8000),
    selection: selected ? read(from, to, 4000) : "",
    truncated: title.length > 512 || end - start > 8000 || (selected && to - from > 4000),
  };
}

// Once shared across sessions, this editor cannot establish who authored
// the remaining text. A fresh editor starts a new ownership lifetime.
export function useDraftAccount(source:object | null) {
  const auth = useHostedAuthStatus();
  const account = guestBuildActive() ? null : conversationAccount(auth.status, auth.subject);
  const owners = useRef(new WeakMap<object,string|null>());
  useLayoutEffect(() => {
    if (!source) return;
    const known = owners.current;
    if (!known.has(source)) known.set(source,account);
    else if (known.get(source) !== account) known.set(source,null);
  }, [source,account]);
  return source && owners.current.has(source) && owners.current.get(source) !== account ? null : account;
}

/** A retained registration cannot return a replacement editor after unmount. */
export function useWorkingTarget(copy: WorkingCopy): ReadWorkingTarget {
  const account = useDraftAccount(copy.editor);
  const {editor, title, surface, worldId, localId, generation, editable, populated, documentId, revision, dirty} = copy;
  const target = useMemo(() => workingTarget({
    editor, title, surface, worldId, localId, generation, editable, populated, documentId, revision, dirty,
  }, account), [account, editor, title, surface, worldId, localId, generation, editable, populated, documentId, revision, dirty]);
  const current = useRef<typeof target>(null);
  useLayoutEffect(() => {
    current.current = target;
    return () => { current.current = null; };
  }, [target]);
  const {titleInput, createBranch, emptyScene} = copy;
  return useMemo(() => {
    const read = () => current.current === target ? target : null;
    return Object.assign(read, {
      hasTextSelection() {
        if (!read() || !editor?.isEditable || editor.isDestroyed) return false;
        const selection = editor.state.selection;
        return selection instanceof TextSelection && !selection.empty;
      },
      watchExcerpt(invalidate:()=>void, contentOnly=false) {
        if (!target || !editor || editor.isDestroyed) return () => {};
        if (!contentOnly) return watchEditorExcerpt(editor,invalidate);
        editor.on("update",invalidate);
        editor.on("destroy",invalidate);
        return () => {
          editor.off("update",invalidate);
          editor.off("destroy",invalidate);
        };
      },
      prepare(change: Change) {
        if (!read() || !editor?.isEditable || editor.isDestroyed) return;
        if (documentId && (change === "opening" || change === "title")) return;
        if (change === "section" && surface !== "build") return;
        if (change === "branch" && (surface !== "plan" || !createBranch || !(emptyScene || editor.isEmpty))) return;
        const input = titleInput?.current;
        if (change === "title" && (!input || input.disabled || title.trim())) return;
        if (change === "opening" && !(emptyScene || editor.isEmpty)) return;
        const {doc, selection} = editor.state;
        const {from, to, $from, $to} = selection;
        let anchor: number | {from: number; to: number} = change === "append" || change === "section" ? doc.content.size : emptyScene ? doc.content.size - 1 : 1;
        if (change === "replace_selection") {
          if (selection.empty || to - from > 4000 || !$from.sameParent($to)
              || $from.parent.type.name !== "paragraph") return;
          const selected = doc.textBetween(from, to);
          if (!selected.trim() || selected.length !== to - from) return;
          // Double-click selection can include adjacent spaces that prose admission trims.
          anchor = {from: to - selected.trimStart().length, to: from + selected.trimEnd().length};
        }
        if (change === "append" && (emptyScene || editor.isEmpty)) return;
        let consumed = false;
        return (text: string) => {
          if (consumed || !read() || editor.isDestroyed || !editor.isEditable || editor.state.doc !== doc
              || !text.trim() || text.length > 8000) return false;
          consumed = true;
          if (change === "title") {
            if (!input?.isConnected || input !== titleInput?.current || input.disabled || input.value !== title
                || /[\r\n]/.test(text) || text.length > 200) return false;
            // Use the text field's native undo stack and the same input handler as typing.
            input.focus();
            input.select();
            return read() !== null && input.ownerDocument.activeElement === input && input.value === title
              && input.selectionStart === 0 && input.selectionEnd === title.length && !input.readOnly
              && input.ownerDocument.execCommand("insertText", false, text.trim())
              && input.value === text.trim();
          }
          if (change === "branch") return createBranch!(editor, text);
          const {content} = admitMarkdownInsertion(text);
          const section = change === "section";
          if (!content.length || (section && (content.length < 2 || content[0].attrs?.level !== 2))
              || content.some((block, index) => block.type !== (section && index === 0 ? "heading" : "paragraph")
                || !block.content?.length || block.content.some(node => node.type !== "text" || node.marks?.length))) return false;
          if (!read() || editor.state.doc !== doc) return false;
          if (change === "replace_selection" && (editor.state.selection !== selection || content.length !== 1)) return false;
          insertReviewedMarkdownAtAnchor(editor, anchor, content, JSON.stringify(editor.getJSON()));
          editor.commands.focus(change === "replace_selection" ? undefined : "end");
          return true;
        };
      },
      excerpt: () => read() && editor?.isEditable && !editor.isDestroyed ? editorExcerpt(editor, title) : undefined,
    });
  }, [target, editor, title, titleInput, documentId, surface, createBranch, emptyScene]);
}
