import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import {
  SurfaceContextHost,
  SurfaceContextProvider,
} from "../../surfaceInteraction/contextHost";
import {
  fixturePlanDocumentDescriptor,
  fixtureWorkspaceDocumentRecord,
} from "../config/planSessionDescriptor";
import { PlanSurfaceContext, WorldPlanSurfaceContext } from "./PlanSurfaceContext";

const DOC_A = "11111111-1111-4111-8111-111111111111";

function renderPlanContext(overrides: Partial<Parameters<typeof PlanSurfaceContext>[0]> = {}) {
  const onSelect = vi.fn();
  const onRetryList = vi.fn();
  const onSubmit = vi.fn();

  render(
    <SurfaceContextProvider>
      <PlanSurfaceContext
        campaignId="longmont-c2"
        liveSession={22}
        memorySession={null}
        documents={[
          fixtureWorkspaceDocumentRecord({
            document_id: DOC_A,
            title: "C2 Session 23 Prep",
            target_session: 23,
          }),
        ]}
        listStatus="ready"
        activeDocument={fixturePlanDocumentDescriptor({
          documentId: DOC_A,
          title: "C2 Session 23 Prep",
          targetSession: 23,
        })}
        switching={false}
        switchError={null}
        onSelect={onSelect}
        onRetryList={onRetryList}
        createControlProps={{
          campaignId: "longmont-c2",
          campaignLabel: "Longmont C2",
          suggestedSession: 23,
          suggestedTitle: "C2 Session 23 Prep",
          onSubmit,
        }}
        {...overrides}
      />
      <SurfaceContextHost />
    </SurfaceContextProvider>,
  );

  return { onSelect, onRetryList, onSubmit };
}

describe("PlanSurfaceContext", () => {
  it("publishes selector and shared create action without redundant metadata in the context host", () => {
    renderPlanContext({
      saveStatusLabel: "Unsaved local changes",
    });

    const host = screen.getByTestId("surface-context-host");
    expect(within(host).queryByText("PREP")).not.toBeInTheDocument();
    expect(within(host).getByTestId("plan-document-select")).toHaveValue(DOC_A);
    expect(within(host).getByTestId("plan-canvas-title")).toHaveTextContent("C2 Session 23 Prep");
    expect(within(host).queryByText("S23")).not.toBeInTheDocument();
    expect(within(host).queryByTestId("plan-canvas-save-status")).not.toBeInTheDocument();
    expect(within(host).getByTestId("plan-document-create-open")).toHaveAccessibleName("New Plan");
  });

  it("shows empty prep state and create action when no active document", () => {
    renderPlanContext({
      activeDocument: null,
      documents: [],
      listStatus: "ready",
    });

    const host = screen.getByTestId("surface-context-host");
    expect(within(host).getByText("No Plan loaded")).toBeInTheDocument();
    expect(within(host).queryByTestId("plan-document-select")).not.toBeInTheDocument();
    expect(within(host).getByTestId("plan-document-create-open")).toBeInTheDocument();
  });

  it("surfaces switching and switch errors in the PREP module", () => {
    renderPlanContext({
      switching: true,
      switchError: "Could not open the selected prep document.",
    });

    const host = screen.getByTestId("surface-context-host");
    expect(within(host).getByText("Switching…")).toBeInTheDocument();
    expect(within(host).getByText(/Could not open the selected prep document/i)).toBeInTheDocument();
  });

  it("opens the new prep popover from the context bar", async () => {
    const user = userEvent.setup();
    renderPlanContext();

    const host = screen.getByTestId("surface-context-host");
    await user.click(within(host).getByTestId("plan-document-create-open"));

    expect(screen.getByTestId("surface-context-popover")).toBeInTheDocument();
    expect(within(screen.getByTestId("surface-context-popover")).getByText("New Plan")).toBeInTheDocument();
    expect(screen.getByTestId("plan-document-create-form")).toBeInTheDocument();
  });

  it("selects by exact documentId", async () => {
    const user = userEvent.setup();
    const DOC_B = "22222222-2222-4222-8222-222222222222";
    const { onSelect } = renderPlanContext({
      documents: [
        fixtureWorkspaceDocumentRecord({ document_id: DOC_A, title: "Prep A", target_session: 23 }),
        fixtureWorkspaceDocumentRecord({ document_id: DOC_B, title: "Prep B", target_session: 26 }),
      ],
    });

    const host = screen.getByTestId("surface-context-host");
    await user.selectOptions(within(host).getByTestId("plan-document-select"), DOC_B);
    expect(onSelect).toHaveBeenCalledWith(DOC_B);
  });
});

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
          title="Of Conks Session 28"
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
    expect(within(host).getByRole("button", { name: "New Plan" })).toBeInTheDocument();
    expect(within(host).getByRole("button", { name: "New Plan" })).toHaveTextContent("New Plan");
    expect(within(host).queryByText("PLAN", { exact: true })).not.toBeInTheDocument();
    expect(within(host).queryByText("Of Conks", { exact: true })).not.toBeInTheDocument();
    fireEvent.click(within(host).getByRole("button", { name: "New Plan" }));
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
          title="Saved Plan"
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
