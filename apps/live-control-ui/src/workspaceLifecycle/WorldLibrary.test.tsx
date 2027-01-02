import { WorldSelector } from "../selectedWorld/WorldSelector";
import { impactLabels, retainedLabels } from "./worldDeletion";
import { SignedInHome } from "../home/SignedInHome";
import { readHomeContinuation, rememberHomeContinuation } from "../home/homeContinuation";
import { forgetBuildArticle, rememberBuildArticle, readLastBuildArticle, writePendingImportDocumentIdToStorage } from "../buildSurface/buildDocumentNavigation";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import * as deletion from "./worldDeletion";
import * as api from "../api/liveApi";
import * as library from "./worldLibrary";
import WorldLibrary from "./WorldLibrary";
import { registerWorldChangeGuard } from "../selectedWorld/worldChangeGuard";

vi.mock("../chrome/AppChrome", () => ({ AppChrome: ({children}: {children: React.ReactNode}) => children }));
const account = vi.hoisted(() => ({subject: "owner"}));
vi.mock("../auth/HostedAuthGate", () => ({ useHostedAuthStatus: () => ({status:"authenticated", subject:account.subject}) }));
vi.mock("./workspaceTrashApi", () => ({ listWorkspaceTrash: async () => [] }));
vi.mock("../api/liveApi", () => ({
  apiFetch: vi.fn(), authenticatedApiFetch: vi.fn(), listWorldContainers: vi.fn(), listWorkspacePageInventory: vi.fn(), listWorldPlanInventoryPage: vi.fn(),
  workspaceDeletion: vi.fn(), listLibrarySessions: vi.fn(), listWorldThreatDrafts: vi.fn(), deleteBuildStatblock: vi.fn(),
}));
const world = { world_id: "w", name: "Willow", created_at: "2026-12-08", source_root_relpath: "w", schema_version: "dmb_world_container_record_v1" } as const;
const record = {world_id:"w", title:"Brook", status:"active", document_id:"a", kind:"worldbuilding_source"};
const page = {records:[record], next_before_document_id:null, next_before_updated_at:null};
const click = async (name: string | RegExp) => {
  const button = await screen.findByRole("button", {name});
  await act(async () => { fireEvent.click(button); });
};
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  HTMLDialogElement.prototype.close = function () { this.open = false; };
});
beforeEach(() => {
  vi.mocked(api.listWorldContainers).mockResolvedValue({ schema_version:"dmb_world_container_registry_v1",
    records:[{...world, name:"Alpine", world_id:"a"}, world] });
  vi.mocked(api.listWorldThreatDrafts).mockResolvedValue([{ world_id:"w", name:"Owl", saved_revision_id:"s", draft_id:"d", version:4 }]);
});
afterEach(() => {
  account.subject = "owner";
  localStorage.removeItem("buddy:home-continuation:owner");
  vi.restoreAllMocks();
  vi.resetAllMocks();
});

it("opens with current World first, filters Worlds, and only pages through an expanded folder", async () => {
  vi.mocked(api.listWorkspacePageInventory).mockResolvedValueOnce({...page, next_before_document_id:"a", next_before_updated_at:"t"} as never)
    .mockResolvedValueOnce({...page, records:[{...record, document_id:"b", title:"Grove"}]} as never);
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await screen.findByText("Alpine");
  expect(screen.getAllByRole("listitem")[0]).toHaveTextContent("Willow");
  expect(api.listWorkspacePageInventory).not.toHaveBeenCalled();
  await click("Pages");
  expect(await screen.findByRole("link",{name:"Brook"})).toHaveAttribute("href","/build?world=w&documentId=a");
  await click("Load more");
  expect(await screen.findByText("Grove")).toBeVisible();
  expect(api.listWorkspacePageInventory).toHaveBeenLastCalledWith({worldId:"w",status:"active"},{documentId:"a",updatedAt:"t"},expect.any(AbortSignal));
  expect(api.listLibrarySessions).not.toHaveBeenCalled();
  fireEvent.change(screen.getByRole("searchbox"), {target:{value:"ALP"}});
  expect(screen.queryByText("Grove")).toBeNull();
});

it("reuses the matching World folder through search, pagination and deletion preview", async ({ onTestFinished }) => {
  const read = vi.fn();
  const folder = vi.spyOn(library, "readFolder").mockResolvedValueOnce({
    next: { updatedAt: "t", documentId: "39" },
    items: Array.from({ length: 40 }, (_, i) => ({
      get name() { read(i); return `Page ${i}`; },
      href: `/build?world=w&documentId=${i}`,
      removal: { folder: "pages" as const, id: String(i), revision: 1 },
    })),
  }).mockRejectedValueOnce(new Error("offline")).mockResolvedValueOnce({
    items: [{ name: "Last Page", href: "/build?world=w&documentId=40" }],
  });
  onTestFinished(() => folder.mockRestore());
  vi.mocked(api.workspaceDeletion).mockResolvedValueOnce({confirmation:"stamp", scenePinCount:0});
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("Pages");
  const link = await screen.findByText("Page 39");
  read.mockClear();
  fireEvent.change(screen.getByRole("searchbox"), {target:{value:" WiLL "}});
  expect(screen.queryByText("Alpine")).toBeNull();
  expect(read).not.toHaveBeenCalled();
  await click("Load more");
  await click("Retry");
  expect(await screen.findByText("Last Page")).toBeVisible();
  expect(read).not.toHaveBeenCalled();
  await click("Delete Page 0");
  await waitFor(() => expect(screen.getByText("Delete permanently")).toBeEnabled());
  await click("Cancel");
  expect(read.mock.calls.filter(([i]) => i !== 0)).toHaveLength(0);
  expect(link).toBeVisible();
  expect(folder).toHaveBeenCalledTimes(3);
  expect(api.workspaceDeletion).toHaveBeenCalledOnce();
});

it("drops a late page after switching folders during pagination", async () => {
  let finish!: (result: typeof page) => void;
  const inventory = vi.mocked(api.listWorkspacePageInventory)
    .mockResolvedValueOnce({ ...page, next_before_document_id: "a", next_before_updated_at: "t" } as never)
    .mockImplementationOnce(() => new Promise(resolve => { finish = result => resolve(result as never); }));
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("Pages");
  await click("Load more");
  await click("Statblocks");
  expect(inventory.mock.calls[1][2]?.aborted).toBe(true);
  await act(async () => finish({ ...page, records: [{ ...record, document_id: "b", title: "Late" }] }));
  expect(await screen.findByText("Owl")).toBeVisible();
  expect(screen.queryByText(/Brook|Late/)).toBeNull();
});

