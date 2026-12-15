import { DocumentTitleSearch } from './DocumentTitleSearch';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { DocumentReferenceProvider } from './DocumentReferenceProvider';
import { listWorldContainers, listWorkspacePageInventory, listWorldPlanInventoryPage } from '../api/liveApi';

vi.mock('../api/liveApi', async original => ({
  ...await original<typeof import('../api/liveApi')>(),
  listWorldContainers: vi.fn(),
  listWorkspacePageInventory: vi.fn(),
  listWorldPlanInventoryPage: vi.fn(),
}));

const worldId = 'edge';
const id = 'ee682c2b-90d2-4b7a-aae5-944cf1ef6062';
const title = 'Exchange Warehouse Map';

it('focuses the title after native dialog opening selects its first button', () => {
  const toolbar = document.createElement('div');
  document.body.append(toolbar);
  const original = Object.getOwnPropertyDescriptor(HTMLDialogElement.prototype, 'showModal');
  Object.defineProperty(HTMLDialogElement.prototype, 'showModal', {
    configurable: true,
    value(this: HTMLDialogElement) {
      this.setAttribute('open', '');
      this.querySelector('button')!.focus();
    },
  });
  const view = render(<DocumentReferenceProvider worldId={worldId} sourceIdentity="build" toolbar={toolbar}>
    <h1>Build</h1>
  </DocumentReferenceProvider>);
  try {
    fireEvent.keyDown(window, { code: 'KeyO', altKey: true, shiftKey: true });
    expect(screen.getByRole('searchbox')).toHaveFocus();
  } finally {
    view.unmount();
    toolbar.remove();
    if (original) Object.defineProperty(HTMLDialogElement.prototype, 'showModal', original);
    else Reflect.deleteProperty(HTMLDialogElement.prototype, 'showModal');
  }
});

it('opens an unattached result and returns to its search without changing the workspace', async () => {
  const first = {
    schema_version: 'dmb_workspace_document_registry_v1',
    records: [{ document_id: id, title, world_id: worldId, kind: 'worldbuilding_source',
      content_status: 'committed', status: 'active', updated_at: '2026-12-10T00:00:00Z' } as Awaited<ReturnType<typeof listWorkspacePageInventory>>['records'][number]],
    campaign_tags: null, next_before_document_id: null, next_before_updated_at: null,
  } as Awaited<ReturnType<typeof listWorkspacePageInventory>>;
  const olderId = 'ed282c2b-90d2-4b7a-aae5-944cf1ef6062';
  vi.mocked(listWorkspacePageInventory)
    .mockResolvedValueOnce({ ...first, next_before_document_id: id, next_before_updated_at: first.records[0].updated_at })
    .mockResolvedValue({ ...first, records: [{ ...first.records[0], document_id: olderId }] });
  vi.mocked(listWorldPlanInventoryPage).mockResolvedValue({
    schema_version: 'dmb_workspace_document_registry_v2', scope_mode: 'world', world_id: worldId, records: [],
    next_before_document_id: null, next_before_updated_at: null,
  });
  const toolbar = document.createElement('div');
  document.body.append(toolbar);
  const load = vi.fn().mockResolvedValue({
    title, markdown: '## Warehouse', digest: 'fixture', revisionLabel: 'Saved page',
  });
  const view = render(<DocumentReferenceProvider worldId={worldId} sourceIdentity="graph" toolbar={toolbar} load={load}>
    <input aria-label="Workspace draft" defaultValue="unsaved work" />
  </DocumentReferenceProvider>);
  try {
    fireEvent.click(within(toolbar).getByRole('button', { name: 'Open document' }));
    const search = screen.getByRole('searchbox', { name: 'Document title' });
    fireEvent.change(search, { target: { value: 'warehouse' } });
    fireEvent.click(await screen.findByRole('button', { name: 'Load more documents' }));
    await waitFor(() => expect(screen.getAllByRole('link', { name: title })).toHaveLength(2));
    const matches = await screen.findAllByRole('link', { name: title });
    expect(matches).toHaveLength(2);
    expect(screen.getByText(new RegExp(id))).toBeInTheDocument();
    expect(screen.getByText(new RegExp(olderId))).toBeInTheDocument();
    const older = matches.find(link => link.getAttribute('href')?.includes(olderId))!;
    fireEvent.click(older);
    expect(await screen.findByRole('dialog', { name: title })).toBeInTheDocument();
    expect(load).toHaveBeenCalledWith(expect.objectContaining({ worldId, documentId: olderId }), worldId);
    fireEvent.click(screen.getByRole('button', { name: /Previous reference/ }));
    expect(screen.getByRole('searchbox', { name: 'Document title' })).toHaveValue('warehouse');
    expect(older).toHaveFocus();
    expect(listWorkspacePageInventory).toHaveBeenCalledTimes(2);
    const returnedSearch = screen.getByRole('searchbox', { name: 'Document title' });
    returnedSearch.focus();
    fireEvent.change(returnedSearch, { target: { value: 'warehouse map' } });
    await screen.findByRole('link', { name: title });
    expect(returnedSearch).toHaveFocus();
    fireEvent.change(returnedSearch, { target: { value: '' } });
    fireEvent.change(returnedSearch, { target: { value: 'warehouse map' } });
    expect(screen.queryByRole('link', { name: title })).not.toBeInTheDocument();
    expect(screen.getByText('Searching this World…')).toBeInTheDocument();
    await screen.findByRole('link', { name: title });
    fireEvent.click(screen.getByRole('button', { name: 'Close reference' }));
    expect(within(toolbar).getByRole('button', { name: 'Open document' })).toHaveFocus();
    expect(screen.getByRole('textbox', { name: 'Workspace draft' })).toHaveValue('unsaved work');
    fireEvent.click(within(toolbar).getByRole("button", { name: "Open document" }));
    expect(screen.getByRole("searchbox")).toHaveValue("");
    expect(screen.getByRole("searchbox")).toHaveFocus();
    expect(screen.queryByRole("link", { name: title })).not.toBeInTheDocument();
  } finally {
    view.unmount();
    toolbar.remove();
  }
});

