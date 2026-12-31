import { RulesToolbox } from "./RulesToolbox";
import { DeferredMediaImageWizard } from "../media/DeferredMediaImageWizard";
import { requestImageLibrary } from "../media/useToolboxImages";
import { WorkspaceDocumentButton } from "./DocumentButton";
import { dungeonMindLoginHref, useHostedAuthStatus } from "../auth/HostedAuthGate";
import { guestBuildActive } from "../guestWorld/guestBuildSession";
import { lazy, Suspense, useEffect, useLayoutEffect, useId, useRef, useState, type KeyboardEvent, type MouseEvent } from "react";
import { APP_NAV_ITEMS, matchesAppNavRoute, type AppRouteKey } from "./appChromeConfig";
import { AppNavigationLinks } from "./AppNavigationLinks";
import { interceptPrimaryNavigationClick, primaryAppNavigationTarget, shouldInterceptPrimaryNavigationClick } from "./appNavigation";
import { useSelectedWorld } from "../selectedWorld/SelectedWorldContext";
import { WorldSelector } from "../selectedWorld/WorldSelector";
import { canChangeWorld } from "../selectedWorld/worldChangeGuard";
import { worldScopedSurfaceHref } from "../selectedWorld/worldSelectionNavigation";
import { AppearanceControl } from "../ui/AppearanceControl";
import { useWorldIndexingStatus } from "./useWorldIndexingStatus";
import "./CompactAppNavigation.css";

const WorldLibrary = lazy(() => import("../workspaceLifecycle/WorldLibrary"));

function ImageLibraryButton({ ready, chooseWorld }: { ready: boolean; chooseWorld?: () => void }) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  return <>
    <button type="button" className="app-nav-images" ref={trigger} aria-label="Open Image Library" title="Image Library"
      disabled={!ready && !chooseWorld} onClick={() => {
        if (!ready) chooseWorld?.();
        else if (requestImageLibrary()) setOpen(true);
      }}>
      <svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none"
        stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round">
        <rect x="3" y="3" width="18" height="18" rx="3" />
        <circle cx="8.5" cy="8.5" r="1.5" />
        <path d="m3 17 5-5 4 4 4-5 5 6" />
      </svg>
    </button>
    {open && ready && <DeferredMediaImageWizard initialView="library" onClose={() => {
      setOpen(false);
      trigger.current?.focus();
    }} />}
  </>;
}

function LibraryButton({ current }: {current?: string}) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const restoreFocus = useRef(false);
  useLayoutEffect(() => {
    if (!open && restoreFocus.current) {
      restoreFocus.current = false;
      trigger.current?.focus();
    }
  }, [open]);
  return <>
    <button ref={trigger} type="button" aria-label="World library" aria-haspopup="dialog" title="World library"
      onClick={() => setOpen(true)}>
      <svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round">
        <path d="M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2ZM3 10h18"/>
      </svg>
    </button>
    {open && <Suspense fallback={<span role="status">Opening…</span>}>
      <WorldLibrary current={current} close={() => { restoreFocus.current = true; setOpen(false); }} />
    </Suspense>}
  </>;
}

