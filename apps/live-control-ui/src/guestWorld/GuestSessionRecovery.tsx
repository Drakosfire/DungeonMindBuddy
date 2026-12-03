import { useState } from "react";

import { restartExpiredGuestSession } from "./guestBuildSession";

export function GuestSessionRecovery() {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function startFresh() {
    setPending(true);
    setError(null);
    try {
      await restartExpiredGuestSession();
      window.location.replace(window.location.pathname);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not start a fresh guest session.");
      setPending(false);
    }
  }

  return <>
    <button className="native-demo-button native-demo-button--light" type="button"
      disabled={pending} onClick={() => void startFresh()}>
      {pending ? "Starting guest session…" : "Start a fresh guest session"}
    </button>
    {error ? <p role="alert">{error} <a href={window.location.pathname}>Reopen this surface</a></p> : null}
  </>;
}
