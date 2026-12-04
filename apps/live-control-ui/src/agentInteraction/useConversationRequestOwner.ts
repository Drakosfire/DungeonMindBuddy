import { useCallback, useMemo, useRef, useState } from 'react';

export interface ConversationRequestLease {
  token: symbol;
  owner: symbol;
  scopeKey: string;
  fenceKey: string;
}

/** Owns the single active request or preparation for a World conversation. */
export function useConversationRequestOwner() {
  const requestRef = useRef<ConversationRequestLease | null>(null);
  const [sending, setSending] = useState(false);

  const begin = useCallback((owner: symbol, scopeKey: string, fenceKey: string, label: string): symbol | null => {
    if (requestRef.current !== null) return null;
    const token = Symbol(label);
    requestRef.current = {token, owner, scopeKey, fenceKey};
    setSending(true);
    return token;
  }, []);
  const owns = useCallback((token: symbol) => requestRef.current?.token === token, []);
  const finish = useCallback((token: symbol): boolean => {
    if (requestRef.current?.token !== token) return false;
    requestRef.current = null;
    setSending(false);
    return true;
  }, []);
  const abandon = useCallback((owner: symbol): boolean => {
    if (requestRef.current?.owner !== owner) return false;
    requestRef.current = null;
    setSending(false);
    return true;
  }, []);
  return useMemo(() => ({requestRef, sending, begin, owns, finish, abandon}),
    [sending, begin, owns, finish, abandon]);
}
