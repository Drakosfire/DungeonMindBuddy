import { createDocumentInspectionCache } from './documentInspectionCache';
import type { DocumentInspection } from './resolveDocumentReference';
import { describe, expect, it, vi } from 'vitest';
import { webcrypto } from 'node:crypto';
import { parseDocumentReference, admittedDocumentHref } from './documentReference';
import { resolveDocumentReference } from './resolveDocumentReference';
import type { DocumentReference } from './documentReference';
const ID = 'bba72416-9dfe-49bb-add0-21a346e9a421';
const href = `/build?world=elderwyld&documentId=${ID}`;
const origin = 'https://buddy.example';
const target: DocumentReference = { surface: 'build', worldId: 'elderwyld', documentId: ID };
const text = '# Saved page';
const digest = Array.from(new Uint8Array(await webcrypto.subtle.digest('SHA-256', new TextEncoder().encode(text))))
  .map(byte => byte.toString(16).padStart(2, '0')).join('');
const snapshot = { schema_version: 'dmb_workspace_document_snapshot_v1', record: {
  document_id: ID, world_id: 'elderwyld', campaign_id: 'elderwyld', kind: 'worldbuilding_source', status: 'active',
  content_status: 'committed', revision: 9, title: 'Saved page' }, markdown: text, content_sha256: digest, loaded_revision: 9 };
function reads(value: unknown = snapshot) {
  return { build: vi.fn().mockResolvedValue(value), plan: vi.fn().mockResolvedValue({
    schema_version: 'dmb_workspace_committed_revision_v2', document_id: ID, kind: 'plan', world_id: 'elderwyld',
    campaign_id: null, status: 'active', work_revision_id: 'ccdcf910-55a5-4fa6-83f4-2b7a7dfca029', object_revision: 20, revision_n: 3, markdown: text, content_sha256: digest, title: 'Old Plan',
  }) };
}

describe('document reference identity', () => {
  it('admits exact root-relative and same-origin pointers without inventing revision identity', () => {
    expect(parseDocumentReference(`${href}&revision=8`, origin)).toMatchObject({kind:'document',target:{registryRevision:8}});
    expect(parseDocumentReference(`${origin}/plan?world=elderwyld&documentId=${ID}&revision_n=3`, origin))
      .toMatchObject({kind:'document',target:{surface:'plan',revisionN:3}});
    expect(parseDocumentReference(`/adventure?world=elderwyld&documentId=${ID}&revision_n=3`, origin))
      .toMatchObject({kind:'document',target:{surface:'plan',revisionN:3}});
    expect(parseDocumentReference(`/adventure?world=elderwyld&documentId=${ID}&mode=run`, origin).kind)
      .toBe('invalid');
    expect(admittedDocumentHref(href)).toBe(true);
    expect(admittedDocumentHref('../source.md')).toBe(false);
  });
  it.each(['&revision=0','&revision=1&revision_n=2','&world=other','&%77orld=other','&campaign=other','&documentId=other',
    '&revision=9007199254740992','&view=bogus','&sourceArtifactId=x','&content_sha256=bad'])('rejects selectors %s', suffix => {
    expect(parseDocumentReference(href + suffix, origin).kind).toBe('invalid');
  });
  it('does not capture unrelated routes or foreign lookalikes', () => {
    expect(parseDocumentReference('https://elsewhere.example'+href, origin).kind).toBe('other');
    expect(parseDocumentReference('/play?world=elderwyld&run=one', origin).kind).toBe('other');
    expect(parseDocumentReference('/build?world=elderwyld', origin).kind).toBe('other');
    for (const value of [`${origin}/a/../build?world=elderwyld&documentId=${ID}`,`https://u:p@buddy.example${href}`,href+'\\evil']) {
      expect(parseDocumentReference(value, origin).kind).toBe('invalid');
    }
  });
});

