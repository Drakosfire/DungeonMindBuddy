import type {Editor} from "@tiptap/core";
import type {WorldQuestionRequest} from "../api/types";
import {useLayoutEffect, useMemo, useRef} from "react";
import {guestBuildActive} from "../guestWorld/guestBuildSession";
import {useHostedAuthStatus} from "../auth/HostedAuthGate";

type Workspace = "build" | "plan";
type WorkingCopy = {
  editor: Editor | null;
  title: string;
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

export function conversationAccount(status: string, subject: string | null) {
  return status === "local_operator" ? "local"
    : status === "authenticated" && subject ? "user:" + subject : null;
}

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
  excerpt(): Excerpt | undefined;
};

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

function excerpt(editor: Editor, title: string): Excerpt {
  const {doc, selection: {from, to}} = editor.state;
  // Bound traversal too. A selection outside the opening excerpt remains available.
  const read = (start: number, end: number, limit: number) =>
    doc.textBetween(start, Math.min(start + limit, end), "\n").slice(0, limit).replace(/[\uD800-\uDBFF]$/, "");
  return {
    title: title.slice(0, 512).replace(/[\uD800-\uDBFF]$/, ""),
    text: read(0, doc.content.size, 8000),
    selection: read(from, to, 4000),
    truncated: title.length > 512 || doc.content.size > 8000 || to - from > 4000,
  };
}

/** A retained registration cannot return a replacement editor after unmount. */
export function useWorkingTarget(copy: WorkingCopy): ReadWorkingTarget {
  const auth = useHostedAuthStatus();
  const account = guestBuildActive() ? null : conversationAccount(auth.status, auth.subject);
  const {editor, title, surface, worldId, localId, generation, editable, populated, documentId, revision, dirty} = copy;
  const target = useMemo(() => workingTarget({
    editor, title, surface, worldId, localId, generation, editable, populated, documentId, revision, dirty,
  }, account), [account, editor, title, surface, worldId, localId, generation, editable, populated, documentId, revision, dirty]);
  const current = useRef<typeof target>(null);
  useLayoutEffect(() => {
    current.current = target;
    return () => { current.current = null; };
  }, [target]);
  return useMemo(() => {
    const read = () => current.current === target ? target : null;
    return Object.assign(read, {
      excerpt: () => read() && editor?.isEditable && !editor.isDestroyed ? excerpt(editor, title) : undefined,
    });
  }, [target, editor, title]);
}
