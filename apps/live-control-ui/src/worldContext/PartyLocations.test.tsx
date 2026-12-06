import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { PartyLocations } from "./PartyLocations";
import type { PlayRunProgress } from "../api/types";
import type { WorldContextReference } from "./worldContextReferences";

it("moves a member independently and leaves the group's location intact", async () => {
  const user = userEvent.setup();
  const references: WorldContextReference[] = [
    { role: "Location", label: "Edge", nodeId: "ent:edge" },
    { role: "Location", label: "Exchange", nodeId: "ent:exchange" },
    { role: "Present", label: "Baergrom", nodeId: "ent:baergrom" },
  ];
  const progress: PlayRunProgress = {
    current_scene_id: "scene:gate", current_beat_id: "beat:first", resolved_beat_ids: [],
    selections: {}, notes_by_element_id: {}, group_scene_ids: { Salvage: "scene:gate" },
    group_locations: { Salvage: "ent:exchange" },
    party_positions: { "ent:baergrom": { group: "Salvage", location: null } },
  };
  const onChange = vi.fn();
  render(<PartyLocations references={references} progress={progress} disabled={false} onChange={onChange} onOpen={vi.fn()} />);
  await user.click(screen.getByText("Party locations"));
  await user.click(screen.getByLabelText("Move Baergrom", { selector: "summary" }));
  fireEvent.change(screen.getByRole("combobox", { name: "Move Baergrom" }), { target: { value: "ent:edge" } });
  expect(onChange).toHaveBeenCalledWith({ party_positions: { "ent:baergrom": { group: "Salvage", location: "ent:edge" } } });
  expect(progress.group_locations).toEqual({ Salvage: "ent:exchange" });
  await user.click(screen.getByLabelText("Move Salvage", { selector: "summary" }));
  fireEvent.change(screen.getByRole("combobox", { name: "Move Salvage" }), { target: { value: "ent:edge" } });
  expect(onChange).toHaveBeenLastCalledWith({
    group_locations: { Salvage: "ent:edge" },
    party_positions: { "ent:baergrom": { group: "Salvage", location: null } },
  });
});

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