it("rejects mismatched World data and preserves unsaved review guards", async () => {
  vi.mocked(api.listWorldPlanInventoryPage).mockResolvedValueOnce({ ...page, records:[{...record,kind:"plan",world_id:"a"}]} as never)
    .mockResolvedValueOnce({...page, records:[{...record,kind:"plan"}]} as never);
  const close = vi.fn();
  render(<WorldLibrary current="w" close={close} />);
  await click("Adventures");
  expect(await screen.findByRole("alert")).toHaveTextContent("Couldn’t load");
  expect(screen.queryByText("Brook")).toBeNull();
  await click("Retry");
  const link = await screen.findByRole("link",{name:"Brook"});
  expect(link).toHaveAttribute("href","/adventure?world=w&documentId=a");
  const cleanup = registerWorldChangeGuard(() => false);
  try {
    fireEvent.click(link);
    expect(close).not.toHaveBeenCalled();
    expect(screen.getByRole("status")).toHaveTextContent("Save your statblock");
  } finally { cleanup(); }
});

it("opens a specific session, without starting another one", async () => {
  const row = {world_id:"w",playable_artifact_id:"p",run_id:"r",run_revision:2,created_at:"2026-10-15",title:"Ford"};
  const next = { createdAt: row.created_at, runId: row.run_id };
  vi.mocked(api.listLibrarySessions)
    .mockResolvedValueOnce({items:[row], next})
    .mockResolvedValueOnce({items:[{...row,run_id:"older",title:"Hill"}], next:undefined});
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("Sessions");
  await click("Load more");
  expect(await screen.findByRole("link",{name:/Hill/})).toHaveAttribute("href","/adventure?world=w&run=older&mode=run");
  expect(api.listLibrarySessions).toHaveBeenLastCalledWith("w", expect.any(AbortSignal), next);
  expect(screen.queryByRole("button",{name:"Load more"})).toBeNull();
  expect(await screen.findByRole("link",{name:/Ford/})).toHaveAttribute("href","/adventure?world=w&run=r&mode=run");
});

it("requires confirmation and pins the exact World, draft and version", async () => {
  rememberHomeContinuation("owner", "Willow", "/statblock?world=w&draft=d&revision=old");
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("Statblocks");
  expect(await screen.findByRole("link",{name:/Owl.*Original revision/})).toHaveAttribute("href","/build?world=w&draft=d&revision=s");
  await click("Delete Owl");
  expect(screen.getByRole("heading",{name:/Permanently delete/})).toHaveTextContent("Owl");
  await click("Cancel");
  expect(api.deleteBuildStatblock).not.toHaveBeenCalled();
  await click("Delete Owl");
  await click("Delete permanently");
  await waitFor(() => expect(api.deleteBuildStatblock).toHaveBeenCalledWith("w","d",4));
  expect(await screen.findByText("Deleted Owl.")).toBeVisible();
  expect(readHomeContinuation("owner")?.href).toBe("/build?world=w");
  expect(screen.getByText("Empty folder")).toBeVisible();
  expect(screen.getByRole("button", { name: "Statblocks" })).toHaveFocus();
});

it("retains the exact retry after the server drops the draft from its list", async () => {
  vi.mocked(api.deleteBuildStatblock).mockRejectedValueOnce(new Error("Connection lost"));
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("Statblocks");
  await click("Delete Owl");
  vi.mocked(api.listWorldThreatDrafts).mockResolvedValue([]);
  await click("Delete permanently");
  expect(await screen.findByText(/Deletion could not be confirmed/)).toBeVisible();
  await click("Retry permanent deletion");
  expect(await screen.findByText("Deleted Owl.")).toBeVisible();
  expect(screen.getByText("Empty folder")).toBeVisible();
  expect(screen.getByRole("button", { name: "Statblocks" })).toHaveFocus();
  expect(vi.mocked(api.deleteBuildStatblock).mock.calls).toEqual([["w","d",4],["w","d",4]]);
});

it("leaves the library mounted when Escape closes its nested Trash dialog", async () => {
  const close = vi.fn();
  render(<WorldLibrary current="w" close={close} />);
  await click("Trash");
  const trash = await screen.findByRole("dialog",{ name: "World Trash" });
  fireEvent(trash, new Event("cancel",{ cancelable:true }));
  expect(close).not.toHaveBeenCalled();
  expect(screen.getByRole("dialog",{ name: "World library" })).toBeVisible();
});

async function selectSession(title: string | null = null) {
  vi.mocked(api.listLibrarySessions).mockResolvedValue({items:[
    {world_id:"w", title, run_id:"s", run_revision:3, playable_artifact_id:"p", created_at:"2026-12-08"}
  ], next:undefined});
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("Sessions");
  await click(/Delete Session/);
}

it.each([null, "Session Brook"])("resumes only an active source after confirmed session deletion (%s)", async title => {
  rememberHomeContinuation("owner", "Willow", "/adventure?world=w&mode=run&run=s&card=c");
  vi.mocked(api.workspaceDeletion).mockResolvedValueOnce({confirmation:"stamp", scenePinCount:0}).mockResolvedValueOnce({confirmation:"", scenePinCount:0});
  await selectSession(title);
  const button = await screen.findByText("Delete permanently");
  await waitFor(() => expect(button).toBeEnabled());
  expect(api.workspaceDeletion).toHaveBeenCalledTimes(1);
  fireEvent.click(button);
  await screen.findByText(/^Deleted Session/);
  expect(readHomeContinuation("owner")?.href).toBe(title ? "/adventure?world=w&documentId=p" : "/adventure?world=w");
  expect(api.workspaceDeletion).toHaveBeenLastCalledWith("w","sessions","s",3,{confirmation:"stamp"});
});

it("blocks a changed session and cancels without deleting", async () => {
  vi.mocked(api.workspaceDeletion).mockRejectedValueOnce(new Error("changed"));
  await selectSession();
  await screen.findByText(/Cannot confirm/);
  expect(screen.getByText("Delete permanently")).toBeDisabled();
  await click("Cancel");
  expect(api.workspaceDeletion).toHaveBeenCalledTimes(1);
});

it("discards the approval after an uncertain session delete", async () => {
  rememberHomeContinuation("owner", "Willow", "/adventure?world=w&mode=run&run=s");
  vi.mocked(api.workspaceDeletion).mockResolvedValueOnce({confirmation:"stamp", scenePinCount:0}).mockRejectedValueOnce(new Error("conflict"));
  await selectSession();
  await waitFor(() => expect(screen.getByText("Delete permanently")).toBeEnabled());
  await click("Delete permanently");
  await screen.findByText(/Reopen Sessions/);
  expect(readHomeContinuation("owner")?.href).toBe("/adventure?world=w&mode=run&run=s");
  const folder = screen.getByRole("button", { name: "Sessions" });
  expect(folder).toHaveFocus();
  expect(folder).toHaveAttribute("aria-expanded", "false");
  await click("Sessions");
  expect(api.listLibrarySessions).toHaveBeenCalledTimes(2);
  expect(screen.queryByText("Retry permanent deletion")).toBeNull();
  expect(api.workspaceDeletion).toHaveBeenCalledTimes(2);
});