it('chooses a World inside the Home dialog using the toolbar shortcut', async () => {
  vi.mocked(listWorldContainers).mockResolvedValue({
    records: [{ world_id: worldId, name: 'Edge' }],
  } as Awaited<ReturnType<typeof listWorldContainers>>);
  const toolbar = document.createElement('div');
  document.body.append(toolbar);
  const view = render(<DocumentReferenceProvider worldId={null} sourceIdentity="home" toolbar={toolbar}>
    <h1>Welcome back</h1>
  </DocumentReferenceProvider>);
  try {
    fireEvent.keyDown(window, { code: 'KeyO', altKey: true, shiftKey: true });
    const dialog = screen.getByRole('dialog', { name: 'Open document' });
    fireEvent.click(await within(dialog).findByRole('button', { name: 'Edge' }));
    expect(within(dialog).getByRole('searchbox')).toHaveFocus();
    expect(within(dialog).getByText('Searching Edge')).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole('button', { name: 'Close reference' }));
    expect(screen.getByRole('heading', { name: 'Welcome back' })).toBeInTheDocument();
    expect(within(toolbar).getByRole('button', { name: 'Open document' })).toHaveFocus();
  } finally {
    view.unmount();
    toolbar.remove();
  }
});

it('reports only complete current reads, ignoring cancelled and partial searches', async () => {
  const result = { records: [{ document_id: id, title, world_id: worldId, status: 'active',
    updated_at: '2026-12-10T00:00:00Z', kind: 'worldbuilding_source', content_status: 'committed' }] } as Awaited<ReturnType<typeof listWorkspacePageInventory>>;
  let finish!: () => void;
  vi.mocked(listWorkspacePageInventory).mockReset()
    .mockImplementationOnce((_, __, ___, record) => new Promise(resolve => {
      finish = () => { record?.(99); resolve(result); };
    }))
    .mockImplementation(async (_, __, ___, record) => { record?.(12); return result; });
  vi.mocked(listWorldPlanInventoryPage).mockReset()
    .mockImplementation(async (_, __, ___, ____, record) => {
      record?.(15);
      return { records: [] } as Awaited<ReturnType<typeof listWorldPlanInventoryPage>>;
    });
  const view = render(<DocumentTitleSearch worldId={worldId} onResultsReady={vi.fn()} />);
  try {
    const input = screen.getByRole('searchbox');
    const row = view.container.firstElementChild;
    fireEvent.change(input, { target: { value: 'old' } });
    fireEvent.change(input, { target: { value: 'current' } });
    await waitFor(() => expect(row).toHaveAttribute('data-document-search-ms'));
    await act(async () => finish());
    expect(row).toHaveAttribute('data-search-build-server-ms', '12.0');
    expect(row).toHaveAttribute('data-search-plan-server-ms', '15.0');
    vi.mocked(listWorldPlanInventoryPage).mockRejectedValueOnce(new Error('failed'));
    fireEvent.change(input, { target: { value: 'new' } });
    await screen.findByRole('button', { name: 'Retry search' });
    expect(row).not.toHaveAttribute('data-document-search-ms');
    expect(row).not.toHaveAttribute('data-search-build-server-ms');
  } finally {
    view.unmount();
  }
});

