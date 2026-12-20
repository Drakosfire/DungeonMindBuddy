import {useImageLibraryTarget} from "../media/useToolboxImages";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, afterEach, describe, expect, it, vi } from "vitest";
import type { SelectedWorldState } from "../selectedWorld/SelectedWorldContext";
import { CompactAppNavigation } from "./CompactAppNavigation";
import { WorkspaceToolbox, AdventureTransport, useAdventureCardFocus, useAdventureSelection, useWorkspacePrimaryNavigation, WorkspacePrimaryNavigation } from "./WorkspacePrimaryNavigation";
import { AppChrome } from "./AppChrome";
import { AgentInteractionProvider } from "../agentInteraction/AgentInteractionProvider";
import { PeekRegionProvider } from "../surfaceInteraction/peekHost";
import { SurfaceContextProvider, useSurfaceContextContribution } from "../surfaceInteraction/contextHost";
import userEvent from '@testing-library/user-event';
import {GuidedTourProvider,useGuidedTour} from '../guidedTour/GuidedTour';
import {TestTourLauncher} from '../guidedTour/TestTourLauncher';
import {createWalkthrough} from '../guidedTour/protocol';
import {writeWalkthrough,pointerKey,recordKey} from '../guidedTour/storage';

const managed: SelectedWorldState = { kind: "managed", worldId: "elderwyld", name: "Elderwyld", documentId: null };
let selection: SelectedWorldState = managed;
vi.mock("../selectedWorld/SelectedWorldContext", () => ({ useSelectedWorld: () => selection }));
afterEach(() => { selection = managed; });
vi.mock("../selectedWorld/WorldSelector", () => ({ WorldSelector: ({ creationPath, switchRef }: { creationPath: string; switchRef: React.RefObject<HTMLButtonElement | null> }) => <button ref={switchRef} data-creation-path={creationPath}>Switch World: Elderwyld</button> }));

