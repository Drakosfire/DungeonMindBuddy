import {act, fireEvent, render, screen, waitFor} from "@testing-library/react";
import {expect, it, vi} from "vitest";
import {authenticatedApiFetch, usesLoopbackLiveApi} from "../api/liveApi";
import {openRetainedPdf, pdfRegionKey, retainedPdfKey} from "../api/retainedPdfRegions";
import {BuildPdfPreview, CropOcr, PdfPages} from "./BuildPdfPreview";

vi.mock("../api/liveApi", () => ({authenticatedApiFetch: vi.fn(), usesLoopbackLiveApi: vi.fn()}));

const region = {
  source_revision_id: "srev:fixture", content_sha256: "a".repeat(64),
  page: 5, left: 0, top: 0, right: 0.48, bottom: 0.44,
};

it.each([true, false])("renders only a reply for the submitted crop (%s)", async matches => {
  vi.mocked(authenticatedApiFetch).mockResolvedValueOnce({
    response: Response.json({
      text: "Armor Class 16",
      trace: {schema:"buddy_operation_trace_v1",world_id:"elderwyld",calls:[],gaps:[],
        result:{region:{...region,page:matches?5:6},text:"Armor Class 16"}},
      region: {...region, page: matches ? 5 : 6},
    }),
  } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  render(<CropOcr worldId="elderwyld" region={region} hasPdfText />);
  fireEvent.change(screen.getByLabelText("Instructions for Buddy (optional)"), {
    target: {value: "Extract only AC."},
  });
  fireEvent.click(screen.getByRole("button", {name: "Ask Buddy about this capture"}));
  expect(authenticatedApiFetch).toHaveBeenCalledWith(
    "/api/live/agent/worlds/elderwyld/build-pdf-sources/review",
    {method: "POST", body: JSON.stringify({region, instruction: "Extract only AC.", trace: true})},
  );
  if (matches) {
    const result = await screen.findByLabelText("Buddy’s review · Page 5") as HTMLTextAreaElement;
    expect(result.value).toBe("Armor Class 16");
    expect(screen.getByText("Explore trace")).toBeTruthy();
  } else {
    expect((await screen.findByRole("alert")).textContent).toMatch(/did not match/);
    expect(screen.queryByText("Explore trace")).toBeNull();
    expect(screen.queryByLabelText("Buddy’s review · Page 5")).toBeNull();
  }
});

it("previews a statblock found by local OCR against the submitted source region", async () => {
  vi.mocked(authenticatedApiFetch).mockResolvedValueOnce({
    response: Response.json({
      text: "Grotesque Tree\nHuge plant, unaligned\nArmor Class 11 (natural armor)\nHit Points 39 (6d8+12)\nSTR DEX CON INT WIS CHA\n17 (+3) 9 (-1) 15 (+2) 7 (-2) 10 (0) 10 (0)",
    }),
  } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  render(<CropOcr worldId="elderwyld" region={region} hasPdfText />);
  fireEvent.click(screen.getByRole("button", {name: "Try OCR instead"}));
  fireEvent.click(await screen.findByRole("button", {name: "Preview statblock fields"}));
  expect(screen.getByText("Page 5 · srev:fixture")).toBeInTheDocument();
  expect(screen.getByText("11")).toBeInTheDocument();
  expect(screen.getByText("39 (6d8+12)")).toBeInTheDocument();
  expect(vi.mocked(authenticatedApiFetch)).toHaveBeenCalledWith(
    "/api/live/agent/worlds/elderwyld/build-pdf-sources/ocr",
    {method: "POST", body: JSON.stringify({...region, trace: true})},
  );
});

it("does not offer a statblock candidate for ordinary OCR prose", async () => {
  vi.mocked(authenticatedApiFetch).mockResolvedValueOnce({
    response: Response.json({text: "The Greenfields lie south-east of Baldur’s Gate."}),
  } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  render(<CropOcr worldId="elderwyld" region={region} hasPdfText />);
  fireEvent.click(screen.getByRole("button", {name: "Try OCR instead"}));
  expect(await screen.findByLabelText("OCR transcription")).toBeInTheDocument();
  expect(screen.queryByRole("button", {name: "Preview statblock fields"})).toBeNull();
});

it("does not associate isolated OCR armor and hit-point labels as one statblock", async () => {
  vi.mocked(authenticatedApiFetch).mockResolvedValueOnce({
    response: Response.json({text: "Workshop notes\nArmor Class 11\nThe creature had Hit Points 39 in an unrelated caption."}),
  } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  render(<CropOcr worldId="elderwyld" region={region} hasPdfText />);
  fireEvent.click(screen.getByRole("button", {name: "Try OCR instead"}));
  expect(await screen.findByLabelText("OCR transcription")).toBeInTheDocument();
  expect(screen.queryByRole("button", {name: "Preview statblock fields"})).toBeNull();
});

it("keeps image-only OCR as an image result without a statblock candidate", async () => {
  vi.mocked(authenticatedApiFetch).mockResolvedValueOnce({
    response: Response.json({text: "<|ref|>image<|/ref|><|det|>[[0,0,100,100]]<|/det|>"}),
  } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  render(<CropOcr worldId="elderwyld" region={region} hasPdfText={false} />);
  fireEvent.click(screen.getByRole("button", {name: "Read capture with OCR"}));
  expect(await screen.findByText("OCR found an image in this region without transcribing any text.")).toBeInTheDocument();
  expect(screen.queryByRole("button", {name: "Preview statblock fields"})).toBeNull();
});

vi.mock("pdfjs-dist", () => ({ GlobalWorkerOptions: {}, getDocument: vi.fn() }));

it.each([[true, true], [false, true], [false, false]])(
  "retains a capture without reloading PDF.js (loopback %s, shortcuts %s)", async (local, shortcuts) => {
  vi.mocked(usesLoopbackLiveApi).mockReturnValue(local);
  const {getDocument} = await import("pdfjs-dist");
  const load = vi.mocked(getDocument).mockClear();
  const convertToViewportPoint = vi.fn((x: number, y: number) => [x, y]);
  const heading = {str: "River crossing", transform: [1, 0, 0, 1, 20, 25], width: 25, height: 1};
  const getTextContent = vi.fn(async () => ({items: [heading]})).mockResolvedValueOnce({items: []});
  load.mockReturnValue({
    promise: Promise.resolve({
      numPages: 2,
      getPage: async () => ({
        getViewport: () => ({width: 100, height: 100, convertToViewportPoint}),
        render: () => ({promise: Promise.resolve(), cancel: vi.fn()}),
        getTextContent,
      }),
    }),
    destroy: async () => {},
  } as unknown as ReturnType<typeof getDocument>);
  const fetch = vi.mocked(authenticatedApiFetch);
  fetch.mockClear();
  const result = (response: Response) => ({response}) as Awaited<ReturnType<typeof authenticatedApiFetch>>;
  fetch.mockResolvedValueOnce(result(Response.json(region)));
  const file = new File(["%PDF-fixture"], "fixture.pdf");
  Object.defineProperty(file, "arrayBuffer", {value: async () => new TextEncoder().encode("%PDF-fixture").buffer});
  const context = vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({drawImage: vi.fn()} as unknown as CanvasRenderingContext2D);
  const image = vi.spyOn(HTMLCanvasElement.prototype, "toBlob").mockImplementation(callback => {
    callback(new Blob(["fixture"], {type: "image/png"}));
  });
  const createUrl = vi.fn()
    .mockReturnValueOnce("blob:fixture")
    .mockReturnValueOnce("blob:recapture")
    .mockReturnValue("blob:page-two");
  const revokeUrl = vi.fn();
  vi.stubGlobal("URL", class extends URL {
    static createObjectURL = createUrl;
    static revokeObjectURL = revokeUrl;
  });
  try {
    const view = render(<BuildPdfPreview worldId="repeat-fixture" initialFile={file} persistShortcuts={shortcuts} />);
    async function selectCrop(page: number, start = 10) {
      const canvas = await screen.findByLabelText(`PDF page ${page}`);
      canvas.getBoundingClientRect = () => new DOMRect(0, 0, 100, 100);
      Object.defineProperty(canvas, "setPointerCapture", {configurable: true, value: vi.fn()});
      function point(type: string, x: number) {
        const event = new MouseEvent(type, {bubbles: true, clientX: x, clientY: x});
        Object.defineProperty(event, "pointerId", {value: 1});
        fireEvent(canvas, event);
      }
      await waitFor(() => {
        point("pointerdown", start);
        point("pointerup", 60);
        expect(screen.getByRole("button", {name: "Capture region"})).toBeEnabled();
      });
    }
    await selectCrop(1);
    expect(getTextContent).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", {name: "Capture region"}));
    const tools = screen.getByText("Crop tools");
    fireEvent.click(tools);
    const retain = screen.getByRole("button", {name: "Retain PDF source"});
    retain.focus();
    fireEvent.click(retain);
    await screen.findByText(shortcuts ? "Region shortcut added." : "PDF retained.");
    const validate = screen.queryByRole("button", {name: "Save region shortcut", hidden: true});
    if (shortcuts) {
      fetch.mockResolvedValueOnce(result(new Response(null, {status: 204})));
      validate!.focus();
      fireEvent.click(validate!);
      expect(validate).toHaveAttribute("aria-disabled", "true");
      fireEvent.click(validate!);
      await screen.findByText("Region shortcut added.");
      expect(validate).toHaveFocus();
      expect(fetch.mock.calls[1][0]).toContain("/region:validate");
    } else {
      expect(tools).toHaveFocus();
      expect(validate).toBeNull();
      expect(screen.queryByRole("button", {name: "Retain PDF source", hidden: true})).toBeNull();
    }
    expect(fetch).toHaveBeenCalledTimes(shortcuts ? 2 : 1);
    expect(load).toHaveBeenCalledTimes(1);
    expect(await screen.findByRole("img", {name: "Captured region of page 1"})).toHaveAttribute("src", "blob:fixture");
    fireEvent.click(screen.getByRole("button", {name: "Capture region"}));
    expect(await screen.findByRole("img", {name: "Captured region of page 1"})).toHaveAttribute("src", "blob:recapture");
    expect(revokeUrl).toHaveBeenCalledWith("blob:fixture");
    expect(screen.queryByText(/Region shortcut added|PDF retained/)).toBeNull();
    await screen.findByText(/No PDF text runs were selected/);
    expect(getTextContent).toHaveBeenCalledTimes(1);
    const localActions = ["Read capture with OCR", "Ask Buddy about this capture"].map(
      name => screen.queryByRole("button", {name, hidden: true}),
    );

    let rejectOldCrop: (() => void) | undefined;
    if (shortcuts) {
      fetch.mockReturnValueOnce(new Promise(resolve => {
        rejectOldCrop = () => resolve(result(new Response(null, {status: 404})));
      }));
      fireEvent.click(screen.getByRole("button", {name: "Save region shortcut"}));
    }
    fireEvent.click(screen.getByRole("button", {name: "Next page"}));
    await selectCrop(2);
    getTextContent.mockRejectedValueOnce(new Error("read failed"));
    fireEvent.click(screen.getByRole("button", {name: "Capture region"}));
    await screen.findByText("The PDF text layer could not be read.");
    fireEvent.click(screen.getByRole("button", {name: "Capture region"}));
    const field = await screen.findByDisplayValue("River crossing");
    if (rejectOldCrop) {
      await act(async () => rejectOldCrop?.());
      expect(screen.queryByText(/Could not validate/)).toBeNull();
      expect(screen.getByRole("button", {name: "Save region shortcut", hidden: true})).toHaveAttribute("aria-disabled", "false");
    }
    expect(field).toHaveAccessibleName("Text from the PDF layer");
    expect(field).toHaveAccessibleDescription(/Check against the image/);
    const conversions = convertToViewportPoint.mock.calls.length;
    expect(conversions).toBeGreaterThan(0);
    fireEvent.click(screen.getByText("Add another region"));
    await selectCrop(2, 40);
    fireEvent.click(screen.getByRole("button", {name: "Capture region"}));
    await screen.findByText(/No PDF text runs were selected/);
    expect(convertToViewportPoint).toHaveBeenCalledTimes(conversions);
    expect(getTextContent).toHaveBeenCalledTimes(3);
    fireEvent.click(screen.getByText("Add another region"));
    const [first, second] = screen.getAllByRole("button", { name: /^Remove region / });
    fireEvent.click(first);
    expect(screen.getByText("Region added")).toBeDisabled();
    expect(screen.getByText("Extract statblock")).toBeEnabled();
    fireEvent.click(second);
    expect(screen.queryByText("Extract statblock")).toBeNull();
    expect(screen.queryByText("Clear selection")).toBeNull();
    expect(screen.queryByText("Crop tools")).toBeNull();
    expect(screen.getByText("Extract whole PDF")).toBeEnabled();
    view.unmount();
    expect(revokeUrl).toHaveBeenCalledWith("blob:recapture");
    expect(localActions.map(Boolean)).toEqual([local, local]);
  } finally {
    context.mockRestore();
    image.mockRestore();
    vi.unstubAllGlobals();
    for (const key of Object.keys(localStorage)) {
      if (key.includes("repeat-fixture")) localStorage.removeItem(key);
    }
  }
});

it("removes an existing browser shortcut without touching the PDF service", () => {
  const worldId = "remove-fixture";
  const key = retainedPdfKey(worldId) + pdfRegionKey(region);
  localStorage.setItem(key, JSON.stringify({name: "notes.pdf", locator: region}));
  try {
    const requestCount = vi.mocked(authenticatedApiFetch).mock.calls.length;
    const preview = render(<BuildPdfPreview worldId={worldId} />);
    expect(screen.getByRole("button", {name: "notes.pdf · Page 5"})).toBeVisible();
    fireEvent.click(screen.getByRole("button", {name: "Remove shortcut for notes.pdf · Page 5"}));
    expect(localStorage.getItem(key)).toBeNull();
    expect(screen.queryByRole("list", {name: "Retained PDFs"})).not.toBeInTheDocument();
    preview.unmount();
    render(<BuildPdfPreview worldId={worldId} />);
    expect(screen.queryByRole("list", {name: "Retained PDFs"})).not.toBeInTheDocument();
    expect(authenticatedApiFetch).toHaveBeenCalledTimes(requestCount);
  } finally {
    localStorage.removeItem(key);
  }
});

it("opens a catalog document in one request without selecting its first page", async () => {
  const fetch = vi.mocked(authenticatedApiFetch).mockClear();
  const headers = {"X-Pdf-Sha256": region.content_sha256, "X-Pdf-Created-At": "2026-12-12T00:00:00Z"};
  fetch.mockResolvedValueOnce({response: new Response("pdf", {headers}), csrf: null, requestEpoch: 1});
  const opened = await openRetainedPdf("world", region.source_revision_id);
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch).toHaveBeenCalledWith("/api/live/agent/worlds/world/build-pdf-sources/open",
    expect.objectContaining({method: "POST", body: JSON.stringify({document_revision_id: region.source_revision_id})}));
  expect(opened?.file.name).toBe("PDF · 2026-12-12 · aaaaaaaa");
  expect(opened?.receipt).toEqual({ source_revision_id: region.source_revision_id, content_sha256: region.content_sha256 });
  expect(opened?.restored).toBeUndefined();
  fetch.mockResolvedValueOnce({response: new Response("pdf"), csrf: null, requestEpoch: 1});
  await expect(openRetainedPdf("world", region.source_revision_id)).rejects.toThrow("Missing PDF metadata");
});

it("reports a withdrawn document without falling back to a catalog scan", async () => {
  const fetch = vi.mocked(authenticatedApiFetch).mockClear();
  fetch.mockResolvedValueOnce({response: new Response(null, {status: 404}), csrf: null, requestEpoch: 1});
  render(<BuildPdfPreview worldId="world" initialRetained={region.source_revision_id} />);
  expect(await screen.findByRole("alert")).toHaveTextContent("This retained PDF could not be found.");
  expect(fetch).toHaveBeenCalledTimes(1);
});

it.each([true, false])("restores a saved crop only on the exact digest (matches %s)", async matches => {
  const key = retainedPdfKey("world") + pdfRegionKey(region);
  localStorage.setItem(key, JSON.stringify({name: "mill.pdf", locator: region}));
  try {
    const digest = matches ? region.content_sha256 : "b".repeat(64);
    const headers = {"X-Pdf-Sha256": digest, "X-Pdf-Created-At": "2026-12-12T00:00:00Z"};
    const fetch = vi.mocked(authenticatedApiFetch).mockClear();
    fetch.mockResolvedValueOnce({response: new Response("pdf", {headers}), csrf: null, requestEpoch: 1});
    const opened = await openRetainedPdf("world", region.source_revision_id);
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(JSON.parse(String(fetch.mock.calls[0][1]?.body))).toEqual({
      document_revision_id: region.source_revision_id, shortcut: region,
    });
    expect(opened?.file.name).toBe(matches ? "mill.pdf" : "PDF · 2026-12-12 · bbbbbbbb");
    expect(opened?.restored).toEqual(matches ? region : undefined);
    expect(opened?.receipt.content_sha256).toBe(digest);
  } finally {
    localStorage.removeItem(key);
  }
});

it("reads only the requested revision's shortcuts and restores the earliest page", async () => {
  const target = { ...region, source_revision_id: 'srev:"one' };
  const entries = [
    { ...target, page: target.page + 1 },
    target,
    ...Array.from({ length: 100 }, (_, i) => ({ ...target, source_revision_id: target.source_revision_id + i })),
  ];
  const keys = entries.map(entry => retainedPdfKey("world") + pdfRegionKey(entry));
  entries.forEach((locator, i) => localStorage.setItem(keys[i], JSON.stringify({ name: "test.pdf", locator })));
  const reads = vi.spyOn(Storage.prototype, "getItem");
  try {
    const headers = { "X-Pdf-Sha256": target.content_sha256, "X-Pdf-Created-At": "2026-12-12T00:00:00Z" };
    vi.mocked(authenticatedApiFetch).mockResolvedValueOnce({
      response: new Response("pdf", { headers }), csrf: null, requestEpoch: 1,
    });
    const opened = await openRetainedPdf("world", target.source_revision_id);
    expect(opened?.restored).toEqual(target);
    expect(reads.mock.calls.filter(([key]) => keys.includes(key))).toHaveLength(2);
  } finally {
    reads.mockRestore();
    keys.forEach(key => localStorage.removeItem(key));
  }
});

it("waits for the restored PDF page to render before enabling capture", async () => {
  const {getDocument} = await import("pdfjs-dist");
  let finish!: () => void;
  const promise = new Promise<void>(resolve => { finish = resolve; });
  const draw = vi.fn(() => ({promise, cancel: vi.fn()}));
  vi.mocked(getDocument).mockReturnValueOnce({
    promise: Promise.resolve({
      numPages: 5,
      getPage: async () => ({getViewport: () => ({width: 100, height: 100}), render: draw}),
    }),
    destroy: async () => {},
  } as unknown as ReturnType<typeof getDocument>);
  const file = new File(["%PDF-fixture"], "fixture.pdf");
  Object.defineProperty(file, "arrayBuffer", {value: async () => new TextEncoder().encode("%PDF-fixture").buffer});
  render(<PdfPages file={file} restored={region} worldId="restored" />);
  await waitFor(() => expect(draw).toHaveBeenCalledOnce());
  const capture = screen.getByRole("button", {name: "Capture region"});
  expect(capture).toBeDisabled();
  finish();
  await waitFor(() => expect(capture).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: /^Remove region / }));
  expect(capture).toBeDisabled();
  expect(screen.queryByText("Extract statblock")).toBeNull();
});

it("jumps between review regions without reopening the PDF or resetting zoom", async () => {
  const { getDocument } = await import("pdfjs-dist");
  const getPage = vi.fn(async () => ({
    getViewport: () => ({ width: 100, height: 100 }),
    render: () => ({ promise: Promise.resolve(), cancel: vi.fn() }),
  }));
  const destroy = vi.fn(async () => {});
  const load = vi.mocked(getDocument).mockClear().mockReturnValueOnce({
    promise: Promise.resolve({ numPages: 5, getPage }), destroy,
  } as unknown as ReturnType<typeof getDocument>);
  const file = new File(["%PDF-fixture"], "fixture.pdf");
  const read = vi.fn(async () => new TextEncoder().encode("%PDF-fixture").buffer);
  Object.defineProperty(file, "arrayBuffer", { value: read });
  const viewer = (locator: typeof region) => <div className="build-source-workspace__pane">
    <PdfPages file={file} restored={locator} readOnly />
  </div>;
  const view = render(viewer(region));
  const canvas = await screen.findByLabelText("PDF page 5");
  fireEvent.change(screen.getByLabelText("Zoom"), { target: { value: "200" } });
  const pane = view.container.firstElementChild!;
  Object.defineProperties(pane, { clientWidth: { value: 500 }, clientHeight: { value: 400 } });
  vi.spyOn(canvas.nextElementSibling!, "getBoundingClientRect").mockReturnValue(new DOMRect(700, 600, 200, 100));
  view.rerender(viewer({ ...region, left: 0.7, right: 0.9, top: 0.6, bottom: 0.7 }));
  expect(pane.scrollLeft).toBe(550);
  expect(pane.scrollTop).toBe(450);
  expect(screen.getByLabelText("PDF page 5")).toBe(canvas);
  expect(canvas.nextElementSibling).toHaveStyle({ left: "70%" });
  expect(getPage).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByLabelText("Previous page"));
  expect(screen.getByLabelText("PDF page 4").nextElementSibling).toBeNull();
  view.rerender(viewer({ ...region }));
  expect(screen.getByLabelText("PDF page 5").nextElementSibling).toHaveStyle({ left: "0%" });
  expect(screen.getByLabelText("Zoom")).toHaveValue("200");
  expect(read).toHaveBeenCalledOnce();
  expect(load).toHaveBeenCalledOnce();
  expect(destroy).not.toHaveBeenCalled();
  view.unmount();
  expect(destroy).toHaveBeenCalledOnce();
});

it("retries a failed source when the reviewer reselects its region", async () => {
  const { getDocument } = await import("pdfjs-dist");
  const file = new File(["%PDF-fixture"], "fixture.pdf");
  const read = vi.fn(async () => new TextEncoder().encode("%PDF-fixture").buffer)
    .mockRejectedValueOnce(new Error("read failed"));
  Object.defineProperty(file, "arrayBuffer", { value: read });
  vi.mocked(getDocument).mockReturnValueOnce({
    promise: Promise.resolve({
      numPages: 5,
      getPage: async () => ({
        getViewport: () => ({ width: 100, height: 100 }),
        render: () => ({ promise: Promise.resolve(), cancel: vi.fn() }),
      }),
    }),
    destroy: async () => {},
  } as unknown as ReturnType<typeof getDocument>);
  const view = render(<PdfPages file={file} restored={region} readOnly />);
  expect(await screen.findByRole("alert")).toHaveTextContent("could not be opened");
  view.rerender(<PdfPages file={file} restored={{ ...region }} readOnly />);
  expect(await screen.findByLabelText("PDF page 5")).toBeInTheDocument();
  expect(read).toHaveBeenCalledTimes(2);
});

async function mockTwoPagePdf() {
  const { getDocument } = await import("pdfjs-dist");
  const draw = vi.fn(() => ({ promise: Promise.resolve(), cancel: vi.fn() }));
  vi.mocked(getDocument).mockReturnValueOnce({
    promise: Promise.resolve({
      numPages: 2,
      getPage: async () => ({ getViewport: () => ({ width: 100, height: 100 }), render: draw }),
    }),
    destroy: async () => {},
  } as unknown as ReturnType<typeof getDocument>);
  return draw;
}

it("extracts only the chosen crop after paging through a catalog PDF", async () => {
  const draw = await mockTwoPagePdf();
  const fetch = vi.mocked(authenticatedApiFetch).mockClear();
  const headers = { "X-Pdf-Sha256": region.content_sha256, "X-Pdf-Created-At": "2026-12-12T00:00:00Z" };
  fetch.mockResolvedValueOnce({ response: new Response("%PDF-fixture", { headers }), csrf: null, requestEpoch: 1 });
  fetch.mockResolvedValueOnce({ response: new Response(null, { status: 503 }), csrf: null, requestEpoch: 1 });
  const read = Object.getOwnPropertyDescriptor(File.prototype, "arrayBuffer");
  Object.defineProperty(File.prototype, "arrayBuffer", {
    configurable: true, value: async () => new TextEncoder().encode("%PDF-fixture").buffer,
  });
  try {
    render(<BuildPdfPreview worldId="catalog" initialRetained={region.source_revision_id} persistShortcuts={false} />);
    await screen.findByLabelText("PDF page 1");
    expect(screen.queryByRole("list", { name: "Selected statblock regions" })).toBeNull();
    expect(screen.queryByText("Clear selection")).toBeNull();
    expect(screen.queryByText("Extract statblock")).toBeNull();
    expect(screen.getByText("Extract whole PDF")).toBeEnabled();
    fireEvent.click(screen.getByLabelText("Next page"));
    await waitFor(() => expect(draw).toHaveBeenCalledTimes(2));
    const canvas = screen.getByLabelText("PDF page 2");
    canvas.getBoundingClientRect = () => new DOMRect(0, 0, 100, 100);
    Object.defineProperty(canvas, "setPointerCapture", { value: vi.fn() });
    for (const [type, x] of [["pointerdown", 25], ["pointerup", 75]] as const) {
      const event = new MouseEvent(type, { bubbles: true, clientX: x, clientY: x });
      Object.defineProperty(event, "pointerId", { value: 1 });
      fireEvent(canvas, event);
    }
    fireEvent.click(screen.getByText("Extract statblock"));
    await screen.findByRole("alert");
    expect(fetch).toHaveBeenCalledTimes(2);
    expect(fetch.mock.calls[1][0]).toMatch(/\/from-regions$/);
    expect(JSON.parse(String(fetch.mock.calls[1][1]?.body)).regions).toEqual([
      { ...region, page: 2, left: 0.25, top: 0.25, right: 0.75, bottom: 0.75 },
    ]);
  } finally {
    if (read) Object.defineProperty(File.prototype, "arrayBuffer", read);
    else Reflect.deleteProperty(File.prototype, "arrayBuffer");
  }
});

it("extracts every page without saving page one as a region shortcut", async () => {
  await mockTwoPagePdf();
  const file = new File(["%PDF-fixture"], "fixture.pdf");
  Object.defineProperty(file, "arrayBuffer", { value: async () => new TextEncoder().encode("%PDF-fixture").buffer });
  const fetch = vi.mocked(authenticatedApiFetch).mockClear();
  const receipt = { source_revision_id: region.source_revision_id, content_sha256: region.content_sha256 };
  fetch.mockResolvedValueOnce({ response: Response.json(receipt), csrf: null, requestEpoch: 1 });
  fetch.mockResolvedValueOnce({ response: new Response(null, { status: 503 }), csrf: null, requestEpoch: 1 });
  const saveShortcut = vi.fn();
  render(<PdfPages file={file} worldId="whole" onRetained={saveShortcut} />);
  fireEvent.click(await screen.findByText("Extract whole PDF"));
  await screen.findByRole("alert");
  expect(JSON.parse(String(fetch.mock.calls[1][1]?.body))).toMatchObject({
    whole_pdf: true,
    regions: [1, 2].map(page => ({ ...receipt, page, left: 0, top: 0, right: 1, bottom: 1 })),
  });
  expect(saveShortcut).not.toHaveBeenCalled();
});
