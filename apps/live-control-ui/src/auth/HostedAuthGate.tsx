import { invalidateHostedGraphAccess } from "../api/liveApi";
import { AppNavigationLinks } from "../chrome/AppNavigationLinks";
import { markRecoveryStartup } from "../agentInteraction/recoveryStartupTiming";
import "../chrome/CompactAppNavigation.css";
import "./signedOutNavigation.css";

import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";

function SignedOutNavigation() {
  const pathname = window.location.pathname.replace(/\/+$/, "") || "/";
  return <><a className="app-skip-link" href="#hosted-auth-content" onClick={(event) => {
    const content = document.getElementById("hosted-auth-content");
    if (!content) return;
    event.preventDefault();
    content.focus();
  }}>Skip to content</a><nav className="signed-out-nav app-site-nav app-site-nav--compact" data-expanded="true" aria-label="Buddy navigation">
    <a className="signed-out-nav__brand" href="/">DungeonMind · Buddy</a>
    <div className="signed-out-nav__routes app-site-nav__routes">
      <AppNavigationLinks current={item => item.href === pathname || (item.href === "/adventure" && (pathname === "/plan" || pathname === "/play"))} />
      <a className="signed-out-nav__external" href="https://www.dungeonmind.net/">DungeonMind.net ↗</a>
    </div>
  </nav></>;
}

export type HostedAuthStatus = "checking" | "authenticated" | "signed_out" | "unavailable" | "local_operator";

interface HostedAuthContextValue {
  readonly status: HostedAuthStatus;
  /** Presentation scope only. The server remains the owner/access authority. */
  readonly subject: string | null;
  readonly displayName: string | null;
}

const localSession: HostedAuthContextValue = { status: "local_operator", subject: null, displayName: null };
const HostedAuthContext = createContext(localSession);

type HostedAuthGateProps = {
  children: ReactNode;
  enabled: boolean;
  /** Permit only the canonical index to render its distinct signed-out playground. */
  allowSignedOutChildren?: boolean;
};

const SESSION_PATH = "/api/auth/session";
const LOGIN_PATH = "/api/auth/login";
const SESSION_REFRESH_MS = 60_000;

export function useHostedAuthStatus(): HostedAuthContextValue {
  return useContext(HostedAuthContext);
}

export function dungeonMindLoginHref(locationHref: string): string {
  const currentLocation = new URL(locationHref, typeof window === "undefined" ? "http://localhost" : window.location.href);
  currentLocation.searchParams.delete("auth_error");
  const returnTo = `${currentLocation.pathname}${currentLocation.search}${currentLocation.hash}`;
  return `${LOGIN_PATH}?return_to=${encodeURIComponent(returnTo)}`;
}

