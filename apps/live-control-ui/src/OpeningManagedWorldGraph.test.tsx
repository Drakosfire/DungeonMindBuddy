// @vitest-environment jsdom
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { cleanup } from "@testing-library/react";
import { OpeningManagedWorldGraph } from "./BuddyApp";
import { initializeWorldGraph } from "./api/liveApi";
import { StrictMode } from "react";

vi.mock("./api/liveApi", async importOriginal => ({
  ...await importOriginal<typeof import("./api/liveApi")>(),
  initializeWorldGraph: vi.fn(),
}));
vi.mock("./appEntryShared", () => ({
  ManagedWorldGraph: () => <div>Graph is ready</div>,
  NativeGraphDemo: () => null,
  IsolatedEntry: () => null,
}));

afterEach(() => { cleanup(); vi.resetAllMocks(); });

it("opens a reserved World and offers a retry when initialization fails", async () => {
  vi.mocked(initializeWorldGraph).mockRejectedValueOnce(new Error("offline"))
    .mockResolvedValueOnce({} as Awaited<ReturnType<typeof initializeWorldGraph>>);
  render(<OpeningManagedWorldGraph worldId="new-world" worldTitle="New World" stateScopeId="new-world" needsInitialization />);
  expect(await screen.findByRole("alert")).toHaveTextContent("could not be opened");
  fireEvent.click(screen.getByRole("button", { name: "Retry" }));
  await waitFor(() => expect(screen.getByText("Graph is ready")).toBeTruthy());
  expect(initializeWorldGraph).toHaveBeenCalledTimes(2);
});

it("does not initialize an already active graph", () => {
  render(<OpeningManagedWorldGraph worldId="active-world" worldTitle="World" stateScopeId="active-world" needsInitialization={false} />);
  expect(screen.getByText("Graph is ready")).toBeTruthy();
  expect(initializeWorldGraph).not.toHaveBeenCalled();
});

it("only starts one initialization under StrictMode", async () => {
  vi.mocked(initializeWorldGraph).mockResolvedValueOnce({} as Awaited<ReturnType<typeof initializeWorldGraph>>);
  render(<StrictMode><OpeningManagedWorldGraph worldId="new-world" worldTitle="World" stateScopeId="new-world" needsInitialization /></StrictMode>);
  await screen.findByText("Graph is ready");
  expect(initializeWorldGraph).toHaveBeenCalledTimes(1);
});
