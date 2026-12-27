import {fieldKey,FieldChange} from "./FieldChange";
import {draftKey, useDraftUndo} from "./DraftEditors";
import type {DraftEdits} from "./ConversationDraftEditor";
import {observeDocumentReceipt} from "./documentReceipt";
import { observeGraphReceipt } from "../graphReceipt";
import { lazy, Suspense, useEffect, useRef, useState } from "react";
import type { ConversationGraphWriteReceipt, SavedDocumentLink, SavedLooseEnd, SavedPassageLink } from "../api/types";
import { readActiveConversationMessages, undoSavedAction } from "../api/conversationLibraryApi";
import "./SavedAction.css";

const DraftEditor = lazy(async()=>({default:(await import("./ConversationDraftEditor")).ConversationDraftEditor}));

interface Props {
  world: string;
  conversation?: string | null;
  turn: string;
  summary: string | null;
  graph?: ConversationGraphWriteReceipt | null;
  documentLink?: SavedDocumentLink;
  passage?: SavedPassageLink | null;
  looseEnd?: SavedLooseEnd;
  refresh?: () => void;
  edits?: DraftEdits;
  onDraft?:(id:string,active:boolean)=>void;
}

export function SavedAction({world, conversation, turn, summary, graph, passage, looseEnd, documentLink:link, refresh, edits, onDraft}: Props) {
  const draft = link && "kind" in link && link.kind==="chat_draft" ? link : undefined;
  const combat = link && "kind" in link && link.kind==="combat_note" ? link : undefined;
  const play = link && "kind" in link && link.kind==="play_field" ? link : undefined;
  const documentLink = link && "document_id" in link ? link : undefined;
  const scope = conversation && draft && draft.turn_id===turn ? {worldId:world,conversationId:conversation,
    turnId:draft.producer_turn_id,draftNumber:draft.draft_number} : undefined;
  const reserveDraft = useDraftUndo();
  const [localEdits] = useState<DraftEdits>(()=>new Map());
  const change = graph?.change ?? passage?.change ?? link?.change ?? looseEnd?.change;
  const [state, setState] = useState<"ready" | "checking" | "unknown" | "denied" | "conflict" | "done">("ready");
  const busy = useRef(false);
  const [draftBusy,setDraftBusy] = useState(false);
  const undone = Boolean(change?.undo) || state === "done";
  const field=play ?? combat;
  const hasGraph = Boolean(graph);
  const documentId = documentLink?.document_id ?? passage?.document_id ?? (field && fieldKey(field));
  const runRevision = play?.field==="scene_note" && !undone ? play.run_revision : undefined;
  useEffect(() => {
    if (documentId) observeDocumentReceipt({world, documentId, turn, undone, ...(runRevision!==undefined && {runRevision})});
  }, [world, documentId, turn, undone, runRevision]);
  useEffect(() => {
    if (hasGraph) observeGraphReceipt(world, turn, undone);
  }, [hasGraph, world, turn, undone]);
  const unavailable = state === "denied" || state === "conflict";
  async function undo() {
    if (!conversation || !change || busy.current || undone || unavailable) return;
    const release = scope ? reserveDraft(draftKey(scope)) : undefined;
    if (release === null) {
      setDraftBusy(true);
      return;
    }
    setDraftBusy(false);
    busy.current = true;
    setState("checking");
    try {
      try {
        await undoSavedAction(world, conversation, turn);
      } catch (error) {
        const status = (error as {status?: number})?.status;
        if (status && [401, 403, 404, 409].includes(status)) throw error;
        // An interrupted acknowledgement may follow a committed write. Only
        // read history automatically. Another POST requires a user gesture.
        const history = await readActiveConversationMessages(world, undefined, AbortSignal.timeout(8000))
          .catch(() => null);
        if (!history) throw error;
        const row = history.messages.find(item => item.turn_id === turn);
        if (history.world_id !== world || history.conversation_id !== conversation ||
            row?.status !== "completed") throw error;
        const receipt = graph ? row.graph_write_receipt : passage ? row.saved_passage
          : looseEnd ? row.saved_loose_end : row.saved_document;
        const sameTarget = graph
          ? row.graph_write_receipt?.node_id === graph.node_id &&
            row.graph_write_receipt.assertion_id === graph.assertion_id &&
            row.graph_write_receipt.additional_assertion_id === graph.additional_assertion_id
          : passage ? row.saved_passage?.document_id === documentId
          : looseEnd ? row.saved_loose_end?.effect_id === looseEnd.effect_id
            && row.saved_loose_end.action === looseEnd.action && row.saved_loose_end.playable_id === looseEnd.playable_id
            && row.saved_loose_end.scene_id === looseEnd.scene_id
          : combat ? !!row.saved_document && "encounter_id" in row.saved_document &&
            row.saved_document.encounter_id===combat.encounter_id && row.saved_document.participant_id===combat.participant_id &&
            row.saved_document.field===combat.field && row.saved_document.revision===combat.revision
          : play ? !!row.saved_document && "run_id" in row.saved_document &&
            row.saved_document.run_id === play.run_id && row.saved_document.scene_id === play.scene_id &&
            row.saved_document.field === play.field && row.saved_document.run_revision === play.run_revision &&
            row.saved_document.review_revision === play.review_revision
          : draft ? !!row.saved_document && "producer_turn_id" in row.saved_document &&
            row.saved_document.producer_turn_id === draft.producer_turn_id &&
            row.saved_document.draft_number === draft.draft_number && row.saved_document.revision === draft.revision
          : !!row.saved_document && "document_id" in row.saved_document && row.saved_document.document_id === documentId &&
            row.saved_document?.plan_scene_id === documentLink?.plan_scene_id &&
            row.saved_document?.work_revision_id === documentLink?.work_revision_id;
        if (!sameTarget || !receipt?.change?.undo || receipt.change.before !== change.before ||
            receipt.change.after !== change.after) throw error;
      }
      // Navigation can unmount the receipt while Undo is being committed.
      if (graph) observeGraphReceipt(world, turn, true);
      if (documentId) observeDocumentReceipt({world, documentId, turn, undone:true});
      setState("done");
      refresh?.();
    } catch (error) {
      if (graph) observeGraphReceipt(world, turn, undefined);
      const status = (error as {status?: number})?.status;
      setState(status === 403 || status === 401 ? "denied"
        : status === 409 || status === 404 ? "conflict" : "unknown");
    } finally {
      release?.();
      busy.current = false;
    }
  }
  return <div className="buddy-saved-action">
    {summary && <p>{summary}</p>}
    {field && field.turn_id===turn && !undone && state==="ready" &&
      <FieldChange key={JSON.stringify([world,turn,fieldKey(field),field.change.after])}
        world={world} link={field}/>}
    {!draft && !field && !undone && state !== "denied" && <div className="world-plan-agent-conversation__source-actions">
      {graph && <>
        <a href={"/graph?" + new URLSearchParams({world, node: graph.node_id})}>Open saved node</a>
        {[graph.assertion_id, graph.additional_assertion_id].map((edge, i) => edge &&
          <a key={edge} href={"/graph?" + new URLSearchParams({world, edge})}>
            Open saved relationship{graph.additional_assertion_id ? " " + (i + 1) : ""}
          </a>)}
      </>}
      {documentLink?.plan_scene_id && documentLink.turn_id === turn &&
        <a target="_blank" rel="noopener noreferrer" href={"/adventure?" + new URLSearchParams({
          world, documentId: documentLink.document_id, card: documentLink.plan_scene_id, view: "cards",
        })}>Open card in {documentLink.title} ↗</a>}
      {documentLink && !documentLink.plan_scene_id && <a target="_blank" rel="noopener noreferrer" href={"/build?" + new URLSearchParams({
        world, documentId: documentLink.document_id,
      })}>Open {documentLink.title} ↗</a>}
      {documentLink && !documentLink.plan_scene_id && documentLink.change.before !== null && documentLink.turn_id === turn &&
        <a target="_blank" rel="noopener noreferrer" href={"/build?" + new URLSearchParams({
          world, documentId: documentLink.document_id, savedPassage: turn,
        })}>Show change ↗</a>}
      {passage && <a target="_blank" rel="noopener noreferrer" href={"/build?" + new URLSearchParams({
        world, documentId: passage.document_id, savedPassage: passage.turn_id,
      })}>Open saved passage in {passage.title || "untitled page"} ↗</a>}
    </div>}
    {scope && state !== "denied" && state !== "checking" && <Suspense fallback={null}>
      <div className="world-chat-drafts"><DraftEditor key={draftKey(scope)} scope={scope} edits={edits ?? localEdits} onDraft={onDraft}/></div>
    </Suspense>}
    {change && <div className="buddy-saved-action__controls">
      {state !== "denied" && <details>
        <summary>{link ? "View revisions" : "View changes"}</summary>
        <dl>
          {change.before !== null && <><dt>Before</dt><dd>{change.before}</dd></>}
          <dt>{change.before === null ? "Added" : "After"}</dt>
          <dd>{change.after}</dd>
        </dl>
      </details>}
      {conversation && !undone && !unavailable && <button type="button"
        onClick={undo} disabled={state === "checking"}>
        <span aria-hidden="true">↶ </span>
        {state === "checking" ? "Checking Undo…" : state === "unknown" ? "Check Undo" : "Undo"}
      </button>}
      {draftBusy && <span role="status">Draft is busy. Try Undo after it finishes.</span>}
      {undone && <strong role="status">Undone</strong>}
      {!undone && state === "unknown" && <span role="status">The reply was interrupted. Check Undo to verify this change.</span>}
      {!undone && state === "denied" && <span role="alert">Undo needs World owner access. Check your account.</span>}
      {!undone && state === "conflict" && <span role="alert">Undo unavailable. Check the current record before editing.</span>}
    </div>}
  </div>;
}