it("confirms only the selected Adventure and names the data retained", async () => {
  rememberHomeContinuation("owner", "Willow", "/adventure?world=w&documentId=a&card=c");
  vi.mocked(api.listWorldPlanInventoryPage).mockResolvedValue({...page, records:[
    {...record, kind:"plan", revision:5}
  ]} as never);
  vi.mocked(api.workspaceDeletion).mockResolvedValueOnce({confirmation:"stamp", scenePinCount:2}).mockResolvedValueOnce({confirmation:"", scenePinCount:0});
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("Adventures");
  await click("Delete Brook");
  await screen.findByText(/Chats and shared media/);
  await waitFor(() => expect(screen.getByText("Delete permanently")).toBeEnabled());
  expect(screen.getByText("Deletes 2 private card cues.")).toBeVisible();
  expect(api.workspaceDeletion).toHaveBeenCalledTimes(1);
  await click("Delete permanently");
  await screen.findByText("Deleted Brook.");
  expect(readHomeContinuation("owner")?.href).toBe("/adventure?world=w");
  expect(api.workspaceDeletion).toHaveBeenLastCalledWith("w","adventures","a",5,{confirmation:"stamp"});
});

it.each(["mode=run&plan=%20a%20", "documentId=a"])("protects the open Adventure at %s", async query => {
  const previous = window.location.href;
  try {
    history.replaceState(null, "", "/adventure?world=w&" + query);
    vi.mocked(api.listWorldPlanInventoryPage).mockResolvedValue({...page, records:[
      {...record, kind:"plan", revision:5}
    ]} as never);
    render(<WorldLibrary current="w" close={vi.fn()} />);
    await click("Adventures");
    await click("Delete Brook");
    await screen.findByText(/Leave this Adventure/);
    expect(screen.getByText("Delete permanently")).toBeDisabled();
    expect(api.workspaceDeletion).not.toHaveBeenCalled();
  } finally {
    history.replaceState(null, "", previous);
  }
});

it("refuses a permanent delete if a pending local write appears after preview", async () => {
  vi.mocked(api.listWorldPlanInventoryPage).mockResolvedValue({...page, records:[
    {...record, kind:"plan", revision:5}
  ]} as never);
  vi.mocked(api.workspaceDeletion).mockResolvedValueOnce({confirmation:"stamp", scenePinCount:0});
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("Adventures");
  await click("Delete Brook");
  await waitFor(() => expect(screen.getByText("Delete permanently")).toBeEnabled());
  const key = "dmb:world-plan-local-draft:v2:w";
  try {
    localStorage.setItem(key, JSON.stringify({document_id:"a", pending_write:{phase:"commit"}}));
    await click("Delete permanently");
    await screen.findByText(/resolve local edits/);
    expect(api.workspaceDeletion).toHaveBeenCalledTimes(1);
    expect(screen.getByText("Delete permanently")).toBeDisabled();
  } finally {
    localStorage.removeItem(key);
  }
});

it("updates mounted Home and persisted Continue only after confirming Page deletion", async () => {
  vi.mocked(api.listWorkspacePageInventory).mockResolvedValue({...page, records:[{...record,revision:7}]} as never);
  vi.mocked(api.workspaceDeletion).mockResolvedValueOnce({confirmation:"cancelled", scenePinCount:0}).mockResolvedValueOnce({confirmation:"checked", scenePinCount:0}).mockResolvedValueOnce({confirmation:"", scenePinCount:0});
  const href = "/build?world=w&documentId=a";
  rememberHomeContinuation("owner", "Willow", href);
  rememberBuildArticle("w", "a");
  rememberBuildArticle("other", "a");
  const home = <SignedInHome createWorld={false} requestedWorldId={null} />;
  const mounted = render(home);
  const continuation = () => screen.getByRole("link", {name:"Continue Willow"});
  expect(continuation()).toHaveAttribute("href", href);
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("Pages");
  await click("Delete Brook");
  await waitFor(() => expect(screen.getByText("Delete permanently")).toBeEnabled());
  expect(continuation()).toHaveAttribute("href", href);
  await click("Cancel");
  expect(continuation()).toHaveAttribute("href", href);
  expect(readHomeContinuation("owner")?.href).toBe(href);
  await click("Delete Brook");
  await screen.findByText(/Published graph data/);
  await waitFor(() => expect(screen.getByText("Delete permanently")).toBeEnabled());
  await click("Delete permanently");
  await screen.findByText("Deleted Brook.");
  expect(readLastBuildArticle("w")).toBeNull();
  expect(continuation()).toHaveAttribute("href", "/build?world=w");
  mounted.unmount();
  render(home);
  expect(continuation()).toHaveAttribute("href", "/build?world=w");
  expect(readLastBuildArticle("other")).toBe("a");
  forgetBuildArticle("other","a");
  expect(api.workspaceDeletion).toHaveBeenLastCalledWith("w","pages","a",7,{confirmation:"checked"});
});

it.each([true,false])("protects a pending Page import before or after preview (%s)", async early => {
  vi.mocked(api.listWorkspacePageInventory).mockResolvedValue({...page, records:[{...record,revision:7}]} as never);
  vi.mocked(api.workspaceDeletion).mockResolvedValueOnce({confirmation:"checked", scenePinCount:0});
  writePendingImportDocumentIdToStorage(early ? "a" : "unrelated");
  try {
    render(<WorldLibrary current="w" close={vi.fn()} />);
    await click("Pages");
    await click("Delete Brook");
    if (!early) {
      await waitFor(() => expect(screen.getByText("Delete permanently")).toBeEnabled());
      writePendingImportDocumentIdToStorage("a");
      await click("Delete permanently");
    }
    await screen.findByText(/Finish the pending import/);
    expect(screen.getByText("Delete permanently")).toBeDisabled();
    expect(api.workspaceDeletion).toHaveBeenCalledTimes(early ? 0 : 1);
  } finally {
    writePendingImportDocumentIdToStorage(null);
  }
});

it("renders the first 100 PDFs without requesting the next page and retries only that page", async () => {
  const pdf = (n:number) => ({
    source_revision_id:"rev-"+String(n).padStart(3,"0"), content_sha256:String(n).padStart(8,"0"), created_at:"2026-12-12",
  });
  const result = (documents:ReturnType<typeof pdf>[], next:string|null) =>
    ({response: Response.json({documents, next})} as Awaited<ReturnType<typeof api.authenticatedApiFetch>>);
  const fetch = vi.mocked(api.authenticatedApiFetch)
    .mockResolvedValueOnce(result(Array.from({length:100}, (_,i) => pdf(i)), "rev-099"))
    .mockRejectedValueOnce(new Error("offline"))
    .mockResolvedValueOnce(result([pdf(100)], null));
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("PDFs");
  await screen.findByText("PDF · 2026-12-12 · 00000099");
  expect(fetch).toHaveBeenCalledTimes(1);
  await click("Load more");
  await click("Retry");
  const last = await screen.findByText("PDF · 2026-12-12 · 00000100");
  expect(last).toHaveAttribute("href", "/build?world=w&pdf=rev-100");
  expect(screen.getAllByText(/^PDF ·/)).toHaveLength(101);
  expect(fetch.mock.calls.map(([path]) => path.split("?")[1])).toEqual(["after=", "after=rev-099","after=rev-099"]);
  expect(screen.queryByText("Load more")).toBeNull();
});

