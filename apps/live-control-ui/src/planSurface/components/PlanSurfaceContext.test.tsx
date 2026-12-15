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
          documentTitle={draft} records={rows} onSelect={onSelect} onNewPlan={() => blank(draft)}
          toolbar={<span>{draft}</span>} />
        <SurfaceContextHost />
      </SurfaceContextProvider>
    );
    const {rerender} = render(view("Draft", first));
    const selector = screen.getByRole("combobox");
    title.mockClear();
    rerender(view("Edited", latest));
    expect(screen.getByText("Edited")).toBeVisible();
    expect(title).not.toHaveBeenCalled();
    fireEvent.change(selector, {target:{value:"42"}});
    expect(latest).toHaveBeenCalledWith("42");
    expect(first).not.toHaveBeenCalled();
    fireEvent.change(selector, {target:{value:""}});
    expect(blank).toHaveBeenCalledWith("Edited");
    rerender(view("Missing", latest, []));
    expect(selector).toHaveDisplayValue("Missing");
    rerender(view("Edited again", latest, [{...records[99]!, title:"Renamed"}]));
    expect(selector).toHaveDisplayValue("Renamed");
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
          documentTitle="Of Conks Session 28"
          records={[record]}
          onSelect={onSelect}
          onNewPlan={onNewPlan}
        />
        <SurfaceContextHost />
      </SurfaceContextProvider>,
    );

    const host = screen.getByTestId("surface-context-host");
    expect(within(host).getByTestId("world-plan-document-select")).toHaveValue(DOC_A);
    expect(within(host).getByRole("option", { name: "Of Conks Session 28" })).toBeInTheDocument();
    expect(within(host).queryByText(/S\d+/)).not.toBeInTheDocument();
    expect(within(host).getByRole("button", { name: "New Adventure" })).toBeInTheDocument();
    expect(within(host).getByRole("button", { name: "New Adventure" })).toHaveTextContent("New Adventure");
    expect(within(host).queryByText("PLAN", { exact: true })).not.toBeInTheDocument();
    expect(within(host).queryByText("Of Conks", { exact: true })).not.toBeInTheDocument();
    fireEvent.click(within(host).getByRole("button", { name: "New Adventure" }));
    expect(onNewPlan).toHaveBeenCalledOnce();
  });

  it("routes blank selection to the existing blank Plan and saved selection to its exact document", () => {
    const onSelect = vi.fn();
    const onNewPlan = vi.fn();
    render(
      <SurfaceContextProvider>
        <WorldPlanSurfaceContext
          worldId="world-a"
          documentId={DOC_A}
          localDraftId={null}
          documentTitle="Saved Plan"
          records={[{ ...record, title: "Saved Plan", target_relpath: null }]}
          onSelect={onSelect}
          onNewPlan={onNewPlan}
        />
        <SurfaceContextHost />
      </SurfaceContextProvider>,
    );
    const selector = screen.getByTestId("world-plan-document-select");
    fireEvent.change(selector, { target: { value: "" } });
    expect(onNewPlan).toHaveBeenCalledOnce();
    fireEvent.change(selector, { target: { value: DOC_A } });
    expect(onSelect).toHaveBeenCalledWith(DOC_A);
  });
});
