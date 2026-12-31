import * as receipts from "../api/documentReceipts";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as campaigns from "../api/buildCampaigns";
import * as liveApi from "../api/liveApi";
import * as worldbuildingApi from "../api/buildWorldbuildingApi";
import * as selectedWorld from "../selectedWorld/SelectedWorldContext";
import {
  buildInitialWorkspaceDocumentLocalState,
  writeWorkspaceDocumentLocalState,
} from "../tiptap/state/tiptapLocalState";
import { BuildCanvasTestProvider } from "./buildCanvasTestProvider";
import { BuildIngestToolbar } from "./BuildIngestToolbar";

vi.mock("../api/liveApi", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/liveApi")>();
  return {
    ...actual,
    getWorkspaceDocumentSnapshot: vi.fn(),
    getNativeWorldSourceAdmissionStatus: vi.fn(),
    admitNativeWorldSource: vi.fn(),
    authenticatedApiFetch: vi.fn(),
    launchExtractionRun: vi.fn(),
    getExtractionRunStatus: vi.fn(),
    updateWorkspaceDocumentMetadata: vi.fn(),
  };
});

const DOC_ID = "ffffffff-ffff-4fff-8fff-ffffffffffff";
const DOC_B = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
const RUN_ID = "99999999-9999-4999-8999-999999999999";
const RUN_B = "88888888-8888-4888-8888-888888888888";
const ARTIFACT = "artifact:worldbuilding:x";

function nativeSourceStatus(state: "pending" | "admitted" = "pending") {
  return {
    schema_version: "dmb_native_world_source_admission_status_v1" as const,
    state,
    code: state === "pending" ? "native_admission_pending" : null,
    message: state === "pending" ? "Saved source is pending" : null,
    world_id: "eldyrwild",
    document_id: DOC_ID,
    loaded_revision: 2,
    body_sha256: "b".repeat(64),
    admission_id: "admission-id",
    space_id: "eldyrwild",
    published_revision_id: state === "admitted" ? "rev:2" : null,
    source_artifact_id: state === "admitted" ? "source:1" : null,
    source_revision_id: state === "admitted" ? "source-rev:1" : null,
    evidence_ref_id: state === "admitted" ? "evidence:1" : null,
    span_start_byte: state === "admitted" ? 0 : null,
    span_end_byte: state === "admitted" ? 10 : null,
  };
}

function seedCleanLocal(documentId: string, revision: number, sha: string) {
  writeWorkspaceDocumentLocalState(window.localStorage, {
    ...buildInitialWorkspaceDocumentLocalState({
      documentId,
      title: "Source",
      campaignId: "eldyrwild",
      kind: "worldbuilding_source",
      targetSession: null,
      surface: "build",
      baseRevision: revision,
      baseContentSha256: sha,
      starterContent: { type: "doc", content: [] },
    }),
    dirty: false,
  });
}

function snapshot(documentId: string, revision: number, sha: string, contentStatus: "draft" | "committed" = "committed") {
  return {
    schema_version: "dmb_workspace_document_snapshot_v1" as const,
    record: {
      schema_version: "dmb_workspace_document_record_v1" as const,
      document_id: documentId,
      title: "Source",
      campaign_id: "eldyrwild",
      target_session: null,
      kind: "worldbuilding_source" as const,
      target_relpath: `out/workspace/worldbuilding/${documentId}.md`,
      status: "active" as const,
      content_status: contentStatus,
      revision,
      created_at: "2026-07-22T00:00:00Z",
      updated_at: "2026-07-22T00:00:00Z",
      source_domain: "worldbuilding",
      profile_id: "worldbuilding_shepherds_flock_v0@0.1",
      document_class: "lore",
      authority_state: "draft" as const,
      visibility_state: "internal" as const,
    },
    markdown: "# Source\n",
    content_sha256: sha,
    file_fingerprint: "fp",
    file_exists: true,
    loaded_revision: revision,
  };
}