describe("compact command-board navigation", () => {
  it("stops and resumes the linked Adventure, carrying the card without separate mode tabs", () => {
    const contribution = {
      id: "adventure-test",
      order: 10,
      surfaceIdentity: { surfaceId: "plan", instanceKey: "test-adventure" },
      content: <WorkspaceToolbox><button>Toolbox</button></WorkspaceToolbox>,
    };
    let forgetRun: NonNullable<ReturnType<typeof useWorkspacePrimaryNavigation>>["forgetRun"];
    function Selection({ route, plan, run }: { route: "plan" | "play"; plan: string; run?: string }) {
      useSurfaceContextContribution(contribution);
      useAdventureSelection("elderwyld", plan, run);
      useAdventureCardFocus(route, "elderwyld", plan, "scene:bath-house", run);
      const controls = useWorkspacePrimaryNavigation();
      forgetRun = controls!.forgetRun;
      return <AdventureTransport>{route === "play"
        ? <button ref={controls?.focusTransport} onClick={controls?.stopPlay}>Stop play</button>
        : controls?.resumeRunHref && <button ref={controls.focusTransport} data-href={controls.resumeRunHref}>Resume play</button>}
      </AdventureTransport>;
    }
    const workspace = (route: "plan" | "play", plan: string, run?: string) =>
      <AgentInteractionProvider><PeekRegionProvider><SurfaceContextProvider>
        <WorkspacePrimaryNavigation route={route}>
          <AppChrome activeRoute={route}><Selection route={route} plan={plan} run={run} /></AppChrome>
        </WorkspacePrimaryNavigation>
      </SurfaceContextProvider></PeekRegionProvider></AgentInteractionProvider>;
    const view = render(workspace("play", "session31", "rehearsal"));
    const header = screen.getByTestId("app-chrome-header");
    expect(screen.queryByRole("navigation", { name: "Adventure workspace" })).not.toBeInTheDocument();
    const toolbar = within(screen.getByTestId("surface-context-host"));
    expect(toolbar.getByRole("group", { name: "Adventure playback" })).toContainElement(
      toolbar.getByRole("button", { name: "Stop play" }),
    );
    expect(within(header.querySelector("nav")!).getByRole("button", { name: "Toolbox" })).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Stop play" }));
    expect(window.location.pathname + window.location.search).toBe(
      "/adventure?world=elderwyld&documentId=session31&card=scene%3Abath-house");
    view.rerender(workspace("plan", "session31"));
    expect(screen.getByTestId("app-chrome-header")).toBe(header);
    expect(screen.getByRole("button", { name: "Resume play" })).toHaveFocus();
    expect(screen.getByRole("button", { name: "Resume play" })).toHaveAttribute("data-href",
      "/adventure?world=elderwyld&run=rehearsal&card=scene%3Abath-house&mode=run");
    act(() => forgetRun("another-world", "session31", "rehearsal"));
    expect(screen.getByRole("button", { name: "Resume play" })).toBeVisible();
    view.rerender(workspace("plan", "another"));
    expect(screen.queryByRole("button", { name: "Resume play" })).not.toBeInTheDocument();
    view.unmount();
    render(workspace("plan", "session31"));
    expect(screen.getByRole("button", { name: "Resume play" })).toHaveAttribute("data-href",
      "/adventure?world=elderwyld&run=rehearsal&card=scene%3Abath-house&mode=run");
    act(() => forgetRun("elderwyld", "session31", "older"));
    expect(sessionStorage.getItem(JSON.stringify(["dmb:stopped-run", "elderwyld", "session31"]))).toBe("rehearsal");
    act(() => forgetRun("elderwyld", "session31", "rehearsal"));
    expect(screen.queryByRole("button", { name: "Resume play" })).not.toBeInTheDocument();
    sessionStorage.clear();
    window.history.replaceState({}, "", "/");
  });
  it("preserves creation destinations while a World is selected", () => {
    const view = render(<CompactAppNavigation activeRoute="graph" />);
    expect(screen.getByRole("button", { name: "Switch World: Elderwyld" })).toHaveAttribute("data-creation-path", "/graph");
    view.rerender(<CompactAppNavigation activeRoute="build" />);
    expect(screen.getByRole("button", { name: "Switch World: Elderwyld" })).toHaveAttribute("data-creation-path", "/adventure");
  });
  it("returns focus only after the modal library releases the workspace", async () => {
    const user = userEvent.setup();
    const modal = vi.fn(function(this: HTMLDialogElement) { this.open = true; });
    const close = vi.fn(function(this: HTMLDialogElement) { this.open = false; });
    const proto = HTMLDialogElement.prototype;
    const saved = {showModal: proto.showModal, close: proto.close};
    Object.assign(proto, {showModal: modal, close});
    const list = vi.spyOn(await import("../api/liveApi"), "listWorldContainers")
      .mockResolvedValue({schema_version:"dmb_world_container_registry_v1",records:[]});
    try {
      render(<CompactAppNavigation activeRoute="plan" />);
      const trigger = screen.getByRole("button", {name:"World library"});
      await user.click(trigger);
      const dismiss = await screen.findByRole("button", {name:"Close library"});
      const focus = vi.spyOn(trigger, "focus");
      await user.click(dismiss);
      expect(close.mock.invocationCallOrder.at(-1)).toBeLessThan(focus.mock.invocationCallOrder[0]);
      expect(trigger).toHaveFocus();
    } finally {
      Object.assign(proto, saved);
      list.mockRestore();
    }
  });
  it("opens the current editor library or browses without a document", async () => {
    const open = vi.fn();
    function Target() {
      useImageLibraryTarget(true, open);
      return null;
    }
    const view = render(<><CompactAppNavigation activeRoute="plan" /><Target /></>);
    fireEvent.click(screen.getByRole("button", {name: "Open Image Library"}));
    expect(open).toHaveBeenCalledOnce();
    view.rerender(<><CompactAppNavigation activeRoute="combat" /></>);
    fireEvent.click(screen.getByRole("button", {name: "Open Image Library"}));
    expect(open).toHaveBeenCalledOnce();
    const library = await screen.findByRole("region", {name: "Image library"});
    view.rerender(<><CompactAppNavigation activeRoute="combat" /><Target /></>);
    fireEvent.click(screen.getByRole("button", {name: "Open Image Library"}));
    expect(open).toHaveBeenCalledOnce();
    expect(screen.getByRole("region", {name: "Image library"})).toBe(library);
  });
  it("places World selection before secondary World actions in keyboard order", () => {
    render(<CompactAppNavigation activeRoute="plan" />);
    const selector = screen.getByRole("button", { name: "Switch World: Elderwyld" });
    const library = screen.getByRole("button", { name: "World library" });
    expect(selector.compareDocumentPosition(library) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
  it("prioritizes the creation workflow and does not expose the unfinished tour", () => {
    render(<GuidedTourProvider worldId="elderwyld"><CompactAppNavigation activeRoute="plan" /></GuidedTourProvider>);
    const nav = screen.getByRole("navigation", {name: "Command board navigation"});
    expect(within(nav).getAllByRole("link").map(link => link.textContent)).toEqual([
      "Home", "Build", "Adventure", "Graph", "Players", "Combat Tracker",
    ]);
    for (const label of ["Build", "Adventure"]) expect(within(nav).getByRole("link", { name: label })).toHaveClass("app-site-nav__primary");
    expect(within(nav).getByRole("link", { name: "Graph" })).not.toHaveClass("app-site-nav__primary");
    expect(within(nav).getByRole("link", { name: "Adventure" })).toHaveAttribute("aria-current", "page");
    expect(within(nav).getByRole("link", { name: "Build" })).not.toHaveAttribute("aria-current");
    expect(within(nav).queryByRole("button", {name: /(?:start|resume|review|open) tour/i})).not.toBeInTheDocument();
  });
  it("starts expanded and lets the compass collapse and reopen the route links", () => {
    render(<CompactAppNavigation activeRoute="plan" />);
    expect(screen.getByRole("button", { name: "Close navigation" })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("link", { name: "Build" })).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Close navigation" }));
    expect(screen.getByRole("button", { name: "Open navigation" })).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("link", { name: "Build" })).not.toBeInTheDocument();
    expect(document.querySelector(".app-nav-current")).toHaveTextContent("Adventure");
    fireEvent.click(screen.getByRole("button", { name: "Open navigation" }));
    expect(screen.getByRole("link", { name: "Build" })).toBeVisible();
    expect(within(screen.getByRole("navigation",{name:"Command board navigation"})).getByRole("button",{name:"World library",exact:true})).toBeVisible();
    expect(screen.getByRole("button", { name: "Switch World: Elderwyld" })).toBeVisible();
  });
  it("starts with only the active route label on a phone and restores focus when dismissed", async () => {
    const matchMedia = vi.fn().mockReturnValue({ matches: true });
    vi.stubGlobal("matchMedia", matchMedia);
    try {
      render(<CompactAppNavigation activeRoute="build" />);
      expect(matchMedia).toHaveBeenCalledWith("(max-width: 600px)");
      const compass = screen.getByRole("button", { name: "Open navigation" });
      expect(compass).toHaveAttribute("aria-expanded", "false");
      expect(screen.getByText("Build", { selector: ".app-nav-current" })).toBeVisible();
      expect(screen.queryByRole("link", { name: "Build" })).not.toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Switch World: Elderwyld" })).toBeVisible();
      compass.focus();
      await userEvent.keyboard("{Enter}{Tab}");
      expect(screen.getByRole("link", { name: "Home" })).toHaveFocus();
      await userEvent.keyboard("{Escape}");
      expect(compass).toHaveFocus();
      expect(compass).toHaveAttribute("aria-expanded", "false");
    } finally {
      vi.unstubAllGlobals();
    }
  });
  it("scrolls only the route strip to reveal an offscreen active route", () => {
    const geometry = vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      if (this.classList.contains("app-site-nav__routes")) return new DOMRect(0, 0, 180, 32);
      return new DOMRect(this.textContent === "Combat Tracker" ? 280 : 0, 0, 100, 32);
    });
    try {
      const view = render(<CompactAppNavigation activeRoute="combat" />);
      const strip = screen.getByRole("link", { name: "Combat Tracker" }).parentElement!;
      expect(strip.scrollLeft).toBe(200);
      const toggle = screen.getByRole("button", { name: "Close navigation" });
      toggle.focus();
      view.rerender(<CompactAppNavigation activeRoute="plan" />);
      expect(screen.getByRole("link", { name: "Adventure" })).toHaveAttribute("aria-current", "page");
      expect(toggle).toHaveFocus();
    } finally {
      geometry.mockRestore();
    }
  });
  it("keeps Graph navigation and groups settings under Profile", () => {
    render(<CompactAppNavigation activeRoute="graph" />);
    expect(screen.getByRole("link", {name: "Graph"})).toBeVisible();
    const menu = screen.getByLabelText("Profile");
    fireEvent.click(menu);
    expect(screen.getByRole("button", {name: "Appearance"})).toBeVisible();
    const open = vi.fn();
    screen.getByRole("button", {name: "Switch World: Elderwyld"}).addEventListener("click", open);
    fireEvent.click(screen.getByRole("button", {name: "Load World"}));
    expect(open).toHaveBeenCalledOnce();
    expect(screen.getByRole("button", {name: "Switch World: Elderwyld"})).toHaveFocus();
    expect(menu.closest("details")).not.toHaveAttribute("open");
  });
  it("keeps the requested World in early navigation without granting managed controls", () => {
    selection = { kind: "loading", requestedWorldId: "oak & ash" };
    const view = render(<CompactAppNavigation activeRoute="play" adventureHref="/adventure?mode=run" />);
    const build = screen.getByRole("link", { name: "Build" });
    expect(build).toHaveAttribute("href", "/build?world=oak%20%26%20ash");
    expect(screen.getByRole("link", { name: "Adventure" })).toHaveAttribute("href", "/adventure?world=oak+%26+ash&mode=run");
    expect(screen.queryByRole("button", { name: "World library" })).toBeNull();
    view.rerender(<CompactAppNavigation activeRoute="play" localOnly />);
    expect(build).toHaveAttribute("href", "/build");
    selection = { kind: "error", message: "Unavailable" };
    view.rerender(<CompactAppNavigation activeRoute="play" />);
    expect(build).toHaveAttribute("href", "/build");
    selection = { kind: "loading", requestedWorldId: null };
    view.rerender(<CompactAppNavigation activeRoute="play" />);
    expect(build).toHaveAttribute("href", "/build");
    selection = managed;
    view.rerender(<CompactAppNavigation activeRoute="play" />);
    expect(build).toHaveAttribute("href", "/build?world=elderwyld");
  });
  it("shows World-scoped routes and dismisses them with Escape without navigation", () => {
    render(<CompactAppNavigation activeRoute="plan" />);
    const nav = screen.getByRole("navigation", { name: "Command board navigation" });
    expect(within(nav).getByRole("link", { name: "Adventure" })).toHaveAttribute("href", "/adventure?world=elderwyld");
    expect(within(nav).getByRole("link", { name: "Adventure" })).toHaveAttribute("aria-current", "page");
    expect(within(nav).getByRole("link", { name: "Combat Tracker" })).toHaveAttribute("href", "/combat?world=elderwyld");
    fireEvent.keyDown(within(nav).getByRole("link", { name: "Build" }), { key: "Escape" });
    expect(screen.getByRole("button", { name: "Open navigation" })).toHaveFocus();
    expect(screen.queryByRole("link", { name: "Build" })).not.toBeInTheDocument();
  });
  it("preserves same-document World navigation and retains the links after a normal click", () => {
    window.history.replaceState({}, "", "/plan?world=elderwyld");
    const history = vi.spyOn(window.history, "pushState");
    render(<CompactAppNavigation activeRoute="plan" />);
    fireEvent.click(screen.getByRole("link", { name: "Build" }));
    expect(history).toHaveBeenCalledTimes(1);
    expect(window.location.pathname + window.location.search).toBe("/build?world=elderwyld");
    expect(screen.getByRole("button", { name: "Close navigation" })).toHaveAttribute("aria-expanded", "true");
    history.mockRestore();
  });
  it("keeps the header and primary navigation in place while swapping the routed surface", async () => {
    const view = render(
      <AgentInteractionProvider><PeekRegionProvider>
        <WorkspacePrimaryNavigation route="build">
          <AppChrome key="build" activeRoute="build">Build workspace</AppChrome>
        </WorkspacePrimaryNavigation>
      </PeekRegionProvider></AgentInteractionProvider>,
    );
    const nav = screen.getByRole("navigation", { name: "Command board navigation" });
    const header = screen.getByTestId("app-chrome-header");
    expect(header).toContainElement(nav);
    const controls = within(nav).getAllByRole("button");
    await userEvent.setup().tab();
    expect(screen.getByRole("link", { name: "Skip to content" })).toHaveFocus();
    view.rerender(
      <AgentInteractionProvider><PeekRegionProvider>
        <WorkspacePrimaryNavigation route="plan">
          <AppChrome key="plan" activeRoute="plan">Plan workspace</AppChrome>
        </WorkspacePrimaryNavigation>
      </PeekRegionProvider></AgentInteractionProvider>,
    );
    expect(screen.getByTestId("app-chrome-header")).toBe(header);
    expect(screen.getByTestId("app-chrome-header")).toContainElement(nav);
    const open = within(nav).getByRole("button", { name: "Open document" });
    expect(within(nav).getAllByRole("button").filter(button => button !== open)).toEqual(controls);
    expect(nav).toHaveTextContent("Adventure");
  });

  it("retains manual collapse on a surface change", () => {
    const view = render(<CompactAppNavigation activeRoute="plan" />);
    fireEvent.click(screen.getByRole("button", { name: "Close navigation" }));
    view.rerender(<CompactAppNavigation activeRoute="build" />);
    expect(screen.getByRole("button", { name: "Open navigation" })).toHaveAttribute("aria-expanded", "false");
    expect(document.querySelector(".app-nav-current")).toHaveTextContent("Build");
  });
});

