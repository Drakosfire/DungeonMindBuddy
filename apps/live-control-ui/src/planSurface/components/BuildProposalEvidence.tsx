import {useEffect,useState} from "react";
import {getBuildProposalPrompt,type BuildProposalRecord} from "../../api/buildDocumentProposalApi";
import {getAgentNativeBodyExcerpt} from "../../api/liveApi";
import {SourceCitationEvidence} from "./SourceCitationEvidence";
import {relatedPageChoice} from "./sourceCitationReads";
import {PreparedRequestInspector} from "./PreparedRequestInspector";

export function BuildPrompt({ record }: { record: BuildProposalRecord }) {
  const [payload, setPayload] = useState<string | null>(null); const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController(); let active = true;
    if (!record.authorization?.evidence_id) return;
    getBuildProposalPrompt(record.reservation.basis.world_id, record.action_id, controller.signal).then(value => {
      const auth = record.authorization!;
      if (value.schema !== 'dmb_build_proposal_prompt_v1' || value.world_id !== record.reservation.basis.world_id
        || value.action_id !== record.action_id || value.reference.evidence_id !== auth.evidence_id
        || value.reference.provider_attempt_id !== auth.provider_attempt_id || value.reference.payload_sha256 !== auth.payload_sha256
        || value.reference.payload_utf8_bytes !== auth.payload_utf8_bytes) throw new Error('binding');
      const body = JSON.parse(value.payload_json);
      if (!body || typeof body !== 'object' || Array.isArray(body)) throw new Error('envelope');
      if (active) setPayload(value.payload_json);
    }).catch(() => { if (active) setError(true); });
    return () => { active = false; controller.abort(); };
  }, [record]);
  return !record.authorization?.evidence_id ? <p>No complete request was captured for this proposal.</p>
    : error ? <p role="alert">The captured request is unavailable.</p>
    : payload ? <PreparedRequestInspector payloadJson={payload} /> : <p role="status">Loading captured request…</p>;
}
export function BuildProposalCitations({record}: {record: BuildProposalRecord}) {
  const origin = record.reservation.origin;
  const citations = record.proposal?.citations ?? [];
  const recaps = record.proposal?.recap_citations ?? [];
  if (!origin || (!citations.length && !recaps.length)) return null;
  const world = record.reservation.basis.world_id;
  const savedStatements = citations.map((citation, index) => {
    const source = relatedPageChoice({kind: 'related_page_claim', read_id: citation.read_id,
      page: citation.page, text: citation.supports}, world, origin.durable_turn_id, index);
    return {text: citation.supports, choices: [{...source, load: async () => {
      const markdown = await source.load();
      if (typeof markdown !== 'string' || !markdown.includes(citation.quote)) {
        throw new Error('Proposal citation differs from the retained passage');
      }
      return citation.quote;
    }}]};
  });
  const recapStatements = recaps.map((citation, index) => ({
    text: citation.supports,
    choices: [{
      key: `recap:${index}`,
      number: citations.length + index + 1,
      segmentIndex: citations.length + index,
      title: 'Recap excerpt',
      label: 'Read recap excerpt',
      kind: 'section' as const,
      load: async () => {
        const result = await getAgentNativeBodyExcerpt(world, origin.durable_turn_id, index);
        if (result.world_id !== world || result.turn_id !== origin.durable_turn_id
            || result.citation_index !== index || result.citation.read_event_id !== citation.read_event_id
            || result.citation.section_id !== citation.section_id || result.citation.excerpt_sha256 !== citation.excerpt_sha256
            || !result.content.includes(citation.quote)) {
          throw new Error('Proposal citation differs from the retained passage');
        }
        return result.content;
      },
    }],
  }));
  return <SourceCitationEvidence identity={record.action_id} statements={[...savedStatements, ...recapStatements]} />;
}
