import { PageCoverage } from "./PageCoverage";
import { forgetWorldRequests } from "../agentInteraction/conversationRequestStorage";
import { WorldDeletionPanel } from "./WorldDeletionPanel";
import { discoverDeletions, type Operation } from "./worldDeletion";
import { mergePending, reviewPending, type Report } from "./worldDeletionWorkflow";
import { WorldSelectionReview } from "./WorldSelectionReview";
import { announceWorldRemoval, watchPeerCatalog } from "../selectedWorld/worldCatalogChange";
import { forgetHomeWorld, forgetHomeTarget } from "../home/homeContinuation";
import { readLastBuildArticle, forgetBuildArticle, readPendingImportDocumentIdFromStorage } from "../buildSurface/buildDocumentNavigation";
import { adventureCache } from "../planSurface/clearTrashedPlanRecovery";
import { useHostedAuthStatus } from "../auth/HostedAuthGate";
import { useWorkspacePrimaryNavigation } from "../chrome/WorkspacePrimaryNavigation";
import { memo, useCallback, useEffect, useMemo, useLayoutEffect, useRef, useState, type MouseEvent } from "react";
import { createPortal } from "react-dom";
import { deleteBuildStatblock, workspaceDeletion, listWorldContainers } from "../api/liveApi";
import type { WorldContainerRecord } from "../api/types";
import { navigatePrimaryAppHref, shouldInterceptPrimaryNavigationClick } from "../chrome/appNavigation";
import { canChangeWorld } from "../selectedWorld/worldChangeGuard";
import { readSavedStatblockTarget } from "../statblocks/savedStatblockLocation";
import { WorkspaceTrashControl } from "./WorkspaceTrashControl";
import { announceWorkspaceInventoryChange } from "./workspaceInventoryChange";
import { folders, readFolder, type Cursor, type Entry, type Folder, type Page } from "./worldLibrary";
import { LibrarySelectionActions, useLibrarySelection } from "../shared/LibrarySelection";
import "./worldLibrary.css";

const worldRows = {
  id: (world: WorldContainerRecord) => world.world_id,
  label: (world: WorldContainerRecord) => world.name,
};

type Selection = {
  world: WorldContainerRecord;
  item: Entry;
  finish: (deleted: boolean) => HTMLElement | null;
};
type Actions = { open: (event: MouseEvent<HTMLAnchorElement>) => void; remove: (target: Selection) => void };

const removalTypes = {
  sessions: {
    name: "session", folder: "Sessions", dependencies: "linked combat, saved rolls or pending edits",
    effects: "Session notes, edits and reviews will be permanently deleted. The source Adventure will remain.",
  },
  adventures: {
    name: "Adventure", folder: "Adventures", dependencies: "saved sessions or encounter templates",
    effects: "All saved versions and the working draft will be deleted. Chats and shared media will remain.",
  },
  pages: {
    name: "Page", folder: "Pages", dependencies: "guest releases, recaps or linked publications",
    effects: "All Page versions, layouts and the working draft will be deleted. Published graph data, chats and media will remain.",
  },
  statblocks: {
    name: "statblock", folder: "Statblocks",
    effects: "All saved revisions and exclusive artwork will be deleted. Shared artwork, the World creature and saved encounters will remain. Links to deleted revisions will stop working.",
  },
};

function deletionBlocker(worldId: string, removal: NonNullable<Entry["removal"]>, scope: string) {
  if (removal.folder === "pages" && readPendingImportDocumentIdFromStorage() === removal.id) {
    return "Finish the pending import before deleting this Page.";
  }
  if (removal.folder === "adventures" && adventureCache(worldId, removal.id, scope).blocked) {
    return "Open this Adventure and resolve local edits before deleting it.";
  }
  const query = new URLSearchParams(window.location.search);
  const activeKeys = removal.folder === "sessions" ? ["run"] : ["documentId", "plan"];
  if (activeKeys.some(key => query.get(key)?.trim().toLowerCase() === removal.id.toLowerCase())) {
    return `Leave this ${removalTypes[removal.folder].name} before deleting it.`;
  }
}