// Exercise the real storage owner; navigation must not create its own tour state.
describe('retained tour behavior through a test-only launcher',()=>{
  beforeEach(()=>{localStorage.clear();vi.spyOn(HTMLElement.prototype,'getClientRects').mockReturnValue([new DOMRect(0,0,100,24)] as unknown as DOMRectList);});
  afterEach(()=>vi.restoreAllMocks());
  function seed(phase:'running'|'paused'|'exited'='running',worldId='elderwyld'){
    const record=createWalkthrough(worldId,'conks','walk-'+worldId,'2026-10-30T00:00:00Z');record.phase=phase;
    writeWalkthrough(localStorage,record,null);return record;
  }
  function Workspace({worldId='elderwyld'}:{worldId?:string|null}){return <GuidedTourProvider worldId={worldId}><CompactAppNavigation activeRoute="build"/><TestTourLauncher/></GuidedTourProvider>;}
  it('offers Start with navigation visible; keyboard opening creates no guidance or domain request',async()=>{
    const write=vi.spyOn(Storage.prototype,'setItem'),fetch=vi.spyOn(globalThis,'fetch');
    render(<Workspace/>);
    const entry=screen.getByRole('button',{name:'Start tour'});expect(entry).toBeVisible();
    entry.focus();await userEvent.keyboard('{Enter}');
    expect(screen.getByRole('complementary',{name:'Guided journey'})).toBeVisible();
    expect(screen.getByRole('button',{name:'Close tour panel'})).toHaveFocus();
    fireEvent.click(screen.getByRole('button',{name:'Close tour panel'}));expect(entry).toHaveFocus();
    expect(write).not.toHaveBeenCalled();expect(fetch).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button',{name:'Close navigation'}));
    expect(screen.getAllByRole('button',{name:'Start tour'})).toHaveLength(1);
    expect(screen.queryByRole('button',{name:'Guided journey'})).not.toBeInTheDocument();
  });
  it.each(['running','paused','exited'] as const)('offers Resume for %s guidance without changing its phase',phase=>{
    seed(phase);const bytes=localStorage.getItem(recordKey('elderwyld','walk-elderwyld'));
    const write=vi.spyOn(Storage.prototype,'setItem');render(<Workspace/>);
    fireEvent.click(screen.getByRole('button',{name:'Resume tour'}));
    expect(screen.getByRole('complementary',{name:'Guided journey'})).toBeVisible();
    expect(localStorage.getItem(recordKey('elderwyld','walk-elderwyld'))).toBe(bytes);expect(write).not.toHaveBeenCalled();
  });
  it('offers Review for historical guidance and retains its original bytes',()=>{
    const record=JSON.parse(JSON.stringify(seed()));delete record.steps.generation;delete record.dispatchRevision;
    record.schema='dmb_guided_journey_v2';record.version=2;
    localStorage.setItem(recordKey('elderwyld',record.id),JSON.stringify(record));
    localStorage.setItem(pointerKey('elderwyld'),JSON.stringify({schema:'dmb_guided_journey_pointer_v2',id:record.id}));
    const write=vi.spyOn(Storage.prototype,'setItem');render(<Workspace/>);
    fireEvent.click(screen.getByRole('button',{name:'Review tour'}));expect(screen.getByText(/This is a read-only record/)).toBeInTheDocument();
    expect(write).not.toHaveBeenCalled();
  });
  it('offers neutral Open for damaged guidance or no managed World',()=>{
    localStorage.setItem(pointerKey('elderwyld'),'damaged');const write=vi.spyOn(Storage.prototype,'setItem');
    const view=render(<Workspace/>);fireEvent.click(screen.getByRole('button',{name:'Open tour'}));
    expect(screen.getByRole('alert')).toBeVisible();expect(write).not.toHaveBeenCalled();
    view.rerender(<Workspace worldId={null}/>);expect(screen.getByRole('button',{name:'Open tour'})).toBeVisible();
    expect(screen.getByText('Select a managed World before starting a walkthrough.')).toBeVisible();
  });
  it('never presents the prior World walkthrough when the next World record cannot be read',()=>{
    seed();localStorage.setItem(pointerKey('damaged-world'),'damaged');
    const write=vi.spyOn(Storage.prototype,'setItem');const view=render(<Workspace/>);
    fireEvent.click(screen.getByRole('button',{name:'Resume tour'}));
    fireEvent.click(screen.getByRole('button',{name:'More guidance'}));
    expect(screen.getByRole('button',{name:'Export walkthrough'})).toBeVisible();
    view.rerender(<Workspace worldId="damaged-world"/>);
    expect(screen.getByRole('button',{name:'Open tour'})).toBeVisible();
    expect(screen.getByRole('alert')).toBeVisible();
    expect(screen.queryByRole('button',{name:'Export walkthrough'})).not.toBeInTheDocument();
    expect(screen.queryByRole('heading',{name:'Open the source'})).not.toBeInTheDocument();
    expect(screen.getByRole('button',{name:'Of Conks and Cons'})).toBeDisabled();
    expect(write).not.toHaveBeenCalled();
  });
  it('does not advertise Start or the prior World record while a new World resolves',()=>{
    seed();const labels:string[]=[];
    function Probe(){labels.push(useGuidedTour()!.entryLabel);return null;}
    const view=render(<GuidedTourProvider worldId="elderwyld"><Probe/><CompactAppNavigation activeRoute="build"/><TestTourLauncher/></GuidedTourProvider>);
    expect(labels[0]).toBe('Open tour');expect(screen.getByRole('button',{name:'Resume tour'})).toBeVisible();
    labels.length=0;
    view.rerender(<GuidedTourProvider worldId="new-world"><Probe/><CompactAppNavigation activeRoute="build"/><TestTourLauncher/></GuidedTourProvider>);
    expect(labels[0]).toBe('Open tour');expect(screen.getByRole('button',{name:'Start tour'})).toBeVisible();
    labels.length=0;
    view.rerender(<GuidedTourProvider worldId="elderwyld"><Probe/><CompactAppNavigation activeRoute="build"/><TestTourLauncher/></GuidedTourProvider>);
    expect(labels[0]).toBe('Open tour');expect(screen.getByRole('button',{name:'Resume tour'})).toBeVisible();
  });
});