describe('owner-backed saved document reads', () => {
  it('checks returned bytes and exact current registry revision', async () => {
    vi.stubGlobal('crypto',webcrypto);
    expect(await resolveDocumentReference({...target,registryRevision:9,digest},'elderwyld',reads())).toMatchObject({markdown:text,digest});
  });
  it('never substitutes current Build for missing historical revision', async () => {
    await expect(resolveDocumentReference({...target,registryRevision:8},'elderwyld',reads())).rejects.toThrow('has not been substituted');
  });
  it('uses exact immutable Plan reads and validates the returned revision', async () => {
    const api = reads();
    await expect(resolveDocumentReference({...target,surface:'plan',revisionN:3,digest},'elderwyld',api)).resolves.toMatchObject({revisionLabel:expect.stringContaining('historical')});
    expect(api.plan).toHaveBeenCalledWith(ID,3);
    await expect(resolveDocumentReference({...target,surface:'plan'},'elderwyld',api)).resolves.toMatchObject({revisionLabel:'Saved Adventure · content revision 3'});
    await expect(resolveDocumentReference({...target,surface:'plan',revisionN:4},'elderwyld',api)).rejects.toThrow('does not match');
  });
  it.each([
    { record:{...snapshot.record,world_id:'foreign'} }, { record:{...snapshot.record,document_id:'foreign'} },
    { record:{...snapshot.record,status:'trashed'} }, { record:{...snapshot.record,kind:'plan'} },
    { record:{...snapshot.record,content_status:'draft'} }, { loaded_revision:8 }, {markdown:'changed'},
  ])('rejects mismatched owner or bytes %j', async changed => {
    await expect(resolveDocumentReference(target,'elderwyld',reads({...snapshot,...changed}))).rejects.toThrow();
  });
  it('rejects cross-World and unsupported revision kinds before IO', async () => {
    const api=reads();
    await expect(resolveDocumentReference(target,'foreign',api)).rejects.toThrow('another World');
    await expect(resolveDocumentReference({...target,revisionN:8},'elderwyld',api)).rejects.toThrow('not available');
    expect(api.build).not.toHaveBeenCalled(); expect(api.plan).not.toHaveBeenCalled();
  });
});

describe('scoped document reuse', () => {
  it('coalesces reads without mixing revision selectors or crossing Worlds', async () => {
    const result = { title: 'Exchange', markdown: 'Safe directions', digest: 'fixture', revisionLabel: 'Saved' };
    const load = vi.fn().mockResolvedValue(result);
    const cache = createDocumentInspectionCache(load);
    const first = cache.read(target, target.worldId);
    expect(cache.read({ ...target, heading: 'inventory' }, target.worldId)).toBe(first);
    await first;
    expect(cache.isReopen(target, target.worldId)).toBe(true);
    expect(cache.isReopen({ ...target, registryRevision: 8 }, target.worldId)).toBe(false);
    await expect(cache.read(target, 'foreign')).rejects.toThrow('another World');
    expect(load).toHaveBeenCalledTimes(1);
  });

  it('tracks even large reopens by time alone and forgets denied reads', async () => {
    const now = vi.spyOn(Date, 'now').mockReturnValue(1);
    try {
      const load = vi.fn().mockResolvedValueOnce({ markdown: 'x'.repeat(1_000_001) })
        .mockResolvedValueOnce({ markdown: 'updated' }).mockRejectedValueOnce(new Error('Denied'));
      const cache = createDocumentInspectionCache(load);
      await cache.read(target, target.worldId);
      expect(cache.isReopen(target, target.worldId)).toBe(true);
      now.mockReturnValue(15_001);
      expect(cache.isReopen(target, target.worldId)).toBe(false);
      await cache.read(target, target.worldId);
      expect(cache.isReopen(target, target.worldId)).toBe(true);
      await expect(cache.read(target, target.worldId)).rejects.toThrow('Denied');
      expect(cache.isReopen(target, target.worldId)).toBe(false);
    } finally {
      now.mockRestore();
    }
  });

  it('keeps simultaneous reads from different access generations distinct', async () => {
    const result = { title: 'Exchange', markdown: 'Safe directions', digest: 'fixture', revisionLabel: 'Saved' };
    const load = vi.fn().mockResolvedValue(result);
    const cache = createDocumentInspectionCache(load);
    const before = cache.read(target, target.worldId, 1);
    const after = cache.read(target, target.worldId, 2);
    expect(before).not.toBe(after);
    await before;
    expect(cache.isReopen(target, target.worldId, 3)).toBe(false);
    await after;
    expect(load).toHaveBeenCalledTimes(2);
  });

  it('keeps an invalidated in-flight result out of the cache and rechecks on reopen', async () => {
    const pending: ((data: DocumentInspection) => void)[] = [];
    const load = vi.fn(() => new Promise<DocumentInspection>(resolve => pending.push(resolve)));
    const cache = createDocumentInspectionCache(load);
    const stale = cache.read(target, target.worldId);
    cache.invalidate(target.documentId);
    const fresh = cache.read(target, target.worldId);
    const result = { title: 'Exchange', markdown: 'Fresh directions', digest: 'fresh', revisionLabel: 'Saved' };
    pending[1](result);
    await fresh;
    expect(cache.isReopen(target, target.worldId)).toBe(true);
    const now = vi.spyOn(Date, "now").mockReturnValue(Date.now() + 15_001);
    try {
      pending[0]({ ...result, markdown: "Stale directions", digest: "stale" });
      await stale;
      expect(cache.isReopen(target, target.worldId)).toBe(false);
    } finally {
      now.mockRestore();
    }
    expect(load).toHaveBeenCalledTimes(2);
  });
});

