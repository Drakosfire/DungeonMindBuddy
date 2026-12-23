import { setNativeGraphAccessToken } from "../api/liveApi";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import * as statblockLinks from "../statblocks/savedStatblockLocation";
import { pdfRegionKey, retainedPdfKey } from "../api/retainedPdfRegions";
import type { WorkspaceDocumentRecord } from "../api/types";
import { BuildDocumentSelector } from "./BuildDocumentSelector";

const DOC_A = "11111111-1111-4111-8111-111111111111";
const DOC_B = "22222222-2222-4222-8222-222222222222";

function record(documentId: string, title: string, campaignId: string): WorkspaceDocumentRecord {
  return {
    schema_version: "dmb_workspace_document_record_v1",
    document_id: documentId,
    title,
    campaign_id: campaignId,
    target_session: null,
    kind: "worldbuilding_source",
    target_relpath: `out/workspace/worldbuilding/${documentId}.md`,
    status: "active",
    content_status: "draft",
    revision: 1,
    created_at: "2026-07-22T00:00:00Z",
    updated_at: "2026-07-22T00:00:00Z",
    source_domain: "worldbuilding",
    document_class: "lore",
    authority_state: "draft",
    visibility_state: "internal",
  };
}

function openCategory(name: string) {
  fireEvent.click(screen.getByTestId("build-document-select"));
  const dialog = screen.getByRole("dialog", { name: "Switch Build document" });
  if (name !== "Recent") fireEvent.click(within(dialog).getByRole("button", { name, exact: true }));
  return dialog;
}