it.each([
  ["Pages", "/build?world=w&documentId=a", "Page"],
  ["Adventures", "/adventure?world=w&mode=run&plan=%20A%20", "Adventure"],
  ["Sessions", "/adventure?world=w&run=s", "session"],
])("rechecks the open route before committing deletion from %s", async (folder, route, label) => {
  const previous = window.location.href;
  vi.mocked(api.workspaceDeletion).mockResolvedValue({confirmation:"stamp", scenePinCount:0});
  try {
    if (folder === "Sessions") {
      await selectSession();
    } else {
      const pages = folder === "Pages";
      const inventory = pages ? api.listWorkspacePageInventory : api.listWorldPlanInventoryPage;
      vi.mocked(inventory).mockResolvedValue({ ...page, records: [
        { ...record, kind: pages ? "worldbuilding_source" : "plan", revision: 5 },
      ] } as never);
      render(<WorldLibrary current="w" close={vi.fn()} />);
      await click(folder);
      await click("Delete Brook");
    }
    const button = screen.getByText("Delete permanently");
    await waitFor(() => expect(button).toBeEnabled());
    history.replaceState(null, "", route);
    fireEvent.click(button);
    expect(api.workspaceDeletion).toHaveBeenCalledTimes(1);
    expect(screen.getByText(`Leave this ${label} before deleting it.`)).toBeVisible();
    expect(button).toBeDisabled();
  } finally {
    history.replaceState(null, "", previous);
  }
});

it("keeps the folder and cursor after deleting a Page at the pagination boundary", async () => {
  const inventory = vi.mocked(api.listWorkspacePageInventory);
  inventory.mockResolvedValueOnce({
    records: [{ ...record, revision: 1 }], next_before_document_id: "a", next_before_updated_at: "t",
  } as never).mockResolvedValueOnce({
    ...page, records: [{ ...record, document_id: "b", title: "Grove", revision: 2 }],
  } as never);
  vi.mocked(api.workspaceDeletion).mockResolvedValueOnce({confirmation:"stamp", scenePinCount:0}).mockResolvedValueOnce({confirmation:"", scenePinCount:0});
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("Pages");
  await click("Delete Brook");
  await click("Delete permanently");
  expect(screen.queryByText("Brook")).toBeNull();
  expect(screen.getByRole("button", {name: "Pages"})).toHaveAttribute("aria-expanded", "true");
  expect(inventory).toHaveBeenCalledTimes(1);
  await click("Load more");
  expect(await screen.findByText("Grove")).toBeVisible();
  expect(inventory).toHaveBeenLastCalledWith({worldId:"w",status:"active"}, {documentId:"a",updatedAt:"t"}, expect.any(AbortSignal));
});

it("keeps other Worlds open across consecutive deletions and focuses neighboring entries", async () => {
  const drafts = vi.mocked(api.listWorldThreatDrafts);
  drafts.mockImplementation(async worldId => ["Owl", "Finch"].map(name => ({
    world_id: worldId, name: worldId + name, saved_revision_id: "s", draft_id: name, version: 4,
  })));
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("Statblocks");
  await click("Delete wOwl");
  await click("Delete permanently");
  expect(screen.getByRole("link", {name:/wFinch/})).toHaveFocus();
  await click("Alpine");
  fireEvent.click(screen.getAllByRole("button", {name:"Statblocks"})[1]);
  await click("Delete aFinch");
  await click("Delete permanently");
  expect(screen.getByRole("link", {name:/aOwl/})).toHaveFocus();
  expect(screen.getByRole("link", {name:/wFinch/})).toBeVisible();
  expect(screen.queryByRole("link", {name:/wOwl|aFinch/})).toBeNull();
  expect(drafts).toHaveBeenCalledTimes(2);
});

it("reloads the affected folder after cancelling an uncertain statblock retry", async () => {
  vi.mocked(api.deleteBuildStatblock).mockRejectedValueOnce(new Error("Lost response"));
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("Statblocks");
  await click("Delete Owl");
  await click("Delete permanently");
  await screen.findByText("Retry permanent deletion");
  await click("Cancel");
  expect(screen.getByRole("button", {name: "Statblocks"})).toHaveFocus();
  vi.mocked(api.listWorldThreatDrafts).mockResolvedValue([]);
  await click("Statblocks");
  expect(await screen.findByText("Empty folder")).toBeVisible();
  expect(api.listWorldThreatDrafts).toHaveBeenCalledTimes(2);
});

it("selects matching Worlds without opening folders and shows hidden selections", async () => {
  render(<WorldLibrary current="w" close={vi.fn()} />);
  const alpine = await screen.findByRole("checkbox", {name: "Select Alpine"});
  fireEvent.click(alpine);
  expect(screen.getByRole("button", {name: "Alpine"})).toHaveAttribute("aria-expanded", "false");
  const search = screen.getByRole("searchbox");
  fireEvent.change(search, {target:{value:"Will"}});
  expect(screen.getByText("1 selected · 1 outside this view")).toBeVisible();
  await click("Select all matching");
  expect(screen.getByText("2 selected · 1 outside this view")).toBeVisible();
  await click("Deselect all matching");
  fireEvent.change(search, {target:{value:""}});
  expect(screen.getByRole("checkbox", {name:"Select Alpine"})).toBeChecked();
  await click("Clear selection");
  expect(screen.getByRole("checkbox", {name:"Select Alpine"})).not.toBeChecked();
  expect(api.listWorldContainers).toHaveBeenCalledTimes(1);
  expect(api.listWorkspacePageInventory).not.toHaveBeenCalled();
  expect(api.listLibrarySessions).not.toHaveBeenCalled();
});

it("drops the old account's query and selection before replacement Worlds arrive", async () => {
  const close = vi.fn();
  const view = render(<WorldLibrary current="w" close={close} />);
  fireEvent.click(await screen.findByRole("checkbox", {name: "Select Willow"}));
  fireEvent.change(screen.getByRole("searchbox"), {target:{value:"Will"}});
  expect(screen.getByText("1 selected")).toBeVisible();
  vi.mocked(api.listWorldContainers).mockReturnValueOnce(new Promise(() => {}));
  account.subject = "replacement";
  view.rerender(<WorldLibrary current="w" close={close} />);
  expect(screen.getByText("Loading Worlds…")).toBeVisible();
  expect(screen.queryByText(/Willow/)).toBeNull();
  expect(screen.getByRole("searchbox")).toHaveValue("");
  expect(screen.queryByText("1 selected")).toBeNull();
  expect(screen.queryByRole("button", {name:"Clear selection"})).toBeNull();
});

