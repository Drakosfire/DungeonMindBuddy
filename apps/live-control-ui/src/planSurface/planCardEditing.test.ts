import { readFileSync } from "node:fs";
import { insertSceneBeforeOutlineCard } from "./planPlayableAuthoring";
import {preserveLeadingYamlFrontmatter} from "../tiptap/markdown/stripLeadingYamlFrontmatter";
import { tiptapJsonToSemanticMarkdown } from "../tiptap/markdown/calloutMarkdown";
import { Node as PMNode } from "@tiptap/pm/model";
import { Editor } from "@tiptap/core";
import { act, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { DEFAULT_MARKDOWN_EDITOR_EXTENSIONS } from "../tiptap/MarkdownEditorCore";
import { markdownToTiptapDoc } from "../tiptap/markdown/markdownToTiptap";
import * as playable from "../tiptap/playable/playableStructureIndex";
import { readFocusedCardDraft, focusCardTail, withoutEmptySceneLines, PlanCardEditing, exportPlanCardMarkdown, planCardRange, renameFocusedPlanCard, setPlanCardScope } from "./planCardEditing";
const source = `<!-- dmb-playable-element:v2 kind=beat id=beat:road beat_kind=spine -->
## Road
Keep watch.
<!-- dmb-playable-element:v2 kind=scene id=scene:a -->
### Scene A
Alpha body.
#### Ordinary heading
More body.
<!-- dmb-playable-element:v2 kind=scene id=scene:b -->
### Scene B
Beta body.
`;
let editor: Editor;
afterEach(() => editor?.destroy());
function setup() { return editor = new Editor({ extensions: [...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS, PlanCardEditing], content: markdownToTiptapDoc(source).doc }); }
it("shares only the current card title, body and in-scope selection for discussion", () => {
  const ed = setup();
  setPlanCardScope(ed, { active: true, sceneId: "scene:a" });
  const start = planCardRange(ed.state.doc, "scene:a")!.from + 1;
  ed.commands.setTextSelection({from:start, to:start + 5});
  expect(readFocusedCardDraft(ed, "scene:a")).toEqual({
    title:"Scene A", text:"Alpha body.\nOrdinary heading\nMore body.", selection:"Alpha", truncated:false,
  });
  expect(readFocusedCardDraft(ed, "scene:b")).toBeNull();
  setPlanCardScope(ed, { active: true, sceneId: "scene:b" });
  expect(readFocusedCardDraft(ed, "scene:a")).toBeNull();
  expect(readFocusedCardDraft(ed, "scene:b")).toEqual({
    title:"Scene B", text:"Beta body.", selection:"", truncated:false,
  });
  ed.setEditable(false);
  expect(readFocusedCardDraft(ed, "scene:b")).toBeNull();
  ed.setEditable(true);
  setPlanCardScope(ed, { active: false, sceneId: null });
  expect(readFocusedCardDraft(ed, "scene:b")).toBeNull();
});

it("ignores untyped card tails during Markdown comparison, including the last card", () => {
  const ed = setup();
  const original = ed.state.doc;
  for (const sceneId of ["scene:a", "scene:b"]) {
    setPlanCardScope(ed, { active: true, sceneId });
    expect(focusCardTail(ed, sceneId, ed.view.dom, 500)).toBe(true);
    expect(withoutEmptySceneLines(ed.state.doc).eq(original)).toBe(true);
  }
  ed.commands.insertContent("Ending");
  expect(withoutEmptySceneLines(ed.state.doc).textContent).toBe(original.textContent + "Ending");
});

it("can add another card after typing and erasing on blank paper", () => {
  const ed = setup();
  setPlanCardScope(ed, { active: true, sceneId: "scene:a" });
  focusCardTail(ed, "scene:a", ed.view.dom, 500);
  ed.commands.insertContent("x");
  const to = ed.state.selection.from;
  ed.commands.deleteRange({ from: to - 1, to });
  setPlanCardScope(ed, { active: false, sceneId: null });
  insertSceneBeforeOutlineCard(ed, "scene:b", "Another card");
  expect(ed.getText()).toContain("Another card");
});

it("keeps redo available after clicking blank paper", () => {
  const ed = setup();
  setPlanCardScope(ed, { active: true, sceneId: "scene:a" });
  ed.commands.insertContentAt(planCardRange(ed.state.doc, "scene:a")!.from + 1, "Remember");
  ed.commands.undo();
  expect(ed.getText()).not.toContain("Remember");
  focusCardTail(ed, "scene:a", ed.view.dom, 500);
  ed.commands.redo();
  expect(ed.getText()).toContain("Remember");
});

it("reuses scene decorations across cursor moves and refreshes on scope, editability and content changes", () => {
  const ed = setup();
  ed.commands.insertContentAt(ed.state.doc.content.size, markdownToTiptapDoc(
    "<!-- dmb-playable-element:v2 kind=choice id=choice:return scene=scene:b -->\n### Return\n\n" +
    "<!-- dmb-playable-element:v2 kind=option id=option:back activates=scene:a -->\n- Go back\n",
  ).doc.content!);
  setPlanCardScope(ed, { active: true, sceneId: "scene:a" });
  const start = planCardRange(ed.state.doc, "scene:a")!.from + 1;
  const index = vi.spyOn(playable, "indexPlayableStructureV2");
  try {
    for (let offset = 1; offset <= 5; offset++) ed.commands.setTextSelection(start + offset);
    expect(ed.state.selection.from).toBe(start + 5);
    ed.commands.insertContent("Extra ");
    expect(ed.getText()).toContain("AlphaExtra ");
    expect(index).not.toHaveBeenCalled();
    setPlanCardScope(ed, { active: true, sceneId: "scene:b" });
    expect(ed.view.dom.querySelector(".plan-card-scene-button")?.textContent).toBe("Go back");
    const calls = index.mock.calls.length;
    ed.commands.setTextSelection(planCardRange(ed.state.doc, "scene:b")!.from + 1);
    expect(index).toHaveBeenCalledTimes(calls);
    expect(ed.view.dom.querySelector(".plan-card-title")?.textContent).toBe("Scene B");
    ed.setEditable(false);
    expect(index).toHaveBeenCalledTimes(2);
    ed.setEditable(true);
    ed.commands.insertContent("Updated ");
    expect(ed.getText()).toContain("Updated Beta");
    expect(index).toHaveBeenCalledTimes(4);
  } finally {
    index.mockRestore();
  }
});

it("renames only the focused scene and preserves its identity and neighboring markdown", () => {
  const ed = setup();
  setPlanCardScope(ed, { active: true, sceneId: "scene:a" });
  expect(renameFocusedPlanCard(ed, "scene:b", "Wrong card")).toBe(false);
  expect(renameFocusedPlanCard(ed, "scene:a", "The bridge at dawn")).toBe(true);
  expect(planCardRange(ed.state.doc, "scene:a")).not.toBeNull();
  const canonical = tiptapJsonToSemanticMarkdown(ed.getJSON());
  const saved = exportPlanCardMarkdown(ed, source, canonical).markdown;
  expect(saved).toContain("kind=scene id=scene:a -->\n### The bridge at dawn\n\nAlpha body.");
  expect(saved.slice(saved.indexOf("kind=scene id=scene:b")))
    .toBe(source.slice(source.indexOf("kind=scene id=scene:b")));
  ed.commands.undo();
  expect(ed.state.doc.nodeAt(planCardRange(ed.state.doc, "scene:a")!.heading)?.textContent).toBe("Scene A");
});

it("starts writing inside a title-only card without changing neighboring scenes", () => {
  const ed = setup();
  const range = planCardRange(ed.state.doc, "scene:a")!;
  ed.view.dispatch(ed.state.tr.delete(range.from, range.to));
  setPlanCardScope(ed, { active: true, sceneId: "scene:a" });
  const button = ed.view.dom.querySelector<HTMLButtonElement>(".plan-card-start-writing");
  expect(button?.textContent).toBe("Start writing");
  button?.click();
  ed.commands.insertContent("The prologue begins.");
  const emptySource = source.replace("Alpha body.\n#### Ordinary heading\nMore body.\n", "");
  const saved = exportPlanCardMarkdown(ed, emptySource, tiptapJsonToSemanticMarkdown(ed.getJSON())).markdown;
  expect(saved).toContain("### Scene A\n\nThe prologue begins.");
  expect(saved).toContain("### Scene B\nBeta body.");
  expect(ed.view.dom.querySelector(".plan-card-start-writing")).toBeNull();
});

it("edits the current scene body while rejecting prefix/suffix, select-all, duplicate markers and multi-step attacks", () => {
  const ed = setup(); setPlanCardScope(ed, {active:true,sceneId:"scene:a"});
  const a = planCardRange(ed.state.doc,"scene:a")!;
  ed.commands.insertContentAt(a.from+1,"Edited ");
  expect(ed.getText()).toContain("Edited Alpha");
  const safe = ed.getJSON();
  ed.commands.insertContentAt(ed.state.doc.content.size-1," hidden"); expect(ed.getJSON()).toEqual(safe);
  ed.commands.selectAll(); ed.commands.deleteSelection(); expect(ed.getJSON()).toEqual(safe);
  ed.commands.insertContentAt(a.from,markdownToTiptapDoc('<!-- dmb-playable-element:v2 kind=scene id=scene:new -->\n### New\nNo').doc.content!); expect(ed.getJSON()).toEqual(safe);
  ed.view.dispatch(ed.state.tr.insertText("safe",a.from+1).insertText("unsafe",1)); expect(ed.getJSON()).toEqual(safe);
  setPlanCardScope(ed,{active:true,sceneId:"missing"});ed.commands.insertContent("blocked");expect(ed.getJSON()).toEqual(safe);
});
it("allows longer option text but blocks changing its nested identity at the scene boundary", () => {
  const ed = setup();
  const end = planCardRange(ed.state.doc, "scene:a")!.to;
  ed.commands.insertContentAt(end, markdownToTiptapDoc(
    "<!-- dmb-playable-element:v2 kind=choice id=choice:path -->\n### Path\n\n" +
    "<!-- dmb-playable-element:v2 kind=option id=option:left -->\n- Left\n",
  ).doc.content!);
  setPlanCardScope(ed, { active: true, sceneId: "scene:a" });
  let option = -1;
  ed.state.doc.descendants((node, pos) => {
    if (node.attrs.playableElementId === "option:left") option = pos;
  });
  expect(option).toBeGreaterThan(end);
  ed.view.dispatch(ed.state.tr.insertText("Turn ", option + 2));
  expect(ed.state.doc.nodeAt(option)?.textContent).toBe("Turn Left");
  const saved = ed.state.doc;
  ed.view.dispatch(ed.state.tr.setNodeAttribute(option, "playableElementId", "option:right"));
  expect(ed.state.doc).toBe(saved);
});
it("keeps scene/view history groups distinct and rejected undo/redo leaves stacks usable", () => {
  const ed=setup();setPlanCardScope(ed,{active:true,sceneId:"scene:a"});
  ed.commands.insertContentAt(planCardRange(ed.state.doc,"scene:a")!.from+1,"A edit ");
  setPlanCardScope(ed,{active:true,sceneId:"scene:b"});
  ed.commands.insertContentAt(planCardRange(ed.state.doc,"scene:b")!.from+1,"B edit ");
  ed.commands.undo();expect(ed.getText()).not.toContain("B edit");expect(ed.getText()).toContain("A edit");
  const before=ed.getJSON();ed.commands.undo();expect(ed.getJSON()).toEqual(before);
  setPlanCardScope(ed,{active:false,sceneId:null});ed.commands.undo();expect(ed.getText()).not.toContain("A edit");
  ed.commands.redo();expect(ed.getText()).toContain("A edit");
  setPlanCardScope(ed,{active:true,sceneId:"scene:a"});const after=ed.getJSON();ed.commands.redo();expect(ed.getJSON()).toEqual(after);
});

it("exports only the selected body and preserves exact prefix/suffix Markdown bytes", () => {
  const ed=setup();setPlanCardScope(ed,{active:true,sceneId:"scene:a"});
  ed.commands.insertContentAt(planCardRange(ed.state.doc,"scene:a")!.from+1,"Edited ");
  const canonical = tiptapJsonToSemanticMarkdown(ed.getJSON());
  const serialize = vi.spyOn(PMNode.prototype, "toJSON");
  let result: string;
  try {
    result = exportPlanCardMarkdown(ed,source,canonical).markdown;
    expect(serialize.mock.contexts).not.toContainEqual(expect.objectContaining({type:ed.schema.nodes.doc}));
  } finally {
    serialize.mockRestore();
  }
  const boundary="<!-- dmb-playable-element:v2 kind=scene id=scene:b -->";
  expect(result.split(boundary)[1]).toBe(source.split(boundary)[1]);
  expect(result.slice(0,result.indexOf("### Scene A")+11)).toBe(source.slice(0,source.indexOf("### Scene A")+11));
  expect(result).toContain("Edited Alpha body.");
});
it("compares a rename against the exact source when the rendered import lags", () => {
  const ed = setup();
  setPlanCardScope(ed, { active: true, sceneId: "scene:a" });
  const markdown = source.replace("Scene A", "Bridge");
  const stale = { markdown, imported: markdownToTiptapDoc(markdown) };
  expect(renameFocusedPlanCard(ed, "scene:a", "Bridge")).toBe(true);
  const canonical = tiptapJsonToSemanticMarkdown(ed.getJSON());
  expect(exportPlanCardMarkdown(ed, source, canonical, undefined, stale).markdown).toContain("### Bridge");
});
it("ends the last scene with the writer's single newline while preserving its prefix", () => {
  const ed = setup();
  setPlanCardScope(ed, { active: true, sceneId: "scene:b" });
  ed.commands.insertContentAt(planCardRange(ed.state.doc, "scene:b")!.from + 1, "Edited ");
  const result = exportPlanCardMarkdown(ed, source, tiptapJsonToSemanticMarkdown(ed.getJSON()));
  expect(result.markdown).toBe(source.replace("Beta body.", "\nEdited Beta body."));
});

it("rejects a scene export that would lose a neighboring edit", () => {
  const ed = setup();
  setPlanCardScope(ed, { active: true, sceneId: "scene:a" });
  const canonical = tiptapJsonToSemanticMarkdown(ed.getJSON());
  expect(() => exportPlanCardMarkdown(ed, source.replace("Beta body.", "Changed neighbor."), canonical))
    .toThrow("The scene edit cannot preserve this document.");
});

it("preserves scoped media and tables through export", () => {
  const ed=setup();setPlanCardScope(ed,{active:true,sceneId:"scene:a"});
  ed.commands.insertContentAt(planCardRange(ed.state.doc,"scene:a")!.from+1,markdownToTiptapDoc('![Map](dmb-media:73b40978-e638-4ab3-992d-5dc493e8d229)\n\n| A | B |\n| --- | --- |\n| one | two |').doc.content!);
  const canonical=tiptapJsonToSemanticMarkdown(ed.getJSON());
  const output=exportPlanCardMarkdown(ed,source,canonical).markdown;
  expect(output).toContain("dmb-media:73b40978");expect(output).toContain("| one | two |");
});
it("allows intermediate trailing whitespace while preserving sibling source",()=>{
 const ed=setup();setPlanCardScope(ed,{active:true,sceneId:"scene:a"});
 const range=planCardRange(ed.state.doc,"scene:a")!;ed.commands.insertContentAt(range.to-1," ");
 expect(()=>exportPlanCardMarkdown(ed,source,tiptapJsonToSemanticMarkdown(ed.getJSON()))).not.toThrow();
});
it("owns frontmatter once in both Cards and Document exports",()=>{
 const ed=setup();const withYaml="---\ntitle: Retained\n---\n\n"+source;
 const canonical=tiptapJsonToSemanticMarkdown(ed.getJSON());
 setPlanCardScope(ed,{active:true,sceneId:"scene:a"});
 expect(exportPlanCardMarkdown(ed,withYaml,canonical).markdown.match(/title: Retained/g)).toHaveLength(1);
 setPlanCardScope(ed,{active:false,sceneId:null});
 expect(exportPlanCardMarkdown(ed,withYaml,canonical).markdown.match(/title: Retained/g)).toHaveLength(1);
});

it("uses an explicit Cards snapshot for isolated export without changing either editor scope", () => {
  const mounted=setup();setPlanCardScope(mounted,{active:true,sceneId:"scene:a"});
  const isolated=new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:mounted.getJSON()});
  try {
    isolated.commands.insertContentAt(planCardRange(isolated.state.doc,"scene:a")!.from+1,"Edited ");
    const canonical=tiptapJsonToSemanticMarkdown(isolated.getJSON());
    const raw="---\ntitle:  Retained\n---\n\n"+source;
    const result=exportPlanCardMarkdown(isolated,raw,canonical,{active:true,sceneId:"scene:a"}).markdown;
    expect(result.startsWith(raw.slice(0,raw.indexOf("### Scene A")+"### Scene A".length))).toBe(true);
    const sibling="<!-- dmb-playable-element:v2 kind=scene id=scene:b -->";
    expect(result.slice(result.indexOf(sibling))).toBe(raw.slice(raw.indexOf(sibling)));
    expect(result).toContain("Edited Alpha body.");
    // An explicit isolated snapshot does not activate scope on that editor.
    expect(exportPlanCardMarkdown(isolated,raw,canonical).markdown).toBe(preserveLeadingYamlFrontmatter(raw,canonical));
    expect(exportPlanCardMarkdown(mounted,raw,tiptapJsonToSemanticMarkdown(mounted.getJSON())).markdown).not.toContain("Edited Alpha");
  } finally {isolated.destroy();}
});

