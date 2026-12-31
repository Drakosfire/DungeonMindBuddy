import {SurfaceNavbarIconButton} from "../surfaceInteraction/contextHost/SurfaceNavbarIconButton";
import {WorldPlanAgentAnswer} from "../planSurface/components/WorldPlanAgentAnswer";
import {AppearanceControl} from "../ui/AppearanceControl";
import {isConversationLifecycle} from "../api/types";
import {discussionOrigin,useDiscussionRetries} from "./useDiscussionRetries";
import {savedStatblockHref} from "../statblocks/savedStatblockLocation";
import {ConversationRetryAttempts} from "./ConversationRetryAttempts";
import {AdventureSuggestion,type AdventureReviewTarget} from "./AdventureSuggestion";
import {WorldReplyBody} from "./WorldReplyBody";
import {WorldLiveRetrieval} from "./WorldLiveRetrieval";
import {WorldReplyTrace} from "./WorldReplyTrace";
import {isSelectedPassage,type SelectedPassage} from "../api/selectedPassage";
import {PassageAttachment,SelectionDiscussion} from "./SelectionDiscussion";
import {DockHeaderActions} from "./WorldConversationDock";
import {WorldDockControls} from "./WorldDockControls";
import {useCallback,useContext,useLayoutEffect,useRef, useMemo, useState, useSyncExternalStore} from "react";
import {buildSuggestionReference,openConversation,readActiveConversationMessages, type ActiveConversationMessages,type ActiveSelection} from "../api/conversationLibraryApi";
import {useWorldHandoff} from "./ConversationWorldAccess";
import {ConversationQuestion} from "./ConversationQuestion";
import {questionState} from "./conversationController";
import {deferredComponent} from "../ui/deferredComponent";
import {DraftEditors,draftKey as numberedDraftKey} from "./DraftEditors";
import {PreparedRosterResult,refreshPreparedRoster} from "../combat/PreparedRosterResult";
import {SavedAction} from "./SavedAction";
import {ConversationComposer, ConversationDeliveryStatus} from "./ConversationComposer";
import {MessageReferences,UnsentMessage} from "./WorldMessageReferences";
import {bindPendingDraft,composerSlots,useWorldComposerDrafts,useWorldDraftBinding,useWorldHeldDrafts,worldDraft,type WorldDraft,type WorldDrafts} from "./conversationComposerDrafts";
import {clientKey,terminal} from "./conversationController";
import type {DraftReader, Origin, Row} from "./conversationController";
import {createRecoveringConversation} from "./recoveringConversation";
import {selectThread,type Selection} from "./conversationSelection";
import {useWorldLibrary} from "./useWorldLibrary";
import {usePeerSelection,type PeerSelection} from "./usePeerSelection";
import {useEarlierMessages} from "./useEarlierMessages";
import {observeRecovery} from "./recoverySchedule";

const BuildSuggestion = deferredComponent(
  async () => ({default:(await import("./BuildSuggestion")).BuildSuggestion}),
  "Build suggestion", {reloadAfterLoadFailure:false},
);

const DraftReview = deferredComponent(
  async () => ({default:(await import("./WorldDraftReview")).WorldDraftReview}),
  "draft review", {reloadAfterLoadFailure:false,loadingFallback:()=>null},
);

function unsentMessage(row:Row) {
  if (row.passage) {
    const label = row.passage.title ? "Selected passage · "+row.passage.title : "Selected passage";
    return row.text+"\n\n"+label+"\n"+row.passage.text;
  }
  return worldDraft(row.text,row.references);
}

const StatblockEvidence = deferredComponent(
  async () => ({default:(await import("../planSurface/components/SavedStatblockPdfEvidence")).SavedStatblockPdfEvidence}),
  "statblock sources", {reloadAfterLoadFailure:false,loadingFallback:()=>null},
);

const CitedAnswer = deferredComponent(
  async () => ({default:(await import("../planSurface/components/SavedCitationAnswer")).SavedCitationAnswer}),
  "sources", {reloadAfterLoadFailure:false, loadingFallback:()=>null,
    wrapFallback:(content,{answer})=><><WorldPlanAgentAnswer answer={answer}/>{content}</>},
);

const Library = deferredComponent(
  async () => ({default:(await import("./ConversationLibrary")).ConversationLibrary}),
  "conversations", {reloadAfterLoadFailure:false},
);

export type WorkspaceBinding = Readonly<{
  account:string;
  world:string;
  origin: Origin;
  draftKey: string;
  admissionDraftKey?: string;
  alternateDraft?: Readonly<{key:string;open:string;back:string}>;
  draftReader?: DraftReader;
  placement?: import("./ConversationDraftEditor").VariantPagePlacement;
  adventure?:AdventureReviewTarget;
}>;

/** A workspace with no domain bindings needs only an opaque instance. */
export function registerWorkspace(account:string, world:string, instance:string):WorkspaceBinding {
  // Match the wire identity exactly. A malformed registration still gets
  // conversation, with a fresh key isolated from every existing draft.
  const trimmed = instance.trim();
  const key = /^[a-zA-Z0-9._:-]{1,128}$/.test(trimmed) ? trimmed : clientKey();
  return {account,world,origin:{surface:"workspace",instance:key},draftKey:"workspace:" + key};
}