export function HostedAuthGate({ children, enabled, allowSignedOutChildren = false }: HostedAuthGateProps) {
  const [session, setSession] = useState<HostedAuthContextValue>({
    status: enabled ? "checking" : "local_operator", subject: null, displayName: null,
  });
  const current = enabled ? session : localSession;
  const { status, subject } = current;
  const pendingSessionCheck = useRef<AbortController | null>(null);
  const sessionRefreshTimer = useRef<number | null>(null);

  const refreshSession = useCallback(async function checkSession() {
    if (!enabled) return;
    const startedAt = performance.now();
    const hasScheduledCheck = sessionRefreshTimer.current !== null;
    const scheduleNextCheck = () => {
      if (sessionRefreshTimer.current !== null) window.clearTimeout(sessionRefreshTimer.current);
      sessionRefreshTimer.current = window.setTimeout(() => {
        sessionRefreshTimer.current = null;
        void checkSession();
      }, Math.max(0, SESSION_REFRESH_MS - (performance.now() - startedAt)));
    };
    if (!hasScheduledCheck) scheduleNextCheck();
    pendingSessionCheck.current?.abort();
    const controller = new AbortController();
    pendingSessionCheck.current = controller;
    const { signal } = controller;
    const accept = (nextStatus: HostedAuthStatus, nextSubject: string | null = null, nextDisplayName: string | null = null) => {
      // An explicit check only displaces the pending poll after a conclusive session response.
      if (hasScheduledCheck && nextStatus !== "unavailable") scheduleNextCheck();
      invalidateHostedGraphAccess(nextSubject);
      if (nextStatus === "authenticated" || nextStatus === "local_operator") {
        markRecoveryStartup("Hosted session accepted");
      }
      setSession(previous => previous.status === nextStatus && previous.subject === nextSubject
        && previous.displayName === nextDisplayName
        ? previous
        : { status: nextStatus, subject: nextSubject, displayName: nextDisplayName });
    };
    try {
      markRecoveryStartup("First hosted session check started");
      const response = await fetch(SESSION_PATH, {
        method: "GET",
        credentials: "same-origin",
        redirect: "error",
        cache: "no-store",
        headers: { Accept: "application/json" },
        signal,
      });
      if (signal.aborted) return;
      if (response.status === 401) {
        accept("signed_out");
        return;
      }
      if (!response.ok) throw new Error("Session status is unavailable");
      const payload = await response.json() as { status?: unknown; subject?: unknown; display_name?: unknown };
      if (signal.aborted) return;
      if (payload.status === "authenticated" && typeof payload.subject === "string"
        && payload.subject.length > 0 && payload.subject === payload.subject.trim()) {
        accept("authenticated", payload.subject,
          typeof payload.display_name === "string" ? payload.display_name.trim() || null : null);
      } else if (payload.status === "local_operator") {
        accept("local_operator");
      } else if (payload.status === "signed_out") {
        accept("signed_out");
      } else {
        throw new Error("Session status is unavailable");
      }
    } catch {
      if (signal.aborted) return;
      // Never retain the previous account's sensitive children on an auth outage.
      accept("unavailable");
    } finally {
      if (pendingSessionCheck.current === controller) pendingSessionCheck.current = null;
    }
  }, [enabled]);

  useEffect(() => {
    if (!enabled) return;
    void refreshSession();
    const onFocus = () => void refreshSession();
    window.addEventListener("focus", onFocus);
    return () => {
      if (sessionRefreshTimer.current !== null) window.clearTimeout(sessionRefreshTimer.current);
      sessionRefreshTimer.current = null;
      pendingSessionCheck.current?.abort();
      pendingSessionCheck.current = null;
      invalidateHostedGraphAccess(null);
      window.removeEventListener("focus", onFocus);
    };
  }, [enabled, refreshSession]);

  if (!enabled || status === "authenticated" || status === "local_operator"
    || status === "signed_out" && allowSignedOutChildren) {
    return (
      <HostedAuthContext.Provider
        key={JSON.stringify([status, subject])}
        value={current}
      >
        {children}
      </HostedAuthContext.Provider>
    );
  }

  if (status === "checking") {
    return <main className="hosted-auth-state" role="status">Checking your sign-in…</main>;
  }

  if (status === "unavailable") {
    return (
      <><SignedOutNavigation /><main id="hosted-auth-content" tabIndex={-1} className="hosted-auth-state" aria-labelledby="hosted-auth-title">
        <h1 id="hosted-auth-title">Sign-in status is unavailable</h1>
        <p>DungeonMind could not check your session. Try again when the authentication service is reachable.</p>
        <button type="button" onClick={() => void refreshSession()}>Retry</button>
      </main></>
    );
  }

  const currentLocation = new URL(window.location.href);
  const authError = currentLocation.searchParams.get("auth_error");
  const message = authError === "cancelled"
    ? "Sign-in was cancelled. You can try again when you are ready."
    : authError
      ? "Sign-in did not complete. Please try again."
      : "Sign in with your DungeonMind account to continue.";
  const loginHref = dungeonMindLoginHref(currentLocation.href);

  return (
    <><SignedOutNavigation /><main id="hosted-auth-content" tabIndex={-1} className="hosted-auth-state" aria-labelledby="hosted-auth-title">
      <h1 id="hosted-auth-title">Sign in to DungeonMind</h1>
      <p>{message}</p>
      <a href={loginHref}>Sign in with DungeonMind</a>
      <button type="button" onClick={() => void refreshSession()}>Check again</button>
    </main></>
  );
}
