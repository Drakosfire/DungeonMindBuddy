import {useCallback, useEffect, useRef, useState} from 'react';
import {forgetWorldQuestion, recoverWorldQuestion, retainUnreadableQuestion, retryWorldGraphCommand} from './worldQuestionDelivery';

type Outcome = Awaited<ReturnType<typeof recoverWorldQuestion>>;
type Pending = Exclude<Outcome, null | {status:'completed'}>;

export function useWorldQuestionRecovery(account: string | null, world: string | null,
  refresh: () => void) {
  const [pending, setPending] = useState<Pending | 'checking' | 'error' | null>(null);
  const generation = useRef(0);
  const check = useCallback(async () => {
    const current = ++generation.current;
    if (!account || !world) { setPending(null); return; }
    setPending('checking');
    try {
      const result = await recoverWorldQuestion(account, world);
      if (current !== generation.current) return;
      if (result?.status === 'completed') {
        setPending(null);
        refresh();
      } else setPending(result);
      return result;
    } catch {
      if (current === generation.current) setPending('error');
    }
  }, [account, world, refresh]);
  useEffect(() => {
    void check();
    return () => { generation.current++; };
  }, [check]);
  async function dismiss() {
    if (!account || !world || !pending || typeof pending === 'string' || pending.status === 'pending') return;
    const current = generation.current;
    try {
      if (pending.status === 'unreadable') await retainUnreadableQuestion(account, world, pending.bytes);
      else if (pending.request.owner_scope.world_id === world) await forgetWorldQuestion(account, pending.request);
      if (generation.current !== current) return;
      if (await check() === null) refresh();
    } catch { if (current === generation.current) setPending('error'); }
  }
  async function retryGraph() {
    if (!account || !world || !pending || typeof pending === 'string' || pending.status !== 'graph'
        || pending.request.owner_scope.world_id !== world) return;
    const current = ++generation.current;
    setPending('checking');
    try { await retryWorldGraphCommand(account, pending); }
    catch { /* Read back the original operation even if its response was lost again. */ }
    if (current === generation.current && await check() === null) refresh();
  }
  return {pending, check, dismiss, retryGraph};
}
