import {useCallback, useEffect, useRef, useState} from 'react';
import type {ActiveConversationMessages} from '../api/conversationLibraryApi';
import {forgetWorldQuestion, recoverWorldQuestion, retainUnreadableQuestion, retryWorldGraphCommand,
  storedQuestion, matchesPeerQuestion, observesQuestion, type QuestionScope} from './worldQuestionDelivery';

type Outcome = Awaited<ReturnType<typeof recoverWorldQuestion>>;
type Pending = Exclude<Outcome, null | {status:'completed'}>;
type Check = Promise<Outcome | undefined>;
const limit = 12;
const observable = () => document.visibilityState !== 'hidden' && navigator.onLine !== false;

export function useWorldQuestionRecovery(account: string | null, world: string | null,
  refresh: () => void, page: ActiveConversationMessages | null,
  correlation: (world:string, turn:string) => Promise<string|null>, scope?:QuestionScope|null) {
  const [pending, setPending] = useState<Pending | 'checking' | 'error' | null>(null);
  const [paused,setPaused] = useState(false);
  const current = useRef<{controller:AbortController; read?:Check} | null>(null);
  const watching = useRef<string|null>(null);
  const attempts = useRef(0);
  const lifetime = useRef(0);
  const stop = useCallback(() => {
    current.current?.controller.abort();
    current.current = null;
  }, []);

  // All observations are reads. Neither an offline browser nor an exhausted
  // budget determines whether a worker committed.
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
        const retained = storedQuestion(account,world,scope ?? undefined);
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
        if (result?.status === 'failed' && scope?.conversation === null) {
          // Acceptance created a conversation. Rebind on the new history
          // pointer before releasing Send or retiring the first question.
          setPending('checking');
          refresh();
          return result;
        }
        if (result?.status === 'failed') await forgetWorldQuestion(account,result.request);
        if (current.current !== task) return;
        if (result?.status === 'completed') {
          setPending(null);
          refresh();
        } else {
          setPending(result);
          if (result?.status === 'graph') refresh();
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

  const [tick,wake] = useState(0);
  const start = useCallback(() => {
    attempts.current = 0;
    setPaused(false);
    return check().finally(() => wake(n => n+1));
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

  const waiting = pending === 'error' || (pending && typeof pending !== 'string'
    && (pending.status === 'pending' || pending.status === 'unseen'));
  useEffect(() => {
    if (!waiting) return;
    let timer: number | undefined;
    const resume = () => {
      window.clearTimeout(timer);
      if (observable()) void start();
      else setPaused(true);
    };
    if (!observable() || attempts.current >= limit) setPaused(true);
    else timer = window.setTimeout(() => {
      if (!observable()) return setPaused(true);
      attempts.current++;
      void check().finally(() => wake(n => n+1));
    }, Math.min(750 * 2 ** attempts.current, 15000));
    window.addEventListener('online',resume);
    window.addEventListener('offline',resume);
    document.addEventListener('visibilitychange',resume);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener('online',resume);
      window.removeEventListener('offline',resume);
      document.removeEventListener('visibilitychange',resume);
    };
  }, [waiting,tick,check,start]);

  // A verified matching message can settle delivery, never grant edit or
  // retry authority. Graph commands still require their full receipt.
  useEffect(() => {
    if ((!waiting && pending !== 'checking') || !account || !world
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
      if (await forgetWorldQuestion(account,req) && !stale) {
        stop();
        setPending(null);
      }
    })().catch(() => { /* The exact outcome read remains authoritative. */ });
    return () => { stale = true; };
  }, [waiting,pending === 'checking',page,account,world,correlation,stop,scope]);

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
  async function retryGraph() {
    if (!account || !world || !pending || typeof pending === 'string' || pending.status !== 'graph'
        || pending.request.owner_scope.world_id !== world || current.current) return;
    const task = {controller:new AbortController()};
    current.current = task;
    setPending('checking');
    try { await retryWorldGraphCommand(account, pending); }
    catch { /* Read back the original operation even if its response was lost again. */ }
    if (current.current !== task) return;
    current.current = null;
    if (await start() === null) refresh();
  }
  const blocking = !!pending && (typeof pending === "string" || !["failed","unreadable"].includes(pending.status));
  return {pending, blocking, clearInterruption, check:start, paused, dismiss, retryGraph};
}