type Destination = Selection | (PeerSelection & {activeAlternate?:{destination:string;key:string}});
type RowStatus = ActiveConversationMessages["messages"][number]["status"];
type Session = ReturnType<typeof createRecoveringConversation>;
type Props = {account:string; world:string; workspace:WorkspaceBinding};

// The parent keys this lifetime by principal and World, never by the active editor.
export function WorldConversationSession(props:Props) {
  const {account,world} = props;
  // Retire unsaved alternative edits with this account and World, not a thread switch.
  const edits=useMemo<import("./ConversationDraftEditor").DraftEdits>(()=>new Map(),[account,world]);
  const drafts = useWorldComposerDrafts(account,world);
  const held=useWorldHeldDrafts(account,world);
  const {keep}=held;
  const [active,setActive] = useState<{owner:Session;selection?:Destination}>();
  const sessions = useRef(new Set<Session>()).current;
  const heldSubscriptions=useRef(new Map<Session,()=>void>()).current;
  // A refusal can arrive after a manual switch while other rows are still
  // under observation. Retain its text once, including across World teardown.
  const retainedKeys=useRef(new Set<string>()).current;
  function takeRefusal(row:Row) {
    if (row.retryDiscussion || !row.refused || retainedKeys.has(row.key)) return false;
    retainedKeys.add(row.key);
    return true;
  }
  const command=useRef<Selection | undefined>(undefined);
  function start(selection?:Destination) {
    command.current?.retire?.();
    command.current=selection && "verify" in selection ? selection : undefined;
    const owner:Session = createRecoveringConversation(account,world,
      (a,w) => sessions.has(owner) && account === a && world === w, 60_000, undefined, refreshPreparedRoster);
    sessions.add(owner);
    heldSubscriptions.set(owner,owner.subscribe(()=>{
      // Keep a proven refusal even if a newer draft keeps this view on the old pointer.
      keep(owner.snapshot().filter(takeRefusal).map(unsentMessage));
    }));
    setActive({owner,selection});
  }
  useLayoutEffect(() => {
    start();
    return () => {
      command.current?.retire?.();
      for (const session of sessions) {
        // Queued and explicitly refused messages have no saved turn.
        // Retain their text in the original World, never as a new submission.
        keep(session.snapshot()
          .filter(row=>!row.retryDiscussion && (takeRefusal(row) || row.observation==="queued" || row.observation==="held"))
          .map(unsentMessage));
        heldSubscriptions.get(session)?.();
        session.dispose();
      }
      heldSubscriptions.clear();
      sessions.clear();
    };
  },[account,world,keep]);

  const handoff=useWorldHandoff();
  useLayoutEffect(()=>{
    if (!active || !handoff || handoff.world!==world) return;
    for (const message of handoff.pending.messages) active.owner.adopt(message);
    drafts.setComposerDrafts(previous=>{
      const next={...previous};
      for (const [key,text] of Object.entries(handoff.pending.drafts)) {
        if (text) next[composerSlots(next,key).available]=text;
      }
      return next;
    });
    handoff.clear();
  },[active,handoff,world,drafts.setComposerDrafts]);

  function select(next?:Destination, staged:WorldDraft[] = []) {
    if (!active) return;
    const previous = active.owner;
    // Unsubmitted messages have no durable identity yet. Preserve their text
    // in this World, without sending to either side of the pointer change.
    const held = previous.snapshot().filter(row => takeRefusal(row) || previous.cancel(row.key));
    const retained = [...held.filter(row=>!row.retryDiscussion).map(unsentMessage),...staged.filter(Boolean)];
    keep(retained);
    // A switch retires the view. Finish observing dispatched requests against
    // their captured thread until they settle or exhaust the recovery budget.
    const release = () => {
      if (previous.snapshot().some(row => row.observation !== "settled"
          && row.observation !== "cancelled" && (row.recovery !== "paused" || row.memoryOnly))) return;
      unsubscribe();
      sessions.delete(previous);
      heldSubscriptions.get(previous)?.();
      heldSubscriptions.delete(previous);
      previous.dispose();
    };
    const unsubscribe = previous.subscribe(release);
    release();
    start(next);
  }
  return <>
    {active && <Conversation key={active.selection?.key ?? "initial"} {...props} {...active}
      edits={edits} drafts={drafts} heldDrafts={held} select={select}/>}
  </>;
}

type SelectedProps = Props & {edits:import("./ConversationDraftEditor").DraftEdits;selection?:Destination;drafts:ReturnType<typeof useWorldComposerDrafts>;heldDrafts:ReturnType<typeof useWorldHeldDrafts>;select:(next?:Destination,staged?:WorldDraft[])=>void};