it("reads selected Worlds only on review and discards stale counts on selection change", async () => {
  const counts = {pages:2,adventures:0,runbooks:0,saved_versions:3,sessions:0,encounters:0,conversations:1,turns:7};
  const reply = (data:unknown) => ({response:Response.json(data)} as Awaited<ReturnType<typeof api.authenticatedApiFetch>>);
  const fetch = vi.mocked(api.authenticatedApiFetch).mockResolvedValueOnce(reply({a:counts}))
    .mockRejectedValueOnce(new Error("offline"));
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await screen.findByRole("checkbox",{name:"Select Alpine"});
  await click("Select all matching");
  expect(fetch).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("2 selected"));
  expect(await screen.findByText("Pages 2 · Saved versions 3 · Conversations 1 · Turns 7")).toBeVisible();
  expect(screen.getByText("Counts unavailable")).toBeVisible();
  expect(fetch).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("checkbox",{name:"Select Willow"}));
  expect(screen.queryByText(/Pages 2/)).toBeNull();
  expect(await screen.findByText("Counts unavailable")).toBeVisible();
  expect(JSON.parse(String(fetch.mock.calls[1][1]?.body))).toEqual({world_ids:["a"]});
});

it("keeps independent counts when a 65-World selection crosses the batch limit", async () => {
  const records = Array.from({length:65},(_,i)=>({...world,name:"Group "+i,world_id:"world-"+i}));
  vi.mocked(api.listWorldContainers).mockResolvedValueOnce({schema_version:"dmb_world_container_registry_v1",records});
  const fetch = vi.mocked(api.authenticatedApiFetch).mockRejectedValueOnce(new Error("gateway"))
    .mockImplementationOnce(async (_,init)=>{
      const {world_ids} = JSON.parse(String(init?.body));
      return {response:Response.json({[world_ids[0]]:{pages:0,adventures:0,runbooks:0,saved_versions:0,sessions:0,encounters:0,conversations:0,turns:0}})} as Awaited<ReturnType<typeof api.authenticatedApiFetch>>;
    });
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await screen.findByRole("checkbox",{name:"Select Group 0"});
  await click("Select all matching");
  fireEvent.click(screen.getByText("65 selected"));
  expect(await screen.findByText("No items in these categories")).toBeVisible();
  expect(screen.getAllByText("Counts unavailable")).toHaveLength(64);
  expect(fetch.mock.calls.map(([,init])=>JSON.parse(String(init?.body)).world_ids.length)).toEqual([64,1]);
});

it("groups by encoded bytes and requests each selected ID exactly once", async () => {
  const records = Array.from({length:50},(_,i)=>({...world,name:"Group "+i,world_id:"界".repeat(32)+i}));
  vi.mocked(api.listWorldContainers).mockResolvedValueOnce({schema_version:"dmb_world_container_registry_v1",records});
  const fetch = vi.mocked(api.authenticatedApiFetch).mockImplementation(async ()=>
    ({response:Response.json({})} as Awaited<ReturnType<typeof api.authenticatedApiFetch>>));
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await screen.findByRole("checkbox",{name:"Select Group 0"});
  await click("Select all matching");
  fireEvent.click(screen.getByText("50 selected"));
  expect(await screen.findAllByText("Counts unavailable")).toHaveLength(50);
  const bodies = fetch.mock.calls.map(([,init])=>String(init?.body));
  for (const body of bodies) expect(new TextEncoder().encode(body).length).toBeLessThanOrEqual(4096);
  expect(bodies.flatMap(body=>JSON.parse(body).world_ids).sort()).toEqual(records.map(r=>r.world_id).sort());
});

it("cancels a pending review and ignores a late response after reopening", async () => {
  type Reply = Awaited<ReturnType<typeof api.authenticatedApiFetch>>;
  let resolve!: (value: Reply)=>void;
  const fetch = vi.mocked(api.authenticatedApiFetch).mockReturnValueOnce(new Promise<Reply>(done=>{resolve=done;}))
    .mockResolvedValueOnce({response:Response.json({})} as Reply);
  render(<WorldLibrary current="w" close={vi.fn()} />);
  fireEvent.click(await screen.findByRole("checkbox",{name:"Select Alpine"}));
  const toggle = screen.getByText("1 selected");
  fireEvent.click(toggle);
  await screen.findByText("Counting saved work…");
  fireEvent.click(toggle);
  await waitFor(()=>expect(fetch.mock.calls[0][1]?.signal?.aborted).toBe(true));
  fireEvent.click(toggle);
  await screen.findByText("Counts unavailable");
  await act(async()=>resolve({response:Response.json({a:{pages:7,adventures:0,runbooks:0,saved_versions:0,sessions:0,encounters:0,conversations:0,turns:0}})} as Reply));
  expect(screen.getByText("Counts unavailable")).toBeVisible();
  expect(screen.queryByText("Pages 7")).toBeNull();
});


function enableDeletion() {
  vi.spyOn(deletion, "discoverDeletions").mockResolvedValue([]);
  vi.mocked(api.listWorldContainers).mockResolvedValue({schema_version:"dmb_world_container_registry_v1",
    records:[{...world, name:"Alpine", world_id:"a"}, world], deletion_available:true});
}
const deletionResponse = (body: object) => ({response:Response.json(body), csrf:null, requestEpoch:0});
const worldReview = () => {
  const protectedCounts = Object.fromEntries(Object.keys(retainedLabels).map(key => [key, 0]));
  const affected = {...Object.fromEntries(Object.keys(impactLabels).map(key => [key, 0])),pages:2};
  return {eligible:{confirmation:"b".repeat(64), totals:{...affected,pages:4},
    worlds:["a","w"].map((world_id,i)=>({world_id, name:i ? "Willow" : "Alpine", operation_id:crypto.randomUUID(),
      affected, protected:{...protectedCounts,objects:1}}))},unavailable:[]};
};

it("keeps deletion hidden without the hosted provider", async () => {
  render(<WorldLibrary close={vi.fn()} />);
  await click("Select all matching");
  expect(screen.getByText("2 selected")).toBeVisible();
  expect(screen.queryByText("Review deletion")).toBeNull();
});

it("counts the Worlds themselves even when there is no additional content", async () => {
  enableDeletion();
  const review = worldReview();
  review.eligible.totals.pages = 0;
  for (const item of review.eligible.worlds) {
    item.affected.pages = 0;
    item.protected.objects = 0;
  }
  vi.mocked(api.authenticatedApiFetch).mockResolvedValueOnce(deletionResponse(review));
  render(<WorldLibrary close={vi.fn()} />);
  await click("Select all matching");
  await click("Review deletion");
  expect((await screen.findByText("Total impact")).parentElement).toHaveTextContent("Total impact · 2 Worlds");
  expect(screen.getAllByText("Delete this World")).toHaveLength(2);
  expect(screen.queryByText(/Keep shared|· None/)).toBeNull();
  await click("Cancel");
  expect(screen.getByText("2 selected")).toBeVisible();
});

