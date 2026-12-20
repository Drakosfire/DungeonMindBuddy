import { act, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";

const loaded = vi.hoisted(() => vi.fn());
vi.mock("./BuddyApp", async importOriginal => {
  const module = await importOriginal<typeof import("./BuddyApp")>();
  loaded();
  return module;
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  window.history.replaceState({}, "", "/");
});

it("loads shared code during sign-in without opening a World or starting a guest session", async () => {
  vi.stubEnv("PROD", true);
  vi.stubEnv("VITE_HOSTED_GUEST_GRAPH", "1");
  vi.stubEnv("VITE_GUEST_RELEASE_PAGE", "0");
  window.history.replaceState({}, "", "/graph");
  let finish!: (response: Response) => void;
  const session = new Promise<Response>(resolve => { finish = resolve; });
  const fetchMock = vi.fn(() => session);
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);
  await waitFor(() => expect(loaded).toHaveBeenCalledTimes(1), { timeout: 3000 });
  expect(screen.getByRole("status")).toHaveTextContent("Checking your sign-in");
  expect(fetchMock).toHaveBeenCalledTimes(1);
  expect(fetchMock).toHaveBeenCalledWith("/api/auth/session", expect.anything());
  await act(async () => finish(new Response(null, { status: 503 })));
  expect(screen.getByRole("heading", { name: "Sign-in status is unavailable" })).toBeInTheDocument();
  expect(fetchMock).toHaveBeenCalledTimes(1);
});