it('prepares and commits a Plan through the same exact World and revision', async () => {
  const api = await import('../api/liveApi');
  const { worldPlanEditorTransport } = await import('./worldPlanEditorTransport');
  const record = {
    schema_version: 'dmb_world_owned_plan_record_v2', scope_mode: 'world', document_id: ID,
    title: 'Saved Plan', world_id: target.worldId, campaign_id: null, target_session: null,
    kind: 'plan', target_relpath: null, status: 'active', content_status: 'committed',
    revision: 9, created_at: '', updated_at: '',
  } as const;
  const read = vi.spyOn(api, 'getWorldOwnedPlanSnapshot').mockResolvedValue({
    schema_version: 'dmb_workspace_document_snapshot_v2', record, markdown: text,
    content_sha256: digest, file_fingerprint: 'postgres', file_exists: false, loaded_revision: 9,
  });
  const prepare = vi.spyOn(api, 'prepareTiptapMarkdownWrite').mockResolvedValue({
    schema_version: 'dmb_tiptap_markdown_write_prepare_v2', scope_mode: 'world', world_id: target.worldId,
    document_id: ID, title: record.title, target_relpath: '', target_display_path: '', registry_revision: 9,
    file_exists: false, writer_ok: true, writer_confirm_token: 'token', diagnostics: [], warnings: [],
  });
  const commit = vi.spyOn(api, 'commitWorldOwnedPlanMarkdownWrite').mockResolvedValue({
    schema_version: 'dmb_tiptap_markdown_write_commit_v2', scope_mode: 'world', world_id: target.worldId,
    document_id: ID, title: record.title, target_relpath: '', target_display_path: '', registry_revision: 10,
    committed_revision: 10, committed_record: { ...record, revision: 10 }, normalized_content_sha256: digest,
    writer_ok: true, file_fingerprint: 'postgres', diagnostics: [],
  });
  try {
    const transport = worldPlanEditorTransport(target.worldId, ID);
    expect((await transport.read()).record.campaign_id).toBeNull();
    const request = { document_id: ID, expected_revision: 9, markdown: text };
    await transport.prepare(request);
    expect(prepare).toHaveBeenCalledWith(expect.objectContaining({ ...request, read_only_prepare: true,
      schema_version: 'dmb_tiptap_markdown_write_prepare_v2', scope_mode: 'world', world_id: target.worldId }));
    await transport.commit({ ...request, writer_confirm_token: 'token' });
    expect(commit).toHaveBeenCalledWith(expect.objectContaining({ ...request,
      schema_version: 'dmb_tiptap_markdown_write_commit_v2', scope_mode: 'world', world_id: target.worldId }));
    prepare.mockResolvedValueOnce({ ...await prepare.mock.results[0].value, registry_revision: 10 });
    await expect(transport.prepare(request)).rejects.toThrow('expected saved Plan revision');
    read.mockResolvedValueOnce({ ...await read.mock.results[0].value, record: { ...record, world_id: 'foreign' } });
    await expect(transport.read()).rejects.toThrow('no longer available in this World');
  } finally {
    read.mockRestore(); prepare.mockRestore(); commit.mockRestore();
  }
});
