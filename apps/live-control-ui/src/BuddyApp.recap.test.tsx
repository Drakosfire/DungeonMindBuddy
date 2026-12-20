import { render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { BuddyApp } from "./BuddyApp";

const requested = vi.hoisted(() => vi.fn());
vi.mock("./LocalWorkspace", () => new Promise(() => {}));
vi.mock("./modules/IngestionModule", () => {
  requested();
  return { IngestionModule: () => null };
});
vi.mock("./selectedWorld/SelectedWorldContext", async importOriginal => ({
  ...await importOriginal<typeof import("./selectedWorld/SelectedWorldContext")>(),
  useSelectedWorld: () => ({ kind: "managed", worldId: "elderwyld", name: "Elderwyld" }),
}));

it("requests the recap editor before the World workspace resolves", async () => {
  render(<BuddyApp locationSnapshot="/ingest?world=elderwyld" />);
  await waitFor(() => expect(requested).toHaveBeenCalledOnce());
  expect(screen.getByText(/Loading World workspace/)).toBeInTheDocument();
});
