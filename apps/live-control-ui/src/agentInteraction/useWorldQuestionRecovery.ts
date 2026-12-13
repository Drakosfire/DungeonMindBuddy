import {useCallback, useEffect, useRef, useState} from 'react';
import type {ActiveConversationMessages} from '../api/conversationLibraryApi';
import {forgetWorldQuestion, recoverWorldQuestion, retainUnreadableQuestion, retryWorldGraphCommand,
  storedQuestion, worldQuestionSlot} from './worldQuestionDelivery';

type Outcome = Awaited<ReturnType<typeof recoverWorldQuestion>>;
type Pending = Exclude<Outcome, null | {status:'completed'}>;
type Check = Promise<Outcome | undefined>;
const limit = 12;
const observable = () => document.visibilityState !== 'hidden' && navigator.onLine !== false;

export function useWorldQuestionRecovery(account: string | null, world: string | null,
  refresh: () => void, page: ActiveConversationMessages | null,
  correlation: (world:string, turn:string) => Promise<string|null>) {
  const [pending, setPending] = useState<Pending | 'checking' | 'error' | null>(null);
  const [paused,setPaused] = useState(false);
  const current = useRef<{controller:AbortController; read?:Check} | null>(null);
  const attempts = useRef(0);
  const lifetime = useRef(0);
  const stop = useCallback(() => {
    current.current?.controller.abort();
    current.current = null;
  }, []);

  // All observations are reads. Neither an offline browser nor an exhausted
  // budget determines whether a worker committed.
  const check = useCallback((): Check => {
    if (!account || !world) return Promise.resolve(null);
    if (current.current) return current.current.read ?? Promise.resolve(undefined);
    const controller = new AbortController();
    const task = {controller, read:undefined as Check|undefined};
    current.current = task;
    const deadline = window.setTimeout(() => controller.abort(), 10000);
    task.read = Promise.resolve().then(async () => {
      try {
        if (current.current !== task) return;
        const retained = storedQuestion(account,world);
        if (retained) setPending(previous => previous ?? 'checking');
        if (!observable() && retained) {
          setPaused(true);
          throw new Error('Recovery paused');
        }
        const result = await recoverWorldQuestion(account,world,controller.signal);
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
  }, [account,world,refresh]);

  const [tick,wake] = useState(0);
  const start = useCallback(() => {
    attempts.current = 0;
    setPaused(false);
    return check().finally(() => wake(n => n+1));
  }, [check]);

  useEffect(() => {
    setPending(null);
    if (!account || !world) return;
    const key = worldQuestionSlot(account,world);
    const onStorage = (event:StorageEvent) => {
      if (event.key !== key && event.key !== null) return;
      // The dispatching tab owns its live stream. Only reconcile removal,
      // never poll merely because a peer just started an ordinary Send.
      if (event.newValue !== null) return;
      stop();
      void start().then(result => { if (result === null) refresh(); });
    };
    window.addEventListener('storage',onStorage);
    void start();
    return () => { lifetime.current++; stop(); window.removeEventListener('storage',onStorage); };
  }, [account,world,start,stop,refresh]);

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
      const item = storedQuestion(account,world);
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
  }, [waiting,pending === 'checking',page,account,world,correlation,stop]);

  async function dismiss() {
    if (!account || !world || !pending || typeof pending === 'string'
        || (pending.status !== 'failed' && pending.status !== 'unreadable')) return;
    const scope = lifetime.current;
    try {
      if (pending.status === 'unreadable') await retainUnreadableQuestion(account, world, pending.bytes);
      else if (pending.request.owner_scope.world_id === world) await forgetWorldQuestion(account, pending.request);
      if (scope === lifetime.current && await start() === null && scope === lifetime.current) refresh();
    } catch { if (scope === lifetime.current) setPending('error'); }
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
  return {pending, check:start, paused, dismiss, retryGraph};
}
