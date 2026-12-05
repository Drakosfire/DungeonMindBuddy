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
  fireEvent.change(screen.getByRole("slider", { name: /Zoom/ }), { target: { value: "75" } });
  fireEvent.keyDown(reopened, { key: "Escape" });
  expect(railKeyDown).not.toHaveBeenCalled();
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(screen.getByRole("button", { name: "Flow outline" })).toHaveFocus();
  fireEvent.click(screen.getByRole("button", { name: "Flow outline" }));
  expect(screen.getByRole("slider", { name: /Zoom/ })).toHaveValue("75");
});
