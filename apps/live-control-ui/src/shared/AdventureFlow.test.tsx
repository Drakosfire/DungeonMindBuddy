import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AdventureFlow, layoutAdventureFlow } from "./AdventureFlow";
import type { ContentsEntry } from "./Contents";

const path = (sceneId: string, sceneTitle: string, label: string) =>
  ({ optionId: `option:${sceneId}`, targetId: sceneId, sceneId, sceneTitle, label });
const entries: ContentsEntry[] = [
  { id: "opening", title: "Opening", current: true, paths: [
    path("fire", "Firefighting", "Fight the fire"), path("feast", "Feast", "Stay at the feast"),
  ] },
  { id: "fire", title: "Firefighting", paths: [path("raid", "Caretaker raid", "Follow the smoke")] },
  { id: "feast", title: "Feast", paths: [path("raid", "Caretaker raid", "Answer the alarm")] },
  { id: "raid", title: "Caretaker raid", paths: [path("opening", "Opening", "Return")] },
];

afterEach(() => {
  Reflect.deleteProperty(HTMLDialogElement.prototype, "showModal");
  Reflect.deleteProperty(HTMLDialogElement.prototype, "close");
  sessionStorage.clear();
});

it("gives two branches a shared destination and lays out a return loop once", () => {
  const { nodes } = layoutAdventureFlow(entries);
  expect(nodes).toHaveLength(4);
  expect(nodes[1].x).toBe(nodes[2].x);
  expect(nodes[1].y).not.toBe(nodes[2].y);
  expect(nodes[3].x).toBeGreaterThan(nodes[1].x);
});

it("uses authored labels and opens a lookahead card without selecting it while browsing", () => {
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", { configurable: true,
    value(this: HTMLDialogElement) { this.setAttribute("open", ""); } });
  Object.defineProperty(HTMLDialogElement.prototype, "close", { configurable: true,
    value(this: HTMLDialogElement) { this.removeAttribute("open"); } });
  const openCard = vi.fn();
  const railKeyDown = vi.fn();
  render(<nav onKeyDown={railKeyDown}>
    <AdventureFlow entries={entries} selectedId="opening" onSelect={openCard} memoryKey="flow-test" />
  </nav>);
  fireEvent.click(screen.getByRole("button", { name: "Flow outline" }));
  const modal = screen.getByRole("dialog", { name: "Adventure flow" });
  const map = within(modal).getByLabelText("Scene map");
  map.scrollTo = (left, top) => { map.scrollLeft = Number(left); map.scrollTop = Number(top); };
  expect(within(map).getByRole("button", { name: /Opening Current scene/ })).toHaveAttribute("aria-pressed", "true");
  fireEvent.click(within(modal).getByRole("button", { name: "Fight the fire → Firefighting" }));
  fireEvent.click(within(modal).getByRole("button", { name: "Follow the smoke → Caretaker raid" }));
  expect(within(map).getByRole("button", { name: /Opening Current scene/ })).toHaveAttribute("aria-pressed", "false");
  expect(openCard).not.toHaveBeenCalled();
  const offset = map.scrollLeft;
  fireEvent.click(within(modal).getByRole("button", { name: "Open scene card" }));
  expect(openCard).toHaveBeenCalledWith("raid");
  expect(screen.queryByRole("dialog")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Flow outline" }));
  const reopened = screen.getByLabelText("Scene map");
  expect(reopened.scrollLeft).toBe(offset);
  expect(within(reopened).getByRole("button", { name: /Caretaker raid/ })).toHaveAttribute("aria-pressed", "true");
  expect(within(reopened).getByRole("button", { name: /Opening Current scene/ })).toHaveAttribute("aria-pressed", "false");
  fireEvent.change(screen.getByRole("slider", { name: /Zoom/ }), { target: { value: "75" } });
  fireEvent.keyDown(reopened, { key: "Escape" });
  expect(railKeyDown).not.toHaveBeenCalled();
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(screen.getByRole("button", { name: "Flow outline" })).toHaveFocus();
  fireEvent.click(screen.getByRole("button", { name: "Flow outline" }));
  expect(screen.getByRole("slider", { name: /Zoom/ })).toHaveValue("75");
});