const FileRow = memo(function FileRow({ item, open, onRemove }: {
  item: Entry;
  open: Actions["open"];
  onRemove: (item: Entry, row: HTMLElement | null) => void;
}) {
  return <div className="world-library__row">
    <a href={item.href} onClick={open}>{item.name}{item.statblock && <small>Original revision</small>}</a>
    {(item.statblock || item.removal) && <button type="button" aria-label={`Delete ${item.name}`} title={"Delete " + removalTypes[item.removal?.folder ?? "statblocks"].name}
      onClick={event => onRemove(item, event.currentTarget.parentElement)}>
      <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
        <path d="M3 6h18M9 6V3h6v3M5 6l1 14h12l1-14M10 10v6M14 10v6" />
      </svg>
    </button>}
  </div>;
});

function Contents({ world, folder, open, remove, finishFolder }: Actions & {
  world: WorldContainerRecord;
  folder: Folder;
  finishFolder: (deleted: boolean) => HTMLElement | null;
}) {
  const [page, setPage] = useState<Page>();
  const [coverageVersion, setCoverageVersion] = useState(0);
  const [cursor, setCursor] = useState<Cursor>();
  const [attempt, setAttempt] = useState(0);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  useEffect(() => {
    const controller = new AbortController();
    setStatus("loading");
    void readFolder(world.world_id, folder, controller.signal, cursor).then(result => {
      if (controller.signal.aborted) return;
      setPage(prior => cursor && prior ? { items: [...prior.items, ...result.items], next: result.next } : result);
      setStatus("ready");
    }).catch(() => { if (!controller.signal.aborted) setStatus("error"); });
    return () => controller.abort();
  }, [world.world_id, folder, cursor, attempt]);
  const onRemove = useCallback((item: Entry, row: HTMLElement | null) => {
    remove({ world, item, finish(deleted) {
      if (!deleted) return finishFolder(false);
      setCoverageVersion(version => version + 1);
      setPage(prior => prior && { ...prior, items: prior.items.filter(entry => entry.href !== item.href) });
      return row?.nextElementSibling?.querySelector("a") ?? row?.previousElementSibling?.querySelector("a")
        ?? finishFolder(true);
    } });
  }, [world, remove, finishFolder]);
  const rows = useMemo(() => page?.items.map(item =>
    <FileRow key={item.href} item={item} open={open} onRemove={onRemove} />), [page, open, onRemove]);
  return <div className="world-library__files">
    {folder === "Pages" && page && <PageCoverage key={world.world_id + ":" + coverageVersion} world={world.world_id} entries={page.items} />}
    {rows}
    {status === "loading" ? <p role="status">Loading…</p> : status === "error"
      ? <p role="alert">Couldn’t load {folder}. <button onClick={() => setAttempt(n => n + 1)}>Retry</button></p>
      : page?.next ? <button onClick={() => setCursor(page.next)}>Load more</button>
      : !page?.items.length && <p>Empty folder</p>}
  </div>;
}

const Branch = memo(function Branch({ world, current, checked, toggle, ...actions }: Actions & {
  world: WorldContainerRecord; current: boolean; checked: boolean; toggle: (world: WorldContainerRecord) => void;
}) {
  const [expanded, setExpanded] = useState(current);
  const activeFolder = useRef<HTMLButtonElement>(null);
  const [folder, setFolder] = useState<Folder>();
  return <li>
    <div className="world-library__heading">
      <input type="checkbox" aria-label={`Select ${world.name}`} checked={checked} onChange={() => toggle(world)} />
      <button type="button" className="world-library__branch" aria-expanded={expanded} onClick={() => setExpanded(value => !value)}>
        <span aria-hidden="true">{expanded ? "▾" : "▸"}</span> {world.name} {current && <small>Current</small>}
      </button>
    </div>
    {expanded && <div className="world-library__folders">
      <a href={"/build?" + new URLSearchParams({world: world.world_id})} onClick={actions.open}>Open in Build</a>
      {folders.map(name => <div key={name}>
        <button type="button" ref={folder === name ? activeFolder : null} aria-expanded={folder === name} onClick={() => setFolder(folder === name ? undefined : name)}>
          <span aria-hidden="true">{folder === name ? "▾" : "▸"}</span> {name}
        </button>
        {folder === name && <Contents {...actions} world={world} folder={name} finishFolder={deleted => {
          if (!deleted) setFolder(undefined);
          return activeFolder.current;
        }} />}
      </div>)}
      <WorkspaceTrashControl worldId={world.world_id} current={null} onTrashed={() => undefined} onRestored={() => setFolder(undefined)} />
    </div>}
  </li>;
});

