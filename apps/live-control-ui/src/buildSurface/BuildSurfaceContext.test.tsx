import { useState } from "react";
import { announceWorkspaceInventoryChange } from "../workspaceLifecycle/workspaceInventoryChange";
import { act, fireEvent } from "@testing-library/react";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterAll, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import {
  SurfaceContextHost,
  SurfaceContextProvider,
} from "../surfaceInteraction/contextHost";
import { fixtureWorkspaceDocumentRecord } from "../planSurface/config/planSessionDescriptor";
import type { MarkdownCanvasSessionValue } from "../markdownCanvas/MarkdownCanvasSession";
import { BuildSurfaceContext } from "./BuildSurfaceContext";
import * as guestSession from "../guestWorld/guestBuildSession";

const recoveryDialogPrototype = Object.getPrototypeOf(document.createElement("dialog"));
const originalRecoveryClose = Object.getOwnPropertyDescriptor(recoveryDialogPrototype, "close");
beforeAll(() => Object.defineProperty(recoveryDialogPrototype, "close", { configurable: true, value(this: HTMLDialogElement) { this.removeAttribute("open"); } }));
const originalRecoveryShowModal = Object.getOwnPropertyDescriptor(recoveryDialogPrototype, "showModal");
beforeAll(() => Object.defineProperty(recoveryDialogPrototype, "showModal", { configurable: true, value(this: HTMLDialogElement) { this.setAttribute("open", ""); } }));
afterAll(() => {
  if (originalRecoveryClose) Object.defineProperty(recoveryDialogPrototype, "close", originalRecoveryClose);
  else Reflect.deleteProperty(recoveryDialogPrototype, "close");
  if (originalRecoveryShowModal) Object.defineProperty(recoveryDialogPrototype, "showModal", originalRecoveryShowModal);
  else Reflect.deleteProperty(recoveryDialogPrototype, "showModal");
});

const selectedWorldMock = vi.hoisted(() => ({ managed: false }));
vi.mock("../selectedWorld/SelectedWorldContext", async original => ({
  ...await original<typeof import("../selectedWorld/SelectedWorldContext")>(),
  useSelectedWorld: () => selectedWorldMock.managed ? {kind:"managed", worldId:"elderwyld", name:"Elderwyld", documentId:null} : {kind:"legacy"},
}));

vi.mock("../graphLens/NativeSourceInspection", () => ({ NativeSourceInspection: ({worldId, initialKind}: {worldId:string; initialKind:string}) => <section aria-label="Shared source browser">{worldId} {initialKind}</section> }));

const DOC_A = "11111111-1111-4111-8111-111111111111";

const sessionMock = vi.hoisted(() => ({
  current: null as MarkdownCanvasSessionValue | null,
}));

vi.mock("../markdownCanvas/MarkdownCanvasSession", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../markdownCanvas/MarkdownCanvasSession")>();
  return {
    ...actual,
    useOptionalMarkdownCanvasSession: () => sessionMock.current,
  };
});

const COMMITTED_AT = "2026-10-18T19:30:00.000Z";

function makeSession(overrides: Partial<MarkdownCanvasSessionValue> = {}): MarkdownCanvasSessionValue {
  const record = fixtureWorkspaceDocumentRecord({
    document_id: DOC_A,
    title: "Faction Notes",
    campaign_id: "longmont-c1",
    kind: "worldbuilding_source",
    document_class: "faction",
    content_status: "committed",
    revision: 1,
    updated_at: COMMITTED_AT,
  }) as MarkdownCanvasSessionValue["record"];
  const snapshot = {
    record,
    loaded_revision: 1,
    markdown: "# Faction Notes",
    content_sha256: "sha",
  } as MarkdownCanvasSessionValue["snapshot"];
  return {
    documentId: DOC_A,
    documentKey: `${DOC_A}:1`,
    phase: "ready_clean",
    record,
    snapshot,
    statusLabel: "Committed",
    dirty: false,
    error: null,
    saveDisabled: false,
    saveDisabledReason: null,
    saveMarkdown: vi.fn(),
    activeCommand: null,
    updateDocumentMetadata: vi.fn(),
    lookupAdmission: vi.fn(() => ({
      ok: true,
      envelope: {
        documentId: DOC_A,
        revision: 1,
        contentSha256: "sha",
        contentStatus: "committed" as const,
        documentKind: "worldbuilding_source" as const,
        surfaceId: "build" as const,
      },
    })),
    ...overrides,
  } as unknown as MarkdownCanvasSessionValue;
}

