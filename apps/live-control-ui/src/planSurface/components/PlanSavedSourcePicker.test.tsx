import { createHash } from 'node:crypto';
import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { getCommittedPageSnapshot, listWorkspacePageInventory } from '../../api/liveApi';
import { PlanSavedSourcePicker } from './PlanSavedSourcePicker';
import { readSavedTextCitation } from './sourceCitationReads';

vi.mock('../../api/liveApi', () => ({
  listWorkspacePageInventory: vi.fn(),
  getCommittedPageSnapshot: vi.fn(),
}));

it('attaches only the previewed section of an exact World revision', async () => {
  const world = 'world-1';
  const id = '00000000-0000-0000-0000-000000000123';
  const markdown = '---\nkind: adventure\n---\n# Arrival\nFirst scene.\n\n## Consequences\nAn exact publisher passage.\n\n## Rewards\nFollowing section.';
  const digest = createHash('sha256').update(markdown).digest('hex');
  const record = {document_id: id, title: 'Publisher source', world_id: world, kind: 'worldbuilding_source',
    status: 'active', content_status: 'committed'} as const;
  const snapshot = {record, committed_markdown: markdown, committed_content_sha256: digest};
  vi.mocked(listWorkspacePageInventory).mockResolvedValue({records: [record]} as Awaited<ReturnType<typeof listWorkspacePageInventory>>);
  const read = vi.mocked(getCommittedPageSnapshot);
  read.mockResolvedValue(snapshot as Awaited<ReturnType<typeof getCommittedPageSnapshot>>);
  const attach = vi.fn(() => true);
  render(<PlanSavedSourcePicker worldId={world} target={{identity: 'ending', label: 'Ending', attach}} />);
  fireEvent.click(screen.getByRole('button', { name: 'Add source passage' }));
  fireEvent.click(screen.getByRole('button', {name: 'Load World sources'}));
  fireEvent.change(await screen.findByLabelText('Source document'), {target: {value: id}});
  fireEvent.change(await screen.findByLabelText('Source section'), {target: {value: '1'}});
  expect(screen.getByRole('blockquote')).toHaveTextContent('An exact publisher passage.');
  expect(screen.getByRole('blockquote')).not.toHaveTextContent('Following section.');
  const add = screen.getByRole('button', {name: 'Add passage to Ending'});
  read.mockRejectedValueOnce(new Error('Source is no longer available in this World.'));
  fireEvent.click(add);
  expect(await screen.findByRole('alert')).toHaveTextContent('Source is no longer available');
  expect(attach).not.toHaveBeenCalled();
  fireEvent.click(add);
  await screen.findByText('Passage added to the scene.');
  const refId = `section_${id}_${digest}_1`;
  expect(read).toHaveBeenLastCalledWith(id);
  expect(attach).toHaveBeenCalledWith(refId, 'Publisher source · Consequences');
  await expect(readSavedTextCitation('world-2', refId)).rejects.toThrow('unavailable in the selected World');
  await expect(readSavedTextCitation(world, refId)).resolves.toEqual({title: 'Consequences', content: '## Consequences\nAn exact publisher passage.'});
  read.mockResolvedValueOnce({...snapshot, committed_content_sha256: 'a'.repeat(64)} as Awaited<ReturnType<typeof getCommittedPageSnapshot>>);
  await expect(readSavedTextCitation(world, refId)).rejects.toThrow('source changed');
  expect(screen.getByRole('dialog', {name: 'Add a passage from a World document'})).toContainElement(add);
  add.focus();
  fireEvent.keyDown(add, {key: 'Escape'});
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  expect(screen.getByRole('button', {name: 'Add source passage'})).toHaveFocus();
});

it('distinguishes repeated Actions headings while retaining their exact saved passage IDs', async () => {
  const id = '00000000-0000-0000-0000-000000000124';
  const world = 'world-1';
  const markdown = '# Bed Dragon Wyrmling\n\n## Actions\nApe tactics.\n\n# Ahmed Noke\n\n## Actions\nMounted return.\n\n# Actions (after Bed Dragon Wyrmling)\nLiteral titled section.';
  const digest = createHash('sha256').update(markdown).digest('hex');
  const record = {document_id: id, title: 'Publisher source', world_id: world, kind: 'worldbuilding_source',
    status: 'active', content_status: 'committed'} as const;
  vi.mocked(listWorkspacePageInventory).mockResolvedValue({records: [record]} as Awaited<ReturnType<typeof listWorkspacePageInventory>>);
  vi.mocked(getCommittedPageSnapshot).mockResolvedValue({
    record, committed_markdown: markdown, committed_content_sha256: digest,
  } as Awaited<ReturnType<typeof getCommittedPageSnapshot>>);
  const attach = vi.fn(() => true);
  render(<PlanSavedSourcePicker worldId={world} target={{identity: 'tower', label: 'Tower', attach}} />);
  fireEvent.click(screen.getByRole('button', { name: 'Add source passage' }));
  fireEvent.click(screen.getByRole('button', {name: 'Load World sources'}));
  fireEvent.change(await screen.findByLabelText('Source document'), {target: {value: id}});
  const select = await screen.findByLabelText('Source section');
  expect(screen.getByRole('option', {name: 'Actions (after Bed Dragon Wyrmling) · 2'})).toHaveValue('1');
  expect(screen.getByRole('option', {name: 'Actions (after Bed Dragon Wyrmling)'})).toHaveValue('4');
  expect(screen.getByRole('option', {name: 'Actions (after Ahmed Noke)'})).toHaveValue('3');
  for (const [position, label, expected] of [
    ['1', 'Actions (after Bed Dragon Wyrmling) · 2', 'Ape tactics.'],
    ['3', 'Actions (after Ahmed Noke)', 'Mounted return.'],
  ]) {
    fireEvent.change(select, {target: {value: position}});
    expect(screen.getByRole('blockquote')).toHaveTextContent(expected);
    fireEvent.click(screen.getByRole('button', {name: 'Add passage to Tower'}));
    await screen.findByText('Passage added to the scene.');
    const refId = `section_${id}_${digest}_${position}`;
    expect(attach).toHaveBeenLastCalledWith(refId, `Publisher source · ${label}`);
    await expect(readSavedTextCitation(world, refId)).resolves.toEqual({title: 'Actions', content: `## Actions\n${expected}`});
  }
});