describe("BuildDocumentSelector", () => {
  it("only reads page rows while open and uses the latest rename on reopen", () => {
    const page = record(DOC_A, "Original", "longmont-c1");
    const title = vi.fn(() => page.title);
    const documents = [{ ...page, get title() { return title(); } }];
    const selector = () => <BuildDocumentSelector documents={documents} listStatus="ready"
      activeDocumentId={null} activeRecord={null} preferredCampaignId={null}
      switching={false} onSelect={vi.fn()} />;
    const view = render(selector());
    expect(title).not.toHaveBeenCalled();
    const dialog = within(openCategory("Pages"));
    expect(dialog.getByRole("button", { name: "Original" })).toBeVisible();
    fireEvent.click(dialog.getByRole("button", { name: "Close document picker" }));
    title.mockClear();
    page.title = "Renamed";
    view.rerender(selector());
    expect(title).not.toHaveBeenCalled();
    expect(within(openCategory("Pages")).getByRole("button", { name: "Renamed" })).toBeVisible();
  });

  it("finds a saved statblock by title and addresses its exact revision in Build", async () => {
    setNativeGraphAccessToken("fixture");
    const request = vi.spyOn(globalThis, "fetch").mockImplementation(async url => new Response(JSON.stringify(
      String(url).includes("native-source-inspection/catalog") ? {
        schema: "dmb_native_source_catalog_v1",
        scope: { managed_world_id: "elderwyld", scope_mode: "world", campaign_id: null, native_world_id: "native", revision_id: "rev" },
        catalogue: { space_id: "native", revision_id: "rev", sources: [] },
      } :
      String(url).includes("world-mechanics/associations?world_id=elderwyld&view=picker") ? { creature: ["saved-revision"] } : String(url).includes("statblock-reviews") ? {
        reviews: [{ review_id: "sewer-review", name: "Sewer Meat Extraction", draft_id: "unpublished" },
          { review_id: "saved-review", name: "Already saved extraction", draft_id: "creature" }],
      } : String(url).includes("build-pdf-sources") ? {
        next: null, documents: [{ source_revision_id: "remote", content_sha256: "abcde123",
          created_at: "2026-11-11T00:00:00Z" }],
      } : {
      total: 3,
      drafts: [
        { world_id: "elderwyld", draft_id: "unpublished", name: "Sewer Meat Extraction", saved_revision_id: "unpublished-mechanics" },
        { world_id: "elderwyld", draft_id: "creature", name: "Sewer Meat Creature",
          saved_revision_id: "newer-unpublished-revision" },
        { world_id: "elsewhere", draft_id: "foreign", name: "Sewer Giant",
          saved_revision_id: "other-revision" },
      ],
    })));
    const previousUrl = window.location.href;
    window.history.replaceState({}, "", "/build?world=elderwyld");
    try {
      render(<BuildDocumentSelector worldId="elderwyld"
        documents={[record(DOC_A, "Alpha", "longmont-c1")]} listStatus="ready"
        activeDocumentId={null} activeRecord={null} preferredCampaignId={null}
        switching={false} onSelect={vi.fn()} />);
      expect(request).not.toHaveBeenCalled();
      const dialog = openCategory("All documents");
      const reviews = () => request.mock.calls.filter(([url]) => String(url).includes("statblock-reviews"));
      expect(reviews()).toHaveLength(0);
      expect(await screen.findByRole("button", { name: "PDF · 2026-11-11 · abcde123" }))
        .toHaveAttribute("data-document-id", "/build?world=elderwyld&pdf=remote");
      expect(screen.queryByRole("button", { name: "Sewer Meat Extraction" })).not.toBeInTheDocument();
      const statblock = await screen.findByRole("button", { name: "Sewer Meat Creature" });
      expect(screen.queryByRole("button", { name: "Already saved extraction" })).not.toBeInTheDocument();
      expect(statblock).toHaveAttribute("data-document-id", "/build?world=elderwyld&draft=creature&revision=saved-revision");
      const catalogCalls = () => request.mock.calls.filter(([url]) =>
        String(url).includes("/native-source-inspection/catalog"));
      expect(catalogCalls()).toHaveLength(1);
      fireEvent.click(within(dialog).getByRole("button", { name: "Close document picker" }));
      openCategory("All documents");
      expect(catalogCalls()).toHaveLength(1);
      expect(screen.queryByRole("button", { name: "Sewer Giant" })).not.toBeInTheDocument();
      const href = vi.spyOn(statblockLinks, "buildSavedStatblockHref");
      try {
        await userEvent.type(screen.getByRole("searchbox"), "sewer");
        expect(href).not.toHaveBeenCalled();
      } finally {
        href.mockRestore();
      }
      expect(screen.queryByRole("button", { name: "Alpha" })).not.toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Sewer Meat Creature" })).toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Sewer Meat Extraction" })).not.toBeInTheDocument();
      expect(reviews()).toHaveLength(0);
      fireEvent.click(screen.getByRole("button", { name: "Statblock drafts", exact: true }));
      expect(reviews()).toHaveLength(1);
      expect(await screen.findByRole("button", { name: "Sewer Meat Extraction" }))
        .toHaveAttribute("data-document-id", "/build?world=elderwyld&pdfReview=sewer-review");
      fireEvent.click(screen.getByRole("button", { name: "Sewer Meat Extraction" }));
      expect(window.location.search).toBe("?world=elderwyld&pdfReview=sewer-review");
    } finally {
      window.history.replaceState({}, "", previousUrl);
      request.mockRestore();
      setNativeGraphAccessToken(null);
    }
  });

  it("reuses the picker confirmation and archives the open saved statblock by exact draft version", async () => {
    const path = "/build?world=pilot&draft=creature&revision=saved-revision";
    const previousUrl = window.location.href;
    window.history.replaceState({}, "", path);
    setNativeGraphAccessToken("fixture");
    let holdCatalog = false;
    let publicationReads = 0;
    let finishCatalog: (() => void) | undefined;
    const request = vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      if (init?.method === "DELETE") return new Response(null, { status: 204 });
      const associations = String(url).includes("world-mechanics/associations");
      if (associations && ++publicationReads === 1) return new Response("{}", { status: 503 });
      if (holdCatalog && associations) await new Promise<void>(resolve => { finishCatalog = resolve; });
      const body = associations
        ? { creature: ["saved-revision"] }
        : { total: 1, drafts: [{ world_id: "pilot", draft_id: "creature", version: holdCatalog ? 4 : 3, name: "Test creature" }] };
      return new Response(JSON.stringify(body));
    });
    const deletes = () => request.mock.calls.filter(([, init]) => init?.method === "DELETE");
    try {
      render(<BuildDocumentSelector worldId="pilot" documents={[]} listStatus="ready"
        activeDocumentId={null} activeRecord={null} preferredCampaignId={null}
        switching={false} onSelect={vi.fn()} />);
      const directDelete = screen.getByRole("button", { name: "Delete statblock" });
      expect(request).not.toHaveBeenCalled();
      await userEvent.click(directDelete);
      const dialog = screen.getByRole("dialog", { name: "Delete statblock" });
      expect(await within(dialog).findByText(/unavailable to delete/)).toBeVisible();
      expect(publicationReads).toBe(1);
      expect(within(dialog).queryByRole("button", { name: "Permanently delete statblock" })).toBeNull();
      expect(deletes()).toHaveLength(0);
      await userEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
      await userEvent.click(directDelete);
      expect(await within(dialog).findByText(/Permanently delete “Test creature”/)).toBeVisible();
      expect(publicationReads).toBe(2);
      expect(within(dialog).getByText(/All saved statblock revisions and artwork/)).toBeVisible();
      expect(within(dialog).queryByRole("searchbox")).not.toBeInTheDocument();
      await userEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
      expect(deletes()).toHaveLength(0);
      expect(window.location.pathname + window.location.search).toBe(path);
      expect(directDelete).toHaveFocus();

      holdCatalog = true;
      await userEvent.click(directDelete);
      expect(await within(dialog).findByText("Checking the saved statblock…")).toBeVisible();
      expect(within(dialog).queryByRole("button", { name: "Permanently delete statblock" })).not.toBeInTheDocument();
      expect(deletes()).toHaveLength(0);
      await waitFor(() => expect(finishCatalog).toBeTypeOf("function"));
      finishCatalog?.();
      await userEvent.click(await within(dialog).findByRole("button", { name: "Permanently delete statblock" }));
      await waitFor(() => expect(window.location.search).toBe("?world=pilot"));
      expect(deletes()).toHaveLength(1);
      const [url] = deletes()[0]!;
      expect(String(url)).toContain("/threat-drafts/creature/saved-statblock?world_id=pilot&expected_version=4");
      expect(screen.queryByRole("dialog", { name: "Delete statblock" })).not.toBeInTheDocument();
    } finally {
      window.history.replaceState({}, "", previousUrl);
      request.mockRestore();
      setNativeGraphAccessToken(null);
    }
  });


  it.each(["PDFs", "search", "missing", "retry"])("limits Recent PDF reads and resumes for %s", async mode => {
    const key = "buddy:build:recent:picker";
    const ids = ["first", "second", ...(mode === "missing" ? ["missing"] : [])];
    localStorage.setItem(key, JSON.stringify(ids.map(id => "/build?world=picker&pdf=" + id)));
    setNativeGraphAccessToken("fixture");
    const after: string[] = [];
    const request = vi.spyOn(globalThis, "fetch").mockImplementation(async url => {
      if (!String(url).includes("build-pdf-sources")) return Response.json([]);
      const cursor = new URL(String(url), window.location.href).searchParams.get("after")!;
      after.push(cursor);
      if (mode === "retry" && cursor === "second") return new Response(null, { status: 503 });
      if (String(url).includes("/worlds/other/")) return Response.json({
        next: null, documents: [{ source_revision_id: "third", content_sha256: "other", created_at: "2026-11-12" }],
      });
      const id = cursor === "" ? "first" : cursor === "first" ? "second" : "third";
      return Response.json({ next: id === "third" ? null : id,
        documents: [{ source_revision_id: id, content_sha256: id, created_at: "2026-11-11" }] });
    });
    try {
      const selector = (worldId: string) => <BuildDocumentSelector worldId={worldId} documents={[]} listStatus="ready"
        activeDocumentId={null} activeRecord={null} preferredCampaignId={null} switching={false} onSelect={vi.fn()} />;
      const { rerender } = render(selector("picker"));
      const dialog = within(openCategory("Recent"));
      expect(await dialog.findByRole("button", { name: /^PDF · .*second/ })).toBeVisible();
      expect(after).toEqual(mode === "missing" ? ["", "first", "second"] : ["", "first"]);
      expect(dialog.queryByText(/^PDF · .*third/)).toBeNull();
      if (mode === "search") fireEvent.change(dialog.getByRole("searchbox"), { target: { value: "third" } });
      else fireEvent.click(dialog.getByRole("button", { name: "PDFs" }));
      if (mode === "retry") {
        await dialog.findByText("PDF documents unavailable");
        fireEvent.click(dialog.getByRole("button", { name: "Recent" }));
        expect(await dialog.findByRole("button", { name: /^PDF · .*second/ })).toBeVisible();
        expect(after).toEqual(["", "first", "second", "", "first"]);
        return;
      }
      expect(await dialog.findByRole("button", { name: /^PDF · .*third/ })).toBeVisible();
      expect(after).toEqual(["", "first", "second"]);
      if (mode === "search") fireEvent.click(dialog.getByRole("button", { name: "PDFs" }));
      rerender(selector("other"));
      expect(await dialog.findByRole("button", { name: /^PDF · .*other/ })).toBeVisible();
      expect(after).toEqual(["", "first", "second", ""]);
      expect(dialog.queryByText(/^PDF · .*third/)).toBeNull();
    } finally {
      request.mockRestore();
      localStorage.removeItem(key);
      setNativeGraphAccessToken(null);
    }
  });
  it("opens Recent and Pages without unrelated catalogs and only asks for PDFs once", async () => {
    const key = "buddy:build:recent:picker";
    localStorage.setItem(key, JSON.stringify([DOC_A, "/build?world=other&pdf=foreign"]));
    setNativeGraphAccessToken("fixture");
    const request = vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response(JSON.stringify({
      next: null, documents: [{ source_revision_id: "remote", content_sha256: "abcde123", created_at: "2026-11-11" }],
    })));
    try {
      render(<BuildDocumentSelector worldId="picker" documents={[record(DOC_A, "Alpha", "picker")]}
        listStatus="ready" activeDocumentId={null} activeRecord={null} preferredCampaignId={null}
        switching={false} onSelect={vi.fn()} />);
      const dialog = within(openCategory("Recent"));
      expect(dialog.getByRole("button", { name: "Alpha" })).toBeVisible();
      const choose = (name: string) => fireEvent.click(dialog.getByRole("button", { name }));
      choose("Pages");
      expect(request).not.toHaveBeenCalled();
      choose("PDFs");
      expect(await dialog.findByRole("button", { name: /^(PDF ·)/ })).toBeVisible();
      choose("Pages");
      choose("PDFs");
      expect(request).toHaveBeenCalledTimes(1);
      expect(String(request.mock.calls[0]![0])).toContain("build-pdf-sources");
    } finally {
      request.mockRestore();
      localStorage.removeItem(key);
      setNativeGraphAccessToken(null);
    }
  });

  it("resolves recent PDF links and keeps catalog errors scoped to their category", async () => {
    const key = "buddy:build:recent:picker";
    localStorage.setItem(key, JSON.stringify(["/build?world=picker&pdf=remote"]));
    setNativeGraphAccessToken("fixture");
    const request = vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response("{}", { status: 503 }));
    try {
      render(<BuildDocumentSelector worldId="picker" documents={[]} listStatus="ready"
        activeDocumentId={null} activeRecord={null} preferredCampaignId={null}
        switching={false} onSelect={vi.fn()} />);
      const dialog = within(openCategory("Recent"));
      await dialog.findByText("PDF documents unavailable");
      expect(request).toHaveBeenCalledTimes(1);
      fireEvent.click(dialog.getByRole("button", { name: "Pages" }));
      expect(dialog.queryByText("PDF documents unavailable")).toBeNull();
      expect(dialog.getByText("No documents in this category.")).toBeVisible();
    } finally {
      request.mockRestore();
      localStorage.removeItem(key);
      setNativeGraphAccessToken(null);
    }
  });

  it("searches all published categories from Pages without requesting extraction drafts", async () => {
    setNativeGraphAccessToken("fixture");
    const request = vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response("{}", { status: 503 }));
    try {
      render(<BuildDocumentSelector worldId="search-world" documents={[]} listStatus="ready"
        activeDocumentId={null} activeRecord={null} preferredCampaignId={null}
        switching={false} onSelect={vi.fn()} />);
      const dialog = within(openCategory("Pages"));
      expect(request).not.toHaveBeenCalled();
      fireEvent.change(dialog.getByRole("searchbox"), { target: { value: "lantern" } });
      await dialog.findByText("Ingested text documents unavailable");
      const urls = request.mock.calls.map(([url]) => String(url));
      expect(urls).toHaveLength(4);
      for (const path of ["world-mechanics/associations", "threat-drafts?world_id=search-world&view=picker", "build-pdf-sources", "native-source-inspection/catalog"]) {
        expect(urls.some(url => url.includes(path))).toBe(true);
      }
      expect(urls.some(url => url.includes("statblock-reviews"))).toBe(false);
    } finally {
      request.mockRestore();
      setNativeGraphAccessToken(null);
    }
  });

  it("shows a directly opened PDF on the first Recent view with empty history", async () => {
    const previous = window.location.href;
    window.history.replaceState({}, "", "/build?world=first&pdf=remote");
    setNativeGraphAccessToken("fixture");
    const request = vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response(JSON.stringify({
      next: null, documents: [{ source_revision_id: "remote", content_sha256: "abcde123", created_at: "2026-11-11" }],
    })));
    try {
      render(<BuildDocumentSelector worldId="first" documents={[]} listStatus="ready"
        activeDocumentId={null} activeRecord={null} preferredCampaignId={null}
        switching={false} onSelect={vi.fn()} />);
      const dialog = within(openCategory("Recent"));
      expect(await dialog.findByRole("button", { name: /^PDF ·/ })).toHaveAttribute("aria-current", "page");
      expect(request).toHaveBeenCalledTimes(1);
    } finally {
      request.mockRestore();
      localStorage.removeItem("buddy:build:recent:first");
      window.history.replaceState({}, "", previous);
      setNativeGraphAccessToken(null);
    }
  });

  it("cancels abandoned publication reads and retries only failures on category reentry", async () => {
    setNativeGraphAccessToken("fixture");
    const signals: (AbortSignal | null | undefined)[] = [];
    const request = vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      if (String(url).includes("statblock-reviews")) return Response.json({
        reviews: [{ draft_id: "one", review_id: "review", name: "Recovered review" }],
      });
      signals.push(init?.signal);
      if (signals.length === 1) return new Promise<Response>((_, reject) =>
        init?.signal?.addEventListener("abort", () => reject(new Error("cancelled"))));
      return signals.length === 2 ? new Response("{}", { status: 503 }) : Response.json({});
    });
    try {
      render(<BuildDocumentSelector worldId="retry" documents={[]} listStatus="ready"
        activeDocumentId={null} activeRecord={null} preferredCampaignId={null}
        switching={false} onSelect={vi.fn()} />);
      const dialog = within(openCategory("Statblock drafts"));
      const switchTo = (name: string) => fireEvent.click(dialog.getByRole("button", { name }));
      await waitFor(() => expect(signals).toHaveLength(1));
      switchTo("Pages");
      expect(signals[0]?.aborted).toBe(true);
      switchTo("Statblock drafts");
      await dialog.findByText("Saved statblocks unavailable");
      expect(signals).toHaveLength(2);
      switchTo("Pages");
      switchTo("Statblock drafts");
      await dialog.findByRole("button", { name: "Recovered review" });
      expect(signals).toHaveLength(3);
      expect(request).toHaveBeenCalledTimes(4);
    } finally {
      request.mockRestore();
      setNativeGraphAccessToken(null);
    }
  });

  it("checks publication without loading threat drafts for PDF extractions", async () => {
    setNativeGraphAccessToken("fixture");
    const request = vi.spyOn(globalThis, "fetch").mockImplementation(async url => {
      if (String(url).includes("world-mechanics/associations")) return Response.json({});
      if (String(url).includes("statblock-reviews")) return Response.json({
        reviews: [{ draft_id: "one", review_id: "review", name: "Unpublished review" }],
      });
      return new Response("{}", { status: 503 });
    });
    try {
      render(<BuildDocumentSelector worldId="reviews" documents={[]} listStatus="ready"
        activeDocumentId={null} activeRecord={null} preferredCampaignId={null}
        switching={false} onSelect={vi.fn()} />);
      const dialog = within(openCategory("Statblock drafts"));
      expect(await dialog.findByRole("button", { name: "Unpublished review" })).toBeVisible();
      expect(request).toHaveBeenCalledTimes(2);
      expect(request.mock.calls.some(([url]) => String(url).includes("threat-drafts"))).toBe(false);
    } finally {
      request.mockRestore();
      setNativeGraphAccessToken(null);
    }
  });

  it("matches a published PDF review to its saved revision in Recent", async () => {
    const previous = window.location.href;
    const href = "/build?world=published&draft=creature&revision=saved";
    window.history.replaceState({}, "", href + "&sourceReview=review");
    setNativeGraphAccessToken("fixture");
    const request = vi.spyOn(globalThis, "fetch").mockImplementation(async url => Response.json(
      String(url).includes("world-mechanics/associations")
        ? { creature: ["saved"] }
        : { total: 1, drafts: [{ world_id: "published", draft_id: "creature", version: 1, name: "Guardian" }] },
    ));
    try {
      render(<BuildDocumentSelector worldId="published" documents={[]} listStatus="ready"
        activeDocumentId={null} activeRecord={null} preferredCampaignId={null}
        switching={false} onSelect={vi.fn()} />);
      const entry = await within(openCategory("Recent")).findByRole("button", { name: "Guardian" });
      expect(entry).toHaveAttribute("aria-current", "page");
      expect(entry).toHaveAttribute("data-document-id", href);
      expect(request).toHaveBeenCalledTimes(2);
    } finally {
      request.mockRestore();
      localStorage.removeItem("buddy:build:recent:published");
      window.history.replaceState({}, "", previous);
      setNativeGraphAccessToken(null);
    }
  });

  it("loads the current World’s catalogs while the picker is open", async () => {
    setNativeGraphAccessToken("fixture");
    const request = vi.spyOn(globalThis, "fetch").mockImplementation(async () =>
      new Response("{}", { status: 503 }));
    const props = {
      documents: [], listStatus: "ready" as const, activeDocumentId: null, activeRecord: null,
      preferredCampaignId: null, switching: false, onSelect: vi.fn(),
    };
    const catalogCalls = () => request.mock.calls.filter(([url]) =>
      String(url).includes("/native-source-inspection/catalog"));
    try {
      const view = render(<BuildDocumentSelector {...props} worldId="elderwyld" />);
      const dialog = openCategory("All documents");
      await within(dialog).findByText("Ingested text documents unavailable");
      fireEvent.click(within(dialog).getByRole("button", { name: "Close document picker" }));
      view.rerender(<BuildDocumentSelector {...props} worldId="pilot" />);
      expect(catalogCalls()).toHaveLength(1);
      openCategory("All documents");
      await waitFor(() => expect(catalogCalls()).toHaveLength(2));
      expect(JSON.parse(String(catalogCalls()[1][1]?.body))).toMatchObject({ managed_world_id: "pilot" });
      await screen.findByText("Ingested text documents unavailable");
      view.rerender(<BuildDocumentSelector {...props} worldId="elderwyld" />);
      await waitFor(() => expect(catalogCalls()).toHaveLength(3));
      expect(JSON.parse(String(catalogCalls()[2][1]?.body))).toMatchObject({ managed_world_id: "elderwyld" });
      await screen.findByText("Ingested text documents unavailable");
    } finally {
      request.mockRestore();
      setNativeGraphAccessToken(null);
    }
  });

  it("lists one Build document for multiple saved regions of a PDF", async () => {
    const locator = { source_revision_id: "source", content_sha256: "digest",
      page: 1, left: 0, top: 0, right: 1, bottom: 1 };
    const keys = [locator, { ...locator, page: 2 }].map(region => {
      const key = retainedPdfKey("elderwyld") + pdfRegionKey(region);
      localStorage.setItem(key, JSON.stringify({ name: "MeatMindNode.pdf", locator: region }));
      return key;
    });
    setNativeGraphAccessToken("fixture");
    const staleKey = retainedPdfKey("elderwyld") + pdfRegionKey({ ...locator, source_revision_id: "withdrawn" });
    localStorage.setItem(staleKey, JSON.stringify({
      name: "Withdrawn PDF", locator: { ...locator, source_revision_id: "withdrawn" },
    }));
    const request = vi.spyOn(globalThis, "fetch").mockImplementation(async url => new Response(JSON.stringify(
      String(url).includes("build-pdf-sources")
        ? { next: null, documents: [{ source_revision_id: "source", content_sha256: "digest", created_at: "2026-11-11" }] }
        : String(url).includes("world-mechanics/associations") ? {} : { total: 0, drafts: [] },
    )));
    try {
      render(<BuildDocumentSelector worldId="elderwyld" documents={[]} listStatus="ready"
        activeDocumentId={null} activeRecord={null} preferredCampaignId={null}
        switching={false} onSelect={vi.fn()} />);
      openCategory("PDFs");
      expect(await screen.findByRole("button", { name: "MeatMindNode.pdf" }))
        .toHaveAttribute("data-document-id", "/build?world=elderwyld&pdf=source");
      expect(screen.queryByRole("button", { name: "Withdrawn PDF" })).not.toBeInTheDocument();
    } finally {
      request.mockRestore();
      setNativeGraphAccessToken(null);
      localStorage.removeItem(staleKey);
      keys.forEach(key => localStorage.removeItem(key));
    }
  });

  it("shows placeholder when no active document", () => {
    render(
      <BuildDocumentSelector
        documents={[record(DOC_A, "Alpha", "longmont-c1")]}
        listStatus="ready"
        activeDocumentId={null}
        activeRecord={null}
        preferredCampaignId="longmont-c2"
        switching={false}
        onSelect={vi.fn()}
      />,
    );

    const dialog = openCategory("Recent");
    expect(within(dialog).getByRole("button", { name: "Recent" })).toHaveAttribute("aria-pressed", "true");
    expect(within(dialog).getByText("Documents you open will appear here.")).toBeInTheDocument();
  });

  it("groups options by campaign with preferred campaign first", () => {
    render(
      <BuildDocumentSelector
        documents={[
          record(DOC_A, "Alpha", "longmont-c1"),
          record(DOC_B, "Beta", "longmont-c2"),
        ]}
        listStatus="ready"
        activeDocumentId={DOC_B}
        activeRecord={record(DOC_B, "Beta", "longmont-c2")}
        preferredCampaignId="longmont-c2"
        switching={false}
        onSelect={vi.fn()}
      />,
    );

    const dialog = openCategory("Pages");
    expect(within(dialog).getAllByRole("listitem").map(row => row.textContent)).toEqual([
      "BetaPages · C2", "AlphaPages · C1",
    ]);
  });

  it("disambiguates duplicate titles in the same campaign", () => {
    const duplicateA = record(DOC_A, "Ironveil", "longmont-c1");
    const duplicateB = {
      ...record(DOC_B, " ironVEIL ", "longmont-c1"),
      document_class: "faction" as const,
      updated_at: "2026-08-01T00:00:00Z",
    };

    render(
      <BuildDocumentSelector
        documents={[duplicateA, duplicateB, record("third", "Ironveil", "other")]}
        listStatus="ready"
        activeDocumentId={DOC_A}
        activeRecord={duplicateA}
        preferredCampaignId="longmont-c1"
        switching={false}
        onSelect={vi.fn()}
      />,
    );

    const dialog = openCategory("Pages");
    expect(within(dialog).getByRole("button", { name: "Ironveil" })).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: /Ironveil · lore · updated/i })).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: /Ironveil · faction · updated/i })).toBeInTheDocument();
  });

  it("opens the exact page and preserves search while loading more pages", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    const loadMorePages = vi.fn();
    render(
      <BuildDocumentSelector
        documents={[
          record(DOC_A, "Alpha", "longmont-c1"),
          record(DOC_B, "Beta", "longmont-c2"),
        ]}
        listStatus="ready"
        activeDocumentId={DOC_A}
        activeRecord={record(DOC_A, "Alpha", "longmont-c1")}
        preferredCampaignId="longmont-c1"
        switching={false}
        loadMorePages={loadMorePages}
        onSelect={onSelect}
      />,
    );

    const dialog = openCategory("Pages");
    await user.type(within(dialog).getByRole("searchbox"), "Beta");
    await user.click(within(dialog).getByRole("button", { name: "Load more pages" }));
    expect(loadMorePages).toHaveBeenCalledOnce();
    expect(within(dialog).getByRole("searchbox")).toHaveValue("Beta");
    await user.click(within(dialog).getByRole("button", { name: "Beta" }));
    expect(onSelect).toHaveBeenCalledWith(DOC_B);
  });

  it("overlays live activeRecord title over a stale documents list entry", () => {
    const staleList = record(DOC_A, "Ironveil Property", "longmont-c1");
    const liveRenamed = {
      ...record(DOC_A, "Ironveil Manufactory Grounds", "longmont-c1"),
      revision: 2,
    };

    render(
      <BuildDocumentSelector
        documents={[staleList, record(DOC_B, "Beta", "longmont-c2")]}
        listStatus="ready"
        activeDocumentId={DOC_A}
        activeRecord={liveRenamed}
        preferredCampaignId="longmont-c1"
        switching={false}
        onSelect={vi.fn()}
      />,
    );

    const dialog = openCategory("Recent");
    expect(within(dialog).getByRole("button", { name: "Ironveil Manufactory Grounds" })).toBeInTheDocument();
    expect(within(dialog).queryByRole("button", { name: "Ironveil Property" })).not.toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: "Ironveil Manufactory Grounds" })).toHaveAttribute("aria-current", "page");
  });
});

