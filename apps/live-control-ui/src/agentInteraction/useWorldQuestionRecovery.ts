import {useCallback, useEffect, useRef, useState} from 'react';
import {forgetWorldQuestion, recoverWorldQuestion} from './worldQuestionDelivery';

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
    if (!account || !world || !pending || typeof pending === 'string'
        || pending.request.owner_scope.world_id !== world) return;
    try { await forgetWorldQuestion(account, pending.request); }
    catch { setPending("error"); return; }
    await check();
  }
  return {pending, check, dismiss};
}
