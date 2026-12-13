import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import {
  SurfaceContextHost,
  SurfaceContextProvider,
} from "../../surfaceInteraction/contextHost";
import { WorldPlanSurfaceContext } from "./PlanSurfaceContext";

const DOC_A = "11111111-1111-4111-8111-111111111111";

describe("WorldPlanSurfaceContext", () => {
  it("publishes exact World/document navigation without campaign or session controls", () => {
    const onSelect = vi.fn();
    const onNewPlan = vi.fn();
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
    render(
      <SurfaceContextProvider>
        <WorldPlanSurfaceContext
          worldId="world-a"
          worldName="Of Conks"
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
          worldName="Of Conks"
          documentId={DOC_A}
          localDraftId={null}
          documentTitle="Saved Plan"
          records={[{
            schema_version: "dmb_world_owned_plan_record_v2",
            scope_mode: "world",
            document_id: DOC_A,
            title: "Saved Plan",
            campaign_id: null,
            world_id: "world-a",
            target_session: null,
            kind: "plan",
            target_relpath: null,
            status: "active",
            content_status: "committed",
            revision: 1,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-01-01T00:00:00Z",
          }]}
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