it("reviews hidden Worlds and recovers only the unfinished original operation after reopening", async () => {
  enableDeletion();
  const review = worldReview();
  const request = vi.mocked(api.authenticatedApiFetch)
    .mockResolvedValueOnce(deletionResponse(review))
    .mockResolvedValueOnce(deletionResponse({a:"complete",w:"finish_local"}))
    .mockResolvedValueOnce(deletionResponse({w:"complete"}));
  const drawer = render(<WorldLibrary close={vi.fn()} />);
  await click("Select all matching");
  fireEvent.change(screen.getByRole("searchbox"), {target:{value:"Alpine"}});
  await click("Review deletion");
  expect(await screen.findByText(/Pages 4/)).toBeVisible();
  expect(screen.getAllByText(/Keep shared · Graph objects 1/)).toHaveLength(2);
  await click("Delete 2 Worlds permanently");
  expect(await screen.findByText("Local cleanup pending")).toBeVisible();
  drawer.unmount();
  account.subject = "other";
  const other = render(<WorldLibrary close={vi.fn()} />);
  await screen.findByText("Alpine");
  expect(screen.queryByText(/Check pending/)).toBeNull();
  other.unmount();
  account.subject = "owner";
  render(<WorldLibrary close={vi.fn()} />);
  await click("Check pending deletions (1)");
  expect(screen.getByText("Willow", {selector:"strong"})).toBeVisible();
  await click("Check pending deletions");
  expect(await screen.findByText("Deleted")).toBeVisible();
  await click("Done");
  expect(screen.queryByText(/Check pending/)).toBeNull();
  expect(request).toHaveBeenCalledTimes(3);
  expect(JSON.parse(String(request.mock.calls[2][1]?.body))).toEqual({
    action:"recover",world_ids:["w"],operation_ids:[review.eligible.worlds[1].operation_id]});
});

it("cancels without submitting and refuses to send if recovery storage fails", async () => {
  enableDeletion();
  const request = vi.mocked(api.authenticatedApiFetch).mockImplementation(async () => deletionResponse(worldReview()));
  render(<WorldLibrary close={vi.fn()} />);
  await click("Select all matching");
  await click("Review deletion");
  await click("Cancel");
  expect(request).toHaveBeenCalledTimes(1);
  await click("Review deletion");
  const write = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw Error("quota"); });
  try {
    await click("Delete 2 Worlds permanently");
    expect(await screen.findAllByText(/Skipped. Enable session/)).toHaveLength(2);
    expect(request).toHaveBeenCalledTimes(2);
  } finally { write.mockRestore(); }
});

it("announces each removal once when confirmation crosses the group limit", async () => {
  const records = Array.from({length:65}, (_,i)=>({...world, world_id:"w"+i, name:"World "+i}));
  vi.mocked(api.listWorldContainers).mockResolvedValue({schema_version:"dmb_world_container_registry_v1",
    records, deletion_available:true});
  const reported: string[] = [];
  const observe = (event: Event) => reported.push((event as CustomEvent).detail.worldId);
  window.addEventListener("dmb:workspace-inventory-changed", observe);
  try {
    vi.mocked(api.authenticatedApiFetch).mockImplementation(async (_, init) => {
      const {world_ids, action} = JSON.parse(String(init?.body)) as {world_ids:string[],action:string};
      if (action === "pending") return deletionResponse({subject:"owner",operations:[]});
      if (action === "confirm") return deletionResponse(Object.fromEntries(world_ids.map(id => [id,"complete"])));
      const sample = worldReview().eligible;
      return deletionResponse({unavailable:[],eligible:{...sample,totals:{...sample.totals,pages:2*world_ids.length},
        worlds:world_ids.map(world_id=>({...sample.worlds[0], world_id, operation_id:crypto.randomUUID()}))}});
    });
    render(<WorldLibrary close={vi.fn()} />);
    await click("Select all matching");
    await click("Review deletion");
    await click("Delete 65 Worlds permanently");
    await screen.findByText("Deletion results");
    expect(reported.sort()).toEqual(records.map(w=>w.world_id).sort());
  } finally { window.removeEventListener("dmb:workspace-inventory-changed", observe); }
});

it("requires proof before allowing fresh review after an undelivered confirmation", async () => {
  enableDeletion();
  const request = vi.mocked(api.authenticatedApiFetch)
    .mockResolvedValueOnce(deletionResponse(worldReview()))
    .mockRejectedValueOnce(new Error("lost before dispatch"))
    .mockResolvedValueOnce(deletionResponse({a:"unavailable",w:"not_started"}))
    .mockResolvedValueOnce(deletionResponse({a:"not_started"}))
    .mockResolvedValueOnce(deletionResponse(worldReview()));
  render(<WorldLibrary close={vi.fn()} />);
  await click("Select all matching");
  await click("Review deletion");
  await click("Delete 2 Worlds permanently");
  await click("Check pending deletions");
  expect(await screen.findByText(/Deletion did not start/)).toBeVisible();
  await click("Done");
  expect(screen.queryByText("Review deletion")).toBeNull();
  await click("Check pending deletions (1)");
  await click("Check pending deletions");
  await click("Done");
  await click("Review deletion");
  expect(await screen.findByRole("button",{name:"Delete 2 Worlds permanently"})).toBeVisible();
  expect(request.mock.calls.map(([,init]) => JSON.parse(String(init?.body)).action))
    .toEqual(["preview","confirm","recover","recover","preview"]);
});

it("clears only removed destinations and refreshes the catalog once per group", async () => {
  enableDeletion();
  rememberHomeContinuation("owner", "Willow", "/build?world=w&documentId=x");
  rememberHomeContinuation("neighbor", "Willow", "/build?world=w&documentId=y");
  rememberBuildArticle("w","x");
  rememberBuildArticle("a","z");
  const removed = [
    "dmb:world-question:v1:user%3Aowner:w",
    "dmb:world-question:v1:user%3Aowner:w:retained:copy",
    "dmb:world-question:v2:user%3Aowner:w:turn:retained:copy",
    'buddy.discussion.v1:["user:owner","w"]:turn',
  ];
  const pending = "dmb:world-question:v2:user%3Aowner:a:turn";
  const untouched = [
    "dmb:world-question:v1:user%3Aowner:west",
    "dmb:world-question:v2:user%3Aowner:w%3Aextra:turn",
    'buddy.discussion.v1:["user:neighbor","w"]:turn',
    "dmb:world-question:v2:user%3Aneighbor:w:turn",
  ];
  for (const key of [...removed, pending, ...untouched]) localStorage.setItem(key, "saved");
  vi.mocked(api.authenticatedApiFetch).mockResolvedValueOnce(deletionResponse(worldReview()))
    .mockResolvedValueOnce(deletionResponse({w:"finish_files", a:"finish_local"}))
    .mockResolvedValueOnce(deletionResponse({w:"complete", a:"complete"}));
  const refresh = vi.fn();
  window.addEventListener("dmb:world-catalog-changed", refresh);
  try {
    render(<SignedInHome createWorld={false} requestedWorldId={null} />);
    expect(screen.getByRole("link",{name:"Continue Willow"})).toBeVisible();
    render(<WorldLibrary close={vi.fn()} />);
    await click("Select all matching");
    await click("Review deletion");
    const stale = {schema_version:"dmb_world_container_registry_v1" as const,
      records:[world,{...world, name:"Alpine", world_id:"a"}]};
    let settle!: (value:typeof stale) => void;
    vi.mocked(api.listWorldContainers)
      .mockResolvedValueOnce(stale)
      .mockReturnValueOnce(new Promise(resolve => { settle = resolve; }))
      .mockResolvedValueOnce({...stale,records:[stale.records[1]]})
      .mockResolvedValueOnce({...stale,records:[]});
    render(<WorldSelector />);
    await click("World: Choose");
    expect(await screen.findByRole("button",{name:"Willow"})).toBeVisible();
    act(() => { window.dispatchEvent(new Event("dmb:world-catalog-changed")); });
    refresh.mockClear();
    await click("Delete 2 Worlds permanently");
    expect(await screen.findByRole("button",{name:"Alpine"})).toBeVisible();
    await act(async () => settle(stale));
    expect(screen.queryByRole("button",{name:"Willow"})).toBeNull();
    expect(screen.getByRole("button",{name:"Alpine"})).toBeVisible();
    expect(await screen.findByText("Local cleanup pending")).toBeVisible();
    expect(screen.queryByRole("link",{name:"Continue Willow"})).toBeNull();
    expect(readHomeContinuation("neighbor")?.worldId).toBe("w");
    expect(readLastBuildArticle("w")).toBeNull();
    expect(readLastBuildArticle("a")).toBe("z");
    for (const key of removed) expect(localStorage.getItem(key)).toBeNull();
    expect(localStorage.getItem(pending)).toBe("saved");
    expect(refresh).toHaveBeenCalledTimes(1);
    await click("Check pending deletions");
    expect(localStorage.getItem(pending)).toBeNull();
    for (const key of untouched) expect(localStorage.getItem(key)).toBe("saved");
    expect(readLastBuildArticle("a")).toBeNull();
    expect(refresh).toHaveBeenCalledTimes(2);
  } finally {
    for (const key of [...removed, pending, ...untouched]) localStorage.removeItem(key);
    window.removeEventListener("dmb:world-catalog-changed", refresh);
    localStorage.removeItem("buddy:home-continuation:neighbor");
  }
});

