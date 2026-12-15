import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { PartyLocations } from "./PartyLocations";
import type { PlayRunProgress } from "../api/types";
import type { WorldContextReference } from "./worldContextReferences";

it("moves a member independently and leaves the group's location intact", async () => {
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
  const party = screen.getByText("Party locations", { selector: "summary" });
  expect(party.parentElement).not.toHaveAttribute("open");
  fireEvent.click(party);
  expect(party.parentElement).toHaveAttribute("open");
  const person = screen.getByText("Baergrom", { selector: "summary strong" }).closest("details")!;
  const group = screen.getByText("Salvage", { selector: "summary strong" }).closest("details")!;
  expect(person).not.toHaveAttribute("open");
  expect(group).not.toHaveAttribute("open");
  fireEvent.click(person.querySelector("summary")!);
  expect(person).toHaveAttribute("open");
  expect(group).not.toHaveAttribute("open");
  expect(onChange).not.toHaveBeenCalled();
  fireEvent.change(await screen.findByLabelText("Move Baergrom"), { target: { value: "ent:edge" } });
  expect(onChange).toHaveBeenCalledWith({ party_positions: { "ent:baergrom": { group: "Salvage", location: "ent:edge" } } });
  expect(progress.group_locations).toEqual({ Salvage: "ent:exchange" });
  fireEvent.click(group.querySelector("summary")!);
  fireEvent.change(await screen.findByLabelText("Move Salvage"), { target: { value: "ent:edge" } });
  expect(onChange).toHaveBeenLastCalledWith({
    group_locations: { Salvage: "ent:edge" },
    party_positions: { "ent:baergrom": { group: "Salvage", location: null } },
  });
  fireEvent.click(party);
  expect(party.parentElement).not.toHaveAttribute("open");
});

it("mounts location choices only for the expanded roster row", async () => {
  const references = Array.from({ length: 40 }, (_, i): WorldContextReference[] => [
    { role: "Present", label: "Scout " + i, nodeId: "ent:scout" + i },
    { role: "Location", label: "Camp " + i, nodeId: "ent:camp" + i },
  ]).flat();
  const progress = {
    current_scene_id: "scene:gate", current_beat_id: "beat:first", resolved_beat_ids: [],
    selections: {}, notes_by_element_id: {}, group_scene_ids: { Scouts: "scene:gate" },
  };
  const { container } = render(<PartyLocations references={references} progress={progress}
    disabled={false} onChange={vi.fn()} onOpen={vi.fn()} />);
  const options = () => container.querySelectorAll("option").length;
  expect(options()).toBe(0);
  fireEvent.click(screen.getByText("Party locations"));
  expect(options()).toBe(0);
  const summary = screen.getByText("Scout 0").closest("summary")!;
  fireEvent.click(summary);
  await screen.findByLabelText("Move Scout 0");
  expect(options()).toBe(43);
  fireEvent.click(summary);
  await waitFor(() => expect(options()).toBe(0));
});
