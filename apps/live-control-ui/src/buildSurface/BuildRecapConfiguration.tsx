import { useEffect, useState } from "react";
import { listBuildCampaigns, type CampaignListing } from "../api/buildCampaigns";
import { useMarkdownCanvasSession } from "../markdownCanvas/MarkdownCanvasSession";
import type { WorkspaceDocumentRecord } from "../api/types";
import type {SessionEvidenceRef} from '../playSurface/review/sessionEvidenceApi';
import { deferredComponent } from "../ui/deferredComponent";

const SessionEvidencePicker=deferredComponent(()=>import('../playSurface/review/SessionEvidencePicker').then(m=>({default:m.SessionEvidencePicker})), "session evidence");
export function BuildRecapConfiguration({documentId,worldId,campaignId,session,evidence,onCampaign,onSession,onEvidence,disabled}:{
  documentId:string;worldId:string|null;campaignId:string;session:string;evidence:SessionEvidenceRef[];
  onCampaign:(value:string)=>void;onSession:(value:string)=>void;onEvidence:(refs:SessionEvidenceRef[])=>void;disabled:boolean;
}){
  return <fieldset className="build-recap-settings" disabled={disabled}><legend>External recap</legend>
    <p>Group this extraction by an external source. This does not register a campaign or change the page’s recap settings.</p>
    <label>External group<input aria-label="External group" value={campaignId} onChange={e=>onCampaign(e.target.value)}/></label>
    <label>Source session<input aria-label="Recap source session" type="number" min="1" max="2147483647" step="1" value={session} onChange={e=>onSession(e.target.value)}/></label>
    {worldId?<SessionEvidencePicker
      worldId={worldId} targetKey={`build:${documentId}`} onChange={onEvidence} disabled={disabled}/>
      :<p>Select a verified World to extract this recap.</p>}
    {evidence.length>0&&<p>{evidence.length} session evidence attachment(s) will stay separate from the external recap.</p>}
  </fieldset>;
}

export function validSession(value: string) {
  return /^[0-9]+$/.test(value) && Number(value) >= 1 && Number(value) <= 2147483647;
}

export function suggestedSession(title: string) {
  const match = /^session\s+([0-9]+)(?=\s*[-–—:]|$)/i.exec(title.trim());
  return match && validSession(match[1]) && !/\bsession\s+\d/i.test(title.trim().slice(match[0].length))
    ? String(Number(match[1])) : null;
}