it.each(["index","players","graph"] as const)("opens the shared Rules Lawyer from %s and restores focus", async route => {
  const host = vi.fn();
  const view = render(<CompactAppNavigation activeRoute={route} toolboxActionsRef={host}/>);
  const button = screen.getByRole("button",{name:"Toolbox"});
  const dialog = document.querySelector<HTMLDialogElement>("dialog.rules-toolbox")!;
  dialog.showModal = () => { dialog.open = true; };
  dialog.close = () => { dialog.open = false; dialog.dispatchEvent(new Event("close")); };
  fireEvent.click(button);
  expect(await within(dialog).findByRole("region",{name:"Rules lookup"})).toBeVisible();
  fireEvent.click(within(dialog).getByRole("button",{name:"Close Toolbox"}));
  expect(button).toHaveFocus();
  fireEvent.click(button);
  selection = {...managed, worldId:"another"};
  view.rerender(<CompactAppNavigation activeRoute={route} toolboxActionsRef={host}/>);
  expect(dialog).not.toBeInTheDocument();
  view.rerender(<CompactAppNavigation activeRoute="combat" toolboxActionsRef={host}/>);
  expect(screen.queryByRole("button",{name:"Toolbox"})).toBeNull();
});

it("asks for a World before fetching hosted Home rules", async () => {
  const auth = vi.spyOn(await import("../auth/HostedAuthGate"),"useHostedAuthStatus")
    .mockReturnValue({status:"authenticated",subject:"owner",displayName:null});
  const catalog = vi.spyOn(await import("../api/liveApi"),"getRulesCatalog");
  try {
    selection = {kind:"legacy"};
    render(<CompactAppNavigation activeRoute="index" toolboxActionsRef={vi.fn()} />);
    const selector = screen.getByRole("button",{name:/Switch World/});
    const choose = vi.spyOn(selector,"click");
    const dialog = document.querySelector<HTMLDialogElement>("dialog.rules-toolbox")!;
    dialog.showModal = () => { dialog.open = true; };
    dialog.close = () => { dialog.open = false; };
    fireEvent.click(screen.getByRole("button",{name:"Toolbox"}));
    fireEvent.click(within(dialog).getByRole("button",{name:"Choose World"}));
    expect(choose).toHaveBeenCalledOnce();
    expect(catalog).not.toHaveBeenCalled();
  } finally { auth.mockRestore(); catalog.mockRestore(); }
});

