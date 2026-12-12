import {useCallback, useLayoutEffect, useMemo, useRef} from "react";
import {guestBuildActive} from "../guestWorld/guestBuildSession";
import {useHostedAuthStatus} from "../auth/HostedAuthGate";

type Workspace = "build" | "plan";
type WorkingCopy = {
  editor: object | null;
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

export type ReadWorkingTarget = () => ReturnType<typeof workingTarget>;

/** A retained registration cannot return a replacement editor after unmount. */
export function useWorkingTarget(copy: WorkingCopy): ReadWorkingTarget {
  const auth = useHostedAuthStatus();
  const account = guestBuildActive() ? null : conversationAccount(auth.status, auth.subject);
  const {editor, surface, worldId, localId, generation, editable, populated, documentId, revision, dirty} = copy;
  const target = useMemo(() => workingTarget({
    editor, surface, worldId, localId, generation, editable, populated, documentId, revision, dirty,
  }, account), [account, editor, surface, worldId, localId, generation, editable, populated, documentId, revision, dirty]);
  const current = useRef<typeof target>(null);
  useLayoutEffect(() => {
    current.current = target;
    return () => { current.current = null; };
  }, [target]);
  return useCallback(() => current.current === target ? target : null, [target]);
}
