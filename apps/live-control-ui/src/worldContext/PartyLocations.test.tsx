import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { PartyLocations } from "./PartyLocations";

it("keeps the roster and move pickers collapsed and preserves location updates", async () => {
  const user = userEvent.setup();
  const onChange = vi.fn();
  render(<PartyLocations references={[
    { nodeId: "mira", label: "Mira Vale", role: "Present" },
    { nodeId: "gate", label: "North Gate", role: "Location" },
    { nodeId: "road", label: "Forest Road", role: "Location" },
  ]} progress={{
    current_scene_id: null, current_beat_id: null, resolved_beat_ids: [],
    selections: {}, notes_by_element_id: {}, group_scene_ids: { Scouts: "scene:gate", Rearguard: "scene:gate" },
    party_positions: { mira: { group: "Scouts", location: "road" } },
  }} disabled={false} onChange={onChange} onOpen={vi.fn()} />);
  const party = screen.getByText("Party locations").closest("details");
  expect(party).not.toHaveAttribute("open");
  await user.click(screen.getByText("Party locations"));
  expect(party).toHaveAttribute("open");
  expect(party?.querySelectorAll("details[open]")).toHaveLength(0);
  await user.click(screen.getByLabelText("Move Mira Vale", { selector: "summary" }));
  await user.selectOptions(screen.getByRole("combobox", { name: "Move Mira Vale" }), "gate");
  expect(onChange).toHaveBeenLastCalledWith({ party_positions: { mira: { group: "Scouts", location: "gate" } } });
  await user.selectOptions(screen.getByRole("combobox", { name: "Group for Mira Vale" }), "Rearguard");
  expect(onChange).toHaveBeenLastCalledWith({ party_positions: { mira: { group: "Rearguard", location: null } } });
  await user.click(screen.getByLabelText("Move Scouts", { selector: "summary" }));
  await user.selectOptions(screen.getByRole("combobox", { name: "Move Scouts" }), "gate");
  expect(onChange).toHaveBeenLastCalledWith({
    group_locations: { Scouts: "gate" }, party_positions: { mira: { group: "Scouts", location: null } },
  });
});
