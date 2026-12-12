import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { authenticatedApiFetch, createWorldContainer, listWorldContainers } from "../api/liveApi";
import { baseCandidateDefinition } from "../test/statblockEditorFixtures";
import { WorldSelector } from "../selectedWorld/WorldSelector";
import { canChangeWorld } from "../selectedWorld/worldChangeGuard";
import { BuildPdfStatblockReview } from "./BuildPdfStatblockReview";
import { CompactAppNavigation } from "../chrome/CompactAppNavigation";

const authHarness = vi.hoisted(() => ({ status: "local_operator" as "local_operator" | "authenticated" }));
vi.mock("../auth/HostedAuthGate", () => ({ useHostedAuthStatus: () => ({ status: authHarness.status, subject: authHarness.status === "authenticated" ? "owner" : null, displayName: "Owner" }) }));
vi.mock("../api/liveApi", async importOriginal => ({ ...await importOriginal<typeof import("../api/liveApi")>(), authenticatedApiFetch: vi.fn(), listWorldContainers: vi.fn(), createWorldContainer: vi.fn() }));
vi.mock("../selectedWorld/SelectedWorldContext", () => ({
  useSelectedWorld: () => ({ kind: "managed", worldId: "world-a", name: "World A" }),
  useRetrySelectedWorld: () => () => {},
  SELECTED_WORLD_LOCATION_CHANGED_EVENT: "selected-world-test",
}));
vi.mock("./BuildPdfPreview", () => ({ PdfPages: () => null }));
vi.mock("../chrome/AppChromeWorldGraphStatus", () => ({ AppChromeWorldGraphStatus: () => null }));
vi.mock("../workspaceLifecycle/WorkspaceTrashControl", () => ({ WorkspaceTrashControl: () => null }));
afterEach(() => { cleanup(); vi.resetAllMocks(); vi.unstubAllGlobals(); authHarness.status = "local_operator"; });

it("dismisses the account menu outside and on surface changes but not during sign-out", async () => {
  authHarness.status = "authenticated";
  const user = userEvent.setup();
  const view = render(<CompactAppNavigation activeRoute="play" />);
  const account = screen.getByLabelText("Account: Owner");
  const menu = account.closest("details")!;
  await user.click(account);
  expect(menu).toHaveAttribute("open");
  fireEvent.pointerDown(document.body);
  expect(menu).not.toHaveAttribute("open");
  await user.click(account);
  fireEvent.blur(account, { relatedTarget: screen.getByRole("link", { name: "Build" }) });
  expect(menu).not.toHaveAttribute("open");
  await user.click(account);
  view.rerender(<CompactAppNavigation activeRoute="build" />);
  expect(menu).not.toHaveAttribute("open");
  await user.click(account);
  const dialog = document.querySelector<HTMLDialogElement>('dialog[aria-label="Signing out"]')!;
  dialog.setAttribute("open", "");
  fireEvent.blur(account, { relatedTarget: dialog });
  fireEvent.pointerDown(document.body);
  expect(menu).toHaveAttribute("open");
});

it("keeps an unsaved review when selecting or creating a World, and permits selection after saving", async () => {
  window.history.replaceState({}, "", "/build?world=world-a&pdfReview=review");
  const regions = [{ source_revision_id: "srev:test", content_sha256: "a".repeat(64), page: 2, left: 0, top: 0, right: 1, bottom: 1 }];
  vi.mocked(authenticatedApiFetch).mockImplementation(async (_path, init) => {
    const definition = init?.method === "PUT" ? JSON.parse(String(init.body)).definition : baseCandidateDefinition();
    return { response: Response.json({ revision: init?.method === "PUT" ? 5 : 4, definition, regions }) } as Awaited<ReturnType<typeof authenticatedApiFetch>>;
  });
  vi.mocked(listWorldContainers).mockResolvedValue({ schema_version: "dmb_world_container_registry_v1", records: [{
    schema_version: "dmb_world_container_record_v1", world_id: "world-b", name: "World B", source_root_relpath: "corpus/world-b", created_at: "2026-01-01T00:00:00Z",
  }] });
  const user = userEvent.setup();
  render(<><WorldSelector compact /><BuildPdfStatblockReview worldId="world-a" reviewId="review" /></>);
  const name = await screen.findByRole("textbox", { name: "Creature name" });
  fireEvent.change(name, { target: { value: "Unsaved creature" } });
  await user.click(screen.getByRole("button", { name: "Switch World: World A" }));
  await user.click(await screen.findByRole("button", { name: "World B" }));
  expect(screen.getByRole("alert")).toHaveTextContent("Save your statblock review draft before changing Worlds.");
  expect(name).toHaveValue("Unsaved creature");
  expect(window.location.search).toContain("world=world-a");
  await user.click(screen.getByRole("button", { name: "Start creating a World" }));
  await user.type(screen.getByLabelText("New World name"), "Another World");
  await user.click(screen.getByRole("button", { name: "Create World and open Adventure" }));
  expect(createWorldContainer).not.toHaveBeenCalled();
  expect(name).toHaveValue("Unsaved creature");
  await user.click(screen.getByRole("button", { name: "Save review draft" }));
  await waitFor(() => expect(screen.getByText("Draft saved")).toBeInTheDocument());
  await user.click(screen.getByRole("button", { name: "Start creating a World" }));
  await user.click(screen.getByRole("button", { name: "Switch World: World A" }));
  expect(screen.queryByText(/Save your statblock review draft before/)).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "World B" }));
  expect(window.location.search).toBe("?world=world-b");
});

