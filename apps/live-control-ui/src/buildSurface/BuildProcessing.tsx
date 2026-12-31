import {SurfaceContextPopover} from "../surfaceInteraction/contextHost";
import {ReceiptMenu} from "./BuildProcessingReceipt";
import type {ReceiptResult} from "./BuildProcessingReceipt";
import type {WorkspaceDocumentRecord} from "../api/types";
import {useEffect, useRef, useState} from "react";
import {authenticatedApiFetch} from "../api/liveApi";
import {listBuildCampaigns, type CampaignListing} from "../api/buildCampaigns";
import {useMarkdownCanvasSession} from "../markdownCanvas/MarkdownCanvasSession";
import {campaignLabels, suggestedSession} from "./BuildRecapConfiguration";
import {buildSaveStateFor} from "./useBuildAutosave";

export function BuildProcessing({worldId, documentId, documents, result, loadPageInventory, inlineSettingsVisible = false}: {
  worldId:string; documentId:string; documents?: WorkspaceDocumentRecord[] | null; result?:ReceiptResult;
  inlineSettingsVisible?: boolean;
  loadPageInventory?: () => void;
}) {
  const canvas = useMarkdownCanvasSession();
  const {record: page, settings, snapshot} = canvas;
  const [catalog, setCatalog] = useState<CampaignListing | "unavailable" | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  const [intent, setIntent] = useState<{selection: string; binding?: string} | null>(null);
  const [newCampaign,setNewCampaign] = useState("");
  const [registering,setRegistering] = useState(false);
  const [registrationError,setRegistrationError] = useState(false);
  const [editing,setEditing] = useState(false);
  const [reserved,setReserved] = useState<number>();
  const submitted = useRef(false);
  const {fields} = settings ?? {};
  const recap = fields?.mode === "recap";
  const listing = typeof catalog === "object" ? catalog : null;
  const campaigns = listing?.campaign_ids ?? [];
  const canProcess = !!fields?.mode && !settings?.invalid && catalog !== "unavailable" &&
    (!recap || !listing || (campaigns.includes(fields.campaign) && (!fields.binding || fields.binding === listing.binding)));
  const selection = JSON.stringify([fields?.title.trim(), fields?.mode, fields?.campaign, Number(fields?.session), canvas.documentKey]);
  const recapSettingsVisible = recap && (editing || inlineSettingsVisible);
  const needsCatalog = recapSettingsVisible || settings?.needsBinding || !!intent;

  useEffect(() => {
    if (recapSettingsVisible) loadPageInventory?.();
  }, [recapSettingsVisible, loadPageInventory]);

  const current = result?.data?.current;
  const mismatch = result?.data && (result.data.revision !== snapshot?.loaded_revision ||
    (result.data.content_sha256 ?? "") !== (snapshot?.content_sha256 ?? ""));
  const changes = canvas.dirty || settings?.pending;
  const unresolved = current && (current.refresh_pending ||
    ["queued","processing","interrupted","reconciling","unknown"].includes(current.state));
  useEffect(() => {
    if (reserved !== undefined && current && !mismatch && !sending && reserved === snapshot?.loaded_revision) {
      setReserved(undefined);
      setMessage("");
    }
  }, [current, mismatch, sending, reserved, snapshot?.loaded_revision]);
  const blocked = !!result && (result.denied || result.stale || mismatch || unresolved ||
    reserved === snapshot?.loaded_revision || (current && !changes));

  useEffect(() => {
    if (needsCatalog) setAttempt(previous => previous || 1);
  }, [needsCatalog]);

  useEffect(() => {
    if (!attempt) return;
    const request = new AbortController();
    setCatalog(null);
    listBuildCampaigns(documentId, worldId, request.signal).then(
      value => {if (!request.signal.aborted) setCatalog(value === "denied" ? "unavailable" : value);},
      () => {if (!request.signal.aborted) setCatalog("unavailable");},
    );
    return () => request.abort();
  }, [documentId, worldId, attempt]);

  useEffect(() => {
    const editor = canvas.editor;
    if (!intent || !editor || editor.isDestroyed) return;
    const cancel = () => {
      setIntent(null);
      settings?.setFlush(false);
      setMessage("The page changed. Review your edits before processing.");
    };
    editor.on("update", cancel);
    return () => {editor.off("update", cancel);};
  }, [intent, canvas.editor, settings?.setFlush]);

  // Session edits can precede the catalog. Complete only the exact saved
  // campaign, and never replace a previous binding or infer a different ID.
  useEffect(() => {
    if (settings?.needsBinding && !settings.failed && listing && fields?.campaign &&
        fields.campaign === page?.recap_campaign_id && listing.campaign_ids.includes(fields.campaign)) {
      settings.change({binding:listing.binding});
    }
  }, [settings, fields, listing, page]);

  // A one-shot intent lives only in this mounted World/page. Never resume it
  // after a disconnect, failed save, different selection or page replacement.
  useEffect(() => {
    if (!intent || submitted.current) return;
    const stop = () => {setIntent(null); settings?.setFlush(false);};
    if (blocked || !settings || settings.offline || settings.failed || settings.storageError || !canProcess ||
        !page || !snapshot || page.world_id !== worldId || page.document_id !== documentId ||
        !page.require_processing_intent || selection !== intent.selection ||
        (listing && intent.binding && listing.binding !== intent.binding) || canvas.error || canvas.phase === "conflict") {
      stop();
      setMessage("Processing didn’t start. Check your changes and try again.");
      return;
    }
    if (!listing) return;
    if (settings.pending) settings.setFlush(true);
    if (canvas.activeCommand || settings.pending) return;
    if (canvas.dirty) {
      if (canvas.saveDisabled && canvas.statusLabel === "Saving local copy…") return;
      if (!canvas.saveDisabled) {void canvas.saveMarkdown(); return;}
    }
    // A flush can advance the basis. Await the GET for that exact revision.
    if (result && !result.data) return;
    if (result?.data && result.data.blockers.length) {
      stop();
      setMessage("Processing didn’t start. Check page details and access.");
      return;
    }
    stop();
    if (buildSaveStateFor(canvas) !== "saved" || !canvas.getAdmittedDocument("committed_clean") ||
        !snapshot.committed_markdown?.trim() || snapshot.content_sha256 !== snapshot.committed_content_sha256 ||
        snapshot.markdown !== snapshot.committed_markdown || snapshot.record.world_id !== worldId ||
        (recap ? page.recap_session !== Number(fields?.session) || page.recap_campaign_id !== fields?.campaign
          : page.document_class !== "lore" || page.recap_session != null)) {
      setMessage("Processing didn’t start. Check that the page is saved.");
      return;
    }
    submitted.current = true;
    setReserved(snapshot.loaded_revision);
    setSending(true);
    void (async () => {
      try {
        const {response} = await authenticatedApiFetch("/api/live/graph-preview/document-processing", {
          method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({
            managed_world_id:worldId, document_id:documentId, request_id:crypto.randomUUID(),
            expected_revision:snapshot.loaded_revision, expected_content_sha256:snapshot.content_sha256,
            binding:listing.binding, kind:recap ? "recap" : "worldbuilding",
            campaign_id:recap ? page.recap_campaign_id : page.campaign_id,
            ...(recap ? {session:page.recap_session} : {}),
          }),
        });
        if (response.status === 409) {
          setMessage("The page or campaign changed. Reopen the page before processing.");
          return;
        }
        if (!response.ok) throw Error();
        const receipt = await response.json();
        if (!receipt?.operation_id || receipt.page_revision !== snapshot.loaded_revision ||
          receipt.content_sha256 !== snapshot.content_sha256 || receipt.binding !== listing.binding) throw Error();
        setMessage("Processing request received.");
      } catch {
        setMessage("Couldn’t confirm the request. Check processing status before trying again.");
      } finally {
        window.dispatchEvent(new CustomEvent("dmb:build-processing-changed",{detail:{worldId,documentId,revision:snapshot.loaded_revision}}));
        submitted.current = false;
        setSending(false);
      }
    })();
  }, [blocked, canProcess, result, canvas, documentId, fields, intent, listing, page, recap, selection, settings, snapshot, worldId]);

  if (!page || !settings || !fields) return null;
  const suggestion = suggestedSession(fields.title);
  const pinned = page.campaign_id !== worldId ? page.campaign_id : null;
  const reselect = !!listing && !!fields.campaign && (!campaigns.includes(fields.campaign) ||
    (!!fields.binding && fields.binding !== listing.binding) ||
    (settings.needsBinding && fields.campaign !== page.recap_campaign_id));
  const change = (campaign:string, session:string, selected = false) => settings.change({
    mode:"recap", campaign, session, binding:selected ? listing?.binding ?? "" : fields.binding ||
      (campaign === page.recap_campaign_id && campaigns.includes(campaign) ? listing?.binding ?? "" : ""),
  });
  const modes = <div role="group" className="build-source-mode-toggle" aria-label="Document type">
      <button type="button" className="build-source-mode-toggle__button" aria-pressed={fields.mode === "worldbuilding"}
        onClick={() => settings.change({mode:"worldbuilding", campaign:"", session:"", binding:""})}>Worldbuilding</button>
      <button type="button" className="build-source-mode-toggle__button" aria-pressed={recap}
        onClick={() => {
          if (!recap) change(fields.campaign || (pinned && campaigns.includes(pinned) ? pinned : ""),fields.session);
          if (result) setEditing(true);
        }}>Recap</button>
    </div>;
  const sameSession = documents?.filter(item => item.world_id === worldId && item.status === "active" &&
    item.document_id !== documentId && item.recap_campaign_id === fields.campaign &&
    item.recap_session === Number(fields.session));
  const identifier = pinned || fields.campaign || newCampaign.trim();
  const firstCampaign = listing?.can_create && !campaigns.length;
  const staleRegistration = !!fields.binding && fields.binding !== listing?.binding;
  const setup = <>
    {recapSettingsVisible && !catalog && <p role="status">Loading campaigns…</p>}
    {recap && <fieldset disabled={registering} className="build-recap-settings"><legend>Recap details</legend>
      {!firstCampaign && <label>Campaign<select aria-label="Campaign" disabled={!listing} value={reselect ? "" : fields.campaign} onChange={e => change(e.target.value,fields.session,true)}>
        <option value="">Choose a campaign</option>
        {campaignLabels(campaigns).map(({id,label}) => <option key={id} value={id} disabled={!!pinned && id !== pinned}>{label}</option>)}
      </select></label>}
      {firstCampaign && <label>New campaign identifier
        <input value={pinned || fields.campaign || newCampaign} readOnly={!!pinned || !!fields.campaign} maxLength={128}
          onChange={event=>setNewCampaign(event.target.value)} />
        Start with a letter or digit. Use letters, digits, dots, underscores or hyphens.
      </label>}
      <label>Session number<input inputMode="numeric" value={fields.session} onChange={e => change(fields.campaign,e.target.value)} /></label>
      {suggestion && !fields.session && <button type="button" onClick={() => change(fields.campaign,suggestion)}>Use session {suggestion} from title</button>}
      {!!sameSession?.length && <p role="status">Other pages for this session · {sameSession.map(item=>item.title).join(", ")}</p>}
      {firstCampaign && listing ? <>
        {staleRegistration && <p role="alert">The World binding changed. Discard the unsaved settings and choose again.</p>}
        <button type="button" disabled={staleRegistration || !settings.canRegister || !/^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/.test(identifier)}
          onClick={async () => {
            setRegistering(true);
            setRegistrationError(false);
            try {
              if (!await settings.registerCampaign(identifier,listing.binding)) setRegistrationError(true);
            } catch { setRegistrationError(true); }
            finally {
              setRegistering(false);
              setAttempt(previous=>previous+1);
            }
          }}>Create campaign and apply details</button>
      </> : listing && !campaigns.length ? <p>No campaigns here. Ask the World owner to register one. You can keep writing.</p> : reselect ? <p role="alert">Choose a verified campaign again. The previous selection could not be confirmed.</p>
        : (!canProcess && listing) && <p>Choose a registered campaign and enter a positive whole session number.</p>}
      {registrationError && <p role="alert">Couldn’t confirm campaign creation. Check the campaign list and saved page before retrying.</p>}
    </fieldset>}
    {catalog === "unavailable" && <button type="button" onClick={() => setAttempt(n => n+1)}>Refresh campaigns</button>}
    {(settings.failed || settings.invalid || settings.storageError || (firstCampaign && staleRegistration)) && <div role="alert">
      {settings.storageError ? "Browser recovery is unavailable." : settings.failed ? "Settings couldn’t be confirmed. Review your entries before retrying." : "Complete the page details. Prose can still save."}
      {settings.failed && <p>Loaded settings · {page.title} · {page.recap_campaign_id
        ? page.recap_campaign_id + " / Session " + page.recap_session : page.document_class ?? "No type"}</p>}
      {settings.failed && <button type="button" disabled={!!canvas.activeCommand || canvas.phase === "conflict"}
        onClick={settings.retry}>Apply my settings to this version</button>}
      {settings.pending && <button type="button" onClick={settings.discard}>Discard unsaved settings</button>}
    </div>}
  </>;
  const prior = !!current || !!result?.data?.history.length;
  const command = intent ? (listing ? "Confirming save…" : "Checking target…")
    : sending ? "Requesting…" : prior ? "Process changes" : recap ? "Process recap" : "Process worldbuilding";
  const processLabel = intent ? (listing ? "Saving…" : "Checking…") : sending ? "Starting…" : "Process";
  const process = fields.mode && <button type="button" className="surface-context-action build-process-action"
      title={result ? command : undefined} aria-label={result ? command : undefined}
      disabled={!!blocked || !canProcess || settings.offline || settings.failed || settings.storageError || !!intent || sending || !!canvas.error || canvas.phase === "conflict"}
      onClick={() => {setMessage(""); setIntent({selection, binding: listing?.binding});}}>
      {result ? processLabel : command}
    </button>;
  if (!result || !snapshot) return <section className="build-ingest-toolbar" aria-label="Build source processing">
    {modes}{setup}{process}{message && <p role="status">{message}</p>}
  </section>;

  const visibleCampaigns = !catalog && page.recap_campaign_id === fields.campaign && fields.campaign
    ? [fields.campaign] : campaigns;
  const selected = campaignLabels(visibleCampaigns).find(c=>c.id===fields.campaign);
  const attention = settings.failed || settings.storageError || reselect || catalog==="unavailable";
  const target = attention ? "Check settings" : !fields.mode ? "Choose type" : !recap ? "Worldbuilding"
    : selected ? selected.label+" · "+(fields.session ? "S"+fields.session : "Session?") : "Choose campaign";
  const showReceipt = blocked || !result.data || (!changes && !!result.data.blockers.length && canProcess);
  const uncertain = reserved === snapshot.loaded_revision && !current;
  const recent = current && !changes;
  return <div className="build-process-strip" aria-label="Page processing">
    {modes}
    <SurfaceContextPopover open={editing} onOpenChange={setEditing} title="Document type and target"
      className={"build-target-menu"+(!recap && !attention ? " build-type-only" : "")}
      trigger={<button type="button" title={target} className="surface-context-action" aria-haspopup="dialog"
        aria-expanded={editing} onClick={()=>setEditing(!editing)}><span>{target}</span> ▾</button>}>
      <div className="build-inline-types">{modes}</div>
      {setup}
      <button type="button" onClick={()=>setEditing(false)}>Done</button>
    </SurfaceContextPopover>
    {prior && !showReceipt && <ReceiptMenu result={result} worldId={worldId} revision={snapshot.loaded_revision}
      digest={snapshot.content_sha256} dirty={!!changes} label="Earlier result"/>}
    {(process || showReceipt) && <div className="build-process-slot">
      {intent || sending || !showReceipt ? process :
        <ReceiptMenu result={result} worldId={worldId} readingDocumentId={documentId} revision={snapshot.loaded_revision}
          digest={snapshot.content_sha256} dirty={!!changes}
          label={uncertain ? "Check request" : mismatch ? "Page changed" : undefined}
          compactTrigger={!uncertain && !!mismatch}>
          {uncertain && <p>Buddy is checking this request. If it stays unconfirmed, reopen the page before trying again.</p>}
        </ReceiptMenu>}
    </div>}
    {message && !recent && <span role="status" className="build-command-notice">{message}</span>}
  </div>;
}
