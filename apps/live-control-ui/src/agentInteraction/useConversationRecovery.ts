import {newestMessage, recoverSavedDelivery, type SavedRequest} from './turnDelivery';
import {observeRecovery, observable} from './recoverySchedule';
import {useCallback, useEffect, useRef, useState} from 'react';
import type {ActiveConversationMessages} from '../api/conversationLibraryApi';
import {forgetWorldQuestion, recoverWorldQuestion, retainUnreadableQuestion,
  storedQuestion, offPageCopies, matchesPeerQuestion, observesQuestion, type QuestionScope} from './worldQuestionDelivery';

type Outcome = Awaited<ReturnType<typeof recoverWorldQuestion>>;
type Pending = Exclude<Outcome, null | {status:'completed'}>;
type Check = Promise<Outcome | undefined>;
type HistoryObservation = {
  key: string | null;
  busy: {current: number | null};
  savedWork?: boolean;
  requests?: readonly SavedRequest[];
  world?: string | null;
};

export function useConversationRecovery(account: string | null, world: string | null,
  refresh: () => void, page: ActiveConversationMessages | null,
  correlation: (world:string, turn:string) => Promise<string|null>, scope?:QuestionScope|null, history?:HistoryObservation) {
  const [pending, setPending] = useState<Pending | 'checking' | 'error' | null>(null);
  const [paused,setPaused] = useState(false);
  const current = useRef<{controller:AbortController; read?:Check} | null>(null);
  const watching = useRef<string|null>(null);
  const lifetime = useRef(0);
  const stop = useCallback(() => {
    current.current?.controller.abort();
    current.current = null;
  }, []);

  // A transport timeout cannot determine whether the server committed.
  const check = useCallback((): Check => {
    if (!account || !world || scope === null) return Promise.resolve(null);
    if (current.current) return current.current.read ?? Promise.resolve(undefined);
    const controller = new AbortController();
    const task = {controller, read:undefined as Check|undefined};
    current.current = task;
    let deadline: number | undefined;
    task.read = Promise.resolve().then(async () => {
      try {
        if (current.current !== task) return;
        const isolated = scope?.truncated ? await offPageCopies(account,world,scope) : undefined;
        if (current.current !== task) return;
        const retained = storedQuestion(account,world,scope ?? undefined,isolated);
        watching.current = retained?.key ?? null;
        if (retained) setPending(previous => previous ?? 'checking');
        if (!observable() && retained) {
          setPaused(true);
          throw new Error('Recovery paused');
        }
        if (retained?.status === 'stored' && navigator.locks) {
          // A suspended peer must not hold this conversation forever.
          // After the stream window the server can answer independently.
          const wait = new AbortController();
          const timeout = window.setTimeout(()=>wait.abort(),120000);
          try {
            await navigator.locks.request(retained.key,{signal:AbortSignal.any([controller.signal,wait.signal])},()=>undefined);
          } catch (error) {
            if (!wait.signal.aborted) throw error;
          } finally { window.clearTimeout(timeout); }
          if (current.current !== task) return;
          if (localStorage.getItem(retained.key) !== retained.bytes) {
            watching.current = null;
            setPending(null);
            refresh();
            return null;
          }
        }
        deadline = window.setTimeout(() => controller.abort(), 10000);
        const result = await recoverWorldQuestion(account,world,controller.signal,retained);
        if (current.current !== task) return;
        if ((result?.status === 'failed' || result?.status === 'unconfirmed') && scope?.conversation === null) {
          // Acceptance created a conversation. Rebind on the new history
          // pointer before releasing Send or retiring the first question.
          setPending('checking');
          refresh();
          return result;
        }
        if (result?.status === 'failed' || result?.status === 'unconfirmed')
          await forgetWorldQuestion(account,result.request);
        if (current.current !== task) return;
        if (result?.status === 'completed' || result?.status === 'unconfirmed') {
          setPending(null);
          refresh();
        } else {
          setPending(result);
        }
        return result;
      } catch {
        if (current.current === task) setPending('error');
      } finally {
        window.clearTimeout(deadline);
        if (current.current === task) current.current = null;
      }
    });
    return task.read;
  }, [account,world,refresh,scope]);

  const start = useCallback(() => {
    setPaused(false);
    return check();
  }, [check]);

  useEffect(() => {
    watching.current = null;
    setPending(null);
    if (!account || !world) return;
    const onStorage = (event:StorageEvent) => {
      if (!observesQuestion(account,world,event.key) || scope === null) return;
      if (event.newValue !== null) {
        if (!event.key || !matchesPeerQuestion(account,world,event.key,event.newValue,scope)) return;
        // A suspended tab can receive both events after the peer finished.
        if (localStorage.getItem(event.key) === null) refresh();
        else void start();
        return;
      }
      if (event.key && event.oldValue !== null && event.key !== watching.current) return;
      watching.current = null;
      stop();
      void start().then(result => { if (result === null) refresh(); });
    };
    window.addEventListener('storage',onStorage);
    void start();
    return () => { lifetime.current++; stop(); window.removeEventListener('storage',onStorage); };
  }, [account,world,start,stop,refresh,scope]);

  const waiting = pending === 'error' || (!!pending && typeof pending !== 'string'
    && (pending.status === 'pending' || pending.status === 'unseen'));
  // Checking and waiting share one history settlement. Restarting it on the
  // status response can orphan a removal already queued behind the World lock.
  const settling = waiting || pending === 'checking';
  const historyKey = !history?.savedWork && settling ? null : history?.key;
  const busy = history?.busy;
  const [pausedHistory, setPausedHistory] = useState<string | null>(null);
  // An exact read replaces the matching history poll. Separate saved
  // requests share the same clock and still get a chance to settle.
  useEffect(() => {
    setPausedHistory(null);
    if (!waiting && !historyKey) return;
    let active = true;
    const stopObserving = observeRecovery(async () => {
      const result = waiting ? await check() : undefined;
      if (active && historyKey && busy?.current === null
          && result?.status !== 'completed' && result?.status !== 'unconfirmed') refresh();
      return result?.status === 'pending' ? result.revision : undefined;
    }, value => {
      if (waiting) setPaused(value);
      setPausedHistory(value && historyKey ? historyKey : null);
    });
    return () => { active = false; stopObserving(); };
  }, [waiting, check, historyKey, busy, refresh]);

  const requests = history?.requests;
  const [unconfirmed, setUnconfirmed] = useState<{world:string;id:string;revision:number} | null>(null);
  const lastChecked = useRef<string | null>(null);
  useEffect(() => {
    if (!account || !page || !requests?.length || page.world_id !== history?.world) return;
    const row = newestMessage(page.messages);
    if (row?.status !== 'unconfirmed') return;
    const identity = JSON.stringify([account,page.world_id,page.conversation_id,row.turn_id,row.revision]);
    if (lastChecked.current === identity) return;
    const controller = new AbortController();
    void recoverSavedDelivery(page, requests, correlation, controller.signal).then(result => {
      if (!result || controller.signal.aborted) return;
      if (result.sameRevision && ['expired','abandoned','effect_uncertain'].includes(result.status)) {
        lastChecked.current = identity;
        setUnconfirmed({world:page.world_id, id:result.requestId, revision:result.revision});
      } else refresh();
    }).catch(() => { /* Keep the exact request through a transient read failure. */ });
    return () => controller.abort();
  }, [account, page, requests, history?.world, correlation, refresh]);

  // A verified matching message can settle delivery, never grant edit or
  // retry authority. Graph commands still require their full receipt.
  useEffect(() => {
    if (!settling || !account || !world
        || page?.world_id !== world || !page.conversation_id) return;
    let stale = false;
    void (async () => {
      const item = storedQuestion(account,world,scope ?? undefined);
      if (item?.status !== 'stored') return;
      const req = item.request;
      const expected = req.conversation_baseline.expected_active_conversation_id;
      if ((expected && page.conversation_id !== expected) || req.turn_id !== req.client_thread_id
          || req.turn_id !== req.surface.instance_id) return;
      const row = page.messages.find(m => m.status === 'completed' && m.assistant_text?.trim()
        && m.user_text === req.message && m.provenance.surface_id === req.surface.surface_id
        && m.provenance.surface_instance_id === req.turn_id && m.provenance.primary_work.resolution === 'absent'
        && !m.provenance.direct_graph_write);
      if (!row || row.idempotency_key !== await correlation(world,req.turn_id) || stale) return;
      const ownsCopy = (key: string) => !stale && key === item.key && watching.current === key;
      if (await forgetWorldQuestion(account,req,ownsCopy) && ownsCopy(item.key)) {
        stop();
        setPending(null);
      }
    })().catch(() => { /* The exact outcome read remains authoritative. */ });
    return () => { stale = true; };
  }, [settling,page,account,world,correlation,stop,scope]);

  const clearInterruption = () => setPending(value =>
    value && typeof value !== 'string' && value.status === 'failed' ? null : value);

  async function dismiss() {
    if (!account || !world || !pending || typeof pending === 'string'
        || (pending.status !== 'failed' && pending.status !== 'unreadable')) return;
    if (pending.status === 'failed') return clearInterruption();
    const epoch = lifetime.current;
    try {
      await retainUnreadableQuestion(world,pending.key,pending.bytes);
      if (epoch === lifetime.current && await start() === null && epoch === lifetime.current) refresh();
    } catch { if (epoch === lifetime.current) setPending('error'); }
  }
  const blocking = !!pending && (typeof pending === "string" || !["failed","unreadable"].includes(pending.status));
  // Card answers expire with their question. Never restore a choice label as a new instruction.
  const interruptedDraft = typeof pending === 'object' && pending?.status === 'failed'
    && !pending.request.conversation_baseline.question_answer ? pending.request : null;
  return {pending, blocking, interruptedDraft, clearInterruption, check:start, paused, dismiss,
    unconfirmed, historyPaused: !!historyKey && pausedHistory === historyKey};
}