export function CompactAppNavigation({ activeRoute, adventureHref, localOnly = false, toolboxActionsRef, documentActionsRef, primaryActionsRef, signInReturnTo = "/" }: {
  activeRoute: AppRouteKey;
  adventureHref?: string;
  localOnly?: boolean;
  toolboxActionsRef?: (element: HTMLDivElement | null) => void;
  documentActionsRef?: (element: HTMLDivElement | null) => void;
  primaryActionsRef?: (element: HTMLDivElement | null) => void;
  signInReturnTo?: string;
}) {
  const world = useSelectedWorld();
  const auth = useHostedAuthStatus();
  const indexingWorld = !localOnly && (activeRoute === "build" || activeRoute === "plan" || activeRoute === "play") &&
    world.kind === "managed" && !guestBuildActive() &&
    (auth.status === "authenticated" || auth.status === "local_operator") ? world.worldId : null;
  const indexing = useWorldIndexingStatus(indexingWorld, auth.status === "authenticated", auth.subject);
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState(false);
  const signOutDialog = useRef<HTMLDialogElement>(null);
  const switchRef = useRef<HTMLButtonElement>(null);
  const accountMenu = useRef<HTMLDetailsElement>(null);
  const accountSummary = useRef<HTMLElement>(null);
  useEffect(() => {
    const dismissOutside = (event: PointerEvent) => {
      const menu = accountMenu.current;
      if (menu?.open && event.target instanceof Node && !menu.contains(event.target) && !signOutDialog.current?.open) {
        menu.open = false;
      }
    };
    document.addEventListener("pointerdown", dismissOutside);
    return () => document.removeEventListener("pointerdown", dismissOutside);
  }, []);
  useLayoutEffect(() => {
    if (accountMenu.current) accountMenu.current.open = false;
  }, [activeRoute]);
  useLayoutEffect(() => {
    if (!signingOut && signOutDialog.current?.open) signOutDialog.current.close();
  }, [signingOut]);
  async function signOut() {
    setSignOutError(false);
    if (!canChangeWorld() && !window.confirm("Sign out without saving your statblock edits?")) {
      return;
    }
    // Keep the current editor inert until logout resolves; otherwise a user can
    // begin an edit after the guard check but before the session is closed.
    try {
      if (!signOutDialog.current) throw new Error("Sign-out dialog unavailable");
      signOutDialog.current.showModal();
    } catch {
      setSignOutError(true);
      return;
    }
    setSigningOut(true);
    try {
      const response = await fetch("/api/auth/logout", {
        method: "POST", credentials: "same-origin", redirect: "error", cache: "no-store",
      });
      if (response.status !== 204) throw new Error("Sign-out failed");
      window.location.replace("/");
    } catch {
      setSignOutError(true);
      setSigningOut(false);
    }
  }
  const [expanded, setExpanded] = useState(() => !window.matchMedia?.("(max-width: 600px)").matches);
  const routesId = useId();
  const launcher = useRef<HTMLButtonElement>(null);
  const routes = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    const strip = routes.current;
    const active = strip?.querySelector('[aria-current="page"]');
    if (!expanded || !strip || !active) return;

    const revealActiveRoute = () => {
      const visible = strip.getBoundingClientRect();
      if (!visible.width) return;
      const link = active.getBoundingClientRect();
      if (link.left < visible.left) strip.scrollLeft += link.left - visible.left;
      else if (link.right > visible.right) strip.scrollLeft += link.right - visible.right;
    };

    revealActiveRoute();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(revealActiveRoute);
    observer.observe(strip);
    observer.observe(active);
    return () => observer.disconnect();
  }, [activeRoute, expanded]);
  // Home rechecks access after a peer deletion. Keep the account-wide drawer
  // open through that lookup, but reset it on actual navigation.
  const currentWorld = world.kind === "managed" ? world.worldId : undefined;
  const libraryScope = activeRoute === "index" && auth.status === "authenticated"
    ? new URLSearchParams(window.location.search).get("world") : currentWorld;
  const current = APP_NAV_ITEMS.find(item => matchesAppNavRoute(item, activeRoute))?.label ?? "Buddy";
  const dismiss = (event: KeyboardEvent) => {
    if (event.key !== "Escape" || !expanded) return;
    event.preventDefault();
    setExpanded(false);
    launcher.current?.focus();
  };
  const navigate = (event: MouseEvent<HTMLAnchorElement>) => {
    if (shouldInterceptPrimaryNavigationClick(event, event.currentTarget)
      && primaryAppNavigationTarget(event.currentTarget.href) !== null
      && !canChangeWorld()
      && !window.confirm("Leave without saving your statblock edits?")) {
      event.preventDefault();
      return;
    }
    interceptPrimaryNavigationClick(event);
  };
  return <nav className="app-site-nav app-site-nav--compact" aria-label="Command board navigation" data-expanded={expanded}>
    <button ref={launcher} className="app-nav-compass" type="button" aria-label={expanded ? "Close navigation" : "Open navigation"}
      aria-expanded={expanded} aria-controls={routesId} title={expanded ? "Close navigation" : "Navigate Buddy"}
      onClick={() => setExpanded((open) => !open)} onKeyDown={dismiss}>
      <svg viewBox="0 0 32 32" width="26" height="26" aria-hidden="true">
        <g className="app-nav-symbol__compass">
          <circle cx="16" cy="16" r="12" fill="none" stroke="currentColor" strokeWidth="1.3" />
          <path d="M20 8 18 18 8 24 14 14Z" fill="currentColor" />
          <circle cx="16" cy="16" r="2" fill="#151b22" />
          <path d="M16 1v3m0 24v3M1 16h3m24 0h3" stroke="currentColor" strokeWidth="1.3" />
        </g>
        <g className="app-nav-symbol__reticle" fill="none" stroke="currentColor" strokeWidth="1.5">
          <circle cx="16" cy="16" r="9" />
          <path d="M16 2v8m0 12v8M2 16h8m12 0h8" />
          <circle cx="16" cy="16" r="1.5" />
        </g>
      </svg>
    </button>
    {!expanded ? <span className="app-nav-current">{current}</span> : null}
    <div id={routesId} ref={routes} className="app-site-nav__routes" hidden={!expanded} onKeyDown={dismiss}>
      <AppNavigationLinks current={item => matchesAppNavRoute(item, activeRoute)}
        hrefFor={item => {
          const adventure = item.route === "plan" && adventureHref;
          const href = adventure || item.href;
          if (!item.route || localOnly) return href;
          // Carry explicit navigation intent only. The destination still verifies access.
          if (world.kind === "loading" && world.requestedWorldId) return worldScopedSurfaceHref(href, world.requestedWorldId);
          return world.kind === "managed" && !adventure ? worldScopedSurfaceHref(href, world.worldId) : href;
        }}
        onNavigate={navigate} />
    </div>
    {primaryActionsRef && <div className="app-nav-primary-actions" ref={primaryActionsRef} />}
    <div className="app-nav-utilities">
      {(!localOnly || (auth.status === "authenticated" && world.kind === "legacy" && !guestBuildActive())) && <div className="app-nav-world-context">
        {!localOnly && <WorldSelector switchRef={switchRef} compact indexing={indexingWorld === null ? undefined : indexing} creationPath={auth.status === "authenticated" ? "/build" : activeRoute === "graph" ? "/graph" : activeRoute === "index" ? "/" : "/adventure"} />}
        {(auth.status === "authenticated" || world.kind === "managed") &&
          <LibraryButton key={JSON.stringify([auth.status, auth.subject, libraryScope, activeRoute])} current={currentWorld} />}
      </div>}
      {localOnly && world.kind === "managed" && <span className="app-nav-guest-world">{world.name}</span>}
      <ImageLibraryButton key={JSON.stringify([activeRoute, auth.subject, world.kind === "managed" && world.worldId])}
        ready={world.kind === "managed" && (!guestBuildActive() || import.meta.env.VITE_HOSTED_GUEST_MEDIA === "1")}
        chooseWorld={!localOnly && world.kind !== "managed" && (auth.status === "local_operator" || auth.status === "authenticated")
          ? () => switchRef.current?.click() : undefined} />
      {toolboxActionsRef && <div className="app-nav-toolbox" ref={toolboxActionsRef}>
        {["index", "players", "graph", "surface", "ingest", "statblock"].includes(activeRoute) && !localOnly &&
          (auth.status === "authenticated" || auth.status === "local_operator") &&
          <RulesToolbox chooseWorld={auth.status === "authenticated" && world.kind !== "managed" ? () => switchRef.current?.click() : undefined} key={JSON.stringify([activeRoute, auth.status, auth.subject, world.kind === "managed" && world.worldId])} />}
      </div>}
      {documentActionsRef && <div className="app-nav-document" ref={documentActionsRef}>
        {(activeRoute !== "build" || world.kind === "legacy" && localOnly) &&
          (world.kind === "managed" || auth.status === "authenticated" && world.kind === "legacy") &&
          <WorkspaceDocumentButton key={JSON.stringify([activeRoute, auth.subject, world.kind === "managed" && world.worldId])}
            worldId={world.kind === "managed" ? world.worldId : null} />}
      </div>}
      {auth.status === "signed_out" && <a className="app-nav-sign-in" href={dungeonMindLoginHref(signInReturnTo)} onClick={(event) => {
        if ((guestBuildActive() || activeRoute === "graph" && import.meta.env.VITE_HOSTED_GUEST_GRAPH === "1") && !window.confirm("Your guest work won't be moved to your account. Copy anything you want to keep before signing in. Continue?")) event.preventDefault();
      }}>Sign in</a>}
      <details ref={accountMenu} className="app-nav-account" onBlur={(event) => {
        if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget) && !signOutDialog.current?.open) {
          event.currentTarget.open = false;
        }
      }} onKeyDown={(event) => {
        if (event.target instanceof Element && event.target.closest("dialog")) return;
        if (event.key !== "Escape" || !accountMenu.current?.open) return;
        event.preventDefault();
        accountMenu.current.open = false;
        accountSummary.current?.focus();
      }}>
        <summary ref={accountSummary} aria-label={auth.status === "authenticated" ? `Account: ${auth.displayName ?? auth.subject}` : "Profile"}>
          <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none"
            stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
            <circle cx="12" cy="7.5" r="3.5" />
            <path d="M5 21v-2a7 7 0 0 1 14 0v2" />
          </svg>
        </summary>
        <div className="app-nav-account__menu">
          {auth.status === "authenticated" && <p className="app-nav-account__identity">{auth.displayName ?? auth.subject}</p>}
          {!localOnly && (auth.status === "local_operator" || auth.status === "authenticated" && auth.subject !== null) &&
            <button type="button" onClick={() => {
              if (accountMenu.current) accountMenu.current.open = false;
              const trigger = switchRef.current;
              trigger?.focus();
              if (trigger?.getAttribute("aria-expanded") !== "true") trigger?.click();
            }}>Load World</button>}
          <AppearanceControl route={activeRoute} />
          {auth.status === "authenticated" && <>
          <button type="button" disabled={signingOut} onClick={() => void signOut()}>
            {signingOut ? "Signing out…" : "Sign out"}
          </button>
          {signOutError && <p role="alert">Sign-out failed. Try again.</p>}
          </>}
        </div>
      </details>
    </div>
    <dialog ref={signOutDialog} className="app-appearance" aria-label="Signing out" onCancel={(event) => event.preventDefault()}>
      <p role="status">Signing out…</p>
    </dialog>
  </nav>;
}