it("does not leave edits made while World creation is in flight", async () => {
  window.history.replaceState({}, "", "/build?world=world-a&pdfReview=review");
  const regions = [{ source_revision_id: "srev:test", content_sha256: "a".repeat(64), page: 2, left: 0, top: 0, right: 1, bottom: 1 }];
  vi.mocked(authenticatedApiFetch).mockResolvedValue({ response: Response.json({ revision: 4, definition: baseCandidateDefinition(), regions }) } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  vi.mocked(listWorldContainers).mockResolvedValue({ schema_version: "dmb_world_container_registry_v1", records: [] });
  let resolveCreate!: (world: Awaited<ReturnType<typeof createWorldContainer>>) => void;
  vi.mocked(createWorldContainer).mockReturnValue(new Promise((resolve) => { resolveCreate = resolve; }));
  const user = userEvent.setup();
  const view = render(<><WorldSelector compact /><BuildPdfStatblockReview worldId="world-a" reviewId="review" /></>);
  const name = await screen.findByRole("textbox", { name: "Creature name" });
  await user.click(screen.getByRole("button", { name: "Start creating a World" }));
  await user.type(await screen.findByLabelText("New World name"), "World B");
  await user.click(screen.getByRole("button", { name: "Create World and open Adventure" }));
  fireEvent.change(name, { target: { value: "Edited during creation" } });
  resolveCreate({ schema_version: "dmb_world_container_record_v1", world_id: "world-b", name: "World B", source_root_relpath: "corpus/world-b", created_at: "2026-01-01T00:00:00Z" });
  expect(await screen.findByText("World created. Save your statblock review draft before changing Worlds.")).toBeInTheDocument();
  expect(name).toHaveValue("Edited during creation");
  expect(window.location.search).toContain("world=world-a");
  view.unmount();
  expect(canChangeWorld()).toBe(true);
});

it("protects an unsaved PDF review from header navigation and permits leaving after save", async () => {
  window.history.replaceState({}, "", "/build?world=world-a&pdfReview=review");
  const regions = [{ source_revision_id: "srev:test", content_sha256: "a".repeat(64), page: 2, left: 0, top: 0, right: 1, bottom: 1 }];
  vi.mocked(authenticatedApiFetch).mockImplementation(async (_path, init) => {
    const definition = init?.method === "PUT" ? JSON.parse(String(init.body)).definition : baseCandidateDefinition();
    return { response: Response.json({ revision: init?.method === "PUT" ? 5 : 4, definition, regions }) } as Awaited<ReturnType<typeof authenticatedApiFetch>>;
  });
  const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
  const user = userEvent.setup();
  render(<><CompactAppNavigation activeRoute="build" /><BuildPdfStatblockReview worldId="world-a" reviewId="review" /></>);
  const name = await screen.findByRole("textbox", { name: "Creature name" });
  fireEvent.change(name, { target: { value: "Unsaved creature" } });
  document.addEventListener("click", (event) => event.preventDefault(), { once: true });
  fireEvent.click(screen.getByRole("link", { name: "Adventure" }), { ctrlKey: true });
  expect(confirm).not.toHaveBeenCalled();
  await user.click(screen.getByRole("link", { name: "Adventure" }));
  expect(confirm).toHaveBeenCalledWith("Leave without saving your statblock edits?");
  expect(window.location.pathname + window.location.search).toBe("/build?world=world-a&pdfReview=review");
  expect(name).toHaveValue("Unsaved creature");
  await user.click(screen.getByRole("button", { name: "Save review draft" }));
  await waitFor(() => expect(screen.getByText("Draft saved")).toBeInTheDocument());
  await user.click(screen.getByRole("link", { name: "Adventure" }));
  expect(confirm).toHaveBeenCalledTimes(1);
  expect(window.location.pathname + window.location.search).toBe("/adventure?world=world-a");
  confirm.mockRestore();
});

it("does not prompt for a no-op Build link and permits an explicit discard to another surface", async () => {
  window.history.replaceState({}, "", "/build?world=world-a&pdfReview=review");
  const regions = [{ source_revision_id: "srev:test", content_sha256: "a".repeat(64), page: 2, left: 0, top: 0, right: 1, bottom: 1 }];
  vi.mocked(authenticatedApiFetch).mockResolvedValue({ response: Response.json({ revision: 4, definition: baseCandidateDefinition(), regions }) } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  const confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
  const user = userEvent.setup();
  render(<><CompactAppNavigation activeRoute="build" /><BuildPdfStatblockReview worldId="world-a" reviewId="review" /></>);
  fireEvent.change(await screen.findByRole("textbox", { name: "Creature name" }), { target: { value: "Unsaved creature" } });
  await user.click(screen.getByRole("link", { name: "Build" }));
  expect(confirm).not.toHaveBeenCalled();
  expect(window.location.pathname + window.location.search).toBe("/build?world=world-a&pdfReview=review");
  await user.click(screen.getByRole("link", { name: "Graph" }));
  expect(confirm).toHaveBeenCalledTimes(1);
  expect(window.location.pathname + window.location.search).toBe("/graph?world=world-a");
  confirm.mockRestore();
});

it("allows cancelling, saving, or explicitly discarding a review before sign-out", async () => {
  authHarness.status = "authenticated";
  window.history.replaceState({}, "", "/build?world=world-a&pdfReview=review");
  const regions = [{ source_revision_id: "srev:test", content_sha256: "a".repeat(64), page: 2, left: 0, top: 0, right: 1, bottom: 1 }];
  vi.mocked(authenticatedApiFetch).mockImplementation(async (_path, init) => {
    const definition = init?.method === "PUT" ? JSON.parse(String(init.body)).definition : baseCandidateDefinition();
    return { response: Response.json({ revision: init?.method === "PUT" ? 5 : 4, definition, regions }) } as Awaited<ReturnType<typeof authenticatedApiFetch>>;
  });
  let finishLogout!: (response: Response) => void;
  const fetchMock = vi.fn(() => new Promise<Response>((resolve) => { finishLogout = resolve; }));
  vi.stubGlobal("fetch", fetchMock);
  const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
  const user = userEvent.setup();
  render(<><CompactAppNavigation activeRoute="build" /><BuildPdfStatblockReview worldId="world-a" reviewId="review" /></>);
  const dialog = document.querySelector<HTMLDialogElement>('dialog[aria-label="Signing out"]')!;
  const showModal = vi.fn(() => dialog.setAttribute("open", ""));
  Object.defineProperty(dialog, "showModal", { value: showModal });
  Object.defineProperty(dialog, "close", { value() { dialog.removeAttribute("open"); } });
  const name = await screen.findByRole("textbox", { name: "Creature name" });
  fireEvent.change(name, { target: { value: "Unsaved creature" } });
  await user.click(screen.getByLabelText("Account: Owner"));
  await user.click(screen.getByRole("button", { name: "Sign out" }));
  expect(confirm).toHaveBeenCalledWith("Sign out without saving your statblock edits?");
  expect(fetchMock).not.toHaveBeenCalled();
  expect(name).toHaveValue("Unsaved creature");
  await user.click(screen.getByRole("button", { name: "Save review draft" }));
  await waitFor(() => expect(screen.getByText("Draft saved")).toBeInTheDocument());
  await user.click(screen.getByRole("button", { name: "Sign out" }));
  expect(showModal).toHaveBeenCalledTimes(1);
  expect(dialog).toHaveAttribute("open");
  expect(fetchMock).toHaveBeenCalledWith("/api/auth/logout", expect.objectContaining({ method: "POST", credentials: "same-origin" }));
  expect(fireEvent(dialog, new Event("cancel", { cancelable: true }))).toBe(false);
  finishLogout(new Response(null, { status: 503 }));
  expect(await screen.findByText("Sign-out failed. Try again.")).toBeInTheDocument();
  expect(dialog).not.toHaveAttribute("open");
  fireEvent.change(name, { target: { value: "Another unsaved change" } });
  confirm.mockReturnValue(true);
  await user.click(screen.getByRole("button", { name: "Sign out" }));
  expect(confirm).toHaveBeenCalledTimes(2);
  expect(fetchMock).toHaveBeenCalledTimes(2);
  finishLogout(new Response(null, { status: 503 }));
  await waitFor(() => expect(dialog).not.toHaveAttribute("open"));
  expect(name).toHaveValue("Another unsaved change");
  confirm.mockRestore();
});

it("does not post logout when the protective modal cannot open", async () => {
  authHarness.status = "authenticated";
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  const user = userEvent.setup();
  render(<CompactAppNavigation activeRoute="build" />);
  const dialog = document.querySelector<HTMLDialogElement>('dialog[aria-label="Signing out"]')!;
  Object.defineProperty(dialog, "showModal", { value() { throw new Error("unavailable"); } });
  await user.click(screen.getByLabelText("Account: Owner"));
  await user.click(screen.getByRole("button", { name: "Sign out" }));
  expect(fetchMock).not.toHaveBeenCalled();
  expect(screen.getByText("Sign-out failed. Try again.")).toBeInTheDocument();
});