function campaignLabels(ids: string[]) {
  const labels = ids.map(id => id.replace(/[._-]+/g, " ").trim().replace(/^\w/, c => c.toUpperCase()));
  const counts = new Map<string, number>();
  for (const label of labels) {
    const key = label.toLowerCase();
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  return ids.map((id, index) => {
    const label = labels[index];
    return { id, label: counts.get(label.toLowerCase()) === 1 ? label : label + " (" + id + ")" };
  });
}

// Key this form by World, page and persisted settings. A late response can
// never apply its draft or catalog to a different selection.
export function RegisteredRecap({ page, worldId, disabled, onSaving, onSelection }: {
  page: WorkspaceDocumentRecord;
  worldId: string;
  disabled: boolean;
  onSaving: (saving: boolean) => void;
  onSelection: (selection: { campaignId: string; session: number } | null) => void;
}) {
  const canvas = useMarkdownCanvasSession();
  const [listing, setListing] = useState<CampaignListing | "denied" | "unavailable" | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [choice, setChoice] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [newId, setNewId] = useState(page.campaign_id !== worldId ? page.campaign_id ?? "" : "");
  const [session, setSession] = useState(String(page.recap_session ?? ""));
  const [error, setError] = useState(false);

  useEffect(() => {
    let ignore = false;
    listBuildCampaigns(page.document_id, worldId).then(
      result => { if (!ignore) setListing(result); },
      () => { if (!ignore) setListing("unavailable"); },
    );
    return () => { ignore = true; };
  }, [attempt, page.document_id, worldId]);

  const pinned = page.campaign_id !== worldId ? page.campaign_id : null;
  const prior = page.recap_campaign_id || pinned;
  const retry = <button type="button" disabled={disabled} onClick={() => {
    setChoice("");
    setCreating(false);
    setListing(null);
    setError(false);
    setAttempt(value => value + 1);
  }}>Refresh campaigns</button>;
  const catalog = typeof listing === "object" ? listing : null;
  const ids = catalog?.campaign_ids ?? [];
  const missing = prior && !ids.includes(prior);
  const selected = choice ?? (missing ? "" : prior || (ids.length === 1 ? ids[0] : ""));
  const campaign = creating ? newId : selected;
  const valid = creating
    ? catalog?.can_create && /^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/.test(campaign) && !ids.includes(campaign)
    : ids.includes(campaign);
  // R1 compares the visible draft with earlier work. This cannot launch a reader.
  const selectedId = valid && !creating ? campaign : "";
  const sessionNumber = validSession(session) ? Number(session) : 0;
  useEffect(() => {
    if (listing) onSelection({ campaignId: selectedId, session: sessionNumber });
    return () => onSelection(null);
  }, [listing, onSelection, selectedId, sessionNumber]);

  if (!listing) return <p role="status">Loading campaigns…</p>;
  if (typeof listing === "string") return <div>
    <p role="alert">{listing === "denied" ? "You don’t have permission to list campaigns in this World."
      : "Campaigns are unavailable. Check the selected World and try again."}</p>
    {prior && <p>Current campaign reference: <code>{prior}</code></p>}
    {retry}
  </div>;

  const pairChanged = campaign !== page.recap_campaign_id || Number(session) !== page.recap_session;
  const changed = creating || pairChanged;
  const canApply = valid && (!pinned || pinned === campaign) && validSession(session) && changed && !disabled;
  const suggestion = suggestedSession(page.title);
  const binding = listing.binding;

  async function apply() {
    if (!canApply) return;
    onSaving(true);
    setError(false);
    try {
      const result = await canvas.updateDocumentMetadata({
        recap_campaign_id: campaign, recap_session: Number(session), recap_binding: binding,
        ...(creating ? { register_recap_campaign: true } : {}),
      });
      if (!result.ok) setError(true);
      else if (creating && !pairChanged) {
        // The page key stays the same. Require a fresh catalog before
        // showing a successful membership repair.
        setChoice(null);
        setCreating(false);
        setListing(null);
        setAttempt(value => value + 1);
      }
    } catch {
      setError(true);
    } finally {
      onSaving(false);
    }
  }

  return <fieldset className="build-recap-settings" disabled={disabled}>
    <legend>Recap details</legend>
    {missing && <p role="alert">Campaign <code>{prior}</code> is unavailable in this World.
      {pinned ? " Check this page’s campaign with the World owner." : " Choose a replacement to change the saved reference."}</p>}
    {!creating && (ids.length ? <label>Campaign
      <select value={selected} onChange={event => setChoice(event.target.value)}>
        <option value="">Choose a campaign</option>
        {campaignLabels(ids).map(({ id, label }) =>
          <option key={id} value={id} disabled={!!pinned && id !== pinned}>{label}</option>)}
      </select>
    </label> : <p>No campaigns are registered in this World.</p>)}
    {listing.can_create && (!pinned || !ids.includes(pinned)) && <>
      <button type="button" aria-pressed={creating} onClick={() => setCreating(!creating)}>
        {creating ? "Cancel creation" : "New campaign"}
      </button>
      {creating && <label>New campaign identifier
        <input value={newId} readOnly={!!pinned} maxLength={128}
          onChange={event => setNewId(event.target.value)} />
        Start with a letter or digit. Use letters, digits, dots, underscores or hyphens.
      </label>}
    </>}
    <label>Session number
      <input type="text" inputMode="numeric" value={session} onChange={event => setSession(event.target.value)} />
    </label>
    {session && !validSession(session) && <p role="alert">Enter a whole number from 1 to 2147483647.</p>}
    {!session && suggestion && <button type="button" onClick={() => setSession(suggestion)}>
      Use session {suggestion} from title
    </button>}
    <button type="button" disabled={!canApply} onClick={() => void apply()}>
      {creating ? "Create campaign and apply details" : "Apply recap details"}
    </button>
    {!changed && valid && <p role="status">Session {session} is set for this page.</p>}
    {error && <div role="alert">Couldn’t apply details. Refresh campaigns or reload the page before trying again. {retry}</div>}
  </fieldset>;
}
