import { HistoryDiscovery } from "./HistoryDiscovery";
import { useEffect, useId, useLayoutEffect, useRef, useState, type FormEvent } from "react";

import {
  listRecapReferences, reviewHistoryScope,
  type CampaignRange, type CatalogRecap, type HistoryScope, type RecapReference, type ScopeReview,
} from "./historyScopeApi";

type DraftRange = { id: string; campaign_id: string; first: string; last: string };
const MAX_SESSION = 2147483647;

function rangeLabel(first: number, last: number) {
  return first === last ? `Session ${first}` : `Sessions ${first}–${last}`;
}

function defaultDraft(catalog: RecapReference[], campaign: string): DraftRange {
  const latest = catalog.filter(item => item.campaign_id === campaign).at(-1)?.session ?? 1;
  return { id: crypto.randomUUID(), campaign_id: campaign, first: "1", last: String(latest) };
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Try again.";
}

export function HistoryScopePanel({ worldId, active }: { worldId: string; active: boolean }) {
  const campaignList = useId();
  const [catalog, setCatalog] = useState<CatalogRecap[]>();
  const [ranges, setRanges] = useState<DraftRange[]>([]);
  const [cutoffRevision, setCutoffRevision] = useState("");
  const [through, setThrough] = useState("");
  const [review, setReview] = useState<{ scope: HistoryScope; result: ScopeReview }>();
  const [catalogError, setCatalogError] = useState("");
  const [reviewError, setReviewError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [busy, setBusy] = useState(false);
  const currentReview = useRef<AbortController | null>(null);

  useLayoutEffect(() => {
    setCatalog(undefined);
    setReview(undefined);
    setReviewError("");
    setBusy(false);
    return () => {
      currentReview.current?.abort();
      currentReview.current = null;
    };
  }, [worldId, active]);

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    setCatalogError("");
    listRecapReferences(worldId, controller.signal).then(result => {
      if (controller.signal.aborted) return;
      setCatalog(result);
      setRanges(prior => !prior.length ? [defaultDraft(result, result[0]?.campaign_id ?? "")] : prior);
    }).catch(error => {
      if (controller.signal.aborted) return;
      currentReview.current?.abort();
      currentReview.current = null;
      setBusy(false);
      setCatalog(undefined);
      setReview(undefined);
      setCatalogError(errorMessage(error));
    });
    return () => controller.abort();
  }, [worldId, active, refresh]);

  const groups = new Map<string, CatalogRecap[]>();
  for (const recap of catalog ?? []) {
    const campaign = groups.get(recap.campaign_id);
    if (campaign) campaign.push(recap);
    else groups.set(recap.campaign_id, [recap]);
  }
  const available = [...groups.keys()];
  const next = available.find(id => !ranges.some(range => range.campaign_id === id));
  const final = ranges.at(-1);
  const cutoffChoices = catalog?.filter(item => item.campaign_id === final?.campaign_id && item.session === Number(final?.last)) ?? [];
  const duplicateCutoffTitles = cutoffChoices.filter(item => cutoffChoices.some(other =>
    other.document_id !== item.document_id && other.title === item.title)).map(item => item.title);
  const selectedCutoff = cutoffChoices.find(item => item.work_revision_id === cutoffRevision);

  function editRanges(nextRanges: DraftRange[]) {
    setRanges(nextRanges);
    setReview(undefined);
    setReviewError("");
  }

  function move(index: number, step: number) {
    const reordered = [...ranges];
    [reordered[index], reordered[index + step]] = [reordered[index + step], reordered[index]];
    editRanges(reordered);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (currentReview.current) return;
    if (cutoffRevision && !selectedCutoff) {
      setReviewError("Refresh the recap list and select the final passage again.");
      return;
    }
    const campaigns: CampaignRange[] = ranges.map(range => ({
      campaign_id: range.campaign_id, first_session: Number(range.first), last_session: Number(range.last),
    }));
    if (new Set(campaigns.map(range => range.campaign_id)).size !== campaigns.length) {
      setReviewError("Choose one range per campaign.");
      return;
    }
    if (campaigns.some(range => range.last_session < range.first_session)) {
      setReviewError("Check the first and last session in each campaign.");
      return;
    }
    const scope: HistoryScope = {
      campaigns,
      cutoff: selectedCutoff ? { document_id: selectedCutoff.document_id,
        work_revision_id: selectedCutoff.work_revision_id, through } : null,
    };
    const controller = new AbortController();
    currentReview.current = controller;
    setBusy(true);
    setReviewError("");
    setReview(undefined);
    try {
      const result = await reviewHistoryScope(worldId, scope, controller.signal);
      if (!controller.signal.aborted) setReview({scope, result});
    } catch (error) {
      if (!controller.signal.aborted) setReviewError(errorMessage(error));
    } finally {
      if (currentReview.current === controller) {
        currentReview.current = null;
        setBusy(false);
      }
    }
  }

  const advanced = catalog && ranges.length > 0 ? <>
    <form onSubmit={submit}>
      <fieldset disabled={busy}>
        <legend>Campaigns in play order</legend>
        <datalist id={campaignList}>{available.map(id => <option key={id} value={id} />)}</datalist>
        {ranges.map((range, index) => <fieldset key={range.id} className="loose-ends-history-range">
          <legend className="sr-only">{range.campaign_id || "Campaign range"}</legend>
          <label>Campaign ID<input value={range.campaign_id} list={campaignList} required
            pattern={/^[A-Za-z0-9][A-Za-z0-9._\-]*$/.source}
            onChange={event => editRanges(ranges.map(item =>
              item === range ? {...item, campaign_id: event.target.value} : item))} /></label>
          <div className="loose-ends-filters">
            <label>First session<input type="number" required min={1} max={MAX_SESSION} value={range.first}
              onChange={event => editRanges(ranges.map(item => item === range ? {...item, first: event.target.value} : item))} /></label>
            <label>Last session<input type="number" required min={1} max={MAX_SESSION} value={range.last}
              onChange={event => editRanges(ranges.map(item => item === range ? {...item, last: event.target.value} : item))} /></label>
          </div>
          {ranges.length > 1 && <div className="loose-ends-actions">
            <button type="button" aria-label={`Move ${range.campaign_id} earlier`} disabled={index === 0} onClick={() => move(index, -1)}>↑ Earlier</button>
            <button type="button" aria-label={`Move ${range.campaign_id} later`} disabled={index === ranges.length - 1} onClick={() => move(index, 1)}>↓ Later</button>
            <button type="button" aria-label={`Remove ${range.campaign_id}`} onClick={() =>
              editRanges(ranges.filter(item => item !== range))}>× Remove</button>
          </div>}
        </fieldset>)}
        <div className="loose-ends-actions">
          {next && <button type="button" onClick={() => editRanges([...ranges, defaultDraft(catalog, next)])}>＋ Add {next}</button>}
          <button type="button" onClick={() => editRanges([...ranges, defaultDraft(catalog, "")])}>＋ Add campaign by ID</button>
        </div>
        <label>End at<select value={cutoffRevision} onChange={event => {
          setCutoffRevision(event.target.value); setThrough(""); setReview(undefined); setReviewError("");
        }}>
          <option value="">End of the final session</option>
          {cutoffRevision && !selectedCutoff && <option value={cutoffRevision}>Selected passage is outside the final session or revision</option>}
          {cutoffChoices.map(item => <option key={item.document_id} value={item.work_revision_id}>
            {item.title}{duplicateCutoffTitles.includes(item.title) && ` · ${item.document_id.slice(0, 8)}`}
          </option>)}
        </select></label>
        {selectedCutoff && <label>Last exact passage to include<textarea value={through} required rows={2}
          onChange={event => {setThrough(event.target.value); setReview(undefined); setReviewError("");}} /></label>}
        <button type="submit">Review selected recaps</button>
      </fieldset>
    </form>
    {busy && <p role="status">Checking the saved revisions…</p>}
    {reviewError && <p role="alert">{reviewError}</p>}
    {review && <section aria-label="Included recap evidence">
      <h4>Included recap evidence</h4>
      {review.result.excluded_final_recaps > 0 && <p>{review.result.excluded_final_recaps} other {review.result.excluded_final_recaps === 1 ? "recap" : "recaps"}
        {" "}of the final session held out because their order relative to the passage is unknown.</p>}
      {review.result.campaigns.map(({campaign, gaps, unsequenced_sessions, recaps}) => <section key={campaign.campaign_id}>
        <h5>{campaign.campaign_id} · {rangeLabel(campaign.first_session, campaign.last_session)}</h5>
        {gaps.length > 0 && <p>Missing saved recaps · {gaps.map(gap => rangeLabel(gap.first_session, gap.last_session)).join(", ")}</p>}
        {unsequenced_sessions.length > 0 && <p>Recaps with unknown relative order · {unsequenced_sessions.join(", ")}</p>}
        {recaps.map(source => <details key={source.work_revision_id}>
          <summary>{rangeLabel(source.session, source.session)} · {source.title}{source.clipped && " · Through selected passage"}</summary>
          <p className="loose-ends-secondary">Saved revision {source.revision_n}</p>
          <p className="loose-ends-prose">{source.included_text}</p>
        </details>)}
      </section>)}
    </section>}
  </> : undefined;

  return <section hidden={!active} className="loose-ends-history" aria-label="Scan saved recaps">
    <h3>Scan saved recaps</h3>
    {catalogError && <p role="alert">{catalogError} <button type="button" onClick={() => setRefresh(value => value + 1)}>Retry</button></p>}
    {!catalog && !catalogError && <p role="status">Loading saved recaps…</p>}
    {catalog?.length === 0 && <p>No saved recaps in this World.</p>}
    {catalog && <HistoryDiscovery worldId={worldId} active={active} campaigns={[...groups]} advanced={advanced}
      onScanFailed={() => setReview(undefined)} onScanSettled={() => setRefresh(value => value + 1)}
      reviewed={review && {scope: review.scope, digest: review.result.review_digest}} />}
  </section>;
}
