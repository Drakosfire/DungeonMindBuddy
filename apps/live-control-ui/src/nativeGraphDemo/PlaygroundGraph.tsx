import { useEffect, useMemo, useState, type ReactNode } from "react";
import { createBuddyIndexGraphApi, type GuestSource } from "./buddyIndexGraphApi";
import { NativeGraphDemo } from "./NativeGraphDemo";

function GuestNodeSources({ nodeId, read }: { readonly nodeId: string; readonly read: (id: string) => Promise<readonly GuestSource[]> }) {
  const [sources, setSources] = useState<readonly GuestSource[] | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    let active = true;
    setSources(null);
    setError(false);
    void read(nodeId).then(value => { if (active) setSources(value); }).catch(() => { if (active) setError(true); });
    return () => { active = false; };
  }, [nodeId, read]);
  return <section aria-label="Node sources"><h3>Sources</h3>{error ? <p role="alert">Sources are unavailable.</p> : sources === null ? <p>Opening sources…</p> : sources.length === 0 ? <p>No source excerpts are linked to this node.</p> : sources.map((source, index) => <details key={index}><summary>{source.role === "context" ? "Context" : "Source evidence"}: {source.claim}</summary><p>{source.qualification}</p><blockquote>{source.text}</blockquote></details>)}</section>;
}

export default function PlaygroundGraph({ guest, renderGuestStart }: {
  guest: boolean;
  renderGuestStart?: (retry: () => void, pending: boolean) => ReactNode;
}) {
  const playgroundApi = useMemo(() => createBuddyIndexGraphApi({ recoverExpiredOnGraphRead: guest }), [guest]);
  const [guestGeneration, setGuestGeneration] = useState(0);
  const [resetting, setResetting] = useState(false);
  const [resetError, setResetError] = useState("");
  if (!guest) return <NativeGraphDemo api={playgroundApi} embedded mode="playground" />;
  return <>
    <div><button type="button" disabled={resetting} onClick={() => {
      if (!window.confirm("Reset your Sizzek World changes?")) return;
      setResetting(true);
      setResetError("");
      void playgroundApi.reset().then(() => setGuestGeneration(value => value + 1))
        .catch(() => setResetError("The reset outcome could not be confirmed. Refresh to reopen your session."))
        .finally(() => setResetting(false));
    }}>Reset guest World</button>{resetError && <span role="alert">{resetError}</span>}</div>
    {resetting ? <p role="status">Resetting your World…</p> :
      <NativeGraphDemo key={guestGeneration} api={playgroundApi} embedded mode="playground" worldTitle="Sizzek World"
        renderGuestStart={renderGuestStart}
        renderGuestNodeDetails={id => <GuestNodeSources key={id} nodeId={id} read={playgroundApi.readSources} />} />}
  </>;
}