describe("BuildIngestToolbar", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    window.history.pushState({}, "", `/build?documentId=${DOC_ID}`);
    seedCleanLocal(DOC_ID, 2, "sha-2");
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(
      snapshot(DOC_ID, 2, "sha-2"),
    );
    vi.mocked(liveApi.getNativeWorldSourceAdmissionStatus).mockResolvedValue(
      nativeSourceStatus(),
    );
    vi.mocked(liveApi.admitNativeWorldSource).mockResolvedValue(
      nativeSourceStatus("admitted"),
    );
  });

  it("replaces routine Extract controls with status for an automatically owned revision", async () => {
    const world = vi.spyOn(selectedWorld, "useSelectedWorld").mockReturnValue({
      kind: "managed", worldId: "eldyrwild", name: "World", documentId: DOC_ID,
    });
    const status = vi.spyOn(worldbuildingApi, "readAutomaticMarkdownStatus").mockResolvedValue({
      state: "pending", document_revision: 2,
    });
    try {
      render(<BuildCanvasTestProvider documentId={DOC_ID}><BuildIngestToolbar documentId={DOC_ID} /></BuildCanvasTestProvider>);
      expect(await screen.findByText("Automatic extraction in progress…")).toBeVisible();
      expect(screen.queryByTestId("build-extract-button")).not.toBeInTheDocument();
      expect(screen.queryByLabelText("Extraction approach")).not.toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Run gazetteer extraction" })).toBeVisible();
    } finally {
      world.mockRestore();
      status.mockRestore();
    }
  });

  describe("registered recap settings", () => {
    const binding = "a".repeat(64);
    const catalog = { binding, campaign_ids: ["winter-campaign"], can_create: true };
    const renderToolbar = () => render(
      <BuildCanvasTestProvider documentId={DOC_ID}><BuildIngestToolbar documentId={DOC_ID} /></BuildCanvasTestProvider>,
    );
    const saved = snapshot(DOC_ID, 2, "sha-2");
    function seed(recap_campaign_id?: string) {
      vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({
        ...saved, record: { ...saved.record, world_id: "eldyrwild", title: "Session 31 – A Day at the Spa",
          ...(recap_campaign_id ? { recap_campaign_id, recap_session: 8 } : {}) },
      });
    }
    beforeEach(() => {
      const world = vi.spyOn(selectedWorld, "useSelectedWorld").mockReturnValue({
        kind: "managed", worldId: "eldyrwild", name: "World", documentId: DOC_ID,
      });
      const listing = vi.spyOn(campaigns, "listBuildCampaigns").mockResolvedValue(catalog);
      seed();
      return () => { world.mockRestore(); listing.mockRestore(); };
    });

    it("keeps a legacy deep link available without launching or migrating", async () => {
      vi.stubEnv("VITE_BUILD_AUTHORING","1");
      vi.stubEnv("VITE_BUILD_RECEIPTS","1");
      const read = vi.spyOn(receipts,"readDocumentReceipts").mockResolvedValue({
        document_id:DOC_ID,world_id:"eldyrwild",revision:2,content_sha256:"sha-2",
        blockers:[],history:[],current:null,state:"history_only",
      });
      try {
        window.history.pushState({}, "", `/build?documentId=${DOC_ID}&extractionRunId=${RUN_ID}`);
        vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue({
          schema_version: "dmb_extraction_run_status_v1",
          run: {
            schema_version: "dmb_extraction_run_v1",
            version: "1.0",
            run_id: RUN_ID,
            source_artifact_id: ARTIFACT,
            source_domain: "worldbuilding",
          profile_id: "worldbuilding_shepherds_flock_v0@0.1",
            status: "reviewable",
          },
          source_artifact_id: ARTIFACT,
          document_id: DOC_ID,
          document_revision: 2,
          source_content_sha256: "sha-2",
          graph_review_handoff: {
            href: `/build?extractionRunId=${RUN_ID}&sourceArtifactId=${ARTIFACT}&documentId=${DOC_ID}&revision=2`,
            extraction_run_id: RUN_ID,
            source_artifact_id: ARTIFACT,
            document_id: DOC_ID,
            document_revision: 2,
          },
        });
        render(<BuildCanvasTestProvider documentId={DOC_ID}>
          <BuildIngestToolbar documentId={DOC_ID} reviewTarget={document.createElement("div")} />
        </BuildCanvasTestProvider>);
        await userEvent.click(await screen.findByRole("button",{name:"Page status"}));
        expect(await screen.findByTestId("build-open-graph-review")).toBeEnabled();
        expect(screen.queryByText("Extraction")).toBeNull();
        expect(liveApi.launchExtractionRun).not.toHaveBeenCalled();
        expect(liveApi.updateWorkspaceDocumentMetadata).not.toHaveBeenCalled();
      } finally {
        window.history.replaceState({}, "", "/build");
        read.mockRestore();
        vi.unstubAllEnvs();
      }
    });

    it.each(["recap", "worldbuilding"] as const)(
      "waits for an explicit %s processing request before reading the campaign catalog", async kind => {
        vi.stubEnv("VITE_BUILD_AUTHORING", "1");
        vi.stubEnv("VITE_BUILD_RECEIPTS", "1");
        const digest = "c".repeat(64);
        const record = {...saved.record, world_id:"eldyrwild", require_processing_intent:true,
          document_class:kind === "recap" ? "recap" : "lore",
          ...(kind === "recap" && {recap_campaign_id:"winter-campaign", recap_session:31})};
        vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({...saved, record, content_sha256:digest,
          committed_content_sha256:digest, committed_markdown:saved.markdown});
        const read = vi.spyOn(receipts, "readDocumentReceipts").mockResolvedValue({
          document_id:DOC_ID, world_id:"eldyrwild", revision:2, content_sha256:digest,
          blockers:[], history:[], state:"ready", current:null,
        });
        let resolveListing!: (value:typeof catalog) => void;
        const list = vi.mocked(campaigns.listBuildCampaigns).mockReturnValueOnce(
          new Promise(resolve => {resolveListing = resolve;}),
        );
        const request = vi.mocked(liveApi.authenticatedApiFetch).mockResolvedValue({
          response:Response.json({operation_id:RUN_ID, page_revision:2, binding, content_sha256:digest}),
          csrf:null, requestEpoch:1,
        });
        try {
          renderToolbar();
          const process = await screen.findByRole("button", {name:new RegExp("Process " + kind)});
          expect(list).not.toHaveBeenCalled();
          expect(process).toBeEnabled();
          await userEvent.click(process);
          expect(list).toHaveBeenCalledTimes(1);
          expect(request).not.toHaveBeenCalled();
          resolveListing(catalog);
          await screen.findByText("Processing request received.");
          expect(request).toHaveBeenCalledTimes(1);
          expect(JSON.parse(request.mock.calls[0][1]?.body as string)).toMatchObject({
            document_id:DOC_ID, expected_revision:2, expected_content_sha256:digest, binding, kind,
          });
        } finally {
          read.mockRestore();
          vi.unstubAllEnvs();
        }
      },
    );

    it.each(["denied", "campaign absent", "offline"] as const)(
      "does not keep a processing intent after a deferred lookup is %s", async scenario => {
        vi.stubEnv("VITE_BUILD_AUTHORING", "1");
        vi.stubEnv("VITE_BUILD_RECEIPTS", "1");
        const digest = "c".repeat(64);
        const record = {...saved.record, world_id:"eldyrwild", require_processing_intent:true,
          document_class:"recap", recap_campaign_id:"winter-campaign", recap_session:31};
        vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({...saved, record, content_sha256:digest,
          committed_content_sha256:digest, committed_markdown:saved.markdown});
        const read = vi.spyOn(receipts, "readDocumentReceipts").mockResolvedValue({
          document_id:DOC_ID, world_id:"eldyrwild", revision:2, content_sha256:digest,
          blockers:[], history:[], state:"ready", current:null,
        });
        let resolveListing!: (value:typeof catalog | "denied") => void;
        const list = vi.mocked(campaigns.listBuildCampaigns).mockReturnValueOnce(
          new Promise(resolve => {resolveListing = resolve;}),
        );
        try {
          renderToolbar();
          const process = await screen.findByRole("button", {name:/Process recap/});
          expect(list).not.toHaveBeenCalled();
          await userEvent.click(process);
          if (scenario === "offline") fireEvent(window, new Event("offline"));
          resolveListing(scenario === "denied" ? "denied"
            : scenario === "campaign absent" ? {...catalog, campaign_ids:[]} : catalog);
          await screen.findByText(/Processing didn’t start/);
          expect(liveApi.authenticatedApiFetch).not.toHaveBeenCalled();
          if (scenario === "offline") {
            fireEvent(window, new Event("online"));
            await waitFor(() => expect(screen.getByRole("button", {name:/Process recap/})).toBeEnabled());
            expect(liveApi.authenticatedApiFetch).not.toHaveBeenCalled();
          } else {
            await userEvent.click(await screen.findByRole("button", {name:/Check settings/}));
            expect(screen.getByRole("dialog", {name:"Document type and target"})).toBeVisible();
            if (scenario === "denied") {
              await userEvent.click(screen.getByRole("button", {name:"Refresh campaigns"}));
              await waitFor(() => expect(list).toHaveBeenCalledTimes(2));
              await waitFor(() => expect(screen.getByRole("button", {name:/Process recap/})).toBeEnabled());
              expect(liveApi.authenticatedApiFetch).not.toHaveBeenCalled();
            }
          }
        } finally {
          read.mockRestore();
          vi.unstubAllEnvs();
        }
      },
    );

    it("rechecks a delayed reservation without replaying a lost request", async () => {
      const state = "queued";
      sessionStorage.clear();
      vi.stubEnv("VITE_BUILD_AUTHORING","1");
      vi.stubEnv("VITE_BUILD_RECEIPTS","1");
      const read = vi.spyOn(receipts,"readDocumentReceipts");
      try {
        const digest = "c".repeat(64);
        const record = {...saved.record, world_id:"eldyrwild", require_processing_intent:true,
          document_class:"recap", recap_campaign_id:"winter-campaign", recap_session:31};
        vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({...saved, record, content_sha256:digest,
          committed_content_sha256:digest, committed_markdown:saved.markdown});
        const ready = {document_id:DOC_ID, world_id:"eldyrwild", revision:2, content_sha256:digest,
          blockers:[], history:[], state:"ready" as const, current:null};
        vi.mocked(liveApi.authenticatedApiFetch).mockRejectedValueOnce(Error("502"));
        read.mockResolvedValueOnce(ready).mockResolvedValueOnce(ready).mockResolvedValue({ ...ready,
          state, current:{state, revision:2, content_sha256:digest, source:"requested",
            campaign_id:"winter-campaign", session:31, run_id:RUN_ID, source_artifact_id:ARTIFACT,
            support:"unknown", extraction:"reviewable", publication:"unknown",
            updated_at:"2026-12-16T00:00:00Z", counts:null}});
        renderToolbar();
        const action = await screen.findByRole("button",{name:/Process recap/});
        expect(action).toHaveTextContent(/^Process$/);
        expect(action.closest(".build-process-slot")).toBeInTheDocument();
        await waitFor(()=>expect(action).toBeEnabled());
        await userEvent.click(action);
        await screen.findByRole("button",{name:"Check request"});
        await screen.findByRole("button",{name:"Queued"}, {timeout:3500});
        expect(liveApi.authenticatedApiFetch).toHaveBeenCalledTimes(1);
        expect(liveApi.launchExtractionRun).not.toHaveBeenCalled();
      } finally { read.mockRestore(); vi.unstubAllEnvs(); }
    });

    it.each(["queued","unknown","completed","failed","offline"] as const)(
      "uses a single receipt slot and does not resubmit %s work", async state => {
      sessionStorage.clear();
      vi.stubEnv("VITE_BUILD_AUTHORING","1");
      vi.stubEnv("VITE_BUILD_RECEIPTS","1");
      const read = vi.spyOn(receipts,"readDocumentReceipts");
      try {
        const digest = "c".repeat(64);
        const record = {...saved.record, world_id:"eldyrwild", require_processing_intent:true,
          document_class:"recap", recap_campaign_id:"winter-campaign", recap_session:31};
        vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({...saved, record, content_sha256:digest,
          committed_content_sha256:digest, committed_markdown:saved.markdown});
        if (state === "offline") read.mockRejectedValue(Error("Unexpected token <html>"));
        else read.mockResolvedValue({document_id:DOC_ID, world_id:"eldyrwild", revision:2, content_sha256:digest,
          blockers:[], history:[], state, current:{state, revision:2, content_sha256:digest, source:"requested",
            campaign_id:"winter-campaign", session:31, run_id:RUN_ID, source_artifact_id:ARTIFACT,
            support:"unknown", extraction:"reviewable", publication:state==="completed"?"no_change":"unknown",
            updated_at:"2026-12-16T00:00:00Z", counts:{created:0,changed:0,held:0,unknown:0,unchanged:0,rejected:0}}});
        renderToolbar();
        const label = {queued:"Queued",unknown:"Unconfirmed",completed:"No changes",failed:"Processing failed",offline:"Reconnecting…"}[state];
        const result = await screen.findByRole("button",{name:label});
        expect(result.closest(".build-process-slot")).toBeInTheDocument();
        expect(screen.queryByRole("button",{name:/^Process (recap|changes)$/})).toBeNull();
        await userEvent.click(result);
        expect(screen.getByRole("dialog",{name:"Processing details"})).toBeVisible();
        expect(screen.queryByText(/Unexpected token/)).toBeNull();
        expect(liveApi.authenticatedApiFetch).not.toHaveBeenCalled();
        expect(liveApi.launchExtractionRun).not.toHaveBeenCalled();
      } finally { read.mockRestore(); vi.unstubAllEnvs(); }
    });

    it.each(["delay","retry","missing"])("preserves a session edit across campaign lookup (%s)", async scenario => {
      sessionStorage.clear();
      const user = userEvent.setup();
      const record = {...saved.record,world_id:"eldyrwild",require_processing_intent:true,document_class:"recap",
        recap_campaign_id:"winter-campaign",recap_session:8};
      vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({...saved,record});
      let release!: (value:typeof catalog) => void;
      const delayed = new Promise<typeof catalog>(resolve => {release = resolve;});
      const list = vi.mocked(campaigns.listBuildCampaigns);
      if (scenario === "retry") list.mockRejectedValueOnce(Error("failed"));
      list.mockReturnValueOnce(delayed);
      vi.mocked(liveApi.updateWorkspaceDocumentMetadata).mockResolvedValue({...record,revision:3,recap_session:31});
      renderToolbar();
      const input = await screen.findByLabelText("Session number");
      await user.clear(input);
      await user.type(input,"31");
      if (scenario === "retry") await user.click(screen.getByRole("button",{name:"Refresh campaigns"}));
      expect(liveApi.updateWorkspaceDocumentMetadata).not.toHaveBeenCalled();
      release(scenario === "missing" ? {...catalog,campaign_ids:["other"]} : catalog);
      if (scenario === "missing") {
        await screen.findByText(/Choose a verified campaign again/);
        expect(screen.getByRole("button",{name:"Process recap"})).toBeDisabled();
        expect(liveApi.updateWorkspaceDocumentMetadata).not.toHaveBeenCalled();
      } else {
        await waitFor(() => expect(liveApi.updateWorkspaceDocumentMetadata).toHaveBeenCalledWith(DOC_ID,{
          expected_revision:2,recap_campaign_id:"winter-campaign",recap_session:31,recap_binding:binding,
        }));
      }
      expect(input).toHaveValue("31");
      expect(liveApi.authenticatedApiFetch).not.toHaveBeenCalled();
      sessionStorage.clear();
    });

    it("allows discarding a restored campaign draft after a World binding change", async () => {
      sessionStorage.clear();
      const user = userEvent.setup();
      const record = {...saved.record,world_id:"eldyrwild",require_processing_intent:true,document_class:null};
      vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({...saved,record});
      const first = renderToolbar();
      await screen.findByRole("button", {name:"Worldbuilding", pressed:false});
      await user.click(screen.getByRole("button",{name:"Recap"}));
      await user.selectOptions(screen.getByLabelText("Campaign"),"winter-campaign");
      await user.type(screen.getByLabelText("Session number"),"33");
      first.unmount();
      vi.mocked(campaigns.listBuildCampaigns).mockResolvedValueOnce({...catalog,binding:"b".repeat(64),campaign_ids:[]});
      renderToolbar();
      expect(await screen.findByText("Create campaign and apply details")).toBeDisabled();
      await user.click(screen.getByText("Discard unsaved settings"));
      expect(screen.queryByLabelText(/New campaign identifier/)).toBeNull();
      expect(liveApi.updateWorkspaceDocumentMetadata).not.toHaveBeenCalled();
      sessionStorage.clear();
    });

    it("offers explicit repair of a saved campaign missing from an empty catalog", async () => {
      sessionStorage.clear();
      const record = {...saved.record, world_id:"eldyrwild", require_processing_intent:true,
        document_class:"recap",recap_campaign_id:"winter-campaign",recap_session:8};
      vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({...saved,record});
      vi.mocked(campaigns.listBuildCampaigns).mockResolvedValueOnce({...catalog,campaign_ids:[]});
      const update = vi.mocked(liveApi.updateWorkspaceDocumentMetadata).mockResolvedValueOnce(record);
      renderToolbar();
      const id = await screen.findByLabelText(/New campaign identifier/);
      expect(id).toHaveValue("winter-campaign");
      expect(id).toHaveAttribute("readonly");
      expect(update).not.toHaveBeenCalled();
      await userEvent.click(screen.getByText("Create campaign and apply details"));
      expect(update).toHaveBeenCalledExactlyOnceWith(DOC_ID,{expected_revision:2, recap_session:8,
        recap_campaign_id:"winter-campaign",register_recap_campaign:true,recap_binding:binding});
      await waitFor(()=>expect(screen.getByLabelText("Campaign")).toHaveValue("winter-campaign"));
    });

    it.each(["owner","denied","conflict"])("registers the first campaign only by explicit owner action (%s)", async scenario => {
      sessionStorage.clear();
      const user = userEvent.setup();
      const record = {...saved.record, world_id:"eldyrwild", require_processing_intent:true, document_class:null};
      vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({...saved, record});
      const empty = {...catalog,campaign_ids:[],can_create:scenario !== "denied"};
      const listing = vi.mocked(campaigns.listBuildCampaigns).mockResolvedValueOnce(empty);
      const update = vi.mocked(liveApi.updateWorkspaceDocumentMetadata);
      renderToolbar();
      await screen.findByRole("button", {name:"Worldbuilding", pressed:false});
      await user.click(screen.getByRole("button",{name:"Recap"}));
      if (scenario === "denied") {
        expect(await screen.findByText(/Ask the World owner/)).toBeVisible();
        expect(screen.queryByLabelText(/New campaign identifier/)).toBeNull();
        return;
      }
      const identifier = await screen.findByLabelText(/New campaign identifier/);
      await user.type(screen.getByLabelText("Session number"),"33");
      await user.type(identifier,"bad id");
      const create = screen.getByText("Create campaign and apply details");
      expect(create).toBeDisabled();
      await user.clear(identifier);
      await user.type(identifier,"winter-campaign");
      expect(update).not.toHaveBeenCalled();
      if (scenario === "conflict") {
        listing.mockResolvedValueOnce(empty);
        update.mockRejectedValueOnce(Error("conflict"));
      } else update.mockResolvedValueOnce({...record,revision:3,document_class:"recap",
          recap_campaign_id:"winter-campaign",recap_session:33});
      await user.click(create);
      await waitFor(()=>expect(listing).toHaveBeenCalledTimes(2));
      expect(update).toHaveBeenCalledExactlyOnceWith(DOC_ID,{expected_revision:2,
        recap_campaign_id:"winter-campaign", recap_session:33, recap_binding:binding, register_recap_campaign:true});
      if (scenario === "conflict") expect(await screen.findByText(/Couldn’t confirm campaign creation/)).toBeVisible();
      else expect(await screen.findByLabelText("Campaign")).toHaveValue("winter-campaign");
      expect(screen.getByLabelText("Session number")).toHaveValue("33");
      expect(liveApi.authenticatedApiFetch).not.toHaveBeenCalled();
      sessionStorage.clear();
    });

    it.each([true, false])("flushes enrolled recap settings before an intentional R4 handoff, accepted=%s", async accepted => {
      sessionStorage.clear();
      const user = userEvent.setup();
      const digest = "c".repeat(64);
      const record = {...saved.record, world_id:"eldyrwild", require_processing_intent:true, document_class:null};
      vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({...saved, record, content_sha256:digest,
        committed_content_sha256:digest, committed_markdown:saved.markdown});
      vi.mocked(liveApi.updateWorkspaceDocumentMetadata).mockImplementationOnce(async () => {
        if (!accepted) throw Error("conflict");
        return {...record, revision:3, document_class:"recap", recap_campaign_id:"winter-campaign", recap_session:31};
      });
      vi.mocked(liveApi.authenticatedApiFetch).mockResolvedValue({response:Response.json({
        operation_id:RUN_ID, page_revision:3, binding, content_sha256:digest}), csrf:null, requestEpoch:1});
      renderToolbar();
      await screen.findByRole("button", {name:"Worldbuilding", pressed:false});
      await user.click(screen.getByRole("button", {name:"Recap"}));
      await user.selectOptions(screen.getByLabelText("Campaign"), "winter-campaign");
      await user.type(screen.getByLabelText("Session number"), "31");
      expect(liveApi.authenticatedApiFetch).not.toHaveBeenCalled();
      await user.click(screen.getByRole("button", {name:"Process recap"}));
      if (accepted) {
        await screen.findByText("Processing request received.");
        const calls = vi.mocked(liveApi.authenticatedApiFetch).mock.calls;
        expect(calls).toHaveLength(1);
        expect(JSON.parse(calls[0][1]?.body as string)).toMatchObject({document_id:DOC_ID, managed_world_id:"eldyrwild",
          expected_revision:3, expected_content_sha256:digest, binding, kind:"recap", campaign_id:"winter-campaign", session:31});
      } else {
        await screen.findByText(/Processing didn’t start/);
        expect(liveApi.authenticatedApiFetch).not.toHaveBeenCalled();
      }
      expect(liveApi.launchExtractionRun).not.toHaveBeenCalled();
      sessionStorage.clear();
    });

    it("loads a saved campaign and prevents a second manual launch", async () => {
      seed("winter-campaign");
      renderToolbar();
      expect(await screen.findByRole("combobox", { name: "Campaign" })).toHaveValue("winter-campaign");
      expect(screen.getByLabelText("Session number")).toHaveValue("8");
      expect(screen.getByRole("button", { name: "Apply recap details" })).toBeDisabled();
      expect(screen.getByRole("button", { name: "Worldbuilding" })).toBeDisabled();
      expect(screen.queryByTestId("build-extract-button")).not.toBeInTheDocument();
    });

    it("preserves historical 2 until the GM explicitly chooses a verified replacement", async () => {
      const user = userEvent.setup();
      seed("2");
      renderToolbar();
      expect(await screen.findByText("2")).toBeInTheDocument();
      const campaign = screen.getByRole("combobox", { name: "Campaign" });
      expect(campaign).toHaveValue("");
      const apply = screen.getByRole("button", { name: "Apply recap details" });
      expect(apply).toBeDisabled();
      await user.selectOptions(campaign, "winter-campaign");
      await user.click(apply);
      expect(liveApi.updateWorkspaceDocumentMetadata).toHaveBeenCalledWith(DOC_ID, {
        expected_revision: 2, recap_campaign_id: "winter-campaign", recap_session: 8, recap_binding: binding,
      });
    });

    it("suggests but never overwrites, and fences the session range", async () => {
      const user = userEvent.setup();
      renderToolbar();
      await user.click(await screen.findByRole("button", { name: "Recap" }));
      expect(await screen.findByRole("combobox", { name: "Campaign" })).toHaveValue("winter-campaign");
      const session = screen.getByLabelText("Session number");
      expect(session).toHaveValue("");
      await user.click(screen.getByText("Use session 31 from title"));
      expect(session).toHaveValue("31");
      const apply = screen.getByRole("button", { name: "Apply recap details" });
      expect(apply).toBeEnabled();
      await user.clear(session);
      await user.type(session, "2147483648");
      expect(apply).toBeDisabled();
      expect(screen.queryByText("Use session 31 from title")).not.toBeInTheDocument();
      expect(liveApi.updateWorkspaceDocumentMetadata).not.toHaveBeenCalled();
    });

    it("disambiguates similar labels and clears selections on a World switch", async () => {
      const user = userEvent.setup();
      vi.mocked(campaigns.listBuildCampaigns).mockResolvedValue({ ...catalog, campaign_ids: ["winter-campaign", "winter_campaign"] });
      const { rerender } = renderToolbar();
      await user.click(await screen.findByRole("button", { name: "Recap" }));
      const campaign = await screen.findByRole("combobox", { name: "Campaign" });
      expect(campaign).toHaveValue("");
      await user.selectOptions(campaign, "Winter campaign (winter_campaign)");
      vi.mocked(selectedWorld.useSelectedWorld).mockReturnValue({
        kind: "managed", worldId: "other", name: "Other World", documentId: DOC_ID,
      });
      rerender(<BuildCanvasTestProvider documentId={DOC_ID}><BuildIngestToolbar documentId={DOC_ID}/></BuildCanvasTestProvider>);
      await user.click(screen.getByRole("button", { name: "Recap" }));
      expect(screen.queryByLabelText("Campaign")).not.toBeInTheDocument();
      expect(campaigns.listBuildCampaigns).toHaveBeenCalledTimes(1);
    });

    it.each(["denied", "unavailable"])("does not permit creation when %s", async state => {
      const user = userEvent.setup();
      const list = vi.mocked(campaigns.listBuildCampaigns);
      if (state === "denied") list.mockResolvedValue("denied");
      else list.mockRejectedValue(new Error("<html>"));
      renderToolbar();
      await user.click(await screen.findByRole("button", { name: "Recap" }));
      expect(await screen.findByRole("button", { name: "Refresh campaigns" })).toBeVisible();
      expect(screen.queryByText("New campaign")).not.toBeInTheDocument();
      expect(screen.queryByText(/html/)).not.toBeInTheDocument();
      expect(screen.queryByTestId("build-extract-button")).not.toBeInTheDocument();
    });

    it.each([true, false])("repairs missing membership without a page revision (pinned %s)", async pinned => {
      const user = userEvent.setup();
      const record = { ...saved.record, world_id: "eldyrwild", campaign_id: pinned ? "winter-campaign" : "eldyrwild",
        recap_campaign_id: "winter-campaign", recap_session: 8 };
      vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({ ...saved, record });
      vi.mocked(liveApi.updateWorkspaceDocumentMetadata).mockResolvedValueOnce(record);
      const listing = vi.mocked(campaigns.listBuildCampaigns);
      listing.mockResolvedValueOnce({ ...catalog, campaign_ids: ["other"] });
      renderToolbar();
      await user.click(await screen.findByText("New campaign"));
      const identifier = screen.getByLabelText(/New campaign identifier/);
      if (pinned) expect(identifier).toHaveAttribute("readonly");
      else await user.type(identifier, "winter-campaign");
      expect(screen.queryByText("Session 8 is set for this page.")).not.toBeInTheDocument();
      const create = screen.getByText("Create campaign and apply details");
      expect(create).toBeEnabled();
      await user.click(create);
      expect(liveApi.updateWorkspaceDocumentMetadata).toHaveBeenCalledExactlyOnceWith(DOC_ID, {
        expected_revision: 2, recap_campaign_id: "winter-campaign", recap_session: 8,
        register_recap_campaign: true, recap_binding: binding,
      });
      expect(await screen.findByText("Session 8 is set for this page.")).toBeVisible();
      expect(listing).toHaveBeenCalledTimes(2);
      expect(screen.getByRole("combobox", { name: "Campaign" })).toHaveValue("winter-campaign");
    });

    it("creates a campaign only after an explicit action on a successful listing", async () => {
      const user = userEvent.setup();
      vi.mocked(campaigns.listBuildCampaigns).mockResolvedValue({ ...catalog, campaign_ids: [] });
      vi.mocked(liveApi.updateWorkspaceDocumentMetadata).mockResolvedValueOnce({
        ...saved.record, world_id: "eldyrwild", revision: 3, recap_campaign_id: "new-campaign", recap_session: 1,
      });
      renderToolbar();
      await user.click(await screen.findByRole("button", { name: "Recap" }));
      expect(await screen.findByText(/No campaigns/)).toBeVisible();
      await user.click(screen.getByText("New campaign"));
      await user.type(screen.getByLabelText(/New campaign identifier/), "new-campaign");
      await user.type(screen.getByLabelText("Session number"), "1");
      expect(liveApi.updateWorkspaceDocumentMetadata).not.toHaveBeenCalled();
      await user.click(screen.getByText("Create campaign and apply details"));
      expect(liveApi.updateWorkspaceDocumentMetadata).toHaveBeenCalledExactlyOnceWith(DOC_ID, {
        expected_revision: 2, recap_campaign_id: "new-campaign", recap_session: 1,
        register_recap_campaign: true, recap_binding: binding,
      });
    });

    it("exposes manual extraction only for an explicit external group", async () => {
      const user = userEvent.setup();
      renderToolbar();
      await user.click(await screen.findByRole("button", { name: "Recap" }));
      await user.click(await screen.findByText("Use an external group"));
      const button = screen.getByTestId("build-extract-button");
      expect(button).toBeDisabled();
      await user.type(screen.getByLabelText("External group"), "2");
      await user.type(screen.getByLabelText("Recap source session"), "31");
      expect(button).toBeEnabled();
      expect(liveApi.updateWorkspaceDocumentMetadata).not.toHaveBeenCalled();
    });
  });

  it("portals a single collapsed menu outside the session without resetting selection on close", async () => {
    const user = userEvent.setup();
    const target = document.createElement("div");
    document.body.append(target);
    try {
      const view = render(<BuildCanvasTestProvider documentId={DOC_ID}>
        <BuildIngestToolbar documentId={DOC_ID} target={target} />
      </BuildCanvasTestProvider>);
      const menu = target.querySelector("details")!;
      expect(menu.open).toBe(false);
      expect(liveApi.getNativeWorldSourceAdmissionStatus).not.toHaveBeenCalled();
      expect(view.container.querySelector("[data-testid=build-ingest-toolbar]")).toBeNull();
      expect(target.querySelectorAll("[data-testid=build-ingest-toolbar]")).toHaveLength(1);
      await user.click(screen.getByText("Extraction", { exact: true }));
      expect(menu.open).toBe(true);
      await waitFor(() => expect(liveApi.getNativeWorldSourceAdmissionStatus).toHaveBeenCalledWith(DOC_ID, 2));
      await user.selectOptions(screen.getByLabelText("Extraction approach"), "gazetteer");
      expect(await screen.findByText(/It isn’t ready to use as evidence in World reviews yet/)).toBeVisible();
      await user.click(screen.getByText("Extraction", { exact: true }));
      expect(menu.open).toBe(false);
      await user.click(screen.getByText("Extraction", { exact: true }));
      expect(screen.getByLabelText("Extraction approach")).toHaveValue("gazetteer");
      expect(liveApi.launchExtractionRun).not.toHaveBeenCalled();
      expect(liveApi.admitNativeWorldSource).not.toHaveBeenCalled();
      view.unmount();
      expect(target.childElementCount).toBe(0);
    } finally {
      target.remove();
    }
  });

  it("keeps a pending source retry across closing and reopening Extraction", async () => {
    const user = userEvent.setup();
    let finish!: (value: ReturnType<typeof nativeSourceStatus>) => void;
    vi.mocked(liveApi.admitNativeWorldSource).mockImplementationOnce(
      () => new Promise(resolve => { finish = resolve; }),
    );
    const target = document.createElement("div");
    document.body.append(target);
    try {
      render(<BuildCanvasTestProvider documentId={DOC_ID}>
        <BuildIngestToolbar documentId={DOC_ID} target={target} />
      </BuildCanvasTestProvider>);
      const toggle = screen.getByText("Extraction", { exact: true });
      await user.click(toggle);
      await user.click(await screen.findByRole("button", { name: "Retry source preparation" }));
      await user.click(toggle);
      await user.click(toggle);
      expect(await screen.findByRole("button", { name: "Preparing source…" })).toBeDisabled();
      finish(nativeSourceStatus("admitted"));
      expect(await screen.findByTestId("build-native-source-evidence")).toBeVisible();
      expect(liveApi.getNativeWorldSourceAdmissionStatus).toHaveBeenCalledTimes(1);
      expect(liveApi.admitNativeWorldSource).toHaveBeenCalledTimes(1);
    } finally {
      target.remove();
    }
  });

  it("shows saved-but-pending native admission and retries the exact selected revision", async () => {
    const user = userEvent.setup();
    render(<BuildCanvasTestProvider documentId={DOC_ID}><BuildIngestToolbar documentId={DOC_ID} /></BuildCanvasTestProvider>);
    expect(await screen.findByText("Source saved. It isn’t ready to use as evidence in World reviews yet.")).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Retry source preparation" }));
    await waitFor(() => {
      expect(liveApi.admitNativeWorldSource).toHaveBeenCalledWith(
        DOC_ID,
        2,
        "b".repeat(64),
      );
      expect(screen.getByTestId("build-native-source-status")).toHaveTextContent("Source saved and ready to use as evidence in World reviews.");
    });
  });

  it("keeps the retry available when saved source readiness cannot be verified", async () => {
    vi.mocked(liveApi.getNativeWorldSourceAdmissionStatus).mockResolvedValue({
      ...nativeSourceStatus(), code: "authority_unavailable",
    });
    render(<BuildCanvasTestProvider documentId={DOC_ID}><BuildIngestToolbar documentId={DOC_ID} /></BuildCanvasTestProvider>);
    expect(await screen.findByText("Source saved. Buddy couldn’t check whether it’s ready for World reviews.")).toBeVisible();
    expect(screen.getByRole("button", { name: "Retry source preparation" })).toBeEnabled();
  });

  it("disables extract until a committed clean source is available", async () => {
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(
      snapshot(DOC_ID, 1, "sha-1", "draft"),
    );
    render(<BuildCanvasTestProvider documentId={DOC_ID}><BuildIngestToolbar documentId={DOC_ID} /></BuildCanvasTestProvider>);
    expect(await screen.findByTestId("build-extract-button")).toBeDisabled();
    expect(screen.getByTestId("build-open-graph-review-disabled")).toBeInTheDocument();
    expect(liveApi.getNativeWorldSourceAdmissionStatus).not.toHaveBeenCalled();
  });

  it("launches extraction and enables Graph Review for a reviewable exact run", async () => {
    const user = userEvent.setup();
    const href =
      `/build?extractionRunId=${RUN_ID}&sourceArtifactId=${ARTIFACT}&documentId=${DOC_ID}&revision=2`;
    vi.mocked(liveApi.launchExtractionRun).mockResolvedValue({
      schema_version: "dmb_extraction_run_launch_v1",
      run: {
        schema_version: "dmb_extraction_run_v1",
        version: "1.0",
        run_id: RUN_ID,
        source_artifact_id: ARTIFACT,
        source_domain: "worldbuilding",
      profile_id: "worldbuilding_shepherds_flock_v0@0.1",
        status: "reviewable",
      },
      source_artifact_id: ARTIFACT,
      document_id: DOC_ID,
      document_revision: 2,
      source_content_sha256: "sha-2",
      diagnostics: [],
      graph_review_handoff: {
        href,
        extraction_run_id: RUN_ID,
        source_artifact_id: ARTIFACT,
        document_id: DOC_ID,
        document_revision: 2,
      },
    });

    render(<><div data-testid="extraction-entry" /><div data-testid="extraction-review" /></>);
    render(<BuildCanvasTestProvider documentId={DOC_ID}><BuildIngestToolbar documentId={DOC_ID}
      target={screen.getByTestId("extraction-entry")} reviewTarget={screen.getByTestId("extraction-review")} /></BuildCanvasTestProvider>);
    const configuration = screen.getByText("Extraction", { exact: true });
    await user.click(configuration);
    await waitFor(() => expect(screen.getByTestId("build-extract-button")).not.toBeDisabled());
    await user.click(screen.getByTestId("build-extract-button"));
    expect(await screen.findByTestId("build-extraction-run-id")).toHaveTextContent(RUN_ID);
    expect(liveApi.launchExtractionRun).toHaveBeenCalledTimes(1);
    expect(liveApi.launchExtractionRun).toHaveBeenCalledWith({
      document_id: DOC_ID,
      expected_revision: 2,
      expected_content_sha256: "sha-2",
      profile_id: "worldbuilding_shepherds_flock_v0",
      profile_version: "0.1",
    });
    const link = await screen.findByTestId("build-open-graph-review");
    expect(link.tagName).toBe("BUTTON");
    expect(link).not.toHaveAttribute("href");
    await user.click(configuration);
    expect(link).toBeVisible();
    await user.click(link);
    const close = await screen.findByRole("button", { name: "Close review" });
    expect(screen.getByRole("group", { name: "Extraction review" })).toHaveFocus();
    await user.click(link);
    expect(screen.getByRole("group", { name: "Extraction review" })).toHaveFocus();
    await user.click(close);
    expect(link).toHaveFocus();
  });

  it("keeps Graph Review disabled and shows diagnostics when launch fails model execution", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.launchExtractionRun).mockResolvedValue({
      schema_version: "dmb_extraction_run_launch_v1",
      run: {
        schema_version: "dmb_extraction_run_v1",
        version: "1.0",
        run_id: RUN_ID,
        source_artifact_id: ARTIFACT,
        source_domain: "worldbuilding",
      profile_id: "worldbuilding_shepherds_flock_v0@0.1",
        status: "failed",
      },
      source_artifact_id: ARTIFACT,
      document_id: DOC_ID,
      document_revision: 2,
      source_content_sha256: "sha-2",
      failure_kind: "model",
      diagnostics: ["OPENAI_API_KEY missing after loading server env"],
      graph_review_handoff: {
        href: `/build?extractionRunId=${RUN_ID}&sourceArtifactId=${ARTIFACT}&documentId=${DOC_ID}&revision=2`,
        extraction_run_id: RUN_ID,
        source_artifact_id: ARTIFACT,
        document_id: DOC_ID,
        document_revision: 2,
      },
    });

    render(<BuildCanvasTestProvider documentId={DOC_ID}><BuildIngestToolbar documentId={DOC_ID} /></BuildCanvasTestProvider>);
    await waitFor(() => expect(screen.getByTestId("build-extract-button")).not.toBeDisabled());
    await user.click(screen.getByTestId("build-extract-button"));
    expect(await screen.findByTestId("build-extraction-run-id")).toHaveTextContent(RUN_ID);
    expect(await screen.findByTestId("build-extraction-error")).toHaveTextContent(
      "Extraction failed",
    );
    expect(screen.getByTestId("build-open-graph-review-disabled")).toBeInTheDocument();
  });

  it("enables Graph Review handoff only for reviewable exact runs", async () => {
    window.history.pushState({}, "", `/build?documentId=${DOC_ID}&extractionRunId=${RUN_ID}`);
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue({
      schema_version: "dmb_extraction_run_status_v1",
      run: {
        schema_version: "dmb_extraction_run_v1",
        version: "1.0",
        run_id: RUN_ID,
        source_artifact_id: ARTIFACT,
        source_domain: "worldbuilding",
      profile_id: "worldbuilding_shepherds_flock_v0@0.1",
        status: "reviewable",
      },
      source_artifact_id: ARTIFACT,
      document_id: DOC_ID,
      document_revision: 2,
      source_content_sha256: "sha-2",
      graph_review_handoff: {
        href: `/build?extractionRunId=${RUN_ID}&sourceArtifactId=${ARTIFACT}&documentId=${DOC_ID}&revision=2`,
        extraction_run_id: RUN_ID,
        source_artifact_id: ARTIFACT,
        document_id: DOC_ID,
        document_revision: 2,
      },
    });

    render(<BuildCanvasTestProvider documentId={DOC_ID}><BuildIngestToolbar documentId={DOC_ID} /></BuildCanvasTestProvider>);
    const link = await screen.findByTestId("build-open-graph-review");
    expect(link.tagName).toBe("BUTTON");
    expect(link).toHaveTextContent("Review extracted knowledge");
    expect(link).toHaveAccessibleName("Review extracted knowledge");
    expect(link).not.toHaveAttribute("href");
  });

  it("drops reviewable document A handoff when selection changes to B", async () => {
    window.history.pushState({}, "", `/build?documentId=${DOC_ID}&extractionRunId=${RUN_ID}`);
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue({
      schema_version: "dmb_extraction_run_status_v1",
      run: {
        schema_version: "dmb_extraction_run_v1",
        version: "1.0",
        run_id: RUN_ID,
        source_artifact_id: ARTIFACT,
        source_domain: "worldbuilding",
      profile_id: "worldbuilding_shepherds_flock_v0@0.1",
        status: "reviewable",
      },
      source_artifact_id: ARTIFACT,
      document_id: DOC_ID,
      document_revision: 2,
      source_content_sha256: "sha-2",
      graph_review_handoff: {
        href: `/build?extractionRunId=${RUN_ID}&sourceArtifactId=${ARTIFACT}&documentId=${DOC_ID}&revision=2`,
        extraction_run_id: RUN_ID,
        source_artifact_id: ARTIFACT,
        document_id: DOC_ID,
        document_revision: 2,
      },
    });

    const { rerender } = render(<BuildCanvasTestProvider documentId={DOC_ID}><BuildIngestToolbar documentId={DOC_ID} /></BuildCanvasTestProvider>);
    expect(await screen.findByTestId("build-open-graph-review")).toBeInTheDocument();

    seedCleanLocal(DOC_B, 5, "sha-b");
    window.history.pushState({}, "", `/build?documentId=${DOC_B}`);
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(
      snapshot(DOC_B, 5, "sha-b"),
    );
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue({
      schema_version: "dmb_extraction_run_status_v1",
      run: {
        schema_version: "dmb_extraction_run_v1",
        version: "1.0",
        run_id: RUN_B,
        source_artifact_id: "artifact:worldbuilding:b",
        source_domain: "worldbuilding",
      profile_id: "worldbuilding_shepherds_flock_v0@0.1",
        status: "prepared",
      },
      source_artifact_id: "artifact:worldbuilding:b",
      document_id: DOC_B,
      document_revision: 5,
      source_content_sha256: "sha-b",
      graph_review_handoff: {
        href: `/build?extractionRunId=${RUN_B}&sourceArtifactId=artifact:worldbuilding:b&documentId=${DOC_B}&revision=5`,
        extraction_run_id: RUN_B,
        source_artifact_id: "artifact:worldbuilding:b",
        document_id: DOC_B,
        document_revision: 5,
      },
    });
    localStorage.setItem(`dmb.buildExtractionRun.${DOC_B}`, RUN_B);

    rerender(<BuildCanvasTestProvider documentId={DOC_B}><BuildIngestToolbar documentId={DOC_B} /></BuildCanvasTestProvider>);

    await waitFor(() => {
      expect(screen.queryByTestId("build-open-graph-review")).not.toBeInTheDocument();
    });
    expect(screen.getByTestId("build-open-graph-review-disabled")).toBeInTheDocument();
    expect(screen.queryByText(RUN_ID)).not.toBeInTheDocument();
  });

  it("disables Refresh and Graph Review while Extract is in flight", async () => {
    const user = userEvent.setup();
    let releaseLaunch: ((value: unknown) => void) | undefined;
    window.history.pushState({}, "", `/build?documentId=${DOC_ID}&extractionRunId=${RUN_ID}`);
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue({
      schema_version: "dmb_extraction_run_status_v1",
      run: {
        schema_version: "dmb_extraction_run_v1",
        version: "1.0",
        run_id: RUN_ID,
        source_artifact_id: ARTIFACT,
        source_domain: "worldbuilding",
      profile_id: "worldbuilding_shepherds_flock_v0@0.1",
        status: "reviewable",
      },
      source_artifact_id: ARTIFACT,
      document_id: DOC_ID,
      document_revision: 2,
      source_content_sha256: "sha-2",
      graph_review_handoff: {
        href: `/build?extractionRunId=${RUN_ID}&sourceArtifactId=${ARTIFACT}&documentId=${DOC_ID}&revision=2`,
        extraction_run_id: RUN_ID,
        source_artifact_id: ARTIFACT,
        document_id: DOC_ID,
        document_revision: 2,
      },
    });
    vi.mocked(liveApi.launchExtractionRun).mockImplementation(
      () => new Promise((resolve) => {
        releaseLaunch = resolve;
      }),
    );

    render(<BuildCanvasTestProvider documentId={DOC_ID}><BuildIngestToolbar documentId={DOC_ID} /></BuildCanvasTestProvider>);
    expect(await screen.findByTestId("build-open-graph-review")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId("build-extract-button")).not.toBeDisabled());

    await user.click(screen.getByTestId("build-extract-button"));
    await waitFor(() => {
      expect(screen.getByTestId("build-extract-button")).toHaveTextContent("Extracting…");
    });
    expect(screen.getByTestId("build-extraction-refresh")).toBeDisabled();
    expect(screen.getByTestId("build-open-graph-review-disabled")).toBeInTheDocument();
    expect(screen.queryByTestId("build-open-graph-review")).not.toBeInTheDocument();

    const statusCalls = vi.mocked(liveApi.getExtractionRunStatus).mock.calls.length;
    await user.click(screen.getByTestId("build-extraction-refresh"));
    expect(vi.mocked(liveApi.getExtractionRunStatus).mock.calls.length).toBe(statusCalls);

    releaseLaunch?.({
      schema_version: "dmb_extraction_run_launch_v1",
      run: {
        schema_version: "dmb_extraction_run_v1",
        version: "1.0",
        run_id: RUN_B,
        source_artifact_id: ARTIFACT,
        source_domain: "worldbuilding",
      profile_id: "worldbuilding_shepherds_flock_v0@0.1",
        status: "reviewable",
      },
      source_artifact_id: ARTIFACT,
      document_id: DOC_ID,
      document_revision: 2,
      source_content_sha256: "sha-2",
      diagnostics: [],
      graph_review_handoff: {
        href: `/build?extractionRunId=${RUN_B}&sourceArtifactId=${ARTIFACT}&documentId=${DOC_ID}&revision=2`,
        extraction_run_id: RUN_B,
        source_artifact_id: ARTIFACT,
        document_id: DOC_ID,
        document_revision: 2,
      },
    });

    expect((await screen.findByTestId("build-open-graph-review")).tagName).toBe("BUTTON");
    expect(screen.getByTestId("build-extraction-refresh")).not.toBeDisabled();
    expect(await screen.findByTestId("build-extraction-run-id")).toHaveTextContent(RUN_B);
  });
});