it("groups only exact registry revisions under the authorized active page", async () => {
  const page = {...record(DOC_A, "Spa", "winter"), world_id:"elderwyld", revision:5};
  const source = (id:string, document:string, revision:string, namespace="dungeonbuddy.workspace-document-registry") => ({
    origin:{namespace, object_id:document, revision_id:revision},
    navigation:{status:"available", kind:"worldbuilding", label:"Spa"},
    source_revision:{source_revision_id:id, content_sha256:"a".repeat(64)}, evidence_ref_ids:["ref"],
  });
  const sources = [
    {...source("unavailable", DOC_A, "registry-revision:1"), navigation:{status:"unavailable", label:"Archived"}},
    source("first", DOC_A, "registry-revision:2"), source("latest", DOC_A, "registry-revision:5"),
    source("other", DOC_B, "registry-revision:2"), source("import", DOC_A, "registry-revision:2", "independent"),
    source("future", DOC_A, "registry-revision:6"), source("bad", DOC_A, "other:5"),
  ];
  setNativeGraphAccessToken("fixture");
  const request = vi.spyOn(globalThis, "fetch").mockImplementation(async url => Response.json(
    String(url).includes("native-source-inspection/catalog") ? {
      schema:"dmb_native_source_catalog_v1", scope:{managed_world_id:"elderwyld", scope_mode:"world",
        campaign_id:null, native_world_id:"native", revision_id:"rev"},
      catalogue:{space_id:"native", revision_id:"rev", sources},
    } : {drafts:[], total:0, documents:[], next:null}));
  try {
    const selector = (parent: WorkspaceDocumentRecord) => <BuildDocumentSelector worldId="elderwyld" documents={[parent]} listStatus="ready"
      activeDocumentId={null} activeRecord={null} preferredCampaignId={null} switching={false} onSelect={vi.fn()} />;
    const view = render(selector(page));
    const dialog = within(openCategory("All documents"));
    await dialog.findByText("Processing history (2)");
    expect(dialog.getByRole("button", {name:"Archived"})).toBeVisible();
    for (const other of [{...page, world_id:"other"}, {...page, status:"discarded" as const}]) {
      view.rerender(selector(other));
      expect(dialog.queryByText(/Processing history/)).toBeNull();
    }
    view.rerender(selector(page));
    fireEvent.click(await dialog.findByText("Processing history (2)"));
    expect(dialog.getAllByRole("button", {name:"Spa"})).toHaveLength(5);
    for (const [revision, id] of [[2,"first"],[5,"latest"]]) {
      const item = dialog.getByRole("button", {name:`Source revision ${revision} · Read only`});
      expect(item).toHaveAttribute("data-document-id", `/build?world=elderwyld&nativeDocument=${id}`);
    }
    fireEvent.click(dialog.getByRole("button", {name:"Delete source revision 2 of Spa"}));
    expect(dialog.getByText(/Delete “Source revision 2 of Spa”/)).toBeVisible();
    fireEvent.click(dialog.getByRole("button", {name:"Delete document"}));
    fireEvent.click(await dialog.findByText("Processing history (1)"));
    const withdrawals = request.mock.calls.filter(([path]) => String(path).endsWith("/build-source-withdrawals"));
    expect(withdrawals).toHaveLength(1);
    expect(JSON.parse(String(withdrawals[0][1]?.body))).toEqual({kind:"text", revision_id:"first"});
    expect(dialog.getAllByRole("button", {name:"Spa"})).toHaveLength(5);
    const previous = window.location.href;
    try {
      fireEvent.click(dialog.getByRole("button", {name:"Source revision 5 · Read only"}));
      expect(window.location.search).toBe("?world=elderwyld&nativeDocument=latest");
    } finally { window.history.replaceState({}, "", previous); }
  } finally {
    request.mockRestore();
    setNativeGraphAccessToken(null);
  }
});

