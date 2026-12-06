import { useLayoutEffect, useRef, useState } from 'react';
import { listWorkspacePageInventory } from '../../api/liveApi';
import type { WorkspaceDocumentRecord } from '../../api/types';
import { readSavedTextCitation } from './sourceCitationReads';
import { readSavedSourcePage, savedSourceSections, savedSourceSectionLabels } from './savedSourceSections';
import type { PlanCitationTarget } from './SourceCitationEvidence';
import { SurfaceContextPopover } from '../../surfaceInteraction/contextHost';

export function PlanSavedSourcePicker({worldId, target, inline = false}: {worldId: string; target: PlanCitationTarget; inline?: boolean}) {
  const [open, setOpen] = useState(false);
  const [records, setRecords] = useState<WorkspaceDocumentRecord[] | null>(null);
  const [cursor, setCursor] = useState<{updatedAt: string; documentId: string} | undefined>();
  const [source, setSource] = useState<Awaited<ReturnType<typeof readSavedSourcePage>> | null>(null);
  const [index, setIndex] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const mounted = useRef(false);
  useLayoutEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  const sections = source ? savedSourceSections(source.markdown, source.title) : [];
  const sectionLabels = savedSourceSectionLabels(sections);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError('');
    setNotice('');
    try { await action(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'The saved source could not be opened.'); }
    finally { setBusy(false); }
  }

  function loadSources() {
    return run(async () => {
      const result = await listWorkspacePageInventory({worldId}, cursor);
      const eligible = result.records.filter(record => record.world_id === worldId && record.kind === 'worldbuilding_source'
        && record.status === 'active' && record.content_status === 'committed');
      setRecords(previous => [...(previous ?? []), ...eligible.filter(record =>
        !previous?.some(item => item.document_id === record.document_id))]);
      setCursor(result.next_before_updated_at && result.next_before_document_id
        ? {updatedAt: result.next_before_updated_at, documentId: result.next_before_document_id} : undefined);
    });
  }

  const contents = <>
    <p>Choose a saved World document and link a passage to this scene.</p>
    {(!records || cursor) && <button type="button" disabled={busy} onClick={() => void loadSources()}>
      {records ? 'Load more sources' : 'Load World sources'}
    </button>}
    {records?.length === 0 && !cursor && <p>No saved source documents in this World.</p>}
    {!!records?.length && <label>Source document <select disabled={busy} value={source?.documentId ?? ''}
      onChange={event => {
        const id = event.currentTarget.value;
        setSource(null);
        setIndex(0);
        if (id) void run(async () => setSource(await readSavedSourcePage(worldId, id)));
      }}>
      <option value="">Choose a document</option>
      {records.map(record => <option key={record.document_id} value={record.document_id}>{record.title}</option>)}
    </select></label>}
    {source && sections.length === 0 && <p>This document has no saved text.</p>}
    {source && sections[index] && <>
      <label>Source section <select disabled={busy} value={index} onChange={event => {
        setIndex(Number(event.currentTarget.value));
        setNotice('');
      }}>
        {sectionLabels.map((label, position) => <option key={position} value={position}>{label}</option>)}
      </select></label>
      <blockquote style={{whiteSpace: 'pre-wrap', maxHeight: '15rem', overflow: 'auto'}} tabIndex={0}>{sections[index].content}</blockquote>
      <button type="button" disabled={busy} onClick={() => void run(async () => {
        const refId = `section_${source.documentId}_${source.sha256}_${index}`;
        await readSavedTextCitation(worldId, refId);
        if (!mounted.current) return;
        const changed = target.attach(refId, `${source.title} · ${sectionLabels[index]}`);
        setNotice(changed ? 'Passage added to the scene.' : 'This passage is already on the scene.');
      })}>Add passage to {target.label}</button>
    </>}
    {busy && <p role="status">Opening saved source…</p>}
    {notice && <p role="status">{notice}</p>}
    {error && <p role="alert">{error}</p>}
  </>;
  if (inline) return <section aria-label="Add source passage">{contents}</section>;
  return <SurfaceContextPopover open={open} onOpenChange={setOpen} title="Add a passage from a World document"
    trigger={<button type="button" className="surface-context-action" aria-expanded={open}
      onClick={() => setOpen(!open)}>Add source passage</button>}>
    {contents}
  </SurfaceContextPopover>;
}
