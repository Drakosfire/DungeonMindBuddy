import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import type { ScenePinTarget } from "./looseEndsApi";
import * as opportunitiesApi from "./opportunitiesApi";
import { OpportunitiesPanel } from "./OpportunitiesPanel";

afterEach(() => vi.restoreAllMocks());

it("keeps a failed idea-cue read retryable after a successful suggestion", async () => {
  const scene: ScenePinTarget = { worldId: "river", workId: "adventure", sceneId: "scene:ford", surface: "prep" };
  const read = vi.spyOn(opportunitiesApi, "listIdeaCues")
    .mockRejectedValueOnce(new Error("Idea cues temporarily unavailable."))
    .mockResolvedValueOnce([{ cue_id: "lantern", title: "Check the lantern", cue: "It flickers twice." }]);
  vi.spyOn(opportunitiesApi, "suggestOpportunities")
    .mockResolvedValueOnce({ scene_title: "The ford", reviewed_recaps: 0, suggestions: [] });

  render(<OpportunitiesPanel worldId={scene.worldId} scene={scene} sourceRevision={7} />);
  await screen.findByText("Idea cues temporarily unavailable.");
  fireEvent.click(screen.getByRole("button", { name: "Find opportunities" }));
  await screen.findByText(/Saved scene · The ford/);
  expect(screen.getByText("Idea cues temporarily unavailable.")).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Retry idea cues" }));
  await screen.findByText("Check the lantern");
  expect(read).toHaveBeenCalledTimes(2);
  expect(screen.queryByText("Idea cues temporarily unavailable.")).not.toBeInTheDocument();
});