it("lists Recap Pages using their current campaign and session", () => {
  const page = record(DOC_A, "The journey", "world");
  render(<BuildDocumentSelector worldId="world" documents={[
    {...page, document_class: "recap", recap_session: 15, recap_campaign_id: "longmont-c2"},
    record(DOC_B, "Ordinary page", "longmont-c1"),
  ]} listStatus="ready" activeDocumentId={null} activeRecord={null}
    preferredCampaignId={null} switching={false} onSelect={vi.fn()} />);
  const dialog = within(openCategory("Recaps"));
  expect(dialog.getByRole("button", {name:"The journey"})).toHaveTextContent("C2 · Session 15");
  expect(dialog.queryByText("Ordinary page")).toBeNull();
});

it("allows older Pages to be loaded from an empty Recaps tab", () => {
  const more = vi.fn();
  render(<BuildDocumentSelector worldId="world" documents={[record(DOC_A, "Lore", "world")]}
    listStatus="ready" activeDocumentId={null} activeRecord={null} loadMorePages={more}
    preferredCampaignId={null} switching={false} onSelect={vi.fn()} />);
  const dialog = within(openCategory("Recaps"));
  expect(dialog.getByText("No Recaps on the loaded pages.")).toBeVisible();
  fireEvent.click(dialog.getByRole("button", {name: "Load more pages"}));
  expect(more).toHaveBeenCalledOnce();
});
