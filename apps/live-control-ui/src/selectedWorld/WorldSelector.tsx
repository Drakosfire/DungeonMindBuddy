import { watchWorldCatalog } from "./worldCatalogChange";
import { useCallback, useEffect, useId, useRef, useState } from "react";

import { dungeonMindLoginHref, useHostedAuthStatus } from "../auth/HostedAuthGate";

import { createWorldContainer, listWorldContainers, LiveApiError } from "../api/liveApi";
import { getAppLocationSnapshot, navigatePrimaryAppHref } from "../chrome/appNavigation";
import type { WorldContainerRecord } from "../api/types";
import { SELECTED_WORLD_LOCATION_CHANGED_EVENT, useRetrySelectedWorld, useSelectedWorld } from "./SelectedWorldContext";
import { selectWorldFromLocation, worldScopedSurfaceHref, WORLD_CATALOG_CHANGED } from "./worldSelectionNavigation";
import { canChangeWorld } from "./worldChangeGuard";

export function WorldSelector({
  switchRef,
  compact = false,
  indexing,
  homeActions = false,
  selectionPath,
  creationPath = "/adventure",
  openForCreation = false,
}: { switchRef?: React.RefObject<HTMLButtonElement | null>; compact?: boolean; indexing?: boolean; homeActions?: boolean; selectionPath?: string; creationPath?: string; openForCreation?: boolean } = {}) {
  const auth = useHostedAuthStatus();
  const canList = auth.status === "local_operator" || auth.status === "authenticated" && auth.subject !== null;
  const selected = useSelectedWorld();
  const retrySelection = useRetrySelectedWorld();
  const menuId = useId();
  const indexingId = `${menuId}-indexing`;
  const indexingMessage = "Indexing saved pages and recaps…";
  const [open, setOpen] = useState(false);
  const [createIntent, setCreateIntent] = useState(false);
  const createInput = useRef<HTMLInputElement>(null);
  const createTrigger = useRef<HTMLButtonElement>(null);
  const fallbackTrigger = useRef<HTMLButtonElement>(null);
  const selectTrigger = switchRef ?? fallbackTrigger;
  const opener = useRef<"create" | "select">("select");
  const [status, setStatus] = useState<"idle" | "loading" | "ready" | "error" | "sign_in">("idle");
  const [worlds, setWorlds] = useState<WorldContainerRecord[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [worldChangeError, setWorldChangeError] = useState<string | null>(null);
  const [filter, setFilter] = useState("");
  const [wizard, setWizard] = useState(false);
  const [newWorldName, setNewWorldName] = useState("");
  const [creatingWorld, setCreatingWorld] = useState(false);
  const [hostedCreationAvailable, setHostedCreationAvailable] = useState(false);
  const navigationChanged = useRef(false);
  const mounted = useRef(false);
  const requestSequence = useRef(0);
  const authIdentity = `${auth.status}:${auth.subject ?? ""}`;
  const authGuard = useRef({ identity: authIdentity, epoch: 0 });
  if (authGuard.current.identity !== authIdentity) {
    authGuard.current = { identity: authIdentity, epoch: authGuard.current.epoch + 1 };
  }
  const canCreate = auth.status === "local_operator" ||
    (auth.status === "authenticated" && hostedCreationAvailable);

  useEffect(() => {
    mounted.current = true;
    const markNavigation = () => { navigationChanged.current = true; };
    window.addEventListener("popstate", markNavigation);
    window.addEventListener(SELECTED_WORLD_LOCATION_CHANGED_EVENT, markNavigation);
    return () => {
      mounted.current = false;
      requestSequence.current += 1;
      window.removeEventListener("popstate", markNavigation);
      window.removeEventListener(SELECTED_WORLD_LOCATION_CHANGED_EVENT, markNavigation);
    };
  }, []);

  useEffect(() => {
    requestSequence.current += 1;
    setCreatingWorld(false);
    setHostedCreationAvailable(false);
    setWorlds([]);
    setNewWorldName("");
    setFilter("");
    setError(null);
    setWorldChangeError(null);
    setOpen(false);
    setCreateIntent(false);
    setStatus("idle");
  }, [authIdentity]);

  const refresh = useCallback(async () => {
    if (!canList) return;
    const sequence = ++requestSequence.current;
    setWorlds([]);
    setHostedCreationAvailable(false);
    setStatus("loading");
    setError(null);
    try {
      const response = await listWorldContainers();
      if (!mounted.current || sequence !== requestSequence.current) return;
      setWorlds(response.records);
      setHostedCreationAvailable(response.creation_available === true);
      setStatus("ready");
    } catch (reason) {
      if (!mounted.current || sequence !== requestSequence.current) return;
      if (homeActions && auth.status === "authenticated" && reason instanceof LiveApiError
        && reason.status === 401 && reason.code === "authentication_required") {
        setStatus("sign_in");
        return;
      }
      setStatus("error");
      setError(reason instanceof Error ? reason.message : "World list is unavailable.");
    }
  }, [auth.status, canList, homeActions]);

  useEffect(() => {
    if (!canList || !openForCreation || auth.status !== "authenticated") return;
    opener.current = "select";
    setCreateIntent(openForCreation);
    setOpen(true);
    void refresh();
  }, [auth.status, authIdentity, canList, openForCreation, refresh]);

  useEffect(() => {
    if (!open || !canList || creatingWorld) return;
    return watchWorldCatalog(() => { void refresh(); });
  }, [canList, open, creatingWorld, refresh]);

  useEffect(() => {
    if (open && createIntent && status === "ready" && canCreate && document.activeElement === createTrigger.current) {
      createInput.current?.focus();
    }
  }, [open, createIntent, status, canCreate]);

  if (!canList) return null;

  const worldLabel = selected.kind === "managed" ? selected.name : selected.kind === "legacy" ? "Choose" : selected.kind === "loading" ? "Opening World…" : "Unavailable";
  const compactLabel = selected.kind === "legacy" ? "Choose World" : worldLabel;
  const compactAction = selected.kind === "legacy" ? "Choose World" : selected.kind === "loading" ? "Opening World…; choose another World" : `Switch World: ${worldLabel}`;
  const query = open && compact ? filter.trim().toLocaleLowerCase() : "";
  const matches = query ? worlds.filter(world => world.name.toLocaleLowerCase().includes(query)) : worlds;
  const options = open && <>
    {worlds.length === 0 ? <p>{canCreate ? "No managed Worlds yet." : "No existing Worlds owned by this account are available on this deployment."}</p> : null}
    {query && worlds.length > 0 && !matches.length && <p role="status">No matching Worlds.</p>}
    {matches.map((world) => (
      <button
        key={world.world_id}
        type="button"
        aria-current={selected.kind === "managed" && selected.worldId === world.world_id ? "true" : undefined}
        onClick={() => {
          if (selectionPath || selected.kind !== "managed" || selected.worldId !== world.world_id) {
            if (!canChangeWorld()) {
              setWorldChangeError("Save your statblock review draft before changing Worlds.");
              return;
            }
            if (selectionPath) navigatePrimaryAppHref(worldScopedSurfaceHref(selectionPath, world.world_id));
            else selectWorldFromLocation(world.world_id);
          }
          setOpen(false);
        }}
      >
        {world.name}
      </button>
    ))}
  </>;
  const worldOptions = status === "ready" ? options : null;
  return (
    <div className={`app-world-selector${homeActions ? " signed-in-home__world-actions" : ""}`} data-testid="world-selector" onKeyDown={(event) => {
      if (event.key !== "Escape" || !open) return;
      event.preventDefault();
      event.stopPropagation();
      setWorldChangeError(null);
      setOpen(false);
      (opener.current === "create" ? createTrigger : selectTrigger).current?.focus();
    }}>
      {homeActions ? <button ref={createTrigger} type="button" aria-controls={menuId} aria-expanded={open && createIntent} onClick={() => {
        setWorldChangeError(null);
        opener.current = "create";
        if (open && createIntent) {
          setOpen(false);
          return;
        }
        setCreateIntent(true);
        setOpen(true);
        if (!open) void refresh();
      }}><span aria-hidden="true">＋</span> New</button> : null}
      <button ref={selectTrigger} className={compact ? "app-world-selector__switch" : undefined} type="button" aria-controls={menuId} aria-expanded={open && (!homeActions || !createIntent)} aria-label={compact ? compactAction : undefined}
        aria-describedby={indexing ? indexingId : undefined}
        title={compact ? (indexing ? indexingMessage : compactAction) : undefined} onClick={() => {
        setWorldChangeError(null);
        setFilter("");
        opener.current = "select";
        if (open && createIntent) {
          setCreateIntent(false);
          return;
        }
        setCreateIntent(false);
        setOpen((current) => !current);
        if (!open) void refresh();
      }}>
        {homeActions ? <><span aria-hidden="true">▱</span> Load World</> : compact ? <>{selected.kind === "managed" || selected.kind === "error" ? <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6">
          {indexing ? <path strokeLinecap="round" strokeLinejoin="round" d="M20 11a8 8 0 0 0-14-4L3 10m0-5v5h5m-4 3a8 8 0 0 0 14 4l3-3m0 5v-5h-5" />
            : <><circle cx="12" cy="12" r="10" /><ellipse cx="12" cy="12" rx="4" ry="10" /><path d="M2 12h20" /></>}
        </svg> : null}<span className="app-world-selector__name">{compactLabel}</span><span aria-hidden="true">▾</span></> : `World: ${worldLabel}`}
      </button>
      {indexing !== undefined && <span id={indexingId} className="sr-only" role="status">{indexing ? indexingMessage : null}</span>}
      {open ? (
        <div id={menuId} className="app-world-selector__menu" aria-label="Select World" data-create-intent={createIntent}>
          {status === "ready" && (createIntent || compact) && !canCreate ? <p role="status">World creation is not available for this account on this deployment.</p> : null}
          {status === "loading" ? <p role="status">Loading Worlds…</p> : null}
          {status === "sign_in" && <div role="alert">
            <p>Your session has ended.</p>
            <a href={dungeonMindLoginHref(window.location.href)}>Sign in to access your Worlds</a>
          </div>}
          {status === "error" ? (
            <div role="alert">
              <p>{error}</p>
              <button type="button" onClick={() => void refresh()}>Retry World list</button>
            </div>
          ) : null}
          {compact && status === "ready" && worlds.length > 0 && (
            <input type="search" aria-label="Find a World" placeholder="Find a World"
              disabled={creatingWorld} value={filter} onChange={event => setFilter(event.target.value)} />
          )}
          {worldChangeError ? <p role="alert">{worldChangeError}</p> : null}
          {canCreate && !query && (!homeActions || createIntent) ? <form onSubmit={(event) => {
            event.preventDefault();
            const name = newWorldName.trim();
            if (!canCreate || !name || creatingWorld) return;
            if (!canChangeWorld()) {
              setWorldChangeError("Save your statblock review draft before creating a World.");
              return;
            }
            setWorldChangeError(null);
            const startingLocation = getAppLocationSnapshot();
            const startingAuthEpoch = authGuard.current.epoch;
            let requestKey: string | undefined;
            let storageKey: string | undefined;
            if (auth.status === "authenticated" && auth.subject) {
              try {
                storageKey = `buddy:world-create:${encodeURIComponent(auth.subject)}:${encodeURIComponent(name)}`;
                const raw = window.sessionStorage.getItem(storageKey);
                const prior = raw ? JSON.parse(raw) as { name?: unknown; key?: unknown } : null;
                requestKey = prior?.name === name && typeof prior.key === "string" && /^[A-Za-z0-9_-]{16,128}$/.test(prior.key)
                  ? prior.key : crypto.randomUUID().replaceAll("-", "");
                window.sessionStorage.setItem(storageKey, JSON.stringify({ name, key: requestKey }));
              } catch {
                setError("World creation needs session storage for safe retries. Please enable it and try again.");
                return;
              }
            }
            navigationChanged.current = false;
            setCreatingWorld(true);
            setError(null);
            void createWorldContainer(requestKey ? { name, request_key: requestKey } : { name }).then((world) => {
              if (authGuard.current.epoch !== startingAuthEpoch) return;
              if (!mounted.current) {
                window.dispatchEvent(new Event(WORLD_CATALOG_CHANGED));
                return;
              }
              if (storageKey) {
                try {
                  const current = JSON.parse(window.sessionStorage.getItem(storageKey) ?? "null") as { key?: unknown } | null;
                  if (current?.key === requestKey) window.sessionStorage.removeItem(storageKey);
                } catch { /* Completed result is authoritative. */ }
              }
              setNewWorldName("");
              if (!navigationChanged.current && getAppLocationSnapshot() === startingLocation) {
                if (!canChangeWorld()) {
                  setWorldChangeError("World created. Save your statblock review draft before changing Worlds.");
                  void refresh();
                  return;
                }
                setOpen(false);
                navigatePrimaryAppHref(wizard ? worldScopedSurfaceHref("/build", world.world_id) + "#creative-direction"
                  : worldScopedSurfaceHref(creationPath, world.world_id));
                setWizard(false);
              } else {
                setOpen(false);
                window.dispatchEvent(new Event(WORLD_CATALOG_CHANGED));
              }
            }).catch((reason) => {
              if (mounted.current && authGuard.current.epoch === startingAuthEpoch) setError(reason instanceof Error ? reason.message : "World could not be created.");
            }).finally(() => { if (mounted.current && authGuard.current.epoch === startingAuthEpoch) setCreatingWorld(false); });
          }}>
            {homeActions && <h2>Create a World</h2>}
            <label>
              New World name
              <input ref={createInput} value={newWorldName} maxLength={100} disabled={creatingWorld} onChange={(event) => setNewWorldName(event.target.value)} />
            </label>
            <label><input type="checkbox" checked={wizard} disabled={creatingWorld}
              onChange={e => setWizard(e.target.checked)} /> Start with the worldbuilding wizard in Build</label>
            <button type="submit" disabled={!newWorldName.trim() || creatingWorld}>
              {creatingWorld ? "Creating…" : wizard ? "Create World and open wizard" : creationPath === "/build" ? "Create World and open Build" : creationPath === "/graph" ? "Create World and open Graph" : creationPath === "/adventure" ? "Create World and open Adventure" : "Create World"}
            </button>
            {error && status !== "error" ? <p role="alert">{error}</p> : null}
          </form> : null}
          {!homeActions || !createIntent ? worldOptions : null}
          {!homeActions && !query && canCreate && selected.kind === "managed" ? <a href={worldScopedSurfaceHref("/build", selected.worldId)}>
            Open this World in Build
          </a> : null}
          {!homeActions && !query && status === "ready" ? <p className="app-world-selector__hint">
            {canCreate
              ? "A new World starts empty. Add content in Build, then explore its Graph."
              : "Your available Worlds are listed here. Creating a World is not available for this account."}
          </p> : null}
          {selected.kind === "error" ? (
            <button type="button" onClick={retrySelection}>Retry selection</button>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