function renderBuildContext(
  overrides: Partial<Parameters<typeof BuildSurfaceContext>[0]> = {},
) {
  const onSelect = vi.fn();
  const onCreate = vi.fn();
  const onRetryList = vi.fn();

  render(
    <SurfaceContextProvider>
      <BuildSurfaceContext
        activeRecord={fixtureWorkspaceDocumentRecord({
          document_id: DOC_A,
          title: "Faction Notes",
          campaign_id: "longmont-c1",
          kind: "worldbuilding_source",
          document_class: "faction",
        })}
        activeDocumentId={DOC_A}
        documents={[
          fixtureWorkspaceDocumentRecord({
            document_id: DOC_A,
            title: "Faction Notes",
            campaign_id: "longmont-c1",
            kind: "worldbuilding_source",
          }),
        ]}
        listStatus="ready"
        switching={false}
        switchError={null}
        creating={false}
        createError={null}
        activationError={null}
        selectDocument={onSelect}
        createDocument={onCreate}
        retryCreatedDocument={vi.fn()}
        loadDocuments={vi.fn()}
        refreshDocuments={onRetryList}
        destinationOptions={[
          {
            kind: "campaign",
            campaignId: "longmont-c1",
            worldId: "eldyrwild",
            label: "longmont-c1",
            value: "campaign:longmont-c1",
          },
          {
            kind: "campaign",
            campaignId: "longmont-c2",
            worldId: "eldyrwild",
            label: "longmont-c2",
            value: "campaign:longmont-c2",
          },
        ]}
        suggestedDestinationValue="campaign:longmont-c1"
        {...overrides}
      />
      <SurfaceContextHost />
    </SurfaceContextProvider>,
  );

  return { onSelect, onCreate, onRetryList };
}

