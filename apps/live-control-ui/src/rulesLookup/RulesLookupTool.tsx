import { RulesLawyer } from "./RulesLawyer";
import './rulesReader.css';
import {useHostedAuthStatus} from '../auth/HostedAuthGate';
import { useSelectedWorld } from "../selectedWorld/SelectedWorldContext";
import { RulesPassageView } from './RulesPassageView';
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, getNativeGraphAccessGeneration, getRulesCatalog, getRulesPassage, queryRulesEvidence } from '../api/liveApi';
import type { RulesCatalog, RulesHit, RulesLookupPacket, RulesPassage } from '../api/rulesLookupTypes';

const digest = (value: unknown): value is string => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value);
export function rulesPageLabel(item: { printed_page: number | null; pdf_page_index: number }) {
  return item.printed_page === null ? `PDF page ${item.pdf_page_index + 1}` : `Page ${item.printed_page}`;
}
function validatePacket(packet: RulesLookupPacket, corpus: string) {
  if (packet.schema !== 'dmb_rules_lookup_packet_v1' || packet.corpus !== corpus || !digest(packet.query_id)
    || packet.coverage_status !== 'limited' || !Array.isArray(packet.hits) || packet.hits.length > 4
    || !['evidence', 'no_evidence'].includes(packet.status) || (packet.status === 'evidence') !== (packet.hits.length > 0)
    || typeof packet.coverage !== 'string' || packet.coverage.length > 1000
    || new Set(packet.hits.map(hit => hit.citation_id)).size !== packet.hits.length
    || packet.hits.some(hit => hit.corpus !== corpus || hit.ruleset_id !== packet.ruleset_id || !digest(hit.citation_id)
      || !digest(hit.unit_id) || !digest(hit.text_sha256) || !digest(hit.source_sha256) || !digest(hit.page_fingerprint)
      || typeof hit.section !== 'string' || hit.section.length > 500 || typeof hit.source_title !== 'string' || hit.source_title.length > 500
      || !Number.isSafeInteger(hit.pdf_page_index) || hit.pdf_page_index < 0
      || (hit.printed_page !== null && (!Number.isSafeInteger(hit.printed_page) || hit.printed_page < 1))
      || typeof hit.source_uri !== 'string' || !/^https:\/\/[^\s]+$/.test(hit.source_uri) || hit.source_uri.length > 1000
      || hit.excerpt_start !== 0 || typeof hit.excerpt !== 'string' || hit.excerpt_end !== Array.from(hit.excerpt).length || typeof hit.excerpt_complete !== 'boolean'
      || hit.excerpt_end > 1400)) {
    throw new Error('The rules evidence did not match this source.');
  }
}
export type RulesMemory = {current: {
  epoch: number; preference: string | null; worldId?: string; corpus: string; question: string; packet: RulesLookupPacket | null;
} | null};

export default function RulesLookupTool({memory}: {memory?: RulesMemory} = {}) {
  const auth = useHostedAuthStatus();
  const world = useSelectedWorld();
  const worldId = world.kind === "managed" ? world.worldId : undefined;
  const owner = auth.status === 'local_operator' ? 'local' : auth.subject;
  const localReview = import.meta.env.DEV && import.meta.env.VITE_PRECISION_REVIEW === "true"
    && auth.status === "local_operator";
  if (memory && (auth.status === "authenticated" || localReview) && owner && worldId) return <RulesLawyer localReview={localReview} key={JSON.stringify([owner,worldId])} owner={owner} world={worldId} />;
  const preference = owner && worldId ? JSON.stringify(['rules-source',auth.status,owner,worldId]) : null;
  return <RulesSession preference={preference} key={JSON.stringify([worldId, preference, !!memory])} worldId={worldId} memory={memory} />;
}