it("finds owner cleanup without a local record or catalog row and never submits automatically", async () => {
  enableDeletion();
  const id = crypto.randomUUID();
  vi.mocked(deletion.discoverDeletions).mockRejectedValueOnce(Error("offline"))
    .mockResolvedValueOnce([{world_id:"gone",operation_id:id}]);
  const request = vi.mocked(api.authenticatedApiFetch).mockResolvedValueOnce(deletionResponse({gone:"complete"}));
  render(<WorldLibrary close={vi.fn()} />);
  await click("Select all matching");
  await screen.findByRole("alert");
  expect(screen.queryByText("Review deletion")).toBeNull();
  await click("Retry check");
  await click("Check pending deletions (1)");
  expect(screen.getByText("gone")).toBeVisible();
  expect(request).not.toHaveBeenCalled();
  await click("Check pending deletions");
  expect(await screen.findByText("Deleted")).toBeVisible();
  expect(request).toHaveBeenCalledTimes(1);
  expect(JSON.parse(String(request.mock.calls[0][1]?.body))).toEqual({
    action:"recover",world_ids:["gone"],operation_ids:[id]});
  await click("Done");
  expect(screen.queryByText(/Check pending deletions/)).toBeNull();
});

it("finishes catalog removal when browser request cleanup is denied", async () => {
  enableDeletion();
  vi.mocked(deletion.discoverDeletions).mockResolvedValue([{world_id:"w", operation_id:crypto.randomUUID()}]);
  vi.mocked(api.authenticatedApiFetch).mockResolvedValueOnce(deletionResponse({w:"complete"}));
  const key = "dmb:world-question:v1:user%3Aowner:w";
  localStorage.setItem(key, "saved");
  const refresh = vi.fn();
  window.addEventListener("dmb:world-catalog-changed", refresh);
  const remove = Storage.prototype.removeItem;
  const denied = vi.spyOn(Storage.prototype, "removeItem").mockImplementation(function(this: Storage, name) {
    if (this === localStorage && name === key) throw new DOMException("Denied", "SecurityError");
    remove.call(this, name);
  });
  try {
    render(<WorldLibrary close={vi.fn()} />);
    await click("Check pending deletions (1)");
    await click("Check pending deletions");
    await click("Done");
    expect(denied).toHaveBeenCalledWith(key);
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(await screen.findByRole("checkbox", {name:"Select Alpine"})).toBeVisible();
    expect(screen.queryByRole("checkbox", {name:"Select Willow"})).toBeNull();
  } finally {
    denied.mockRestore();
    localStorage.removeItem(key);
    window.removeEventListener("dmb:world-catalog-changed", refresh);
  }
});

it("defers peer catalog refresh during review and retains only still listed selections", async () => {
  enableDeletion();
  const channel = {onmessage: (_event: {data: unknown}) => {}, close: vi.fn(), postMessage: vi.fn()};
  vi.stubGlobal("BroadcastChannel", class { constructor() { return channel; } });
  try {
    const request = vi.mocked(api.authenticatedApiFetch).mockResolvedValueOnce(deletionResponse(worldReview()));
    const drawer = render(<WorldLibrary close={vi.fn()} />);
    await click("Select all matching");
    await click("Review deletion");
    await screen.findByText("Total impact");
    vi.mocked(api.listWorldContainers).mockResolvedValue({schema_version:"dmb_world_container_registry_v1",
      records:[world], deletion_available:true});
    act(() => { channel.onmessage({data:"refresh"}); channel.onmessage({data:"refresh"}); });
    expect(api.listWorldContainers).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button",{name:"Delete 2 Worlds permanently"})).toBeVisible();
    await click("Cancel");
    expect(await screen.findByRole("checkbox",{name:"Select Willow"})).toBeChecked();
    expect(screen.queryByRole("checkbox",{name:"Select Alpine"})).toBeNull();
    expect(screen.getByText("1 selected")).toBeVisible();
    expect(api.listWorldContainers).toHaveBeenCalledTimes(2);
    expect(request).toHaveBeenCalledTimes(1);
    expect(channel.postMessage).not.toHaveBeenCalled();
    drawer.unmount();
    expect(channel.close).toHaveBeenCalledOnce();
  } finally { vi.unstubAllGlobals(); }
});

it("drops passive peer discoveries after remote completion without losing tab requests", async () => {
  enableDeletion();
  const channel = {onmessage: (_event: {data: unknown}) => {}, close: vi.fn()};
  vi.stubGlobal("BroadcastChannel", class { constructor() { return channel; } });
  const key = "buddy:world-deletion:account%3Aowner";
  const local = JSON.stringify([{world_id:"lost",operation_id:crypto.randomUUID()}]);
  sessionStorage.setItem(key, local);
  vi.mocked(deletion.discoverDeletions).mockResolvedValueOnce([{world_id:"a",operation_id:crypto.randomUUID()}]);
  try {
    render(<WorldLibrary close={vi.fn()} />);
    await click("Check pending deletions (2)");
    await click("Cancel");
    expect(sessionStorage.getItem(key)).toBe(local);
    act(() => channel.onmessage({data:"refresh"}));
    await click("Check pending deletions (1)");
    expect(screen.getByText("lost")).toBeVisible();
    expect(sessionStorage.getItem(key)).toBe(local);
    expect(api.authenticatedApiFetch).not.toHaveBeenCalled();
  } finally {
    sessionStorage.removeItem(key);
    vi.unstubAllGlobals();
  }
});

