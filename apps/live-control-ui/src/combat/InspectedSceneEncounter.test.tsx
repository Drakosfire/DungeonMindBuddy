import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { InspectedSceneEncounter } from "./InspectedSceneEncounter";
import { previewRunEncounter } from "./runEncountersApi";

vi.mock("./runEncountersApi", () => ({ previewRunEncounter: vi.fn() }));

it("reads only the inspected scene and rejects a preview for another scene", async () => {
  const request = vi.mocked(previewRunEncounter);
  request.mockImplementation(async (worldId, scope) => ({
    world_id: worldId, run_id: scope.runId, scene_id: "scene:raid",
    title: "Caretaker raid", initialization_policy: "dmb_fresh_scene_encounter_v1",
    preparation_digest: "prep", preview_digest: "preview",
    template: { encounter_id: "raid", revision: 1, digest: "snapshot" },
    actors: [{ actor_id: "one", name: "Caretaker", hp_before: 4, hp_after: 4,
      typed_maximum: true, temp_hp_before: 0, conditions_before: [], defeated_before: false, waiting_to_enter: true }],
  }));

  const view = render(<InspectedSceneEncounter worldId="hempholm" runId="run" sceneId="scene:raid" />);
  expect(request).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Preview prepared encounter"));
  expect(await screen.findByText("Caretaker · Waiting to enter")).toBeVisible();
  expect(request).toHaveBeenCalledWith("hempholm", { runId: "run", sceneId: "scene:raid" });
  expect(screen.queryByRole("button", { name: /start|retry|cancel/i })).not.toBeInTheDocument();

  view.rerender(<InspectedSceneEncounter key="fire" worldId="hempholm" runId="run" sceneId="scene:fire" />);
  expect(screen.queryByText(/Caretaker · Waiting to enter/)).not.toBeInTheDocument();
  fireEvent.click(screen.getByText("Preview prepared encounter"));
  expect(await screen.findByText("The encounter preview belongs to a different scene.")).toBeVisible();
  expect(screen.queryByText(/Caretaker · Waiting to enter/)).not.toBeInTheDocument();
});