describe("BuildSurfaceContext", () => {
  beforeEach(() => {
    selectedWorldMock.managed = false;
    sessionMock.current = makeSession();
  });

  it.each(["copied", "error", "dirty", "foreign"] as const)("handles saved page transfer to Adventure: %s", async scenario => {
    const user = userEvent.setup();
    const clipboard = vi.spyOn(navigator.clipboard, "writeText");
    try {
      if (scenario === "error") clipboard.mockRejectedValueOnce(new Error("Clipboard denied"));
      selectedWorldMock.managed = true;
      const session = makeSession();
      const record = { ...session.snapshot!.record, world_id: scenario === "foreign" ? "another-world" : "elderwyld" };
      sessionMock.current = {
        ...session,
        record,
        dirty: scenario === "dirty",
        snapshot: { ...session.snapshot!, record, committed_markdown: "The ferryman wants his bell back." },
      };
      renderBuildContext();
      if (scenario === "foreign") {
        expect(screen.queryByRole("button", { name: "Copy for Adventure" })).not.toBeInTheDocument();
        return;
      }
      const button = screen.getByRole("button", { name: "Copy for Adventure" });
      if (scenario === "dirty") {
        expect(button).toBeDisabled();
        expect(clipboard).not.toHaveBeenCalled();
        return;
      }
      await user.click(button);
      expect(clipboard).toHaveBeenCalledWith("The ferryman wants his bell back.");
      expect(session.saveMarkdown).not.toHaveBeenCalled();
      if (scenario === "copied") {
        expect(await screen.findByRole("link", { name: "Open Adventure" })).toHaveAttribute("href", "/adventure?world=elderwyld");
      } else {
        expect(await screen.findByText(/Could not copy the page/)).toBeInTheDocument();
        expect(screen.queryByRole("link", { name: "Open Adventure" })).not.toBeInTheDocument();
      }
    } finally {
      clipboard.mockRestore();
    }
  });

  it.each([true, false])("uses the document picker for recaps (loaded=%s)", loaded => {
    selectedWorldMock.managed = true;
    renderBuildContext(loaded ? {} : {activeDocumentId:null,activeRecord:null});
    expect(screen.queryByRole("button", { name: "Browse recaps" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open Build document" })).toBeInTheDocument();
  });

  it("explains blocked Save and exposes protected-draft review in the real navbar", async () => {
    const prepare = vi.fn(() => ({ documentId: DOC_A, fence: "fence", editorText: "Local draft", preservedMarkdown: "# Preserved source" }));
    Object.assign(sessionMock.current!, { dirty: true, phase: "ready_dirty", documentId: DOC_A,
      documentKey: `${DOC_A}:1`, exportedMarkdownAuthoritative: true, draftRecoveryAvailable: false,
      saveDisabled: true, saveDisabledReason: "Save is paused to protect a recovered draft.",
      prepareDraftRecovery: prepare, confirmDraftRecovery: vi.fn(), restoreDraftRecovery: vi.fn() });
    renderBuildContext();
    const save = screen.getByTestId("build-navbar-save");
    expect(save).toBeDisabled();
    expect(save).toHaveAccessibleDescription("Save is paused to protect a recovered draft.");
    await userEvent.click(screen.getByRole("button", { name: "Review protected draft", exact: true }));
    expect(prepare).toHaveBeenCalledOnce();
    expect(screen.getByRole("dialog", { name: "Review protected draft" })).toHaveTextContent("Local draft");
    expect(sessionMock.current!.saveMarkdown).not.toHaveBeenCalled();
  });

  it("places the explicit extraction portal slot inside the source navbar", () => {
    const attach = vi.fn();
    renderBuildContext({ extractionTargetRef: attach });
    const slot = within(screen.getByTestId("surface-context-host")).getByTestId("build-extraction-slot");
    expect(attach).toHaveBeenCalledWith(slot);
    expect(slot.closest(".build-surface-context__row")).not.toBeNull();
  });

  it("publishes DOCUMENT with selector, badges, status, and Rename", () => {
    renderBuildContext();

    const host = screen.getByTestId("surface-context-host");
    expect(within(host).queryByText("DOCUMENT")).not.toBeInTheDocument();
    expect(within(host).getByTestId("build-navbar-save")).toBeEnabled();
    expect(within(host).getByText("Page details")).toBeInTheDocument();
    expect(within(host).getByTestId("build-document-select")).toHaveAttribute("aria-haspopup", "dialog");
    expect(within(host).getByText("C1")).toBeInTheDocument();
    expect(within(host).getByText("faction")).toBeInTheDocument();
    const saveStatus = within(host).getByTestId("build-document-status");
    expect(saveStatus.querySelector('[data-save-state="saved"]')).not.toBeNull();
    expect(saveStatus.querySelector("time")).toHaveAttribute("dateTime", COMMITTED_AT);
    expect(within(host).getByTestId("build-document-rename-open")).toHaveTextContent("Rename");
    expect(within(host).getByTestId("build-document-create-open")).toHaveAccessibleName("New page");
    expect(within(host).getByTestId("build-document-create-open")).toHaveTextContent("New page");
    expect(within(host).getByTestId("build-navbar-save")).toHaveAccessibleName("Save");
  });

  it.each([false, true])("shows the selected World name in page details (guest=%s)", (guest) => {
    const guestState = vi.spyOn(guestSession, "guestBuildActive").mockReturnValue(guest);
    selectedWorldMock.managed = true;
    const session = makeSession();
    sessionMock.current = { ...session, record: { ...session.record!, campaign_id: "elderwyld" } };
    renderBuildContext();
    const details = screen.getByText("Page details").closest("details")!;
    expect(within(details).getByText("Elderwyld")).toBeInTheDocument();
    expect(within(details).queryByText("elderwyld")).not.toBeInTheDocument();
    guestState.mockRestore();
  });

  it("saves through the existing document command from the navbar", async () => {
    const user = userEvent.setup();
    renderBuildContext();
    await user.click(screen.getByTestId("build-navbar-save"));
    expect(sessionMock.current!.saveMarkdown).toHaveBeenCalledTimes(1);
    expect(sessionMock.current!.updateDocumentMetadata).not.toHaveBeenCalled();
  });

  it("owns the durable save timestamp in the surface navbar", () => {
    renderBuildContext();

    const host = screen.getByTestId("surface-context-host");
    const status = within(host).getByTestId("build-document-status");
    expect(status.closest(".build-surface-context__row")).not.toBeNull();
    expect(status.querySelector('[data-save-state="saved"]')).not.toBeNull();
    expect(status.querySelector("time")).toHaveAttribute("dateTime", COMMITTED_AT);
    expect(status).not.toHaveTextContent("Committed");
  });

  it("shows empty state when no active record", () => {
    sessionMock.current = null;
    renderBuildContext({
      activeRecord: null,
      activeDocumentId: null,
      documents: [],
    });

    const host = screen.getByTestId("surface-context-host");
    expect(within(host).queryByText("Page details")).not.toBeInTheDocument();
    expect(within(host).getByRole("button", { name: "Open Build document" })).toBeInTheDocument();
    expect(within(host).queryByTestId("build-document-rename-open")).not.toBeInTheDocument();
  });

  it("navigates straight to a local draft", async () => {
    const user = userEvent.setup();
    renderBuildContext();

    const host = screen.getByTestId("surface-context-host");
    await user.click(within(host).getByTestId("build-document-create-open"));
    await user.click(screen.getByRole("button", { name: "Blank page" }));
    expect(new URL(location.href).searchParams.get("localDraft")).toBeTruthy();
    expect(screen.queryByTestId("build-document-create-form")).not.toBeInTheDocument();
  });

  it("prefers live Canvas title over controller preflight title", () => {
    sessionMock.current = makeSession({
      record: fixtureWorkspaceDocumentRecord({
        document_id: DOC_A,
        title: "Renamed On Canvas",
        campaign_id: "longmont-c1",
        kind: "worldbuilding_source",
        document_class: "faction",
      }) as MarkdownCanvasSessionValue["record"],
      statusLabel: "Unsaved changes",
      documentKey: `${DOC_A}:2`,
      phase: "ready_dirty",
      dirty: true,
    });
    renderBuildContext({
      documents: [
        fixtureWorkspaceDocumentRecord({
          document_id: DOC_A,
          title: "Stale List Title",
          campaign_id: "longmont-c1",
          kind: "worldbuilding_source",
        }),
      ],
    });
    expect(screen.getByTestId("build-canvas-title")).toHaveTextContent("Renamed On Canvas");
    expect(screen.getByTestId("build-document-status")).toHaveTextContent("Unsaved changes");
    fireEvent.click(screen.getByTestId("build-document-select"));
    expect(
      within(screen.getByRole("dialog", { name: "Switch Build document" })).getByRole("button", {
        name: "Renamed On Canvas",
      }),
    ).toBeInTheDocument();
    expect(
      within(screen.getByRole("dialog", { name: "Switch Build document" })).queryByRole("button", {
        name: "Stale List Title",
      }),
    ).not.toBeInTheDocument();
  });
});

it("admits Build trash only for a clean verified document in the selected World", () => {
  selectedWorldMock.managed = true;
  sessionMock.current = makeSession();
  renderBuildContext();
  expect(screen.getByRole("button",{name:"Delete",exact:true})).toBeEnabled();
  expect(screen.queryByRole("button",{name:"Trash",exact:true})).not.toBeInTheDocument();
});
it("keeps Build deletion disabled while the source has unsaved edits", () => {
  selectedWorldMock.managed = true;
  sessionMock.current = makeSession({dirty:true, phase:"ready_dirty"});
  renderBuildContext();
  expect(screen.getByRole("button",{name:"Delete",exact:true})).toBeDisabled();
});

it("consumes each Restore inventory event once despite a fresh callback and retains the dirty Build session", () => {
  selectedWorldMock.managed = true;
  sessionMock.current = makeSession({dirty:true, phase:"ready_dirty"});
  const originalSession = sessionMock.current;
  const refresh = vi.fn(), select = vi.fn();
  function FeedbackHarness() {
    const [epoch, setEpoch] = useState(0);
    return <SurfaceContextProvider><span data-testid="refresh-feedback-epoch">{epoch}</span>
      <BuildSurfaceContext activeRecord={originalSession.record} activeDocumentId={DOC_A}
        documents={[originalSession.record!]} listStatus="ready" switching={false} switchError={null}
        creating={false} createError={null} activationError={null} importError={null} pendingImportDocumentId={null}
        selectDocument={select} createDocument={vi.fn()} importSourceDocument={vi.fn()} retryImportSource={vi.fn()}
        retryCreatedDocument={vi.fn()} destinationOptions={[]} suggestedDestinationValue="world:elderwyld"
        suggestedCreateCampaignId="elderwyld"
        loadDocuments={vi.fn()}
        refreshDocuments={() => {refresh(); if (refresh.mock.calls.length < 4) setEpoch(value => value+1);}} />
      <SurfaceContextHost /></SurfaceContextProvider>;
  }
  render(<FeedbackHarness />);
  act(() => announceWorkspaceInventoryChange("elderwyld"));
  expect(refresh).toHaveBeenCalledTimes(1);
  expect(screen.getByTestId("refresh-feedback-epoch")).toHaveTextContent("1");
  act(() => announceWorkspaceInventoryChange("other-world"));
  expect(refresh).toHaveBeenCalledTimes(1);
  act(() => announceWorkspaceInventoryChange("elderwyld"));
  expect(refresh).toHaveBeenCalledTimes(2);
  expect(sessionMock.current).toBe(originalSession);
  expect(sessionMock.current.dirty).toBe(true);
  expect(sessionMock.current.saveMarkdown).not.toHaveBeenCalled();
  expect(select).not.toHaveBeenCalled();
  expect(screen.getByRole("button",{name:"Delete",exact:true})).toBeDisabled();
});

it("keeps retained backups under Page details without a permanent recovery control",()=>{
  sessionMock.current=makeSession({dirty:false, exportedMarkdownAuthoritative:false, draftRecoveryAvailable:true,
    conflictRecovery:{prepare:vi.fn(),resolve:vi.fn(),protectedCopies:null}});
  renderBuildContext();
  expect(screen.queryByText("Draft recovery",{exact:true})).not.toBeInTheDocument();
  expect(screen.getByText("Draft and recovery copies").closest(".build-source-actions")).not.toBeNull();
});
it("sends image intent from the surface navbar",async()=>{
  sessionMock.current=makeSession();renderBuildContext();
  const dispatch=vi.spyOn(window,"dispatchEvent");
  fireEvent.click(screen.getByRole("button", {name:"Toolbox"}));
  await userEvent.click(screen.getByRole("button",{name:"Image Library"}));
  expect(dispatch).toHaveBeenCalledWith(expect.objectContaining({type:"dmb:build-studio-action",detail:"image"}));dispatch.mockRestore();
});

it.each([false, true])("enables guest Images only when released (enabled=%s)", enabled => {
  vi.stubEnv("VITE_HOSTED_GUEST_MEDIA", enabled ? "1" : "0");
  const guest = vi.spyOn(guestSession, "guestBuildActive").mockReturnValue(true);
  selectedWorldMock.managed = true;
  sessionMock.current = makeSession();
  renderBuildContext();
  fireEvent.click(screen.getByRole("button", {name:"Toolbox"}));
  expect(screen.getByRole("button", { name: "Image Library" }).hasAttribute("disabled")).toBe(!enabled);
  guest.mockRestore();
  vi.unstubAllEnvs();
});

it("disables node linking when no reference tool is published even for an editable page",()=>{
 sessionMock.current=makeSession();renderBuildContext();
  fireEvent.click(screen.getByRole("button", {name:"Toolbox"}));
 expect(screen.getByRole("button",{name:"Image Library"})).toBeEnabled();
 expect(screen.getByRole("button",{name:"Link existing node"})).toBeDisabled();
});

it("returns keyboard focus to the toolbox on Escape", async () => {
  sessionMock.current = makeSession();
  renderBuildContext();
  const user = userEvent.setup();
  const trigger = screen.getByRole("button", {name:"Toolbox"});
  expect(screen.queryByRole("button", {name:"Image Library"})).toBeNull();
  trigger.focus();
  await user.keyboard("{Enter}");
  await user.tab();
  expect(screen.getByRole("dialog", {name:"Toolbox"})).toContainElement(document.activeElement as HTMLElement);
  await user.keyboard("{Escape}");
  expect(trigger).toHaveFocus();
  expect(trigger).toHaveAttribute("aria-expanded", "false");
});

it("offers Creative Direction in the managed World Toolbox", () => {
  selectedWorldMock.managed = true;
  sessionMock.current = makeSession();
  renderBuildContext();
  fireEvent.click(screen.getByRole("button", {name:"Toolbox"}));
  expect(screen.getByRole("button", {name:"Creative Direction"})).toHaveAttribute("aria-haspopup","dialog");
});

it("resumes Creative Direction per World and puts a proposal in the editor only on request", async () => {
  const { DirectionEditor } = await import("./DirectionEditor");
  const transport = await import("../api/liveTransport");
  const request = vi.spyOn(transport,"apiFetch").mockResolvedValue(null);
  const editor = (world: string) => <DirectionEditor key={world} world={world} close={() => {}} start/>;
  try {
    const view = render(editor("harbor"));
    fireEvent.click(await screen.findByRole("button",{name:"Campaign"}));
    fireEvent.click(screen.getByText("Next →"));
    fireEvent.click(screen.getByText("Wry"));
    view.rerender(editor("lantern"));
    expect(await screen.findByRole("button",{name:"Campaign"})).toHaveAttribute("aria-pressed","false");
    view.rerender(editor("harbor"));
    expect(await screen.findByRole("button",{name:"Wry"})).toHaveAttribute("aria-pressed","true");
    fireEvent.click(screen.getByText("Next →"));
    fireEvent.click(screen.getByText("Next →"));
    request.mockResolvedValueOnce({trace:{world_id:"harbor",schema:"buddy_operation_trace_v1",calls:[],gaps:[]},
      result:{reply:"A suggestion.",draft:"Let weather speak."}});
    fireEvent.click(screen.getByText("Draft direction"));
    const use = await screen.findByText("Use draft in editor");
    request.mockResolvedValueOnce({trace:{world_id:"harbor",schema:"buddy_operation_trace_v1",calls:[],gaps:[]},
      result:{reply:"It gives the storm a voice.",draft:null}});
    fireEvent.change(screen.getByPlaceholderText(/Keep the humor/),{target:{value:"Why?"}});
    fireEvent.click(screen.getByRole("button",{name:"Ask Buddy"}));
    await screen.findByText(/It gives the storm/);
    expect(use).toBeEnabled();
    expect(screen.getByRole("button",{name:"Save"})).toBeDisabled();
    fireEvent.click(use);
    expect(screen.getByRole("button",{name:"Save"})).toBeEnabled();
    expect(request.mock.calls.filter(([,init]) => init?.method === "POST").map(([url])=>url))
      .toEqual(Array(2).fill("/api/live/worlds/harbor/creative-direction/draft"));
  } finally {
    request.mockRestore();
    sessionStorage.removeItem('buddy:direction:v1:["local_operator",null,"harbor"]');
  }
});

it.each([false, true])("undoes the last Creative Direction save including its switch (changed text %s)", async changeText => {
  const { DirectionEditor } = await import("./DirectionEditor");
  const transport = await import("../api/liveTransport");
  const state = (version: number, enabled: boolean, changed: boolean) => ({
    document: { world_id: "harbor", object_revision: version }, enabled,
    revision: { work_revision_id: changed ? "new" : "old", revision_n: changed ? 2 : 1,
      markdown: changed ? "A new voice." : "An old voice." },
  });
  const request = vi.spyOn(transport, "apiFetch").mockResolvedValueOnce(state(4, true, false));
  try {
    render(<DirectionEditor world="harbor" close={() => {}} />);
    const toggle = await screen.findByRole("checkbox", { name: "Use in creative replies" });
    if (changeText) {
      request.mockResolvedValueOnce({trace:{world_id:"harbor",schema:"buddy_operation_trace_v1",calls:[],gaps:[]},
        result:{reply:"A suggestion.",draft:"A new voice."}});
      fireEvent.click(screen.getByText("Develop with Buddy"));
      fireEvent.change(screen.getByPlaceholderText(/Keep the humor/), {target:{value:"Try a new voice."}});
      fireEvent.click(screen.getByRole("button", { name: "Ask Buddy" }));
      fireEvent.click(await screen.findByText("Replace editor text with draft"));
    }
    fireEvent.click(toggle);
    request.mockResolvedValueOnce(state(5, false, changeText));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await screen.findByText("Saved.");
    expect(toggle).not.toBeChecked();
    request.mockResolvedValueOnce(state(6, true, false));
    fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(JSON.parse(String(request.mock.calls.at(-1)?.[1]?.body))).toEqual({
      expected_revision: 5, markdown: "An old voice.", enabled: true,
    });
    await screen.findByText("Last save undone.");
    expect(toggle).toBeChecked();
    expect(screen.queryByRole("button", {name:"Undo"})).toBeNull();
  } finally { request.mockRestore(); }
});
