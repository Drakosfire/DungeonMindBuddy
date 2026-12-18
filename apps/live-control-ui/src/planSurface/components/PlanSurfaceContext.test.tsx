import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import {
  SurfaceContextHost,
  SurfaceContextProvider,
} from "../../surfaceInteraction/contextHost";
import { WorldPlanSurfaceContext } from "./PlanSurfaceContext";

const DOC_A = "11111111-1111-4111-8111-111111111111";

describe("WorldPlanSurfaceContext", () => {
  const record = {
    schema_version: "dmb_world_owned_plan_record_v2" as const,
    scope_mode: "world" as const,
    document_id: DOC_A,
    title: "Of Conks Session 28",
    campaign_id: null,
    world_id: "world-a",
    target_session: null,
    kind: "plan" as const,
    target_relpath: "out/workspace/plan/session-28.md",
    status: "active" as const,
    content_status: "committed" as const,
    revision: 1,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };

  it("keeps saved options stable across toolbar edits and uses current switch handlers", () => {
    const title = vi.fn((i: number) => `Adventure ${i}`);
    const records = Array.from({length: 100}, (_, i) => ({
      ...record, document_id: String(i), get title() { return title(i); },
    }));
    const first = vi.fn();
    const latest = vi.fn();
    const blank = vi.fn();
    const view = (draft: string, onSelect: (id: string) => void, rows = records) => (
      <SurfaceContextProvider>
        <WorldPlanSurfaceContext worldId="world-a" documentId="99" localDraftId={null}
          records={rows} onSelect={onSelect} onNewPlan={() => blank(draft)}
          toolbar={<span>{draft}</span>} />
        <SurfaceContextHost />
      </SurfaceContextProvider>
    );
    const {rerender} = render(view("Draft", first));
    const selector = screen.getByRole("button", { name: "Load Adventure" });
    title.mockClear();
    rerender(view("Edited", latest));
    expect(screen.getByText("Edited")).toBeVisible();
    expect(title).not.toHaveBeenCalled();
    fireEvent.click(selector);
    fireEvent.click(screen.getByRole("button", { name: "Adventure 42" }));
    expect(latest).toHaveBeenCalledWith("42");
    expect(first).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "New Adventure" }));
    expect(blank).toHaveBeenCalledWith("Edited");
    rerender(view("Missing", latest, []));
    expect(selector).toHaveTextContent(/^Load$/);
    rerender(view("Edited again", latest, [{...records[99]!, title:"Renamed"}]));
    expect(screen.queryByText("Renamed")).toBeNull();
    fireEvent.click(selector);
    expect(screen.getByRole("button", { name: "Renamed" })).toHaveAttribute("aria-current", "page");
  });

  it("publishes exact World/document navigation without campaign or session controls", () => {
    const onSelect = vi.fn();
    const onNewPlan = vi.fn();
    render(
      <SurfaceContextProvider>
        <WorldPlanSurfaceContext
          worldId="world-a"
          documentId={DOC_A}
          localDraftId={null}
          records={[record]}
          onSelect={onSelect}
          onNewPlan={onNewPlan}
        />
        <SurfaceContextHost />
      </SurfaceContextProvider>,
    );

    const host = screen.getByTestId("surface-context-host");
    expect(within(host).getByRole("button", { name: "Load Adventure" })).toHaveValue(DOC_A);
    expect(within(host).queryByRole("combobox")).toBeNull();
    expect(within(host).queryByText(/S\d+/)).not.toBeInTheDocument();
    const create = within(host).getByRole("button", { name: "New Adventure" });
    expect(create).toHaveTextContent(/^$/);
    expect(create.querySelector("svg")).toBeInTheDocument();
    expect(create).toHaveAttribute("title", "New Adventure");
    expect(within(host).queryByText(record.title)).toBeNull();
    expect(within(host).queryByText("PLAN", { exact: true })).not.toBeInTheDocument();
    expect(within(host).queryByText("Of Conks", { exact: true })).not.toBeInTheDocument();
    fireEvent.click(within(host).getByRole("button", { name: "New Adventure" }));
    expect(onNewPlan).toHaveBeenCalledOnce();
  });

  it("filters saved adventures, cancels without switching and opens the exact document", () => {
    const onSelect = vi.fn();
    const onNewPlan = vi.fn();
    render(
      <SurfaceContextProvider>
        <WorldPlanSurfaceContext
          worldId="world-a"
          documentId={DOC_A}
          localDraftId={null}
          records={[{ ...record, title: "Saved Plan" }, { ...record, document_id: "other", title: "Other Plan" }]}
          onSelect={onSelect}
          onNewPlan={onNewPlan}
        />
        <SurfaceContextHost />
      </SurfaceContextProvider>,
    );
    const selector = screen.getByRole("button", { name: "Load Adventure" });
    fireEvent.click(selector);
    const search = screen.getByRole("searchbox");
    expect(search).toHaveFocus();
    fireEvent.change(search, { target: { value: "missing" } });
    expect(screen.getByText("No matching adventures.")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Close adventure picker" }));
    expect(selector).toHaveFocus();
    expect(onSelect).not.toHaveBeenCalled();
    fireEvent.click(selector);
    expect(search).toHaveValue("");
    fireEvent.change(search, { target: { value: " OTHER " } });
    expect(screen.queryByRole("button", { name: "Saved Plan" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Other Plan" }));
    expect(onSelect).toHaveBeenCalledWith("other");
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