it("shows the saved statblock disclosure in the editable focused card without changing Markdown", async () => {
 const destination = "[Caretaker](/statblock?world=hempholm&draft=draft-a&revision=rev-exact)";
 editor = new Editor({ extensions: [...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS, PlanCardEditing.configure({worldId:"hempholm"})],
   content: markdownToTiptapDoc(source.replace("Alpha body.", `Alpha body.\n\n${destination}\n`)).doc });
 const before = editor.state.doc;
 await act(async () => { setPlanCardScope(editor, { active: true, sceneId: "scene:a" }); });
 await waitFor(() => expect(editor.view.dom.querySelector(".scene-card-statblock summary")?.textContent).toBe("Statblock · Caretaker"));
 expect(editor.state.doc).toBe(before);
 await act(async () => { setPlanCardScope(editor, { active: true, sceneId: "scene:b" }); });
 expect(editor.view.dom.querySelector(".scene-card-statblock")).toBeNull();
 expect(editor.state.doc).toBe(before);
});

it("shows the writing hint only for an empty card body, even with one soft break", () => {
  const css = readFileSync("src/planSurface/components/PlanCardDeck.css", "utf8");
  const selector = css.match(/([^{}]+)::before\s*\{\s*content: "Start writing…"/)?.[1].trim();
  expect(selector).toBeTruthy();
  const card = document.createElement("div");
  card.innerHTML = '<h3 class="plan-card-title">Title</h3><p><br class="ProseMirror-trailingBreak"></p>';
  const body = card.querySelector("p")!;
  expect(body.matches(selector!)).toBe(true);
  body.innerHTML = "First line<br>Second line";
  expect(body.matches(selector!)).toBe(false);
});