function RulesSession({worldId, memory, preference}: {preference:string|null; worldId?: string; memory?: RulesMemory}) {
  const restoreCitation = useRef<string | null>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const [catalog, setCatalog] = useState<RulesCatalog | null>(null);
  const [corpus, setCorpus] = useState('');
  const [question, setQuestion] = useState('');
  const [packet, setPacket] = useState<RulesLookupPacket | null>(null);
  const [passage, setPassage] = useState<RulesPassage | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);
  const request = useRef<AbortController | null>(null);
  const generation = useRef(0);
  const accessEpoch = useRef(getNativeGraphAccessGeneration());
  function retire() { generation.current++; request.current?.abort(); request.current = null; }
  function begin() {
    retire(); const controller = new AbortController(); request.current = controller; setBusy(true); setError(null);
    const epoch = getNativeGraphAccessGeneration(), current = generation.current;
    const ownerCurrent = () => !controller.signal.aborted && generation.current === current;
    const sameAccess = () => epoch === getNativeGraphAccessGeneration();
    return { controller, ownerCurrent, sameAccess, current: () => {
      if (!ownerCurrent()) return false;
      if (!sameAccess()) throw new Error('Access changed. Reload rules sources.');
      return true;
    } };
  }
  function failed(action: ReturnType<typeof begin>, reason: unknown, fallback: string) {
    if (!action.ownerCurrent()) return;
    // A failed transport recovery can advance its epoch without emitting an event.
    // Settle this owner's error without admitting any prior-access evidence.
    if (!action.sameAccess()) {
      accessEpoch.current = getNativeGraphAccessGeneration();
      setCatalog(null); setCorpus(''); setPacket(null); setPassage(null);
    }
    const message = reason instanceof Error ? reason.message : fallback;
    setError(memory && !message.startsWith('Access changed') ? fallback : message);
  }
  useEffect(() => {
    setCatalog(null); setCorpus(""); setPacket(null); setPassage(null);
    const action = begin();
    void getRulesCatalog(action.controller.signal, worldId).then(value => {
      if (!action.current()) return;
      if (value.schema !== 'dmb_rules_catalog_v1' || !Array.isArray(value.sources) || value.sources.length > 8
        || new Set(value.sources.map(item => item.corpus)).size !== value.sources.length
        || value.sources.some(item => !digest(item.corpus) || typeof item.available !== 'boolean'
          || (item.available && (typeof item.title !== 'string' || !item.title.trim() || item.title.length > 500
            || (item.examples !== undefined && (!Array.isArray(item.examples) || item.examples.length > 2
              || item.examples.some(example => typeof example !== 'string' || !example.trim() || example.length > 800)))
            || typeof item.coverage !== 'string' || item.coverage.length > 1000
            || typeof item.ruleset_id !== 'string' || !/^[a-z0-9_]{1,80}$/.test(item.ruleset_id)
            || !Number.isSafeInteger(item.unit_count) || item.unit_count! < 1 || item.unit_count! > 10000)))) throw new Error('The rules source catalog is invalid.');
      const last = memory?.current;
      const remembered = last && last.epoch === getNativeGraphAccessGeneration() && last.worldId === worldId && last.preference === preference
        && value.sources.find(item => item.available && item.corpus === last.corpus);
      let preferred: string | null = null;
      try { if (preference) preferred = localStorage.getItem(preference); } catch { /* optional */ }
      const choice = value.sources.find(item => item.available && item.corpus === preferred)
        ?? (remembered || value.sources.find(item => item.available));
      setCatalog(value);
      setCorpus(choice?.corpus ?? '');
      if (remembered && last && choice === remembered) {
        setQuestion(last.question);
        if (last.packet?.ruleset_id === remembered.ruleset_id) setPacket(last.packet);
      } else if (memory) setQuestion('');
    }).catch(reason => failed(action, reason, 'Rules sources unavailable.'))
      .finally(() => { if (action.ownerCurrent()) setBusy(false); });
    return retire;
  }, [retry, worldId, memory, preference]);
  useLayoutEffect(() => {
    if (memory && catalog && corpus && accessEpoch.current === getNativeGraphAccessGeneration()) {
      memory.current = {epoch:accessEpoch.current, preference, worldId, corpus, question, packet};
    }
  }, [catalog, corpus, memory, packet, question, worldId, preference]);
  // Access loss retires visible private evidence immediately, not only on the next request.
  useLayoutEffect(() => {
    const changed = () => { const next = getNativeGraphAccessGeneration(); if (next === accessEpoch.current) return; accessEpoch.current = next; retire(); setCatalog(null); setCorpus(''); setPacket(null); setPassage(null); setBusy(false); setError('Access changed. Reload rules sources.'); };
    window.addEventListener(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, changed);
    changed();
    return () => window.removeEventListener(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, changed);
  }, []);
  async function search(query = question) {
    const action = begin(); setPacket(null); setPassage(null);
    try {
      const value = await queryRulesEvidence(corpus, query.trim(), action.controller.signal, worldId);
      if (!action.current()) return;
      validatePacket(value, corpus);
      if (value.ruleset_id !== selected?.ruleset_id) throw new Error('The rules evidence did not match this source.');
      setPacket(value);
    } catch (reason) { failed(action, reason, 'Couldn’t check that question. Try again or choose another source.'); }
    finally { if (action.ownerCurrent()) setBusy(false); }
  }
  async function inspect(hit: RulesHit) {
    const action = begin(); setPassage(null);
    try {
      const value = await getRulesPassage(hit.corpus, hit.citation_id, action.controller.signal, worldId);
      if (!action.current()) return;
      if (value.schema !== 'dmb_rules_passage_v1' || value.corpus !== hit.corpus || value.citation_id !== hit.citation_id
        || ['ruleset_id','unit_id','text_sha256','section','source_title','source_uri','source_sha256','page_fingerprint','pdf_page_index','printed_page']
          .some(key => value[key as keyof RulesPassage] !== hit[key as keyof RulesHit])
        || typeof value.attribution !== 'string' || value.attribution.length > 2000 || typeof value.text !== 'string' || value.text.length > 8192)
        throw new Error('This exact rules passage could not be verified.');
      const actual = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(value.text))))
        .map(byte => byte.toString(16).padStart(2, '0')).join('');
      if (!action.current()) return;
      if (actual !== hit.text_sha256) throw new Error('This exact rules passage could not be verified.');
      setPassage(value);
    } catch (reason) { failed(action, reason, 'Couldn’t verify the full passage. Try opening it again.'); }
    finally { if (action.ownerCurrent()) setBusy(false); }
  }
  const selected = catalog?.sources.find(item => item.corpus === corpus);
  function reset() {
    retire();
    setPacket(null);
    setPassage(null);
    setError(null);
    setBusy(false);
  }
  function match(hit: RulesHit) {
    const reading = passage?.citation_id === hit.citation_id;
    return <article key={hit.citation_id} className="rules-match">
      {!reading && <>
      <h3>{hit.section}</h3>
      <p className="rules-credit">{hit.source_title} · {rulesPageLabel(hit)}</p>
      <blockquote>{hit.excerpt}</blockquote>
      {!hit.excerpt_complete && <p>Excerpt. Open the passage for full text.</p>}
      </>}
      {!reading ? <button type="button" ref={button => {
        if (button && restoreCitation.current === hit.citation_id) {
          restoreCitation.current = null;
          button.focus();
        }
      }} disabled={busy} onClick={() => void inspect(hit)}>Inspect cited passage</button>
        : <RulesPassageView focusHeading section={passage.section} title={passage.source_title} page={rulesPageLabel(passage)}
          text={passage.text} attribution={passage.attribution} sourceUri={passage.source_uri} corpus={passage.corpus}
          textSha256={passage.text_sha256} onClose={() => { restoreCitation.current = hit.citation_id; setPassage(null); }} />}
    </article>;
  }
  return <section aria-label="Rules lookup" className="rules-reader">
    <h2 className={memory ? "sr-only" : undefined}>{memory ? 'Rules Lawyer' : 'Rules Lookup'}</h2>
    {error && <p role="alert">{error}</p>}
    {!busy && (!catalog || !corpus) && <button type="button" onClick={() => setRetry(value => value + 1)}>Reload rules sources</button>}
    {catalog && <>
      <label className="rules-source">Rules source
        <select value={corpus} onChange={event => {
          const next = event.target.value;
          reset();
          setCorpus(next);
          try { if (preference) localStorage.setItem(preference,next); } catch { /* browser storage optional */ }
        }}>
          {!corpus && <option value="">No available sources</option>}
          {catalog.sources.map(item => <option key={item.corpus} value={item.corpus} disabled={!item.available}>
            {item.available ? item.title : 'Source unavailable'}
          </option>)}
        </select>
      </label>
      <p className="rules-coverage">{selected?.coverage ?? 'No rules source is available.'}</p>
      {selected && <form onSubmit={event => {
        event.preventDefault();
        if (question.trim() && !busy) void search();
      }}>
        <label>Rules question
          <textarea ref={input} autoFocus={!!memory} rows={2} value={question} maxLength={800}
            placeholder="What happened at the table?"
            onKeyDown={event => {
              if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }
            }}
            onChange={event => { reset(); setQuestion(event.target.value); }} />
        </label>
        <div className="rules-submit">
          {question && <button type="button" onClick={() => {
            reset(); setQuestion(''); input.current?.focus();
          }}>Clear</button>}
          <button type="submit" disabled={busy || !question.trim()}>Look up rules</button>
        </div>
      </form>}
      {!question && !!selected?.examples?.length && <div className="rules-examples">
        <h3>Try a question</h3>
        {selected.examples.map(example => <button type="button" key={example} disabled={busy}
          onClick={() => { setQuestion(example); void search(example); }}>{example}</button>)}
      </div>}
    </>}
    {busy && <p role="status">{catalog ? 'Reading rules evidence…' : 'Opening rules sources…'}</p>}
    {packet?.status === 'no_evidence' && <p role="status">No matching evidence in this source. Use another rules reference or make a GM ruling for now.</p>}
    {packet?.status === 'evidence' && <>
      <p className="sr-only" role="status">Matching passages. Check which parts of your question the source addresses.</p>
      {match(packet.hits[0])}
      {packet.hits.length > 1 && <details key={packet.query_id}><summary>More passages ({packet.hits.length - 1})</summary>
        {packet.hits.slice(1).map(match)}
      </details>}
      {packet.additional_matches && <p>More passages match. Add a specific term to narrow the search.</p>}
    </>}
  </section>;
}