function readRecovery(scope: string, discovered: readonly Operation[]) {
  try { return reviewPending(scope, discovered).map(w => w.world_id); }
  catch { return null; }
}

type LibraryProps = {current?: string; close: () => void};

export default function WorldLibrary(props: LibraryProps) {
  const auth = useHostedAuthStatus();
  const scope = auth.status === "authenticated" ? `account:${auth.subject ?? ""}` : auth.status;
  return <ScopedLibrary key={scope} auth={auth} scope={scope} {...props} />;
}

function ScopedLibrary({ current, close, scope, auth }: LibraryProps & {scope: string; auth: ReturnType<typeof useHostedAuthStatus>}) {
  // Recovery can reopen on a URL whose World lookup now fails after deletion.
  const active = current ?? new URLSearchParams(window.location.search).get("world")?.trim();
  const [selected, setSelected] = useState(new Map<string, string>());
  const dialog = useRef<HTMLDialogElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const [worlds, setWorlds] = useState<WorldContainerRecord[]>();
  const [enabled, setEnabled] = useState(false);
  const [panel, setPanel] = useState<"review" | "recover">();
  const [removed, setRemoved] = useState(new Set<string>());
  const discovered = useRef<Operation[]>([]);
  const [recovery, setRecovery] = useState<string[] | null>();
  const [discoveryAttempt, retryDiscovery] = useState(0);
  useEffect(() => {
    if (!enabled || auth.status !== "authenticated" || !auth.subject) return;
    const {subject} = auth;
    const controller = new AbortController();
    const {signal} = controller;
    setRecovery(undefined);
    void discoverDeletions(subject, signal).then(pairs => {
      if (signal.aborted) return;
      discovered.current = pairs;
      setRecovery(readRecovery(scope, pairs));
    }).catch(() => { if (!signal.aborted) setRecovery(null); });
    return () => controller.abort();
  }, [enabled, auth.status, auth.subject, scope, discoveryAttempt]);
  function stageRecovery() {
    // Viewing a peer's claim must not turn it into a lost local request.
    mergePending(scope, discovered.current);
    discovered.current = [];
  }
  function finishReview() {
    if (active && removed.has(active)) {
      window.location.replace("/");
      return;
    }
    settle(removed);
    setRecovery(readRecovery(scope, discovered.current));
    setPanel(undefined);
    requestAnimationFrame(() => search.current?.focus());
  }
  function applyReport(results: Report) {
    const gone = [...results].filter(([, state]) => state === "complete" || state === "finish_files").map(([id]) => id);
    if (!gone.length) return;
    setRemoved(previous => new Set([...previous, ...gone]));
    if (auth.subject) {
      forgetHomeWorld(auth.subject, new Set(gone));
      forgetWorldRequests(auth.subject, gone);
    }
    for (const id of gone) {
      const article = readLastBuildArticle(id);
      if (article) forgetBuildArticle(id, article);
      announceWorkspaceInventoryChange(id);
    }
    announceWorldRemoval();
  }
  const [attempt, setAttempt] = useState(0);
  const [failed, setFailed] = useState(false);
  const [query, setQuery] = useState("");
  const returnTo = useRef<HTMLElement | null>(null);
  const [target, setTarget] = useState<Selection>();
  const [retry, setRetry] = useState(false);
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState("");
  const navigation = useWorkspacePrimaryNavigation();
  const [confirmation, setConfirmation] = useState("");
  const [scenePinCount, setScenePinCount] = useState(0);
  const [peerChange, setPeerChange] = useState(false);
  useEffect(() => watchPeerCatalog(() => setPeerChange(true)), []);
  useEffect(() => {
    // Never replace a confirmation or its operation IDs under the user.
    if (!peerChange || panel || target || pending) return;
    setPeerChange(false);
    setWorlds(undefined);
    setRecovery(undefined);
    setAttempt(n => n + 1);
    retryDiscovery(n => n + 1);
  }, [peerChange, panel, target, pending]);
  useEffect(() => {
    const removal = target?.item.removal;
    if (!target || !removal) return;
    setConfirmation("");
    const blocker = deletionBlocker(target.world.world_id, removal, scope);
    if (blocker) {
      setNotice(blocker);
      return;
    }
    const {name, dependencies} = removalTypes[removal.folder];
    const controller = new AbortController();
    const {signal} = controller;
    setNotice(`Checking ${name}…`);
    void workspaceDeletion(target.world.world_id, removal.folder, removal.id, removal.revision, {signal}).then(preview => {
      if (!signal.aborted) {
        setConfirmation(preview.confirmation);
        setScenePinCount(preview.scenePinCount);
        setNotice("");
      }
    }).catch(() => {
      if (!signal.aborted) setNotice(`Cannot confirm this ${name}. Refresh and check for ${dependencies}.`);
    });
    return () => controller.abort();
  }, [target, scope]);
  useLayoutEffect(() => {
    const element = dialog.current!;
    element.showModal();
    search.current?.focus();
    return () => element.close();
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    setFailed(false);
    void listWorldContainers(controller.signal).then(({records, deletion_available}) => {
      if (controller.signal.aborted) return;
      setEnabled(deletion_available === true);
      setSelected(previous => {
        if (!previous.size) return previous;
        const names = new Map(records.map(w => [w.world_id, w.name]));
        return new Map([...previous.keys()].filter(id => names.has(id)).map(id => [id, names.get(id)!]));
      });
      setWorlds(records);
    }).catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [attempt]);
  useLayoutEffect(() => {
    if (target || !returnTo.current) return;
    (returnTo.current.isConnected ? returnTo.current : search.current)?.focus();
    returnTo.current = null;
  }, [target]);
  const open = useCallback((event: MouseEvent<HTMLAnchorElement>) => {
    if (!shouldInterceptPrimaryNavigationClick(event, event.currentTarget)) return;
    event.preventDefault();
    if (!canChangeWorld()) { setNotice("Save your statblock review draft before leaving."); return; }
    const href = event.currentTarget.href;
    close();
    navigatePrimaryAppHref(href, { allowBuildTargetChange: true });
  }, [close]);
  const remove = useCallback((selection: Selection) => {
    returnTo.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setNotice("");
    setRetry(false);
    setConfirmation("");
    setScenePinCount(0);
    setTarget(selection);
  }, []);
  function cancel() {
    if (retry && target) returnTo.current = target.finish(false);
    setNotice("");
    setTarget(undefined);
  }
  async function confirm() {
    if (pending || !target || (target.item.removal && !confirmation)) return;
    if (!canChangeWorld()) {
      setNotice("Save your statblock review draft before deleting.");
      return;
    }
    const {item, world} = target;
    const {removal, statblock} = item;
    const blocker = removal && deletionBlocker(world.world_id, removal, scope);
    if (blocker) {
      setConfirmation("");
      setNotice(blocker);
      return;
    }
    setPending(true);
    setNotice("");
    try {
      const subject = auth.status === "authenticated" && auth.subject;
      if (removal) {
        await workspaceDeletion(world.world_id, removal.folder, removal.id, removal.revision, {confirmation});
        if (subject) forgetHomeTarget(subject, world.world_id, removal);
        if (removal.folder === "sessions") navigation?.forgetRun(world.world_id, removal.plan, removal.id);
        else if (removal.folder === "pages") forgetBuildArticle(world.world_id, removal.id);
        else {
          adventureCache(world.world_id, removal.id, scope).retire?.();
          navigation?.forgetAdventure(world.world_id, removal.id);
        }
      } else if (statblock) {
        await deleteBuildStatblock(world.world_id, statblock.draftId, statblock.version);
        if (subject) forgetHomeTarget(subject, world.world_id, {folder:"statblocks", id:statblock.draftId});
      } else return;
      announceWorkspaceInventoryChange(world.world_id);
      if (!dialog.current) return;
      returnTo.current = target.finish(true);
      setTarget(undefined);
      setNotice(`Deleted ${item.name}.`);
      const active = readSavedStatblockTarget(window.location.href);
      if (active?.worldId === world.world_id && active.draftId === statblock?.draftId) {
        close();
        navigatePrimaryAppHref("/build?" + new URLSearchParams({world: world.world_id}), {allowBuildTargetChange:true});
      }
    } catch {
      if (removal) {
        returnTo.current = target.finish(false);
        setTarget(undefined);
        setConfirmation("");
        announceWorkspaceInventoryChange(world.world_id);
        const {folder, name} = removalTypes[removal.folder];
        setNotice(`Deletion could not be confirmed. Reopen ${folder} and select the ${name} again if it is still listed.`);
        return;
      }
      setNotice("Deletion could not be confirmed. Retry to finish deleting this exact version.");
      setRetry(true);
    } finally {
      setPending(false);
    }
  }
  const selectedType = removalTypes[target?.item.removal?.folder ?? "statblocks"];
  const remaining = useMemo(() => (worlds ?? []).filter(w => !removed.has(w.world_id))
    .sort((a,b) => Number(b.world_id === current) - Number(a.world_id === current) || a.name.localeCompare(b.name)),
    [worlds, removed, current]);
  const reviewNames = useMemo(() => panel === "recover"
    ? new Map(worlds?.map(world => [world.world_id, world.name])) : selected, [panel, worlds, selected]);
  const available = enabled && auth.status === "authenticated" && !!auth.subject;
  const { visible, hidden, actions, toggle, settle } = useLibrarySelection(remaining, query, worldRows, selected, setSelected);
  const branches = worlds && visible.map(world => <Branch key={world.world_id} world={world}
    current={current === world.world_id} checked={selected.has(world.world_id)} toggle={toggle}
    open={open} remove={remove} />);
  return createPortal(<dialog ref={dialog} className="world-library" aria-label="World library" onCancel={event => {
    if (event.target !== event.currentTarget) return;
    event.preventDefault();
    if (!pending) panel ? finishReview() : target ? cancel() : close();
  }}>
    <header><h2>World library</h2><button type="button" aria-label="Close library" disabled={pending} onClick={panel ? finishReview : close}>×</button></header>
    {notice && <p role="status">{notice}</p>}
    {target ? <section aria-label="Confirm deletion">
      <p>{target.world.name} / {selectedType.folder}</p>
      <h3>Permanently delete “{target.item.name}”?</h3>
      <p>{selectedType.effects} This cannot be undone.</p>
      {scenePinCount > 0 && <p>Deletes {scenePinCount} private card {scenePinCount === 1 ? "cue" : "cues"}.</p>}
      <button type="button" autoFocus disabled={pending} onClick={cancel}>Cancel</button>
      <button type="button" className="world-library__delete" disabled={pending || (!!target.item.removal && !confirmation)} onClick={() => void confirm()}>{pending ? "Deleting…" : retry ? "Retry permanent deletion" : "Delete permanently"}</button>
    </section> : null}
    {panel && <WorldDeletionPanel scope={scope} current={active} selected={reviewNames}
      stageRecovery={stageRecovery} recovery={panel === "recover" ? recovery ?? [] : undefined} busy={pending} setBusy={setPending} cancel={finishReview} applied={applyReport} />}
    <div hidden={!!target || !!panel}>
      {available && recovery === undefined && <p role="status">Checking for pending deletions…</p>}
      {available && recovery === null && <p role="alert">Couldn’t check pending deletions. Check your connection and session storage.
        <button type="button" onClick={() => retryDiscovery(n => n + 1)}>Retry check</button></p>}
      {available && recovery?.some(id => selected.has(id)) && <p>Check the pending deletion before reviewing these Worlds again.</p>}
      {available && !!recovery?.length && <button type="button" onClick={() => setPanel("recover")}>
        Check pending deletions ({recovery.length})
      </button>}
      <input ref={search} type="search" aria-label="Find a World" placeholder="Find a World" value={query} onChange={event => setQuery(event.target.value)} />
      {worlds && !failed && <div className="world-library__selection">
        <LibrarySelectionActions actions={actions} disabled={pending} complete />
        {available && recovery && selected.size > 0 && !recovery.some(id => selected.has(id)) && <button type="button" onClick={() => { setNotice(""); setPanel("review"); }}>
          Review deletion
        </button>}
        {selected.size > 0 && <WorldSelectionReview selected={selected} hidden={hidden} hosted={auth.status === "authenticated"} />}
      </div>}
      {failed ? <p role="alert">Couldn’t load Worlds. <button onClick={() => setAttempt(n => n + 1)}>Retry</button></p>
        : !branches ? <p role="status">Loading Worlds…</p> : !branches.length ? <p>No Worlds found.</p>
        : <ul>{branches}</ul>}
    </div>
  </dialog>, document.body);
}