it('keeps unchanged results mounted without reformatting them during inspection', async () => {
  const updated_at = '2026-12-10T00:00:00Z';
  const record = { document_id: id, title, world_id: worldId, status: 'active', updated_at };
  vi.mocked(listWorkspacePageInventory).mockResolvedValue({
    records: [{ ...record, kind: 'worldbuilding_source', content_status: 'committed' }],
  } as Awaited<ReturnType<typeof listWorkspacePageInventory>>);
  vi.mocked(listWorldPlanInventoryPage).mockResolvedValue({
    records: [{ ...record, document_id: 'ed282c2b-90d2-4b7a-aae5-944cf1ef6062', kind: 'plan' }],
  } as Awaited<ReturnType<typeof listWorldPlanInventoryPage>>);
  const format = vi.spyOn(Date.prototype, 'toLocaleString');
  const props = { worldId, onResultsReady: vi.fn() };
  const view = render(<DocumentTitleSearch {...props} />);
  try {
    fireEvent.change(screen.getByRole('searchbox'), { target: { value: 'exchange' } });
    const links = await screen.findAllByRole('link', { name: title });
    expect(links).toHaveLength(2);
    format.mockClear();
    view.rerender(<DocumentTitleSearch {...props} visible={false} />);
    view.rerender(<DocumentTitleSearch {...props} />);
    expect(format).not.toHaveBeenCalled();
    expect(screen.getAllByRole('link', { name: title })[0]).toBe(links[0]);
    expect(screen.getByText(/^Adventure ·/)).not.toHaveTextContent('ed282c2b');
    expect(screen.getByText(/^Build page ·/)).not.toHaveTextContent(id);
  } finally {
    view.unmount();
    format.mockRestore();
  }
});

it('coalesces typing but dispatches Enter, paste and retry once without waiting', async () => {
  vi.useFakeTimers();
  const empty = { records: [], next_before_document_id: null, next_before_updated_at: null };
  const build = vi.mocked(listWorkspacePageInventory).mockReset()
    .mockRejectedValueOnce(new Error('Unavailable'))
    .mockResolvedValue({ ...empty, schema_version: 'dmb_workspace_document_registry_v1', campaign_tags: null });
  const plan = vi.mocked(listWorldPlanInventoryPage).mockReset()
    .mockResolvedValue({ ...empty, schema_version: 'dmb_workspace_document_registry_v2', scope_mode: 'world', world_id: worldId });
  const view = render(<DocumentTitleSearch worldId={worldId} onResultsReady={vi.fn()} />);
  try {
    const field = screen.getByRole('searchbox');
    fireEvent.change(field, { target: { value: 'a' } });
    fireEvent.change(field, { target: { value: 'ab' } });
    fireEvent.keyDown(field, { key: 'Enter', isComposing: true });
    vi.advanceTimersByTime(149);
    expect(build).not.toHaveBeenCalled();
    await act(async () => {
      fireEvent.keyDown(field, { key: 'Enter' });
      fireEvent.keyDown(field, { key: 'Enter' });
    });
    expect(build).toHaveBeenCalledTimes(1);
    expect(build.mock.calls[0][0].titleQuery).toBe('ab');
    fireEvent.click(screen.getByRole('button', { name: 'Retry search' }));
    expect(build).toHaveBeenCalledTimes(2);
    fireEvent.input(field, { target: { value: 'abc' }, inputType: 'insertFromPaste' });
    expect(build).toHaveBeenCalledTimes(3);
    expect(build.mock.calls[1][2]?.aborted).toBe(true);
    fireEvent.change(field, { target: { value: 'harbor' } });
    expect(build).toHaveBeenCalledTimes(4);
    fireEvent.input(field, { target: { value: 'harbors' }, inputType: 'insertText', data: 's' });
    expect(build).toHaveBeenCalledTimes(4);
    await act(async () => { await vi.advanceTimersByTimeAsync(150); });
    expect(build).toHaveBeenCalledTimes(5);
    expect(plan).toHaveBeenCalledTimes(5);
    expect(screen.getByText('No matching saved documents.')).toBeInTheDocument();
    fireEvent.change(field, { target: { value: 'harbors!' } });
    view.unmount();
    vi.advanceTimersByTime(150);
    expect(build).toHaveBeenCalledTimes(5);
  } finally {
    view.unmount();
    vi.useRealTimers();
  }
});