it("keeps the Home library mounted while the same URL loses World access", async () => {
  const auth = vi.spyOn(await import("../auth/HostedAuthGate"), "useHostedAuthStatus")
    .mockReturnValue({status:"authenticated",subject:"owner",displayName:null});
  const list = vi.spyOn(await import("../api/liveApi"), "listWorldContainers")
    .mockResolvedValue({schema_version:"dmb_world_container_registry_v1",records:[]});
  const proto = HTMLDialogElement.prototype;
  const saved = {showModal:proto.showModal, close:proto.close};
  proto.showModal = function() { this.open = true; };
  proto.close = function() { this.open = false; };
  const previous = window.location.href;
  try {
    window.history.replaceState({}, "", "/?world=elderwyld");
    const view = render(<CompactAppNavigation activeRoute="index" />);
    fireEvent.click(screen.getByRole("button", {name:"World library"}));
    const search = await screen.findByRole("searchbox", {name:"Find a World"});
    fireEvent.change(search, {target:{value:"Harbor"}});
    selection = {kind:"loading", requestedWorldId:"elderwyld"};
    view.rerender(<CompactAppNavigation activeRoute="index" />);
    selection = {kind:"error", message:"Unavailable"};
    view.rerender(<CompactAppNavigation activeRoute="index" />);
    expect(search).toBeInTheDocument();
    expect(search).toHaveValue("Harbor");
    expect(list).toHaveBeenCalledTimes(1);
    window.history.replaceState({}, "", "/?world=harbor");
    view.rerender(<CompactAppNavigation activeRoute="index" />);
    expect(search).not.toBeInTheDocument();
  } finally {
    window.history.replaceState({}, "", previous);
    Object.assign(proto, saved);
    auth.mockRestore();
    list.mockRestore();
  }
});
