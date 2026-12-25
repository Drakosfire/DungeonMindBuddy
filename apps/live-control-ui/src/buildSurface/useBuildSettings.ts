import { useEffect, useRef, useState } from "react";
import { useHostedAuthStatus } from "../auth/HostedAuthGate";
import type { MarkdownCanvasSessionValue } from "../markdownCanvas/markdownCanvasTypes";
import type { WorkspaceDocumentRecord } from "../api/types";

type Mode = "recap" | "worldbuilding" | "";
interface Fields { title: string; mode: Mode; campaign: string; session: string; binding: string }
type Draft = Partial<Fields>;
type Canvas = Pick<MarkdownCanvasSessionValue, "activeCommand" | "record" | "phase" | "error" | "lastCommitReceipt" | "updateDocumentMetadata">;

function savedFields(page: WorkspaceDocumentRecord): Fields {
  return { title: page.title, mode: page.recap_session ? "recap" : page.document_class === "lore" ? "worldbuilding" : "",
    campaign: page.recap_campaign_id ?? "", session: String(page.recap_session ?? ""), binding: "" };
}

export function validSession(value: string) {
  return /^[0-9]+$/.test(value) && Number(value) >= 1 && Number(value) <= 2147483647;
}

// Metadata uses the same document command lock as body saves. Only pending
// fields live here. Server responses may acknowledge a prior edit to a field.
export function useBuildSettings(canvas: Canvas) {
  const { subject, status } = useHostedAuthStatus();
  const page = canvas.record;
  const key = page?.require_processing_intent
    ? "build.settings." + JSON.stringify([status, subject, page.world_id, page.document_id]) : "";
  const [loaded, setLoaded] = useState("");
  const [draft, setDraft] = useState<Draft>({});
  const [basis, setBasis] = useState<number | null>(null);
  const [paused, setPaused] = useState(false);
  const [unreadable, setUnreadable] = useState(false);
  const [storageError, setStorageError] = useState(false);
  const [offline, setOffline] = useState(!navigator.onLine);
  const [flush, setFlush] = useState(false);
  const latest = useRef(canvas);
  latest.current = canvas;
  const activeKey = useRef(key);
  activeKey.current = key;
  const revision = page?.revision;
  const fields = page ? {...savedFields(page), ...draft} : null;
  const pending = Object.keys(draft).length > 0;
  const ready = !!key && key === loaded;
  const busy = !!canvas.activeCommand;
  const conflict = canvas.phase === "conflict";
  const changed = pending && basis !== revision;
  const failed = paused || conflict;

  useEffect(() => {
    if (!key) return;
    const online = () => setOffline(false);
    const disconnected = () => setOffline(true);
    window.addEventListener("online", online);
    window.addEventListener("offline", disconnected);
    return () => {
      window.removeEventListener("online", online);
      window.removeEventListener("offline", disconnected);
    };
  }, [key]);

  useEffect(() => {
    if (!key || key === loaded) return;
    setDraft({});
    setUnreadable(false);
    setPaused(false);
    setBasis(null);
    try {
      const raw = sessionStorage.getItem(key);
      if (raw) {
        const stored = JSON.parse(raw);
        if (!stored.draft || Object.entries(stored.draft).some(([k,v]) =>
          !["title","mode","campaign","session","binding"].includes(k) || typeof v !== "string")) throw Error();
        setDraft(stored.draft);
        // Never replay stale selections over a newer remote revision.
        setBasis(stored.revision);
        setPaused(stored.paused === true || stored.revision !== revision);
      }
    } catch { setUnreadable(true); }
    setLoaded(key);
  }, [key, loaded, revision]);

  useEffect(() => {
    if (!ready || !pending || paused) return;
    if (conflict) {
      setPaused(true);
      return;
    }
    if (!changed || busy) return;
    // Only this editor's verified body receipt can advance an unfinished
    // selection. A freshly opened snapshot is never permission to rebase it.
    const receipt = canvas.lastCommitReceipt;
    if (receipt && basis !== null && revision === basis + 1 &&
        receipt.document_id === page?.document_id && receipt.committed_record.world_id === page?.world_id &&
        receipt.committed_revision === revision && !canvas.error &&
        (canvas.phase === "ready_dirty" || canvas.phase === "ready_clean")) {
      setBasis(revision);
    } else setPaused(true);
  }, [ready, pending, paused, conflict, busy, changed, basis, revision, canvas.phase, canvas.lastCommitReceipt, canvas.error, page]);

  useEffect(() => {
    if (!ready || unreadable) return;
    try {
      if (!pending) sessionStorage.removeItem(key);
      else sessionStorage.setItem(key, JSON.stringify({revision:basis, draft, paused}));
      setStorageError(false);
    } catch { setStorageError(true); }
  }, [ready, pending, key, basis, draft, paused, unreadable]);

  const title = fields?.title.trim();
  const recap = fields?.mode === "recap";
  const invalid = !title || (recap && (!fields.campaign || !validSession(fields.session) ||
    (draft.mode !== undefined && !fields.binding)));
  useEffect(() => {
    if (!ready || !pending || changed || busy || offline || failed ||
        !["ready_clean", "ready_dirty", "save_error"].includes(canvas.phase)) return;
    const timer = window.setTimeout(async () => {
      const current = latest.current;
      const record = current.record;
      if (current.activeCommand || !record || record.revision !== basis || !record.require_processing_intent) return;
      const values = {...savedFields(record), ...draft};
      const title = values.title.trim();
      const rename = draft.title !== undefined && title;
      if (!rename && draft.mode === undefined) return;
      const patch = rename ? {title}
        : values.mode === "worldbuilding" ? {document_class: "lore" as const}
        : values.mode === "recap" && values.campaign && validSession(values.session) && values.binding
          ? {recap_campaign_id: values.campaign, recap_session: Number(values.session), recap_binding: values.binding}
          : null;
      if (!patch) return;
      const saved = savedFields(record);
      const unchanged = rename ? title === saved.title : values.mode === saved.mode &&
        (values.mode === "worldbuilding" || (values.campaign === saved.campaign && Number(values.session) === record.recap_session));
      if (!unchanged) {
        const result = await current.updateDocumentMetadata(patch);
        if (activeKey.current !== key) return;
        if (!result.ok) {
          if (result.code !== "conflict" && result.code !== "duplicate_command") setPaused(true);
          return;
        }
        setBasis(result.value.revision);
      }
      setDraft(next => {
        if (rename) {
          if (draft.title !== next.title) return next;
          const { title: _, ...rest } = next;
          return rest;
        }
        if (["mode","campaign","binding","session"].some(k => draft[k as keyof Fields] !== next[k as keyof Fields])) return next;
        return next.title === undefined ? {} : {title: next.title};
      });
    }, flush ? 0 : 650);
    return () => window.clearTimeout(timer);
  }, [ready, pending, changed, busy, offline, failed, canvas.phase, key, draft, flush, basis]);

  if (!ready || !fields || revision === undefined) return undefined;
  // Registration is a one-shot owner action. Never persist it in recovered autosave fields.
  const canRegister = recap && validSession(fields.session) &&
    !busy && !failed && !offline && !changed && !unreadable && !storageError &&
    draft.title === undefined && canvas.phase === "ready_clean";
  async function registerCampaign(id:string, binding:string) {
    if (!canRegister || (fields?.binding && fields.binding !== binding) || latest.current.record?.revision !== revision || activeKey.current !== key) return false;
    const result = await latest.current.updateDocumentMetadata({
      recap_campaign_id:id, recap_session:Number(fields!.session), recap_binding:binding,
      register_recap_campaign:true,
    });
    if (!result.ok || activeKey.current !== key) return false;
    setBasis(result.value.revision);
    setDraft(next => {
      if (next.mode !== "recap" || next.campaign !== draft.campaign || next.session !== draft.session) return next;
      return next.title === undefined ? {} : {title:next.title};
    });
    return true;
  }
  return { canRegister, registerCampaign, fields, pending, needsBinding: draft.mode === "recap" && !draft.binding, failed, storageError:storageError || unreadable, offline, invalid, setFlush,
    change: (change: Draft) => {
      if (!pending) setBasis(revision);
      setDraft(previous => ({...previous, ...change}));
    },
    discard: () => {setDraft({}); setPaused(false);},
    retry: () => {if (!conflict && !busy) {setBasis(revision); setPaused(false);}} };
}

export type BuildSettings = NonNullable<ReturnType<typeof useBuildSettings>>;
