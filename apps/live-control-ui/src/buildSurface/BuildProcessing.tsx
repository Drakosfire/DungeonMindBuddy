import {useEffect, useRef, useState} from "react";
import {authenticatedApiFetch} from "../api/liveApi";
import {listBuildCampaigns, type CampaignListing} from "../api/buildCampaigns";
import {useMarkdownCanvasSession} from "../markdownCanvas/MarkdownCanvasSession";
import {campaignLabels, suggestedSession} from "./BuildRecapConfiguration";
import {buildSaveStateFor} from "./useBuildAutosave";

export function BuildProcessing({worldId, documentId}: {worldId:string; documentId:string}) {
  const canvas = useMarkdownCanvasSession();
  const {record: page, settings, snapshot} = canvas;
  const [catalog, setCatalog] = useState<CampaignListing | "unavailable" | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  const [intent, setIntent] = useState<string | null>(null);
  const submitted = useRef(false);
  const {fields} = settings ?? {};
  const recap = fields?.mode === "recap";
  const listing = typeof catalog === "object" ? catalog : null;
  const campaigns = listing?.campaign_ids ?? [];
  const valid = !!fields?.mode && !settings?.invalid && !!listing && (!recap ||
    (campaigns.includes(fields.campaign) && (!fields.binding || fields.binding === listing.binding)));
  const selection = JSON.stringify([fields?.title.trim(), fields?.mode, fields?.campaign, Number(fields?.session), listing?.binding, canvas.documentKey]);

  useEffect(() => {
    let current = true;
    setCatalog(null);
    listBuildCampaigns(documentId,worldId).then(
      value => {if (current) setCatalog(value === "denied" ? "unavailable" : value);},
      () => {if (current) setCatalog("unavailable");},
    );
    return () => {current = false;};
  }, [documentId,worldId,attempt]);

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
    if (!settings || settings.offline || settings.failed || settings.storageError || !valid ||
        !page || !snapshot || !listing || page.world_id !== worldId || page.document_id !== documentId ||
        !page.require_processing_intent || selection !== intent || canvas.error || canvas.phase === "conflict") {
      stop();
      setMessage("Processing didn’t start. Check your changes and try again.");
      return;
    }
    if (canvas.activeCommand || settings.pending) return;
    if (canvas.dirty) {
      if (canvas.saveDisabled && canvas.statusLabel === "Saving local copy…") return;
      if (!canvas.saveDisabled) {void canvas.saveMarkdown(); return;}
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
        window.dispatchEvent(new CustomEvent("dmb:build-processing-changed",{detail:{worldId,documentId}}));
        submitted.current = false;
        setSending(false);
      }
    })();
  }, [canvas, documentId, fields, intent, listing, page, recap, selection, settings, snapshot, valid, worldId]);

  if (!page || !settings || !fields) return null;
  const suggestion = suggestedSession(fields.title);
  const pinned = page.campaign_id !== worldId ? page.campaign_id : null;
  const reselect = !!listing && !!fields.campaign && (!campaigns.includes(fields.campaign) ||
    (!!fields.binding && fields.binding !== listing.binding) ||
    (settings.needsBinding && fields.campaign !== page.recap_campaign_id));
  const change = (campaign:string, session:string, selected = false) => settings.change({
    mode:"recap", campaign, session, binding:selected ? listing?.binding ?? "" : fields.binding ||
      (campaign === page.recap_campaign_id ? listing?.binding ?? "" : ""),
  });
  return <section className="build-ingest-toolbar" aria-label="Build source processing">
    <div role="group" className="build-source-mode-toggle" aria-label="Document type">
      <button type="button" className="build-source-mode-toggle__button" aria-pressed={fields.mode === "worldbuilding"}
        onClick={() => settings.change({mode:"worldbuilding", campaign:"", session:"", binding:""})}>Worldbuilding</button>
      <button type="button" className="build-source-mode-toggle__button" aria-pressed={recap}
        onClick={() => change(fields.campaign || pinned || "",fields.session)}>Recap</button>
    </div>
    {recap && <fieldset className="build-recap-settings"><legend>Recap details</legend>
      <label>Campaign<select aria-label="Campaign" value={reselect ? "" : fields.campaign} onChange={e => change(e.target.value,fields.session,true)}>
        <option value="">Choose a campaign</option>
        {campaignLabels(campaigns).map(({id,label}) => <option key={id} value={id} disabled={!!pinned && id !== pinned}>{label}</option>)}
      </select></label>
      <label>Session number<input inputMode="numeric" value={fields.session} onChange={e => change(fields.campaign,e.target.value)} /></label>
      {suggestion && !fields.session && <button type="button" onClick={() => change(fields.campaign,suggestion)}>Use session {suggestion} from title</button>}
      {reselect ? <p role="alert">Choose a verified campaign again. The previous selection could not be confirmed.</p>
        : (!valid && listing) && <p>Choose a registered campaign and enter a positive whole session number.</p>}
    </fieldset>}
    {catalog === "unavailable" && <button type="button" onClick={() => setAttempt(n => n+1)}>Refresh campaigns</button>}
    {(settings.failed || settings.invalid || settings.storageError) && <div role="alert">
      {settings.storageError ? "Browser recovery is unavailable." : settings.failed ? "Settings couldn’t be confirmed. Review your entries before retrying." : "Complete the page details. Prose can still save."}
      {settings.failed && <p>Loaded settings · {page.title} · {page.recap_campaign_id
        ? page.recap_campaign_id + " / Session " + page.recap_session : page.document_class ?? "No type"}</p>}
      {settings.failed && <button type="button" disabled={!!canvas.activeCommand || canvas.phase === "conflict"}
        onClick={settings.retry}>Apply my settings to this version</button>}
      {settings.pending && <button type="button" onClick={settings.discard}>Discard unsaved settings</button>}
    </div>}
    {fields.mode && <button type="button" className="surface-context-action"
      disabled={!valid || settings.offline || settings.failed || settings.storageError || !!intent || sending || !!canvas.error || canvas.phase === "conflict"}
      onClick={() => {setMessage(""); settings.setFlush(true); setIntent(selection);}}>
      {intent ? "Confirming save…" : sending ? "Requesting…" : recap ? "Process recap" : "Process worldbuilding"}
    </button>}
    {message && <p role="status">{message}</p>}
  </section>;
}