function Conversation({world,workspace,owner,selection,select,drafts,edits,heldDrafts}:SelectedProps & {owner:Session}) {
  const handoff=useWorldHandoff();
  const rows = useSyncExternalStore(owner.subscribe,owner.snapshot);
  // A closed dock needs no history until the first open or a pending delivery.
  // Once started, keep the same read and owner through collapse and navigation.
  const dock=useContext(WorldDockControls);
  const expanded=dock?.expanded ?? true;
  const [started,setStarted]=useState(false);
  const demand=started || expanded || !!selection || rows.length>0 || !!handoff?.pending.messages.length;
  const [page,setPage] = useState<ActiveConversationMessages>();
  const [selectionOnly,setSelectionOnly] = useState<ActiveSelection>();
  const resolved = !!page || !!selectionOnly;
  const [unconfirmed,setUnconfirmed] = useState(false);
  const [paused,setPaused] = useState(false);
  const openingRecovery=useRef<ReturnType<typeof observeRecovery> | undefined>(undefined);
  const [attempt,retry] = useState(0);
  const {origin,admissionDraftKey,draftReader} = workspace;
  // Typing while the destination is unknown must not mutate the prior draft.
  const {staged,stage}=useWorldDraftBinding(world,drafts);
  const {draftKey:destination,alternateDraft}=workspace;
  const slots={...drafts.composerDrafts,...staged};
  const {current:primary,available}=composerSlots(slots,destination);
  const alternate=alternateDraft && composerSlots(slots,alternateDraft.key).current;
  const alternateKey=alternateDraft?.key;
  // An automatic refresh replaces the thread owner, not the visible draft.
  // Preserve only the slot identity, never text or references from another slot.
  const peer=selection && "snapshot" in selection ? selection : undefined;
  const [choice,setChoice]=useState(()=>({destination,alternateKey,showingAlternate:
    peer?.activeAlternate?.destination===destination && peer.activeAlternate.key===alternateKey}));
  // A mounted session may acquire its parent while the GM is typing. Keep
  // that same slot active before the textarea or picker can see other work.
  const changed=choice.destination!==destination || choice.alternateKey!==alternateKey;
  const showingAlternate=changed
    ? choice.destination===alternateKey && !!alternate && !!slots[alternate]
    : choice.showingAlternate;
  if (changed) setChoice({destination,alternateKey,showingAlternate});
  const draftKey=showingAlternate && alternate ? alternate : primary;
  useLayoutEffect(() => {
    const bind=(messages:WorldDrafts)=>admissionDraftKey && admissionDraftKey!==destination
      ? bindPendingDraft(messages,admissionDraftKey,available) : messages;
    const commit=resolved && Object.keys(staged).length>0;
    drafts.setComposerDrafts(previous=>bind(commit ? {...previous,...staged} : previous));
    if (commit) stage({});
    else stage(bind);
  },[resolved,staged,drafts.setComposerDrafts,admissionDraftKey,destination,available]);

  useLayoutEffect(() => {
    if (!demand) return;
    setStarted(true);
    let live = true;
    let bound = page;
    let head = selectionOnly;
    let pending:AbortController | undefined;
    let stop:ReturnType<typeof observeRecovery> | undefined;
    async function read():Promise<undefined> {
      if (!live || pending) return;
      const abort = new AbortController();
      pending = abort;
      const timer = setTimeout(() => abort.abort(), 10_000);
      try {
        const history = await Promise.race([
          (async () => {
            const opening = !bound && !head;
            if (opening && selection && "snapshot" in selection) return selection.snapshot;
            const intended = opening && selection && "verify" in selection ? await selection.verify(abort.signal) : undefined;
            if (abort.signal.aborted) throw abort.signal.reason;
            const history = opening ? await openConversation(world,abort.signal)
              : await readActiveConversationMessages(world,head?.next_turn_sequence,abort.signal);
            if (intended && (intended.expected_pointer_revision !== history.pointer_revision
                || intended.expected_active_conversation_id !== history.active_conversation_id))
              throw new Error("Selected conversation is no longer active");
            return history;
          })(),
          new Promise<never>((_,reject) => abort.signal.addEventListener("abort",() => reject(abort.signal.reason),{once:true})),
        ]);
        if (!live || abort.signal.aborted) return;
        if (!bound && !head) {
          if (!owner.bind({expected_active_conversation_id:history.active_conversation_id,
                           expected_pointer_revision:history.pointer_revision})) return;
          openingRecovery.current=undefined;
          setUnconfirmed(false);
        }
        if ("next_turn_sequence" in history) {
          // Limit backfill to the range before this owner started dispatching.
          // No peer switch or newly admitted turn may be merged into that range.
          head = history;
          setSelectionOnly(head);
          setPaused(false);
          if (head.next_turn_sequence > 1) stop ??= observeRecovery(read,setPaused);
          else { live = false; stop?.(); }
          return;
        }
        if (head && (head.pointer_revision !== history.pointer_revision
          || head.active_conversation_id !== history.conversation_id)) throw new Error("Earlier conversation changed");
        if (!bound) {
          bound = history;
        } else {
          if (history.pointer_revision !== bound.pointer_revision || history.conversation_id !== bound.conversation_id)
            throw new Error("Conversation changed during recovery");
          // Observe only the original unfinished turns. Do not import a peer's
          // newer messages or duplicate our own in-flight sends during polling.
          const updates = new Map(history.messages.map(item => [item.turn_id,item]));
          bound = {...bound,messages:bound.messages.map(item => {
            const next = updates.get(item.turn_id);
            return !terminal(item.status) && next && item.idempotency_key === next.idempotency_key
              && item.sequence === next.sequence && item.user_text === next.user_text
              && next.revision >= item.revision ? next : item;
          })};
        }
        setPage(bound);
        setPaused(false);
        if (bound.messages.some(item => !terminal(item.status))) {
          stop ??= observeRecovery(read,setPaused);
        } else {
          live = false;
          stop?.();
        }
      } catch {
        if (live && selection && !bound && !head) setUnconfirmed(true);
        if (live) {
          stop ??= observeRecovery(read,setPaused);
          if (!bound && !head) openingRecovery.current=stop;
        }
      } finally {
        clearTimeout(timer);
        pending = undefined;
      }
    }
    void read();
    return () => { live = false; openingRecovery.current=undefined; stop?.(); pending?.abort(); };
  },[world,owner,attempt,selection,demand]);

  const earlier = useEarlierMessages(world,rows,page,expanded);
  const transcript = useMemo(() => {
    const saved = new Map<string, {
      sequence:number; text:string; answer:string|null; status:RowStatus; row?:Row;
      conversation:string|null; revision:number; source?:Origin;
      build?:import("../api/conversationLibraryApi").BuildSuggestionReference;
      references?:import("../api/types").AuthoredReferenceInput|null;
      passage?:SelectedPassage;
      review?:import("./WorldDraftReview").DraftReview;
      suggestion?:import("../api/conversationLibraryApi").SuggestionReference;
      result:Pick<ActiveConversationMessages["messages"][number],"graph_write_receipt"|"build_chat_only"|"accent_preview"|"prepared_roster"|"saved_document"|"saved_passage"|"saved_loose_end"|"user_question"|"retry_lineage"|"saved_statblocks">
        & Pick<NonNullable<Row["saved"]>,"citation_preview">;
    }>();
    for (const turn of earlier.messages) {
      saved.set(turn.turn_id,{sequence:turn.sequence,text:turn.user_text,
        source:discussionOrigin(turn.provenance),revision:turn.revision,references:turn.authored_references,passage:turn.selected_passage,
        build:buildSuggestionReference(turn),
        suggestion:turn.plan_suggestion_id || turn.plan_review_state ? turn : undefined,
        review:turn.conversation_draft_count || turn.conversation_draft_available || turn.variant_approval_requested ? {
          conversation_draft_count:turn.conversation_draft_count,
          conversation_draft_available:turn.conversation_draft_available,
          variant_approval_requested:turn.variant_approval_requested,
          documentId:turn.provenance.primary_work?.kind==="build"
            && turn.provenance.primary_work.resolution==="resolved" ? turn.provenance.primary_work.object_id : null,
        } : undefined,
        answer:turn.assistant_text,status:turn.status,conversation:page?.conversation_id ?? null,result:turn});
    }
    for (const row of rows) {
      if (!row.saved) continue;
      const prior = saved.get(row.saved.turn);
      if (prior && (terminal(prior.status) || prior.sequence !== row.saved.sequence || prior.text !== row.text)) continue;
      saved.set(row.saved.turn,{sequence:row.saved.sequence,text:row.text,
        source:row.saved.retry_context ? row.saved.origin : undefined,revision:row.saved.revision,
        review:row.saved.conversation_draft_count ? {conversation_draft_count:row.saved.conversation_draft_count} : undefined,
        build:row.saved.build,references:row.saved.authored_references,passage:row.saved.selected_passage ?? row.passage ?? prior?.passage,
        suggestion:row.saved.suggestion,
        answer:row.saved.answer,status:row.saved.status,row,conversation:row.saved.conversation,result:row.saved});
    }
    // History already reflects reversals. Join a newer chat acknowledgment
    // to its exact original without mutating the retained history or live row.
    for (const {saved:reply} of rows) {
      const undo=reply?.document_reversal;
      if (!reply || !undo) continue;
      const prior=saved.get(undo.original);
      const link=prior?.result.saved_document;
      if (!prior || prior.conversation!==reply.conversation || prior.sequence>=reply.sequence ||
          !link || !("document_id" in link) || link.document_id!==undo.document_id || link.change.undo) continue;
      prior.result={...prior.result,saved_document:{...link,change:{...link.change,undo:undo.inverse}}};
    }
    // A live retry can postdate the page. Join its exact receipt to the
    // original, still-visible revision before considering it for grouping.
    for (const [id,child] of saved) {
      const request=child.row?.retryDiscussion;
      const link=child.result.retry_lineage;
      if (!request || link?.predecessor_id!==request.turn_id) continue;
      const parent=saved.get(request.turn_id);
      const edge=parent?.result.retry_lineage;
      if (!parent?.source || parent.revision!==request.revision || parent.text!==child.text
        || parent.source.surface!==child.source?.surface || parent.source.instance!==child.source.instance
        || edge?.successor_id) continue;
      parent.result={...parent.result,retry_lineage:{root_id:edge?.root_id ?? request.turn_id,
        ordinal:edge?.ordinal ?? 0,predecessor_id:edge?.predecessor_id ?? null,successor_id:id}};
    }
    // Collapse only an observed, reciprocal retry edge. An unseen successor
    // (for example in another tab) cannot displace a message in this view.
    return [...saved].filter(([id,item]) => {
      const edge = item.result.retry_lineage;
      if (!edge?.successor_id || (item.status !== "failed" && item.status !== "interrupted")) return true;
      const next = saved.get(edge.successor_id);
      const link = next?.result.retry_lineage;
      return !next || !link || next.conversation !== item.conversation || next.sequence <= item.sequence
        || link.predecessor_id !== id || link.root_id !== edge.root_id || link.ordinal !== edge.ordinal + 1;
    }).sort(([,a],[,b]) => a.sequence - b.sequence);
  },[earlier.messages,rows,page?.conversation_id]);
  const thread=expanded ? owner.pointer()?.expected_active_conversation_id ?? null : null;
  const candidates=transcript.filter(([,item])=>thread && thread===item.conversation && item.source
    && (item.status==="failed" || item.status==="interrupted") && !item.result.retry_lineage?.successor_id);
  const eligible=useDiscussionRetries(world,thread,candidates.filter(([,item])=>!item.row).map(([id])=>id));
  type Outcome="applied"|"discarded";
  const [outcomes,setOutcomes]=useState(new Map<string,Outcome>());
  const recordOutcome=useCallback((key:string,state:Outcome)=>{
    setOutcomes(previous=>previous.get(key)===state ? previous : new Map(previous).set(key,state));
  },[]);
  function renderReply(id:string,item:typeof transcript[number][1]) {
    const preview=item.result.citation_preview;
    const outcome=item.suggestion?.plan_review_state ?? outcomes.get(id+":"+item.suggestion?.plan_suggestion_id);
    const timing=!outcome && item.row ? owner.timing(item.row.key) : undefined;
    const answer=item.status==="completed" && item.answer && preview?.status==="ready"
      && preview.answer_segments.some(s=>[
        "source_passage_claim","native_assertion_claim","saved_source_claim","related_page_claim","session_record_claim","session_summary",
      ].includes(s.kind))
      ? <CitedAnswer preserveReply preview={preview} answer={item.answer} worldId={world} turnId={id}/>
      : <WorldPlanAgentAnswer answer={item.answer ?? item.row?.preview ?? ""}/>;
    if (!outcome) return <WorldReplyBody content={item.answer ?? item.row?.preview ?? ""} timing={timing} completed={item.status==="completed"}
      visible={expanded && !library.open}>{answer}</WorldReplyBody>;
    return <>
      <p data-conversation-reply="">{outcome==="applied"
        ? "Suggestion saved in the Adventure." : "Suggestion discarded."}</p>
      {item.answer && <details><summary>Original suggestion</summary><div>{answer}</div></details>}
    </>;
  }
  function retryButton(id:string,item:typeof transcript[number][1]) {
    const {source}=item;
    const context=item.row?.saved?.retry_context ?? eligible?.get(id);
    if (!source || thread!==item.conversation || !context?.eligible || context.revision!==item.revision
      || context.conversation_id!==thread || context.turn_id!==id || context.world_id!==world
      || (item.status!=="failed" && item.status!=="interrupted") || item.result.retry_lineage?.successor_id
      || rows.some(row=>row.retryDiscussion?.turn_id===id && row.observation!=="cancelled")) return null;
    const {surface,instance}=source;
    return <button type="button" onClick={()=>{
      if (owner.accept(item.text,{surface,instance},observedReply,{retry:{turn_id:id,revision:item.revision}}))
        input.current?.focus({preventScroll:true});
    }}>Retry answer</button>;
  }
  // Only latest history and verified receipts can establish conversational
  // context. Scrolling cannot add or suppress an independently observed reply.
  const observedReply = useMemo(() => {
    const latest = new Map(page?.messages.map(item => [item.turn_id,item]));
    let sequence = 0;
    let observed:string|null = null;
    for (const item of latest.values()) {
      if (item.status !== "completed") continue;
      sequence = item.sequence;
      observed = item.turn_id;
    }
    for (const {saved} of rows) {
      if (saved?.status !== "completed" || saved.sequence <= sequence) continue;
      const prior = latest.get(saved.turn);
      if (prior && (terminal(prior.status) || prior.sequence !== saved.sequence || prior.user_text !== saved.text)) continue;
      sequence = saved.sequence;
      observed = saved.turn;
    }
    return observed;
  },[page,rows]);
  const pointer = owner.pointer();
  const switching = !!selection && !resolved;
  const selectionDiscussion=useContext(SelectionDiscussion);
  const [openedSelections,setOpenedSelections]=useState<ReadonlySet<string>>(()=>new Set());
  const [replyJump,setReplyJump]=useState<string>();
  const selectionRows=rows.filter(row=>row.passage && !openedSelections.has(row.key));
  const notice=selectionRows.find(row=>row.saved?.status==="completed") ?? selectionRows.at(-1);
  useLayoutEffect(()=>{
    if (origin.surface!=="build" || switching) return;
    return selectionDiscussion?.bind((sourceWorld,question,passage)=>{
      if (world!==sourceWorld || !isSelectedPassage(passage)) return false;
      const key=owner.accept(question,{surface:"build",instance:origin.instance},observedReply,{passage});
      if (key && paused && !resolved) openingRecovery.current?.resume();
      return key!==null;
    });
  },[selectionDiscussion,owner,origin,world,observedReply,switching,paused,resolved]);
  const noticeKey=notice?.key;
  const noticeTurn=notice?.saved?.turn;
  const noticeLabel=!notice ? null : notice.saved?.status==="completed" ? "Reply ready"
    : notice.observation==="settled" || notice.observation==="cancelled" ? "Check selection reply"
    : notice.recovery==="paused" || notice.observation==="held" ? "Check reply progress"
    : notice.observation==="checking" || notice.observation==="uncertain" ? "Checking for reply…"
    : notice.observation==="queued" ? "Question queued…" : "Buddy is replying…";
  const noticeCanOpen=noticeLabel==="Reply ready" || noticeLabel==="Check selection reply" || noticeLabel==="Check reply progress";
  const {setOpen}=dock ?? {};
  useLayoutEffect(()=>{
    selectionDiscussion?.report(noticeLabel && noticeKey ? {
      label:noticeLabel,
      open:noticeCanOpen ? ()=>{
        if (noticeLabel!=="Check reply progress") setOpenedSelections(previous=>new Set([...previous,noticeKey]));
        setReplyJump(noticeTurn ?? noticeKey);
        setOpen?.(true);
      } : undefined,
    } : null);
    return ()=>selectionDiscussion?.report(null);
  },[selectionDiscussion,noticeLabel,noticeKey,noticeTurn,noticeCanOpen,setOpen]);
  useLayoutEffect(()=>{
    if (!expanded || !replyJump) return;
    const frame=requestAnimationFrame(()=>{
      const message=earlier.viewport.current?.querySelector<HTMLElement>('[data-message-id="'+CSS.escape(replyJump)+'"]');
      message?.scrollIntoView?.({block:"center"});
      message?.focus({preventScroll:true});
      setReplyJump(undefined);
    });
    return ()=>cancelAnimationFrame(frame);
  },[expanded,replyJump,earlier.viewport]);
  const draft=staged[draftKey] ?? drafts.composerDrafts[draftKey] ?? "";
  const text=typeof draft==="string" ? draft : draft.text;
  const references=typeof draft==="string" ? undefined : draft.references;
  function updateDraft(value:WorldDraft) {
    (switching ? stage : drafts.setComposerDrafts)(previous=>({...previous,[draftKey]:value}));
  }
  const input=useRef<HTMLTextAreaElement>(null);
  const heldEntries=Object.entries(heldDrafts.entries);
  function restoreHeld(key:string) {
    const entry=heldDrafts.entries[key];
    if (!entry || !resolved || switching) return;
    const target=showingAlternate && alternateDraft ? alternateDraft.key : destination;
    // Write the new draft before removing the recovery copy. Stacked
    // composer slots keep the user's newer typing available underneath.
    const saved=drafts.setComposerDrafts(previous=>{
      const slots=composerSlots(previous,target);
      if (previous[slots.current]===entry) return previous;
      return {...previous,[slots.available]:entry};
    });
    if (saved) heldDrafts.remove(key);
    if (conflict) library.refreshActive();
    else input.current?.focus({preventScroll:true});
  }
  const [buildReview,setBuildReview]=useState<string>();
  const placement=workspace.placement;
  useLayoutEffect(()=>setBuildReview(undefined),[placement?.documentId,placement?.bridge,thread]);
  const [questionDrafts,setQuestionDrafts]=useState<ReadonlySet<string>>(()=>new Set());
  const onDraft=useCallback((turn:string,present:boolean)=>{
    setQuestionDrafts(previous=>{
      const next=new Set(previous);
      if (present) next.add(turn);
      else next.delete(turn);
      return next;
    });
  },[]);
  const [pickerSlot,setPickerSlot]=useState<string>();
  const draftRevisions=useMemo(()=>{
    const revisions=new Map<string,number>();
    for(const [id,item] of transcript){
      const link=item.result.saved_document;
      if(item.status!=="completed" || !item.conversation || !link || !("kind" in link)
          || link.kind!=="chat_draft" || link.turn_id!==id || link.change.undo) continue;
      const key=numberedDraftKey({worldId:world,conversationId:item.conversation,
        turnId:link.producer_turn_id,draftNumber:link.draft_number});
      revisions.set(key,Math.max(revisions.get(key)??0,link.revision));
    }
    return revisions;
  },[world,transcript]);
  const pickerOpen=expanded && pickerSlot===draftKey;
  useLayoutEffect(()=>{setPickerSlot(undefined);},[draftKey,expanded]);
  const setPickerOpen=(open:boolean)=>setPickerSlot(open ? draftKey : undefined);
  const conflict=rows.some(row=>row.refused);
  const library=useWorldLibrary(world,pointer,expanded,
    rows.some(row=>row.observation!=="settled" && row.observation!=="cancelled")
      || earlier.messages.some(item=>!terminal(item.status)),select);
  const idle=expanded && resolved && !library.deleting && !pickerOpen && !questionDrafts.size && !library.open && !handoff?.pending.messages.length
    // Protect the visible composer (including reference-only drafts). A draft
    // parked on another page cannot keep this tab on a stale conversation.
    && !draft && !Object.values(staged).some(Boolean)
    // A refused send can displace a stale view even when old history is
    // still running. select() keeps exact lookups with the retired owner.
    && !earlier.loading && (conflict || !earlier.messages.some(item=>!terminal(item.status)))
    && rows.every(row=>row.observation==="cancelled" || row.observation==="settled"
      || (conflict && (row.observation==="uncertain" || row.observation==="checking")));
  const assigned=(page ?? selectionOnly)?.active_conversation_id===null && !!pointer?.expected_active_conversation_id;
  usePeerSelection(world,pointer?.expected_pointer_revision,idle,rows,
    (resolved && !!selection && !peer) || assigned,next=>{
      if (owner.snapshot()!==rows || input.current?.value) return;
      select({...next,retained:rows.some(row=>row.refused && !row.retryDiscussion),
        ...(showingAlternate && alternateKey && {activeAlternate:{destination,key:alternateKey}}),
        restoreFocus:document.activeElement===input.current});
    });
  function choose() {
    if (pointer && !library.deleting) select(selectThread(world,pointer));
  }
  return <section className="world-conversation-session" aria-label="World conversation">
    <DockHeaderActions>
      <nav className="world-conversation-controls" aria-label="Conversation controls">
        <SurfaceNavbarIconButton icon="new" label="New conversation" className="conversation-dock__icon-button"
          data-focus-label="New conversation" disabled={!pointer || library.deleting} onClick={choose}/>
        <SurfaceNavbarIconButton icon="history" label="Saved conversations" className="conversation-dock__icon-button"
          data-focus-label="Saved conversations" disabled={library.deleting} onClick={library.show}/>
        <SurfaceNavbarIconButton icon="trash" label="Delete active conversation permanently"
          className="conversation-dock__icon-button" data-focus-label="Delete active conversation permanently"
          disabled={!library.canDelete || switching} onClick={()=>void library.deleteActive()}/>
      </nav>
    </DockHeaderActions>
    {library.deleting && <p className="world-conversation-action-notice" role="status">Deleting conversation…</p>}
    {library.deleteFeedback && <div className="world-conversation-action-notice">
      <span role="status">{library.deleteFeedback.message}</span>
      {library.deleteFeedback.retry &&
        <button type="button" onClick={()=>void library.deleteActive(library.deleteFeedback?.retry ?? undefined)}>Retry deletion</button>}
      <button type="button" onClick={library.refreshActive}>Refresh conversation</button>
    </div>}
    {expanded && library.open && <Library {...library.props}/>}
    {peer?.retained && !rows.length && <p role="status">The conversation changed. Buddy kept your unsent text in this tab.</p>}
    {heldEntries.length>0 && <details className="world-conversation-held-drafts">
      <summary>Unsent text from earlier conversations ({heldEntries.length})</summary>
      {heldDrafts.warning && <p role="status">{heldDrafts.warning}</p>}
      <ul>{heldEntries.map(([key,entry])=><li key={key}>
        <UnsentMessage draft={entry} world={world}/>
        <button type="button" onClick={()=>restoreHeld(key)} disabled={!resolved || switching}>Use as draft</button>
      </li>)}</ul>
    </details>}
    {!heldEntries.length && heldDrafts.warning && <p role="status">{heldDrafts.warning}</p>}
    {switching && <span role="status">{unconfirmed
      ? "Buddy couldn’t confirm the switch. Messages here haven’t been sent."
      : "Opening conversation…"}</span>}
    {switching && unconfirmed && <button type="button" onClick={() => select(undefined,Object.values(staged))}>Show active conversation</button>}
    <div ref={earlier.viewport} onScroll={earlier.onScroll} tabIndex={0} role="region" aria-label="Message history" className="world-conversation-history" style={{overflowY:"auto",overflowAnchor:"none"}}>
    {earlier.error && <p role="status">Buddy couldn’t load earlier messages. Your current conversation is still here.</p>}
    {earlier.more && <button type="button" onClick={earlier.load} disabled={earlier.loading}>
      {earlier.loading ? "Loading earlier messages…" : "Load earlier messages"}
    </button>}
    <DraftEditors revisions={draftRevisions}><ol aria-label="Conversation messages" aria-live={dock ? undefined : "polite"}>
      {transcript.map(([id,item]) => <li key={item.row?.key ?? id}
        data-message-id={id} tabIndex={-1}
        data-conversation-state={item.status} data-conversation-sequence={item.sequence}>
        <p data-conversation-request="">{item.text}</p>
        {item.passage && <PassageAttachment passage={item.passage}/>}
        {!!item.references?.references.length &&
          <MessageReferences worldId={world} label="Message references" readOnly
            value={item.references.references} onChange={()=>{}}/>}
        {renderReply(id,item)}
        {item.suggestion?.plan_suggestion_id && item.conversation && pointer?.expected_active_conversation_id===item.conversation
          && origin.surface==="plan" && workspace.adventure
          && workspace.adventure.documentId===(item.suggestion.plan_suggestion_basis?.document_id
            ?? item.suggestion.provenance?.primary_work.object_id) &&
          <AdventureSuggestion key={JSON.stringify([id,origin.instance,pointer.expected_pointer_revision,item.suggestion.plan_suggestion_id])}
            world={world} conversation={item.conversation} pointer={pointer.expected_pointer_revision}
            message={item.suggestion} target={workspace.adventure} onDraft={onDraft}
            outcome={outcomes.get(id+":"+item.suggestion.plan_suggestion_id)}
            onTerminal={state=>recordOutcome(id+":"+item.suggestion?.plan_suggestion_id,state)}/>}
        {item.build && item.conversation && pointer?.expected_active_conversation_id===item.conversation
          && origin.surface==="build" && placement && placement.documentId===item.build.documentId
          && (buildReview===id
            ? <BuildSuggestion key={JSON.stringify([id,item.revision,pointer.expected_pointer_revision,item.build.action])}
                world={world} conversation={item.conversation} pointer={pointer.expected_pointer_revision}
                target={placement} message={item.build} onDraft={onDraft} close={()=>setBuildReview(undefined)}/>
            : <button type="button" onClick={()=>setBuildReview(id)}>Review Build suggestion</button>)}
        {item.status==="completed" && item.review && item.conversation &&
          <DraftReview key={`review-${id}`} scope={{worldId:world,conversationId:item.conversation,turnId:id}}
            edits={edits} review={item.review} placement={workspace.placement} onDraft={onDraft}/>}
        {item.status === "completed" && item.result.saved_statblocks?.map((sheet,index)=>
          <div key={`${sheet.draft_id}:${sheet.revision_id}:${index}`}>
            <a href={savedStatblockHref({worldId:sheet.world_id,draftId:sheet.draft_id,revisionId:sheet.revision_id})}>
              Open {sheet.name} statblock
            </a>
            {expanded && sheet.pdf_sources && <StatblockEvidence sources={sheet.pdf_sources}/>}
          </div>)}
        {item.status === "completed" && item.result.build_chat_only &&
          <p role="note">Chat only. Buddy couldn’t place the suggestion on the original Build page. The page was left unchanged.</p>}
        {item.status === "completed" && item.result.accent_preview &&
          <AppearanceControl proposedAccent={item.result.accent_preview} route={origin.surface+":"+origin.instance}/>}
        {item.status === "completed" && item.result.prepared_roster &&
          <PreparedRosterResult receipt={item.result.prepared_roster}/>}
        {item.status === "completed" && (item.result.graph_write_receipt || item.result.saved_passage || item.result.saved_document
          || item.result.saved_loose_end) &&
          <SavedAction world={world} conversation={item.conversation} turn={id} summary={null}
            graph={item.result.graph_write_receipt} passage={item.result.saved_passage} documentLink={item.result.saved_document}
            looseEnd={item.result.saved_loose_end} edits={edits} onDraft={onDraft}/>}
        {item.status === "completed" && observedReply && pointer?.expected_active_conversation_id === item.conversation
          && item.result.user_question?.surfaces.includes(origin.surface) && questionState(rows,id) !== "retired" &&
          <ConversationQuestion disabled={questionState(rows,id) === "pending"}
            askUser={{world,onDraft,question:item.result.user_question,
              send:(text,answer)=>owner.accept(text,origin,observedReply,{answer})!==null}}/>}
        {expanded && item.row?.retrieval && <WorldLiveRetrieval key="retrieval" row={item.row}/>}
        {item.row ? <ConversationDeliveryStatus row={item.row} owner={owner}/>
          : item.status !== "completed" && <span role="status">{
            item.status === "failed" ? "Buddy couldn’t finish this reply."
            : item.status === "interrupted" ? "Buddy’s reply was interrupted."
            : (page?.next_before_sequence && item.sequence < page.next_before_sequence ? earlier.paused : paused) ? "Message saved. Reply checks paused." : "Checking for a saved reply…"
          }</span>}
        {retryButton(id,item)}
        {expanded && item.conversation && item.result.retry_lineage && item.result.retry_lineage.ordinal > 0 &&
          <ConversationRetryAttempts key={`attempts-${id}`} context={{world_id:world,conversation_id:item.conversation,
            turn_id:id,...item.result.retry_lineage}}/>}
        {expanded && item.conversation && isConversationLifecycle(item.status) &&
          <WorldReplyTrace key={id} worldId={world}
            conversationId={item.conversation} turnId={id} lifecycle={item.status}
            timing={item.row && owner.timing(item.row.key)}/>}
      </li>).concat(rows.flatMap(row => row.saved || (row.lookupOnly && row.unseenLookup && thread) ? [] : [<li key={row.key} data-message-id={row.key} tabIndex={-1} data-conversation-state="local">
        {!row.retryDiscussion && !row.lookupOnly && <p data-conversation-request="">{row.text}</p>}
        {row.passage && <PassageAttachment passage={row.passage}/>}
        {!!row.references?.length &&
          <MessageReferences worldId={world} label="Message references" readOnly
            value={[...row.references]} onChange={()=>{}}/>}
        <WorldReplyBody content={row.preview ?? ""} timing={owner.timing(row.key)} completed={false} visible={expanded && !library.open}>
          <WorldPlanAgentAnswer answer={row.preview ?? ""}/>
        </WorldReplyBody>
        <ConversationDeliveryStatus row={row} owner={owner}/>
        {expanded && row.retrieval && <WorldLiveRetrieval key="retrieval" row={row}/>}
      </li>]))}
    </ol></DraftEditors>
    </div>
    {earlier.paused && <button type="button" onClick={earlier.check}>Check earlier replies</button>}
    {paused && <button type="button" onClick={() => retry(n => n+1)}>Check conversation</button>}
    {drafts.composerDraftWarning && <p role="status">{drafts.composerDraftWarning}</p>}
    <ConversationComposer owner={owner} origin={origin} draftReader={draftReader}
      inputRef={input} restoreFocus={expanded && (selection?.restoreFocus || handoff?.pending.focused)}
      draftSwitch={alternateDraft && alternate && (showingAlternate || !!slots[alternate]) ? {
        label:showingAlternate ? alternateDraft.back : alternateDraft.open,
        activate:()=>{setChoice({...choice,showingAlternate:!showingAlternate});input.current?.focus({preventScroll:true});},
      } : undefined}
      observedReply={observedReply} text={text} references={references}
      picker={{world,draftKey,open:pickerOpen,setOpen:setPickerOpen,change:next=>updateDraft(worldDraft(text,next))}}
      setText={value=>updateDraft(worldDraft(value,references))} onAccepted={()=>{
        updateDraft("");
        // A new Send can outlive the initial read budget. Only the verified
        // destination can release queued turns, even after a thread switch.
        if (paused && !resolved) openingRecovery.current?.resume();
      }}/>
  </section>;
}