it("finishes recovery even if peer catalog labels arrive during receipt verification", async () => {
  enableDeletion();
  const channel = {onmessage: (_event: {data: unknown}) => {}, close: vi.fn()};
  vi.stubGlobal("BroadcastChannel", class { constructor() { return channel; } });
  try {
    render(<WorldLibrary close={vi.fn()} />);
    await screen.findByText("Willow");
    await waitFor(() => expect(deletion.discoverDeletions).toHaveBeenCalledOnce());
    let list!: (value: Awaited<ReturnType<typeof api.listWorldContainers>>) => void;
    vi.mocked(api.listWorldContainers).mockReturnValueOnce(new Promise(resolve => { list = resolve; }));
    vi.mocked(deletion.discoverDeletions).mockResolvedValueOnce([{world_id:"w",operation_id:crypto.randomUUID()}]);
    let reply!: (value: ReturnType<typeof deletionResponse>) => void;
    vi.mocked(api.authenticatedApiFetch).mockReturnValueOnce(new Promise(resolve => { reply = resolve; }));
    act(() => channel.onmessage({data:"refresh"}));
    await click("Check pending deletions (1)");
    await click("Check pending deletions");
    expect(await screen.findByText("Checking receipts…")).toBeVisible();
    await act(async () => list({schema_version:"dmb_world_container_registry_v1",records:[world],deletion_available:true}));
    expect(screen.getByText("Willow",{selector:"strong"})).toBeVisible();
    await act(async () => reply(deletionResponse({w:"complete"})));
    await click("Done");
    expect(await screen.findByText("No Worlds found.")).toBeVisible();
  } finally { vi.unstubAllGlobals(); }
});

it("updates Continue when another tab removes the remembered Home destination", () => {
  rememberHomeContinuation("owner", "Willow", "/build?world=w&documentId=x");
  render(<SignedInHome createWorld={false} requestedWorldId={null} />);
  const link = () => screen.queryByRole("link", {name:"Continue Willow"});
  expect(link()).toBeVisible();
  localStorage.removeItem("buddy:home-continuation:owner");
  fireEvent(window, new StorageEvent("storage", {key:"buddy:home-continuation:neighbor"}));
  expect(link()).toBeVisible();
  fireEvent(window, new StorageEvent("storage", {key:"buddy:home-continuation:owner"}));
  expect(link()).toBeNull();
});

it("checks coverage on demand and withholds a different World's report", async () => {
  vi.mocked(api.listWorkspacePageInventory).mockResolvedValueOnce(page as never);
  const report = {schema:"dmb_document_coverage_v1", scope:{managed_world_id:"w"},
    catalog:{catalog_complete:false,sources:[{sha256:"same",passage_refs:0}]}, unlinked:[],
    documents:[{document_id:"a", sha256:"same", revision:1, current:[0], issues:["whole_only"]}]};
  vi.mocked(api.apiFetch).mockResolvedValueOnce(report).mockResolvedValueOnce({
    ...report, scope:{managed_world_id:"elsewhere"}});
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("Pages");
  await screen.findByRole("button", {name:"Check page coverage"});
  expect(api.apiFetch).not.toHaveBeenCalled();
  await click("Check page coverage");
  expect(api.apiFetch).toHaveBeenCalledWith("/api/live/native-source-inspection/coverage",
    expect.objectContaining({body:JSON.stringify({managed_world_id:"w", scope_mode:"world", campaign_id:null})}));
  expect(await screen.findByText(/0 of 1 pages/)).toBeVisible();
  expect(screen.getByText(/partial catalog/)).toBeVisible();
  fireEvent.click(screen.getByText(/Page details/));
  expect(screen.getByText(/Whole page only/)).toBeVisible();
  fireEvent.click(screen.getByText("Compare revision hashes"));
  expect(screen.getAllByText("same")).toHaveLength(2);
  expect(screen.getByText(/Core matches/)).toBeVisible();
  await click("Recheck page coverage");
  expect(await screen.findByRole("alert")).toHaveTextContent("unavailable");
  expect(screen.queryByText(/Download private report/)).toBeNull();
  expect(screen.queryByText("Compare revision hashes")).toBeNull();
});

it("counts only matching source bytes and rejects malformed coverage", async () => {
  vi.mocked(api.listWorkspacePageInventory).mockResolvedValueOnce(page as never);
  const row = {document_id:"a", revision:1, sha256:"saved", current:[0,1], issues:["digest_mismatch"]};
  const report = {schema:"dmb_document_coverage_v1", scope:{managed_world_id:"w"},
    catalog:{catalog_complete:true,sources:[{sha256:"saved",passage_refs:2},{sha256:"wrong",passage_refs:5}]},
    unlinked:[], documents:[row,{...row,document_id:"b",current:[1]}]};
  vi.mocked(api.apiFetch).mockResolvedValueOnce(report);
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("Pages");
  await click("Check page coverage");
  expect(await screen.findByText(/1 of 2 pages/)).toBeVisible();
  fireEvent.click(screen.getByText(/Page details/));
  expect(screen.getByText(/2 passage refs/)).toBeVisible();
  expect(screen.getByText(/0 passage refs/)).toBeVisible();
  for (const invalid of [{unlinked:null}, {documents:[{...row,issues:null}]}, {documents:[{...row,current:[-1]}]}]) {
    vi.mocked(api.apiFetch).mockResolvedValueOnce({...report,...invalid});
    await click("Recheck page coverage");
    expect(await screen.findByRole("alert")).toHaveTextContent("unavailable");
    expect(screen.queryByText(/Download private report/)).toBeNull();
  }
});

it.each([true,false])("separates saved and linked hashes with complete catalog %s", async complete => {
  vi.mocked(api.listWorkspacePageInventory).mockResolvedValueOnce(page as never);
  vi.mocked(api.apiFetch).mockResolvedValueOnce({
    schema:"dmb_document_coverage_v1", scope:{managed_world_id:"w"},
    catalog:{catalog_complete:complete, sources:["first","second","unlinked"].map(sha256 => ({sha256,passage_refs:0}))},
    unlinked:[2], documents:[
      {document_id:"page-one", revision:3, sha256:"original", current:[1,0], issues:["duplicate_current"]},
      {document_id:"page-two", revision:1, sha256:null, current:[], issues:["no_saved_digest"]},
    ],
  });
  render(<WorldLibrary current="w" close={vi.fn()} />);
  await click("Pages");
  await click("Check page coverage");
  const summary = await screen.findByText("Compare revision hashes");
  expect(summary.parentElement).not.toHaveAttribute("open");
  fireEvent.click(summary);
  const rows = summary.parentElement!.querySelectorAll("code");
  expect(Array.from(rows, row => row.textContent)).toEqual([
    "page-one", "original", "second", "first", "page-two", "Hash unavailable",
  ]);
  expect(screen.getAllByText(/Core differs/)).toHaveLength(2);
  expect(screen.getByText(complete ? /No current Core link/ : /No current link in this partial catalog/)).toBeVisible();
});
