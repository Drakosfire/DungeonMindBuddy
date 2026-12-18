import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { PlanCardDeck, planSceneEntries } from "./PlanCardDeck";
import type { WorldPlanCardNode } from "./WorldPlanCardProjection";

vi.mock("../../media/useSavedMediaImage", () => ({ useSavedMediaImage: () => ({ url: "https://imagedelivery.net/fixture/map", onError: vi.fn() }) }));
afterEach(() => vi.unstubAllGlobals());
const scene: WorldPlanCardNode = {
  kind: "scene", id: "scene:harbor", title: "Harbor", titleContent: [], order: 1,
  parentId: "beat:arrival", children: [], bodyText: "", bodyContent: [
    { type: "paragraph", content: [{ type: "text", text: "An authored <script> lantern cue." }] },
    { type: "paragraph", content: [{ type: "mediaImage", attrs: { assetId: "ac6c15cc-8c68-4732-8ae2-d9f3f051393a", alt: "Harbor map" } }] },
  ],
};

it("shows an inert draft thumbnail with saved media and keeps the full scene target", () => {
  const select = vi.fn();
  const { rerender } = render(<PlanCardDeck entries={[scene]} sceneId={scene.id} onSelect={select} visible />);
  const card = screen.getByRole("button", { name: "Show scene: Harbor" });
  expect(card).toHaveAttribute("aria-current", "true");
  expect(screen.queryByRole("button", { name: "Scene outline" })).toBeNull();
  expect(card).toHaveTextContent("An authored <script> lantern cue.");
  expect(card.querySelector("script")).toBeNull();
  expect(card.querySelectorAll("button, a, input, textarea")).toHaveLength(0);
  expect(card.querySelector("img")).toHaveAttribute("src", "https://imagedelivery.net/fixture/map");
  fireEvent.click(card);
  expect(select).toHaveBeenCalledWith("scene:harbor");
  rerender(<PlanCardDeck entries={[{ ...scene, bodyContent: [{ type: "paragraph", content: [{ type: "text", text: "New unsaved harbor cue" }] }] }]} sceneId={scene.id} onSelect={select} visible />);
  expect(card).toHaveTextContent("New unsaved harbor cue");
  expect(select).toHaveBeenCalledTimes(1);
});

it("starts collapsed on narrow screens and returns focus to its toggle after selection", () => {
  vi.stubGlobal("matchMedia", () => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
  const select = vi.fn();
  render(<PlanCardDeck entries={[scene]} sceneId={null} onSelect={select} visible />);
  const deck = screen.getByRole("navigation", { name: "Contents" });
  const toggle = within(deck).getByRole("button", { name: "Expand Contents" });
  expect(toggle).toHaveAttribute("aria-expanded", "false");
  expect(within(deck).queryByRole("button", { name: "Show scene: Harbor" })).toBeNull();
  fireEvent.click(toggle);
  fireEvent.click(within(deck).getByRole("button", { name: "Show scene: Harbor" }));
  expect(select).toHaveBeenCalledWith("scene:harbor");
  expect(toggle).toHaveAttribute("aria-expanded", "false");
  expect(toggle).toHaveFocus();
});

it("indexes choices once and preserves scene, beat and option order", () => {
  const beat: WorldPlanCardNode = { ...scene, id: "beat:arrival", kind: "beat", title: "Arrival", parentId: null };
  const second = { ...beat, id: "beat:return", title: "Return" };
  const scenes = Array.from({ length: 100 }, (_, i) => ({
    ...scene, id: "s" + i, title: "Scene " + i, parentId: i < 50 ? beat.id : second.id,
  }));
  const read = vi.fn((i: number) => "s" + i);
  const choices: WorldPlanCardNode[] = scenes.map((_, i) => ({
    ...scene, kind: "choice", id: "c" + i, get sceneId() { return read(i); },
    children: [{ ...scene, kind: "option", id: "o" + i, title: "Next", activates: ["s1", "missing", beat.id] }],
  }));
  const shared = { ...choices[0], id: "shared", sceneId: null, children: [{ ...choices[0].children[0], id: "shared-option", activates: ["s2"] }] };
  const back = { ...shared, id: "back", parentId: second.id,
    children: [{ ...shared.children[0], id: "back-option", activates: [beat.id] }] };
  read.mockClear();
  const entries = planSceneEntries(scenes, [beat, second, ...scenes, shared, ...choices, back]);
  expect(entries[0].paths.map(p => [p.optionId, p.sceneTitle])).toEqual([
    ["shared-option", "Scene 2"], ["o0", "Scene 1"], ["o0", "Arrival (opens Scene 0)"],
  ]);
  expect(entries[50].groupTitle).toBe("Return");
  expect(entries[50].paths.map(p => p.optionId)).toEqual(["o50", "o50", "back-option"]);
  expect(entries[99].paths.map(p => p.sceneId)).toEqual(["s1", "s0"]);
  expect(read.mock.calls.length).toBeLessThanOrEqual(100);
});

it("keeps direct links fixed and opens a beat at its new first scene after insertion", () => {
  const beat: WorldPlanCardNode = { ...scene, id: "beat:town", kind: "beat", title: "Town", parentId: null };
  const gate = { ...scene, id: "scene:gate", parentId: beat.id };
  const road = { ...gate, id: "scene:road" };
  const choice: WorldPlanCardNode = { ...scene, kind: "choice", sceneId: gate.id,
    children: [{ ...scene, kind: "option", activates: [beat.id, gate.id] }] };
  const entries = planSceneEntries([road, gate], [beat, road, gate, choice]);
  expect(entries[1].paths.map(path => [path.targetId, path.sceneId])).toEqual([[beat.id, road.id], [gate.id, gate.id]]);
});