it("restores outline focus from the other workspace view and falls back after a scene is removed", () => {
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", { configurable: true,
    value(this: HTMLDialogElement) { this.setAttribute("open", ""); } });
  Object.defineProperty(HTMLDialogElement.prototype, "close", { configurable: true,
    value(this: HTMLDialogElement) { this.removeAttribute("open"); } });
  const onSelect = vi.fn();
  const prep = render(<AdventureFlow entries={entries} selectedId="opening" onSelect={onSelect} memoryKey="same-adventure" />);
  fireEvent.click(screen.getByRole("button", { name: "Flow outline" }));
  fireEvent.click(within(screen.getByLabelText("Scene map")).getByRole("button", { name: /Firefighting/ }));
  fireEvent.click(screen.getByRole("button", { name: "Close outline" }));
  prep.unmount();
  const run = render(<AdventureFlow entries={entries} selectedId="opening" onSelect={onSelect} memoryKey="same-adventure" />);
  fireEvent.click(screen.getByRole("button", { name: "Flow outline" }));
  expect(within(screen.getByLabelText("Scene map")).getByRole("button", { name: /Firefighting/ })).toHaveAttribute("aria-pressed", "true");
  expect(onSelect).not.toHaveBeenCalled();
  screen.getByLabelText("Scene map").scrollLeft = 450;
  fireEvent.change(screen.getByRole("slider", { name: /Zoom/ }), { target: { value: "75" } });
  fireEvent.click(screen.getByRole("button", { name: "Close outline" }));
  run.rerender(<AdventureFlow entries={entries.filter(entry => entry.id !== "fire")}
    selectedId="opening" onSelect={onSelect} memoryKey="same-adventure" />);
  fireEvent.click(screen.getByRole("button", { name: "Flow outline" }));
  expect(within(screen.getByLabelText("Scene map")).getByRole("button", { name: /Opening Current scene/ })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByLabelText("Scene map").scrollLeft).toBe(0);
  expect(screen.getByRole("slider", { name: /Zoom/ })).toHaveValue("75");
});

it("zooms without rebuilding unrelated paths and updates the open map when scenes change", () => {
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", { configurable: true,
    value(this: HTMLDialogElement) { this.setAttribute("open", ""); } });
  const read = vi.fn(() => entries[1].paths);
  const scenes = entries.map((entry, i) => i === 1 ? { ...entry, get paths() { return read(); } } : entry);
  const onSelect = vi.fn();
  const view = render(<AdventureFlow entries={scenes} selectedId="opening" onSelect={onSelect} />);
  expect(read).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Flow outline" }));
  const map = screen.getByLabelText("Scene map");
  expect(read).toHaveBeenCalled();
  read.mockClear();
  const slider = screen.getByRole("slider");
  for (const value of ["95", "90", "85", "80"]) fireEvent.change(slider, { target: { value } });
  expect(map.style.getPropertyValue("--flow-zoom")).toBe("0.8");
  expect(read).not.toHaveBeenCalled();
  const scroll = vi.fn();
  map.scrollTo = scroll;
  fireEvent.click(screen.getByRole("button", { name: "Fight the fire → Firefighting" }));
  expect(scroll).toHaveBeenCalledWith(260 * 0.8, 0);
  expect(within(map).getByRole("button", { name: /Firefighting/ })).toHaveAttribute("aria-pressed", "true");
  view.rerender(<AdventureFlow entries={entries.slice(0, 1)} selectedId="opening" onSelect={onSelect} />);
  expect(within(map).getByRole("button")).toHaveAttribute("aria-pressed", "true");
  expect(map.querySelector(".adventure-flow__connector")).toBeNull();
  expect(onSelect).not.toHaveBeenCalled();
});
