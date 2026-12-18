import { admitMarkdownInsertion } from '../documentEditing/markdownInsertion';
import { explicitWorldContextEntry, planContextEntries, worldContextReferences, type WorldContextReference, type WorldContextRole } from "../worldContext/worldContextReferences";
import { isTableCaptionAt } from '../tiptap/markdown/tableCaption';
import type { Editor, JSONContent } from '@tiptap/core';
import { TextSelection, type EditorState, type Transaction } from '@tiptap/pm/state';
import { closeHistory } from '@tiptap/pm/history';
import type { Node as PMNode } from '@tiptap/pm/model';
import { generatePlayableElementId, validatePlayableHeadingAttrs } from '../tiptap/playable/playableElementIdentity';
import { indexPlayableStructure, indexPlayableStructureV2, type PlayableStructureIndexV2 } from '../tiptap/playable/playableStructureIndex';
import { tiptapJsonToSemanticMarkdown } from '../tiptap/markdown/calloutMarkdown';
import { markdownToTiptapDoc } from '../tiptap/markdown/markdownToTiptap';
import { semanticMarkdownSerializationDiagnostics } from '../tiptap/markdown/semanticMarkdownSafety';
import { withoutEmptySceneLines, withPlanStructureEditing, cardSceneButtonEdit, planCardRange, planCardScopeKey, planContextEdit } from './planCardEditing';
import type { InspectionPin } from "../api/nativeGraphInspection";
import { isValidGraphNodeId, parseAssertionPdfCitationId, parseSavedTextCitationId } from '../tiptap/references/runbookReferences';
import type { PlaySessionFork } from '../api/types';
import { parseTableJson, TABLE_LANGUAGE } from '../preparedTables/tableGrammar';
import { admittedSavedStatblockTarget, savedStatblockHref, type SavedStatblockTarget } from '../statblocks/savedStatblockLocation';

type Kind = 'scene' | 'beat' | 'choice' | 'option';
type Version = 'v1' | 'v2';
export type PlanStructureAction = {kind: Kind; operation: 'insert' | 'promote' | 'insert-before'; label: string; disabledReason: string | null};
type Outline = {version: Version; marked: boolean; parentEnd: number | null; error: string | null};

function outline(state: EditorState): Outline {
  const json = state.doc.toJSON();
  let marked = false, v2 = false;
  state.doc.descendants(node => {
    if (node.attrs.playableElementKind || node.attrs.playableElementId) marked = true;
    if (node.attrs.playableElementVersion === 'v2') v2 = true;
  });
  const version = !marked || v2 ? 'v2' : 'v1';
  const indexed = version === 'v2' ? indexPlayableStructureV2(json) : indexPlayableStructure(json);
  if (indexed.status !== 'ready') return {version, marked, parentEnd:null, error:'Fix the unsupported or invalid playable structure before adding a Scene or Beat.'};
  const rootKind = version === 'v2' ? 'beat' : 'scene';
  let currentRoot: {pos: number; end: number} | null = null;
  let selectedRoot: {pos: number; end: number} | null = null;
  state.doc.forEach((node, pos, index) => {
    if (node.type.name === 'heading' && node.attrs.level <= 2
      && !isTableCaptionAt(json.content ?? [], index)) {
      if (currentRoot) currentRoot.end = pos;
      const validated = validatePlayableHeadingAttrs(node.attrs);
      currentRoot = validated.status === 'canonical' && validated.identity.kind === rootKind
        ? {pos, end:state.doc.content.size} : null;
    }
    if (pos <= state.selection.from && state.selection.from <= pos + node.nodeSize) selectedRoot = currentRoot;
  });
  // Resolve the end from the same root scan, rather than using the caret as a drop position.
  const parent = selectedRoot as {pos:number; end:number} | null;
  return {version, marked, parentEnd: parent && state.selection.to <= parent.end && state.selection.from >= parent.pos ? parent.end : null, error:null};
}

/** Selection must stay inside one top-level ordinary heading. */
function ordinaryHeading(state: EditorState) {
  if (!(state.selection instanceof TextSelection)) return null;
  const {$from,$to}=state.selection;
  if ($from.depth!==1 || $to.depth!==1 || $from.parent!==$to.parent
    || $from.parent.type.name!=='heading' || validatePlayableHeadingAttrs($from.parent.attrs).status!=='absent') return null;
  if (isTableCaptionAt(state.doc.toJSON().content ?? [], $from.index(0))) return null;
  return {node:$from.parent,position:$from.before(1)};
}

function sceneHeadingPosition(state: EditorState) {
  if (!(state.selection instanceof TextSelection)) return null;
  const {$from,$to}=state.selection;
  if ($from.depth!==1 || $to.depth!==1 || $from.parent!==$to.parent || $from.parent.type.name!=='heading') return null;
  const marker=validatePlayableHeadingAttrs($from.parent.attrs);
  return marker.status==='canonical' && marker.identity.kind==='scene' ? $from.before(1) : null;
}

export function planStructureActions(editor: Editor | null, allowScopedActions = false): PlanStructureAction[] {
  const info = editor && !editor.isDestroyed ? outline(editor.state) : null;
  const heading=editor && !editor.isDestroyed ? ordinaryHeading(editor.state) : null;
  const version = info?.version ?? 'v2';
  const rootKind = version === 'v2' ? 'beat' : 'scene';
  const actions: PlanStructureAction[] = ([rootKind, rootKind === 'beat' ? 'scene' : 'beat'] as Kind[]).map(kind => {
    const promote=version==='v2' && heading?.node.attrs.level===(kind==='beat'?2:3);
    return {
      kind, operation:promote?'promote':'insert',
      label: promote ? `Make this a ${kind==='beat'?'Beat':'Scene'}` : kind === rootKind ? `Add ${kind === 'beat' ? 'Beat' : 'Scene'}` : version === 'v2' ? 'Add Scene to this Beat' : 'Add Beat to this Scene',
      disabledReason: !editor || !editor.isEditable || editor.isDestroyed ? 'Edit this Plan to add playable structure.'
        : !allowScopedActions && planCardScopeKey.getState(editor.state)?.active ? 'Use the adventure’s structure controls.'
        : info?.error ?? (kind !== rootKind && info?.parentEnd == null ? `Place the cursor inside a ${version === 'v2' ? 'Beat' : 'Scene'} first.` : null),
    };
  });
  if (version === 'v2') {
    if (editor && sceneHeadingPosition(editor.state)!==null) {
      actions.push({kind:'scene',operation:'insert-before',label:'Insert Scene before this one',
        disabledReason:actions[0].disabledReason});
    }
    const context = editor ? decisionContext(editor.state, info ?? undefined) : null;
    for (const kind of ['choice', 'option'] as const) {
      actions.push({kind, operation:'insert', label:kind === 'choice' ? 'Add Choice' : 'Add Option',
        disabledReason: actions[0].disabledReason
          ?? (!context || (kind === 'option' && context.kind !== 'choice')
            ? kind === 'choice' ? 'Place the cursor inside a Beat or Scene first.' : 'Place the cursor inside a Choice first.' : null)});
    }
  }
  return actions;
}

/** Existing objects keep their exact parent relationships; only order may shift. */
function ownership(index: PlayableStructureIndexV2) {
  return new Map<string,string>([
    ...index.beats.map(x=>[x.beatId,JSON.stringify(['beat',x.beatKind])] as const),
    ...index.scenes.map(x=>[x.sceneId,JSON.stringify(['scene',x.beatId])] as const),
    ...index.choices.map(x=>[x.choiceId,JSON.stringify(['choice',x.beatId,x.sceneId])] as const),
    ...index.options.map(x=>[x.optionId,JSON.stringify(['option',x.choiceId,x.activates,x.suppresses])] as const),
  ]);
}

/** Explicit registration only; no text rewrite, Save, AI call or version conversion. */
export function promotePlanHeading(editor: Editor,kind: Kind,expectedState: EditorState) {
  if(editor.isDestroyed || !editor.isEditable) throw new Error('This Plan is not editable.');
  if(!editor.state.doc.eq(expectedState.doc)||!editor.state.selection.eq(expectedState.selection))
    throw new Error('The Plan or cursor changed. Choose the structure action again.');
  if(kind !== 'beat' && kind !== 'scene')throw new Error('Only Beat and Scene headings can be promoted.');
  const info=outline(editor.state),heading=ordinaryHeading(editor.state);
  if(info.version!=='v2')throw new Error('Choose one ordinary heading in a current Beat-first Plan.');
  const action=planStructureActions(editor).find(x=>x.kind===kind)!;
  if(action.disabledReason)throw new Error(action.disabledReason);
  if(!heading||heading.node.attrs.level!==(kind==='beat'?2:3))
    throw new Error('Choose one ordinary heading in a current Beat-first Plan.');
  const before=indexPlayableStructureV2(editor.getJSON());
  if(before.status!=='ready')throw new Error('Fix the playable structure before making this heading playable.');
  const id=generatePlayableElementId(kind);
  const tr=editor.state.tr.setNodeMarkup(heading.position,undefined,{
    ...heading.node.attrs,playableElementKind:kind,playableElementId:id,playableElementVersion:'v2',
    ...(kind==='beat'?{playableBeatKind:'spine'}:{}),
  });
  const after=indexPlayableStructureV2(tr.doc.toJSON());
  if(after.status!=='ready')throw new Error('This heading cannot become playable without invalidating the Plan.');
  const next=ownership(after.index);
  for(const [existing,relation] of ownership(before.index)) {
    if(next.get(existing)!==relation)throw new Error('This would change an existing playable relationship. Keep its current Beat, Scene and Choice ownership.');
  }
  verifyRoundtrip(editor,tr.doc);
  editor.view.dispatch(closeHistory(tr).scrollIntoView());
  if(!editor.state.doc.eq(tr.doc))throw new Error('The current editor scope refused this structure change. Open Document.');
  editor.view.focus();
  return id;
}

function verifyRoundtrip(editor: Editor, doc: PMNode) {
  if (semanticMarkdownSerializationDiagnostics(doc.toJSON()).length) throw new Error('This draft contains unsupported content. Resolve it before adding playable structure.');
  const parsed = markdownToTiptapDoc(tiptapJsonToSemanticMarkdown(doc.toJSON()));
  if (parsed.diagnostics.some(item => item.level === 'warning') || !withoutEmptySceneLines(doc).eq(editor.schema.nodeFromJSON(parsed.doc))) {
    throw new Error('This draft cannot round-trip without changing existing content. Resolve its formatting before adding playable structure.');
  }
}

/** One synchronous Plan-owned insertion; no conversion, Save, Graph call or Run mutation. */
export function insertPlanStructure(editor: Editor, kind: Kind, expectedState: EditorState, placement: 'default' | 'before-scene' = 'default') {
  if (kind === 'choice' || kind === 'option') return insertDecisionStructure(editor, kind, expectedState);
  if (editor.isDestroyed || !editor.isEditable) throw new Error('This Plan is not editable.');
  if (!editor.state.doc.eq(expectedState.doc) || !editor.state.selection.eq(expectedState.selection)) throw new Error('The Plan or cursor changed. Choose the structure action again.');
  const info = outline(editor.state);
  const before = placement==='before-scene';
  const action = planStructureActions(editor).find(item => item.kind === kind && (item.operation==='insert-before')===before);
  if (!action) throw new Error('Place the cursor in the Scene heading you want to insert before.');
  if (action.disabledReason) throw new Error(action.disabledReason);
  const rootKind = info.version === 'v2' ? 'beat' : 'scene';
  const position = before ? sceneHeadingPosition(editor.state)! : kind === rootKind ? editor.state.doc.content.size : info.parentEnd!;
  const id = generatePlayableElementId(kind);
  const heading = editor.schema.nodes.heading.create({
    level:kind === rootKind ? 2 : 3,
    playableElementKind:kind,
    playableElementId:id,
    playableElementVersion:info.version === 'v2' ? 'v2' : null,
    ...(kind === 'beat' && info.version === 'v2' ? {playableBeatKind:'spine'} : {}),
  }, editor.schema.text(`New ${kind === 'beat' ? 'Beat' : 'Scene'}`));
  const blank = editor.state.doc.childCount === 1 && editor.state.doc.firstChild?.eq(editor.schema.nodes.paragraph.create());
  const tr = blank ? editor.state.tr.replaceWith(0, editor.state.doc.content.size, heading) : editor.state.tr.insert(position, heading);
  const next = info.version === 'v2' ? indexPlayableStructureV2(tr.doc.toJSON()) : indexPlayableStructure(tr.doc.toJSON());
  if (next.status !== 'ready') throw new Error('The new playable structure is invalid. Nothing was inserted.');
  verifyRoundtrip(editor, tr.doc);
  const start = blank ? 0 : position;
  tr.setSelection(TextSelection.create(tr.doc, start + 1, start + heading.nodeSize - 1));
  editor.view.dispatch(tr.scrollIntoView());
  editor.view.focus();
  return id;
}

/** Add playable headings to an ordinary Plan without moving or rewriting its content. */
function newOpeningScene(editor: Editor, label: string) {
  return editor.schema.nodes.heading.create({ level:3, playableElementKind:'scene',
    playableElementId:generatePlayableElementId('scene'), playableElementVersion:'v2' },
    editor.schema.text(label));
}

// Translate only the former generated placeholders. Keep saved Markdown and IDs intact.
export function cardDisplayName(kind: string, title: string) {
  if (kind === "beat") return title.replace(/^Untitled beat(?= \d+$|$)/, "Untitled parent card");
  if (kind === "scene") return title.replace(/^Untitled scene(?= \d+$|$)/, "Untitled card");
  return title;
}

export type OutlineAction = "after" | "before" | "beat";

function commitCardStructure(editor: Editor, tr: Transaction, removed = new Set<string>()) {
  const before = indexPlayableStructureV2(editor.getJSON());
  const after = indexPlayableStructureV2(tr.doc.toJSON());
  if (before.status !== "ready" || after.status !== "ready") throw new Error("Check the adventure structure before editing.");
  const next = ownership(after.index);
  for (const [id, relation] of ownership(before.index)) {
    if (removed.has(id) ? next.has(id) : next.get(id) !== relation) throw new Error("This would change an existing route or scene.");
  }
  verifyRoundtrip(editor, tr.doc);
  editor.view.dispatch(closeHistory(tr));
  if (!editor.state.doc.eq(tr.doc)) throw new Error("The adventure changed. Try again.");
}

function newParentCard(editor: Editor, title: string) {
  return editor.schema.nodes.heading.create({
      level: 2, playableElementKind: "beat", playableElementId: generatePlayableElementId("beat"),
      playableElementVersion: "v2", playableBeatKind: "spine",
    }, editor.schema.text(title));
}

function cardTitleAllocator(doc: PMNode, removed = new Set<string>()) {
  const titles = new Set(doc.content.content.filter(node => node.attrs.playableElementKind
    && !removed.has(node.attrs.playableElementId))
    .map(node => cardDisplayName(node.attrs.playableElementKind, node.textContent)));
  return (label: string) => {
    let title = label;
    for (let i = 2; titles.has(title); i++) title = label + " " + i;
    return title;
  };
}

export function deleteOutlineCard(editor: Editor, id: string, selected: string | null) {
  if (editor.isDestroyed || !editor.isEditable || planCardScopeKey.getState(editor.state)?.active) {
    throw new Error("The adventure is not editable.");
  }
  const {doc, tr} = editor.state;
  const structure = indexPlayableStructureV2(doc.toJSON());
  if (structure.status !== "ready") throw new Error("Check the adventure structure before deleting.");
  const {scenes, beats, choices, options} = structure.index;
  const parent = beats.some(item => item.beatId === id);
  let from = -1, to = doc.content.size;
  doc.forEach((node, pos) => {
    if (node.type.name !== "heading") return;
    const kind = node.attrs.playableElementKind;
    if (kind !== "beat" && (parent || kind !== "scene")) return;
    if (node.attrs.playableElementId === id) from = pos;
    else if (from >= 0 && to === doc.content.size) to = pos;
  });
  if (from < 0 || (!parent && !scenes.some(item => item.sceneId === id))) throw new Error("This card no longer exists.");
  // Physical placement alone does not imply ownership. A choice may belong
  // to the parent or an earlier card even when it follows this card's text.
  const removed = new Set([id]);
  if (parent) for (const scene of scenes) {
    if (scene.beatId === id) removed.add(scene.sceneId);
  }
  for (const choice of choices) {
    if (removed.has(choice.sceneId ?? choice.beatId)) {
      removed.add(choice.choiceId);
      for (const option of choice.optionOrder) removed.add(option);
    }
  }
  const physical = new Set<string>();
  doc.nodesBetween(from, to, node => {
    if (node.attrs.playableElementId) physical.add(node.attrs.playableElementId);
  });
  if (physical.size !== removed.size || [...physical].some(key => !removed.has(key))) {
    throw new Error("A choice is stored outside its owning card. Move it to that card before deleting.");
  }
  if (options.some(option => !removed.has(option.optionId)
    && [...option.activates, ...option.suppresses].some(target => removed.has(target)))) {
    throw new Error("Another card links here. Update its choice or link before deleting this card.");
  }
  const remaining = scenes.filter(item => !removed.has(item.sceneId));
  const firstRemoved = scenes.find(scene => removed.has(scene.sceneId));
  const next = remaining.find(item => item.sceneId === selected)
    ?? remaining.find(item => item.order > (firstRemoved?.order ?? -1))
    ?? remaining.at(-1);
  const needsBlank = !parent && !remaining.some(scene => scene.beatId === firstRemoved?.beatId);
  if (next && !needsBlank) {
    tr.delete(from, to);
    commitCardStructure(editor, tr, removed);
    return next.sceneId;
  }
  // Keep the final card writable without retaining any of the deleted content.
  const untitled = cardTitleAllocator(doc, removed);
  const blank = newOpeningScene(editor, untitled("Untitled card"));
  tr.replaceWith(from, to, [
    ...(parent ? [newParentCard(editor, untitled("Untitled parent card"))] : []),
    blank, editor.schema.nodes.paragraph.create(),
  ]);
  commitCardStructure(editor, tr, removed);
  return next?.sceneId === selected ? selected : blank.attrs.playableElementId as string;
}

export function addOutlineCard(editor: Editor, sceneId: string, action: OutlineAction) {
  if (editor.isDestroyed || !editor.isEditable || planCardScopeKey.getState(editor.state)?.active) throw new Error("The adventure is not editable.");
  const {doc, tr} = editor.state;
  const range = planCardRange(doc, sceneId);
  if (!range) throw new Error("Select a scene in this adventure.");
  const untitled = cardTitleAllocator(doc);
  const scene = newOpeningScene(editor, untitled("Untitled card"));
  const blocks = [scene, editor.schema.nodes.paragraph.create()];
  let position = action === "before" ? range.heading : range.to;
  if (action === "beat") {
    position = doc.content.size;
    blocks.unshift(newParentCard(editor, untitled("Untitled parent card")));
  }
  tr.insert(position, blocks);
  const body = position + blocks.reduce((size, block) => size + block.nodeSize, 0) - 1;
  tr.setSelection(TextSelection.create(tr.doc, body));
  commitCardStructure(editor, tr);
  return scene.attrs.playableElementId as string;
}

export function renameOutlineItem(editor: Editor, id: string, title: string) {
  const name = title.trim().replace(/\s+/g, " ");
  if (!name || name.length > 120) throw new Error("Enter a title of up to 120 characters.");
  if (editor.isDestroyed || !editor.isEditable || planCardScopeKey.getState(editor.state)?.active) throw new Error("The adventure is not editable.");
  const {doc, tr} = editor.state;
  doc.forEach((node, pos) => {
    if (node.type.name === "heading" && ["scene", "beat"].includes(node.attrs.playableElementKind)
      && node.attrs.playableElementId === id) tr.replaceWith(pos + 1, pos + node.nodeSize - 1, editor.schema.text(name));
  });
  if (!tr.docChanged) throw new Error("Choose a current beat or scene.");
  commitCardStructure(editor, tr);
}

/** Prepare a placed title without mutating the mounted editor until the Plan saves the whole draft. */
function planSceneInsertion(editor: Editor, beforeSceneId: string, title: string) {
  if (editor.isDestroyed || !editor.isEditable || planCardScopeKey.getState(editor.state)?.active) {
    throw new Error('Open the editable Plan Document to place the idea.');
  }
  const state = editor.state;
  const before = indexPlayableStructureV2(state.doc.toJSON());
  if (before.status !== 'ready' || !before.index.scenes.some(scene => scene.sceneId === beforeSceneId)) {
    throw new Error('Select a scene from the current Plan.');
  }
  let position: number | undefined;
  state.doc.forEach((node, offset) => {
    if (node.type.name === 'heading' && node.attrs.playableElementKind === 'scene'
      && node.attrs.playableElementId === beforeSceneId) position = offset;
  });
  if (position === undefined) throw new Error('The selected scene heading is no longer available.');
  const heading = newOpeningScene(editor, title);
  const transaction = state.tr.insert(position, heading);
  const next = transaction.doc;
  if (indexPlayableStructureV2(next.toJSON()).status !== 'ready') throw new Error('The idea could not be placed here.');
  verifyRoundtrip(editor, next);
  return { transaction, sceneId: heading.attrs.playableElementId as string };
}

export function prepareSceneIdeaPlacement(editor: Editor, beforeSceneId: string, title: string) {
  const { transaction, sceneId } = planSceneInsertion(editor, beforeSceneId, title);
  return { body: tiptapJsonToSemanticMarkdown(transaction.doc.toJSON()), sceneId };
}

export function insertSceneBeforeOutlineCard(editor: Editor, beforeSceneId: string, title: string) {
  const name = title.trim();
  if (!name || name.length > 120) throw new Error('Enter a scene title of up to 120 characters.');
  const { transaction, sceneId } = planSceneInsertion(editor, beforeSceneId, name);
  editor.view.dispatch(closeHistory(transaction));
  if (!editor.state.doc.eq(transaction.doc)) throw new Error('The scene could not be inserted.');
  return sceneId;
}

function hasPlayableContent(node: PMNode) {
  if (node.textContent.trim()) return true;
  let media = node.type.name === 'mediaImage';
  node.descendants(child => { if (child.type.name === 'mediaImage') media = true; });
  return media;
}

function planOutlineSections(doc: PMNode) {
  const json = doc.toJSON();
  const sections: { pos: number; title: string }[] = [];
  doc.forEach((node, pos, index) => {
    if (node.type.name === 'heading' && node.attrs.level === 2 && !isTableCaptionAt(json.content ?? [], index)) {
      sections.push({ pos, title: node.textContent });
    }
  });
  return sections;
}

function numberedOutlineSections(doc: PMNode) {
  const blocks: { node: PMNode; pos: number }[] = [];
  doc.forEach((node, pos) => blocks.push({ node, pos }));
  const first = blocks.findIndex(({ node }) => node.type.name === 'orderedList');
  if (first < 0 || (blocks.length - first) % 2 !== 0) return [];
  const sections: { pos: number; node: PMNode; label: PMNode; title: string }[] = [];
  for (let index = first; index < blocks.length; index += 2) {
    const { node, pos } = blocks[index];
    const item = node.firstChild;
    const label = item?.firstChild;
    const number = sections.length + 1;
    if (node.type.name !== 'orderedList' || node.attrs.start !== number
      || node.childCount !== 1 || item?.childCount !== 1 || label?.type.name !== 'paragraph'
      || !label.textContent.trim() || blocks[index + 1].node.type.name !== 'bulletList') return [];
    sections.push({ pos, node, label, title: `${number}. ${label.textContent}` });
  }
  return sections.length >= 2 ? sections : [];
}

export function previewPlanOutline(state: EditorState): string[] {
  const sections = planOutlineSections(state.doc);
  const numbered = sections.length ? [] : numberedOutlineSections(state.doc);
  if (numbered.length) return numbered.map(section => section.title);
  const contextCount = planContextEntries(state.doc.toJSON().content ?? []).length;
  const contextEnd = state.doc.content.content.slice(0, contextCount).reduce((size, node) => size + node.nodeSize, 0);
  const first = state.doc.nodeAt(contextEnd);
  const titleEnd = contextEnd + (first?.type.name === 'heading' && first.attrs.level === 1 ? first.nodeSize : 0);
  const titles = sections.map(section => section.title);
  if (!sections.length || sections[0].pos > titleEnd) titles.unshift('Opening');
  return titles;
}

/** Repeated section labels can identify interleaved routes without treating card order as a path. */
export function suggestOutlineRoutes(titles: readonly string[]): number[][] {
  const routes = titles.map((): number[] => []);
  const tracks = new Map<string, number[]>();
  for (let index = 1; index < titles.length - 1; index++) {
    const title = titles[index].replace(/^\d+[.)]\s+/, '');
    const label = title.match(/^(.+?)\s+[—–]\s+\S/)?.[1].trim().toLowerCase();
    if (!label) return routes;
    const track = tracks.get(label) ?? [];
    track.push(index);
    tracks.set(label, track);
  }
  if (tracks.size < 2 || [...tracks.values()].some(track => track.length < 2)) return routes;
  for (const track of tracks.values()) {
    routes[0].push(track[0]);
    for (let index = 0; index < track.length - 1; index++) {
      routes[track[index]].push(track[index + 1]);
    }
  }
  return routes;
}

export function prepareUnstructuredPlanForPlay(
  editor: Editor,
  expectedState: EditorState,
  routes?: readonly (readonly number[])[],
) {
  if (editor.isDestroyed || !editor.isEditable) throw new Error('This Plan is not editable.');
  if (!editor.state.doc.eq(expectedState.doc)) throw new Error('The Plan changed. Try preparing it again.');
  if (planCardScopeKey.getState(editor.state)?.active) throw new Error('Open Document view to prepare the whole Plan.');
  const original = editor.state.doc;
  const json = original.toJSON();
  const markdown = tiptapJsonToSemanticMarkdown(json);
  if (!markdown.trim()) throw new Error('Add some adventure notes before preparing this Plan.');
  if (markdown.includes('dmb-playable-element:')) throw new Error('This Plan contains playable markers or marker examples. Review those in Document view before preparing it for Play.');
  const contextCount = planContextEntries(json.content ?? []).length;
  const hasBody = original.content.content.slice(contextCount)
    .some(node => node.type.name !== 'heading' && hasPlayableContent(node));
  if (!hasBody) throw new Error('Add some adventure notes beneath the headings before preparing this Plan.');
  let titleEnd = original.content.content.slice(0, contextCount).reduce((size, node) => size + node.nodeSize, 0);
  const headings = planOutlineSections(original).map(section => section.pos);
  const numbered = headings.length ? [] : numberedOutlineSections(original);
  const firstBeatPosition = headings[0] ?? null;
  const bodyPositions: number[] = [];
  original.forEach((node, pos, index) => {
    if (index < contextCount) return;
    if (node.type.name !== 'heading') {
      if (hasPlayableContent(node)) bodyPositions.push(pos);
      return;
    }
    if (node.attrs.level === 1) {
      if (index !== contextCount) throw new Error('Keep one title at the top, or use the playable structure tools for this Plan.');
      titleEnd = pos + node.nodeSize;
    }
  });
  if (firstBeatPosition !== null) {
    const openingEnd = headings.find(pos => pos > firstBeatPosition!) ?? original.content.size;
    if (!bodyPositions.some(pos => pos >= titleEnd && pos < openingEnd)) {
      throw new Error('Add notes to the first section before preparing this Plan for Play.');
    }
  }
  let tr = editor.state.tr;
  for (const pos of headings) {
    const node = original.nodeAt(pos)!;
    tr = tr.setNodeMarkup(pos, undefined, { ...node.attrs, playableElementKind:'beat',
      playableElementId:generatePlayableElementId('beat'), playableElementVersion:'v2', playableBeatKind:'spine' });
  }
  for (const pos of [...headings].reverse()) {
    const heading = original.nodeAt(pos)!;
    tr = tr.insert(pos + heading.nodeSize, newOpeningScene(editor, `${heading.textContent} scene`));
  }
  for (const section of [...numbered].reverse()) {
    const number = section.node.attrs.start;
    const heading = editor.schema.nodes.heading.create({
      level: 2, playableElementKind: 'beat', playableElementId: generatePlayableElementId('beat'),
      playableElementVersion: 'v2', playableBeatKind: 'spine',
    }, section.label.content.addToStart(editor.schema.text(`${number}. `)));
    tr.replaceWith(section.pos, section.pos + section.node.nodeSize, [
      heading, newOpeningScene(editor, `${section.title} scene`),
    ]);
  }
  // Text before the first heading needs its own Beat. A numbered outline can keep a document preamble.
  if (!numbered.length && (firstBeatPosition === null || firstBeatPosition > titleEnd)) {
    const heading = editor.schema.nodes.heading.create({ level:2, playableElementKind:'beat',
      playableElementId:generatePlayableElementId('beat'), playableElementVersion:'v2', playableBeatKind:'spine' },
      editor.schema.text('Opening'));
    tr = tr.insert(titleEnd, [heading, newOpeningScene(editor, 'Opening scene')]);
  }
  commitOutline(editor, tr, routes, routes ? previewPlanOutline(expectedState) : []);
}

/** Only the editor assigns identities and connects the two mutually exclusive outcomes. */
export function createAdventureBranch(editor: Editor, text: string, starter?: JSONContent): boolean {
  if (editor.isDestroyed || !editor.isEditable) return false;
  const {doc} = editor.state;
  if (starter && !doc.eq(editor.schema.nodeFromJSON(starter))) return false;
  if (planCardScopeKey.getState(editor.state)?.active) {
    return !!starter && withPlanStructureEditing(editor, () => createAdventureBranch(editor, text, starter));
  }
  if (!starter && (doc.childCount !== 1 || doc.firstChild?.type.name !== "paragraph" || doc.firstChild.content.size)) return false;
  const {content} = admitMarkdownInsertion(text);
  if (content.length !== 6 || content.some((node, index) =>
    (index % 2 ? node.type !== "paragraph" : node.type !== "heading" || node.attrs?.level !== 2)
    || node.content?.length !== 1 || node.content[0].type !== "text" || node.content[0].marks?.length
    || !node.content[0].text?.trim())) return false;
  const titles = [0, 2, 4].map(index => content[index].content![0].text!.trim());
  if (new Set(titles.map(title => title.toLowerCase())).size !== 3
      || titles.slice(1).some(title => !/^if .+/i.test(title))) return false;
  const blocks = titles.flatMap((title, index) => [
    editor.schema.nodes.heading.create({level: 2, playableElementKind: 'beat',
      playableElementId: generatePlayableElementId('beat'), playableElementVersion: 'v2',
      playableBeatKind: index ? 'optional' : 'spine'}, editor.schema.text(title)),
    newOpeningScene(editor, title),
    editor.schema.nodeFromJSON(content[index * 2 + 1]),
  ]);
  commitOutline(editor, editor.state.tr.replaceWith(0, doc.content.size, blocks), [[1, 2], [], []], titles);
  return true;
}

function commitOutline(editor: Editor, tr: Transaction, routes: readonly (readonly number[])[] | undefined, titles: string[]) {
  if (routes) {
    const preview = indexPlayableStructureV2(tr.doc.toJSON());
    if (preview.status !== 'ready' || routes.length !== preview.index.scenes.length) {
      throw new Error('The proposed routes no longer match the outline.');
    }
    const scenes = preview.index.scenes;
    for (const [source, targets] of routes.entries()) {
      if (new Set(targets).size !== targets.length
        || targets.some(target => !Number.isInteger(target) || !scenes[target] || target === source)) {
        throw new Error('Choose distinct destination cards for each route.');
      }
    }
    for (let source = scenes.length - 1; source >= 0; source--) {
      const targets = routes[source];
      if (!targets.length) continue;
      const nextBeat = preview.index.beats[source + 1];
      let insertAt = tr.doc.content.size;
      if (nextBeat) {
        tr.doc.forEach((node, pos) => {
          if (node.attrs.playableElementId === nextBeat.beatId) insertAt = pos;
        });
      }
      tr.insert(insertAt, [
        choiceHeading(editor, generatePlayableElementId('choice'), 'Continue to', scenes[source].sceneId),
        ...targets.map(target => optionList(editor, titles[target], scenes[target].sceneId)),
      ]);
    }
  }
  const indexed = indexPlayableStructureV2(tr.doc.toJSON());
  if (indexed.status !== 'ready' || indexed.index.beats.length === 0 || indexed.index.scenes.length === 0) throw new Error('This Plan could not be safely prepared for Play.');
  verifyRoundtrip(editor, tr.doc);
  editor.view.dispatch(closeHistory(tr));
  if (!editor.state.doc.eq(tr.doc)) throw new Error('Open Document view to prepare the whole Plan.');
}

/** Explicitly give an existing single-Beat Plan a Scene without moving its notes. */
export function addOpeningSceneToSingleBeat(editor: Editor, expectedState: EditorState) {
  if (editor.isDestroyed || !editor.isEditable) throw new Error('This Plan is not editable.');
  if (!editor.state.doc.eq(expectedState.doc)) throw new Error('The Plan changed. Try again.');
  if (planCardScopeKey.getState(editor.state)?.active) throw new Error('Open Document view to prepare the whole Plan.');
  const original = editor.state.doc;
  const index = indexPlayableStructureV2(original.toJSON());
  if (index.status !== 'ready' || index.index.beats.length !== 1 || index.index.scenes.length || index.index.choices.length || index.index.options.length) {
    throw new Error('Use the playable structure tools to add Scenes to this Plan.');
  }
  let insertAt: number | null = null;
  let body = false;
  let laterRoot = false;
  original.forEach((node, pos) => {
    const identity = validatePlayableHeadingAttrs(node.attrs);
    if (identity.status === 'canonical' && identity.identity.kind === 'beat') insertAt = pos + node.nodeSize;
    else if (insertAt !== null && node.type.name === 'heading' && node.attrs.level <= 2) laterRoot = true;
    else if (insertAt !== null && node.type.name !== 'heading' && hasPlayableContent(node)) body = true;
  });
  if (insertAt === null || laterRoot || !body) throw new Error('Add notes beneath the opening Beat, or use the playable structure tools to add a Scene.');
  const tr = editor.state.tr.insert(insertAt, newOpeningScene(editor, 'Opening scene'));
  const after = indexPlayableStructureV2(tr.doc.toJSON());
  if (after.status !== 'ready' || after.index.scenes.length !== 1) throw new Error('This Plan could not be safely prepared for Play.');
  verifyRoundtrip(editor, tr.doc);
  editor.view.dispatch(closeHistory(tr));
  if (!editor.state.doc.eq(tr.doc)) throw new Error('Open Document view to prepare the whole Plan.');
}


type DecisionContext = {ownerId:string; kind:'beat'|'scene'|'choice'; beatId:string; sceneId:string|null; end:number; start:number};
/** Top-level H2/H3 boundaries own descendants, including paragraphs, tables and lists. */
function decisionContext(state:EditorState,info=outline(state)): DecisionContext|null {
  if(info.version!=='v2'||info.error||!(state.selection instanceof TextSelection))return null;
  let beatId:string|null=null, segment:DecisionContext|null=null;
  let sceneStarted=false;
  const segments:DecisionContext[]=[];
  const content=state.doc.toJSON().content??[];
  state.doc.forEach((node,pos,index)=>{
    if(node.type.name!=='heading'||node.attrs.level>3||isTableCaptionAt(content,index))return;
    if(segment){segment.end=pos;segments.push(segment);segment=null;}
    const identity=validatePlayableHeadingAttrs(node.attrs);
    if(node.attrs.level<=2){
      beatId=identity.status==='canonical'&&identity.identity.kind==='beat'?identity.identity.id:null;
      sceneStarted=false;
    }
    if(!beatId)return;
    if(identity.status!=='canonical'){
      if(!sceneStarted)segment={ownerId:beatId,kind:'beat',beatId,sceneId:null,start:pos,end:state.doc.content.size};
      return;
    }
    if(identity.identity.kind==='scene')sceneStarted=true;
    const typed=identity.identity;
    if(typed.kind==='beat'||typed.kind==='scene'||typed.kind==='choice'){
      segment={ownerId:typed.id,kind:typed.kind,beatId,sceneId:typed.kind==='scene'?typed.id:typed.kind==='choice'?typed.sceneId??null:null,
        start:pos,end:state.doc.content.size};
    }
  });
  if(segment)segments.push(segment);
  return segments.find(x=>state.selection.from>x.start&&state.selection.to<x.end)??null;
}

/** Eligibility can stop at an ordinary H3; insertion must preserve its owner's full Play body. */
function decisionInsertionEnd(state:EditorState,ownerId:string):number {
  const content=state.doc.toJSON().content??[];
  let found=false,end:number|null=null;
  state.doc.forEach((node,pos,index)=>{
    if(end!==null)return;
    if(!found){if(node.attrs.playableElementId===ownerId)found=true;return;}
    if(node.type.name!=='heading'||isTableCaptionAt(content,index))return;
    if(validatePlayableHeadingAttrs(node.attrs).status==='canonical'||node.attrs.level<=2)end=pos;
  });
  if(!found)throw new Error('The selected decision owner is no longer present.');
  return end??state.doc.content.size;
}

export function keepPlayedFork(editor: Editor, fork: PlaySessionFork): "added" | "already" {
  if (editor.isDestroyed || !editor.isEditable || planCardScopeKey.getState(editor.state)?.active) {
    throw new Error("Open the editable Plan Document to keep the session fork.");
  }
  if (!/^fork:[0-9a-f]{32}$/.test(fork.fork_id) || !fork.visited || !fork.rejoin_scene_id) {
    throw new Error("Play the fork and choose where it rejoins before keeping it.");
  }
  const before = indexPlayableStructureV2(editor.getJSON());
  if (before.status !== "ready") throw new Error("Fix the playable structure before keeping the fork.");
  const from = before.index.scenes.find(scene => scene.sceneId === fork.from_scene_id);
  const to = before.index.scenes.find(scene => scene.sceneId === fork.rejoin_scene_id);
  if (!from || !to) throw new Error("The starting or rejoin scene is missing from the current Plan.");
  const suffix = fork.fork_id.slice("fork:".length);
  const beatId = `beat:fork-${suffix}`, sceneId = `scene:fork-${suffix}`;
  const enterChoice = `choice:fork-enter-${suffix}`, exitChoice = `choice:fork-exit-${suffix}`;
  const enterOption = `option:fork-enter-${suffix}`, exitOption = `option:fork-exit-${suffix}`;
  const samePath = (index: PlayableStructureIndexV2) =>
    index.beats.some(entry => entry.beatId === beatId && entry.beatKind === "optional")
    && index.scenes.some(entry => entry.sceneId === sceneId && entry.beatId === beatId)
    && index.choices.some(entry => entry.choiceId === enterChoice && entry.sceneId === from.sceneId)
    && index.choices.some(entry => entry.choiceId === exitChoice && entry.sceneId === sceneId)
    && index.options.some(entry => entry.optionId === enterOption && entry.choiceId === enterChoice && entry.activates.includes(beatId))
    && index.options.some(entry => entry.optionId === exitOption && entry.choiceId === exitChoice && entry.activates.includes(to.sceneId));
  if (samePath(before.index)) return "already";
  const ids = [beatId, sceneId, enterChoice, exitChoice, enterOption, exitOption];
  if (before.index.elements.some(entry => ids.includes(entry.id))) {
    throw new Error("Part of this fork is already in the Plan. Review the existing cards before changing them.");
  }

  const { schema, state } = editor;
  const heading = (kind: "beat" | "scene" | "choice", id: string, title: string, attrs = {}) =>
    schema.nodes.heading.create({level:kind === "beat" ? 2 : 3,playableElementKind:kind,
      playableElementId:id,playableElementVersion:"v2",...attrs},schema.text(title));
  const option = (id: string, label: string, target: string) => schema.nodes.bulletList.create(null,
    schema.nodes.listItem.create({playableElementKind:"option",playableElementId:id,
      playableElementVersion:"v2",playableActivates:[target]},
      schema.nodes.paragraph.create(null,schema.text(label))));
  const title = fork.title.trim().replace(/\s+/g, " ");
  if (!title) throw new Error("Give the fork a title before keeping it.");
  const cue = fork.cue.split(/\r?\n/).map(line=>line.trim()).filter(Boolean)
    .map(line=>schema.nodes.paragraph.create(null,schema.text(line)));
  const tr = state.tr.insert(decisionInsertionEnd(state, from.sceneId), [
    heading("choice",enterChoice,"Take a detour",{playableSceneId:from.sceneId}),
    option(enterOption,title,beatId),
  ]);
  tr.insert(tr.doc.content.size, [
    heading("beat",beatId,title,{playableBeatKind:"optional"}),
    heading("scene",sceneId,title),
    ...cue,
    heading("choice",exitChoice,"Return to the adventure",{playableSceneId:sceneId}),
    option(exitOption,"Rejoin the prepared scene",to.sceneId),
  ]);
  const after = indexPlayableStructureV2(tr.doc.toJSON());
  if (after.status !== "ready" || !samePath(after.index)) {
    throw new Error("The fork could not be connected to the prepared route.");
  }
  const next = ownership(after.index);
  for (const [id, relation] of ownership(before.index)) {
    if (next.get(id) !== relation) throw new Error("Keeping this fork would change an existing playable link.");
  }
  verifyRoundtrip(editor,tr.doc);
  editor.view.dispatch(closeHistory(tr));
  if (!editor.state.doc.eq(tr.doc)) throw new Error("The editor refused the fork change. Open Document.");
  return "added";
}

function optionList(editor: Editor, label: string, targetId?: string, id = generatePlayableElementId('option')) {
  const {schema} = editor;
  return schema.nodes.bulletList.create(null, schema.nodes.listItem.create({
    playableElementKind: 'option', playableElementId: id, playableElementVersion: 'v2',
    ...(targetId ? {playableActivates: [targetId]} : {}),
  }, schema.nodes.paragraph.create(null, schema.text(label))));
}

function choiceHeading(editor: Editor, id: string, label: string, sceneId: string | null) {
  return editor.schema.nodes.heading.create({level: 3, playableElementKind: 'choice',
    playableElementId: id, playableElementVersion: 'v2', playableSceneId: sceneId}, editor.schema.text(label));
}

/** Add a single connected option without replacing any existing scene content. */
export function addCardSceneButton(editor: Editor, sceneId: string, label: string, destination: string) {
  const scope = planCardScopeKey.getState(editor.state);
  if (editor.isDestroyed || !editor.isEditable || !scope?.active || scope.sceneId !== sceneId) {
    throw new Error("Open the intended editable card first.");
  }
  const before = indexPlayableStructureV2(editor.getJSON());
  const name = label.trim();
  if (!name || name.length > 120 || before.status !== "ready"
    || !before.index.scenes.some(scene => scene.sceneId === destination && destination !== sceneId)) {
    throw new Error("Give the button a label and choose another scene in this Plan.");
  }
  const range = planCardRange(editor.state.doc, sceneId);
  if (!range) throw new Error("The source scene could not be found.");
  const candidates = new Set(before.index.choices.filter(choice => choice.sceneId === sceneId).map(choice => choice.choiceId));
  let continueChoice: string | undefined;
  editor.state.doc.forEach((node, pos) => {
    if (pos >= range.from && pos < range.to && candidates.has(node.attrs.playableElementId)
      && node.textContent.trim().toLowerCase() === "continue to") continueChoice = node.attrs.playableElementId;
  });
  const id = generatePlayableElementId("option");
  const blocks = continueChoice ? [] : [choiceHeading(editor, generatePlayableElementId("choice"), "Continue to", sceneId)];
  const transaction = editor.state.tr.insert(decisionInsertionEnd(editor.state, continueChoice ?? sceneId), [
    ...blocks, optionList(editor, name, destination, id),
  ]).setMeta(cardSceneButtonEdit, true);
  const after = indexPlayableStructureV2(transaction.doc.toJSON());
  const option = after.status === "ready" && after.index.options.find(option => option.optionId === id);
  if (after.status !== "ready" || !option || !after.index.choices.some(choice => choice.choiceId === option.choiceId && choice.sceneId === sceneId)) {
    throw new Error("The button could not be connected to this scene.");
  }
  verifyRoundtrip(editor, transaction.doc);
  editor.view.dispatch(closeHistory(transaction));
  if (!editor.state.doc.eq(transaction.doc)) throw new Error("The editor refused the new scene button.");
}

export function renameCardSceneButton(editor: Editor, sceneId: string, optionId: string, label: string) {
  const scope = planCardScopeKey.getState(editor.state);
  const range = planCardRange(editor.state.doc, sceneId);
  const name = label.trim();
  if (editor.isDestroyed || !editor.isEditable || !scope?.active || scope.sceneId !== sceneId
    || !range || !name || name.length > 120) throw new Error("Open the intended card and enter a button label.");
  let target: { from: number; length: number } | null = null;
  editor.state.doc.nodesBetween(range.from, range.to, (node, pos) => {
    if (node.type.name !== "listItem" || node.attrs.playableElementId !== optionId) return;
    const paragraph = node.firstChild;
    const text = paragraph?.firstChild;
    if (paragraph?.type.name === "paragraph" && paragraph.childCount === 1 && text?.isText && !text.marks.length) {
      target = { from: pos + 2, length: text.nodeSize };
    }
    return false;
  });
  const selection = target as { from: number; length: number } | null;
  if (!selection) throw new Error("This button label can be edited in the card text.");
  const transaction = editor.state.tr.insertText(name, selection.from, selection.from + selection.length);
  verifyRoundtrip(editor, transaction.doc);
  editor.view.dispatch(closeHistory(transaction));
  if (!editor.state.doc.eq(transaction.doc)) throw new Error("The editor refused the button label.");
}

export type SceneChoiceOutcome = { label: string } & (
  { sceneId: string; sceneTitle?: never; rejoinSceneId?: never }
  | { sceneId?: never; sceneTitle: string; rejoinSceneId?: string }
);

/** Save a named decision and both destinations as one undoable structural edit. */
export function addConnectedSceneChoice(editor: Editor, expectedState: EditorState, sceneId: string, title: string,
  outcomes: readonly SceneChoiceOutcome[]) {
  if (editor.isDestroyed || !editor.isEditable || planCardScopeKey.getState(editor.state)?.active) {
    throw new Error('Open the editable Plan Document to add a choice.');
  }
  if (!editor.state.doc.eq(expectedState.doc)) throw new Error('The Plan changed. Open the choice form again.');
  const before = indexPlayableStructureV2(editor.getJSON());
  if (before.status !== 'ready' || !before.index.scenes.some(scene => scene.sceneId === sceneId)) {
    throw new Error('Select a scene in a valid Beat-first Plan.');
  }
  const name = title.trim();
  const labels = outcomes.map(outcome => outcome.label.trim());
  if (!name || outcomes.length !== 2 || labels.some(label => !label) || labels[0].toLowerCase() === labels[1].toLowerCase()) {
    throw new Error('Name the choice and give its two outcomes different labels.');
  }
  const sceneIds = new Set(before.index.scenes.map(scene => scene.sceneId));
  const newScenes: PMNode[] = [];
  const destinations = outcomes.map(outcome => {
    if (outcome.sceneId !== undefined) {
      if (!sceneIds.has(outcome.sceneId)) throw new Error('Choose an existing scene for this outcome.');
      return outcome.sceneId;
    }
    const label = outcome.sceneTitle.trim();
    if (!label) throw new Error('Give each new scene a title.');
    if (outcome.rejoinSceneId && !sceneIds.has(outcome.rejoinSceneId)) throw new Error('Choose an existing scene to rejoin.');
    const beatId = generatePlayableElementId('beat');
    const scene = newOpeningScene(editor, label);
    newScenes.push(editor.schema.nodes.heading.create({level:2, playableElementKind:'beat',
      playableElementId:beatId, playableElementVersion:'v2', playableBeatKind:'optional'}, editor.schema.text(label)), scene);
    if (outcome.rejoinSceneId) {
      newScenes.push(choiceHeading(editor, generatePlayableElementId('choice'), 'Continue the route', scene.attrs.playableElementId),
        optionList(editor, 'Rejoin the prepared scene', outcome.rejoinSceneId));
    }
    return beatId;
  });
  const id = generatePlayableElementId('choice');
  const tr = editor.state.tr.insert(decisionInsertionEnd(editor.state, sceneId), [
    choiceHeading(editor, id, name, sceneId),
    ...destinations.map((targetId, index) => optionList(editor, labels[index], targetId)),
  ]);
  if (newScenes.length) tr.insert(tr.doc.content.size, newScenes);
  const after = indexPlayableStructureV2(tr.doc.toJSON());
  if (after.status !== 'ready' || !after.index.choices.some(choice => choice.choiceId === id && choice.sceneId === sceneId)) {
    throw new Error('The choice could not be attached to this scene.');
  }
  const next = ownership(after.index);
  for (const [existing, relation] of ownership(before.index)) {
    if (next.get(existing) !== relation) throw new Error('This would change an existing playable relationship.');
  }
  verifyRoundtrip(editor, tr.doc);
  editor.view.dispatch(closeHistory(tr));
  if (!editor.state.doc.eq(tr.doc)) throw new Error('The editor refused the choice. Open Document.');
}

function insertDecisionStructure(editor:Editor,kind:'choice'|'option',expectedState:EditorState){
  if(editor.isDestroyed||!editor.isEditable)throw new Error('This Plan is not editable.');
  if(!editor.state.doc.eq(expectedState.doc)||!editor.state.selection.eq(expectedState.selection))
    throw new Error('The Plan or cursor changed. Choose the structure action again.');
  if(planCardScopeKey.getState(editor.state)?.active)throw new Error('Open Document to change playable structure.');
  if(outline(editor.state).version!=='v2')throw new Error('Use a current Beat-first Plan to author Choices and Options.');
  const context=decisionContext(editor.state);
  if(!context||(kind==='option'&&context.kind!=='choice'))throw new Error('Place the cursor inside the intended Beat, Scene or Choice first.');
  const before=indexPlayableStructureV2(editor.getJSON());
  if(before.status!=='ready')throw new Error('Fix the playable structure first.');
  if(context.sceneId&&!before.index.scenes.some(x=>x.sceneId===context.sceneId&&x.beatId===context.beatId))
    throw new Error('The Scene does not belong to this Beat.');
  const insertionEnd=decisionInsertionEnd(editor.state,context.ownerId);
  const id=generatePlayableElementId(kind);
  let tr=editor.state.tr;
  if(kind==='choice'){
    const heading=choiceHeading(editor,id,'New Choice',context.sceneId);
    const options=['First option','Second option'].map(label=>optionList(editor,label));
    tr=tr.insert(insertionEnd,[heading,...options]);
  }else{
    tr=tr.insert(insertionEnd,optionList(editor,'New option',undefined,id));
  }
  const after=indexPlayableStructureV2(tr.doc.toJSON());
  if(after.status!=='ready')throw new Error('The new decision would invalidate this Plan.');
  const next=ownership(after.index);
  for(const [existing,relation] of ownership(before.index))if(next.get(existing)!==relation)
    throw new Error('This would change an existing playable relationship.');
  verifyRoundtrip(editor,tr.doc);
  let from=-1,to=-1;
  tr.doc.descendants((node,pos)=>{if(node.attrs.playableElementId===id){from=pos+(kind==='option'?2:1);to=from+node.textContent.length;return false;}});
  if(from<0)throw new Error('The new decision has no editable label.');
  tr.setSelection(TextSelection.create(tr.doc,from,to));
  editor.view.dispatch(closeHistory(tr).scrollIntoView());
  if(!editor.state.doc.eq(tr.doc))throw new Error('The current editor scope refused this structure change. Open Document.');
  editor.view.focus();
  return id;
}

/** Update the authored destinations without replacing the choice or its option text. */
export function setPlanOptionDestinations(editor: Editor, optionId: string, targetIds: readonly string[]) {
  if (editor.isDestroyed || !editor.isEditable || planCardScopeKey.getState(editor.state)?.active) {
    throw new Error("Open the editable Plan Document to change an option’s destinations.");
  }
  const before = indexPlayableStructureV2(editor.getJSON());
  if (before.status !== "ready") throw new Error("Fix the playable structure first.");
  const option = before.index.options.find(entry => entry.optionId === optionId);
  if (!option) throw new Error("This option is no longer in the Plan.");

  const destinations = [...new Set(targetIds)];
  if (destinations.some(id => option.suppresses.includes(id))) {
    throw new Error("An option cannot activate and suppress the same destination.");
  }
  if (destinations.length === option.activates.length &&
      destinations.every((id, index) => option.activates[index] === id)) return;

  const { tr } = editor.state;
  editor.state.doc.descendants((node, pos) => {
    if (node.type.name !== "listItem" || node.attrs.playableElementId !== optionId) return;
    tr.setNodeMarkup(pos, undefined, { ...node.attrs, playableActivates: destinations.length ? destinations : null });
    return false;
  });
  if (!tr.docChanged) throw new Error("The option could not be found in the editor.");

  const after = indexPlayableStructureV2(tr.doc.toJSON());
  if (after.status !== "ready") throw new Error("Choose destinations that exist in this Plan.");
  verifyRoundtrip(editor, tr.doc);
  editor.view.dispatch(closeHistory(tr));
  if (!editor.state.doc.eq(tr.doc)) throw new Error("The editor refused this destination change.");
}


/** Replace one authored activation with a detour and an explicit onward choice. */
export function insertSceneOnPlanPath(editor: Editor, optionId: string, targetId: string, title: string) {
  if (editor.isDestroyed || !editor.isEditable || planCardScopeKey.getState(editor.state)?.active) {
    throw new Error("Open the editable Plan Document to insert a scene.");
  }
  const label = title.trim().replace(/\s+/g, " ");
  if (!label) throw new Error("Give the new scene a title.");
  const before = indexPlayableStructureV2(editor.getJSON());
  if (before.status !== "ready") throw new Error("Fix the playable structure first.");
  const option = before.index.options.find(entry => entry.optionId === optionId);
  if (!option?.activates.includes(targetId)) throw new Error("This path changed. Choose it again.");

  const beatId = generatePlayableElementId("beat");
  const sceneId = generatePlayableElementId("scene");
  const choiceId = generatePlayableElementId("choice");
  const onwardId = generatePlayableElementId("option");
  const destinations = option.activates.map(id => id === targetId ? beatId : id);
  const { schema, state } = editor;
  const tr = state.tr;
  state.doc.descendants((node, pos) => {
    if (node.type.name !== "listItem" || node.attrs.playableElementId !== optionId) return;
    tr.setNodeMarkup(pos, undefined, { ...node.attrs, playableActivates: destinations });
    return false;
  });
  if (!tr.docChanged) throw new Error("This path could not be found in the editor.");

  const heading = (level: number, kind: string, id: string, text: string, attrs = {}) =>
    schema.nodes.heading.create({ level, playableElementKind: kind, playableElementId: id,
      playableElementVersion: "v2", ...attrs }, schema.text(text));
  tr.insert(tr.doc.content.size, [
    heading(2, "beat", beatId, label, { playableBeatKind: "optional" }),
    heading(3, "scene", sceneId, label),
    heading(3, "choice", choiceId, "Continue the route", { playableSceneId: sceneId }),
    schema.nodes.bulletList.create(null, schema.nodes.listItem.create({
      playableElementKind: "option", playableElementId: onwardId, playableElementVersion: "v2",
      playableActivates: [targetId],
    }, schema.nodes.paragraph.create(null, schema.text("Continue to the prepared scene")))),
  ]);
  const after = indexPlayableStructureV2(tr.doc.toJSON());
  if (after.status !== "ready"
    || !after.index.scenes.some(entry => entry.sceneId === sceneId && entry.beatId === beatId)
    || !after.index.choices.some(entry => entry.choiceId === choiceId && entry.sceneId === sceneId)
    || !after.index.options.some(entry => entry.optionId === onwardId && entry.choiceId === choiceId && entry.activates[0] === targetId)) {
    throw new Error("The new scene could not be connected to the existing route.");
  }
  const next = ownership(after.index);
  for (const [id, relation] of ownership(before.index)) {
    const expected = id === optionId
      ? JSON.stringify(["option", option.choiceId, destinations, option.suppresses]) : relation;
    if (next.get(id) !== expected) throw new Error("Inserting this scene would change another route.");
  }
  verifyRoundtrip(editor, tr.doc);
  editor.view.dispatch(closeHistory(tr));
  if (!editor.state.doc.eq(tr.doc)) throw new Error("The editor refused this path change.");
  return sceneId;
}


function sceneCuePlacement(state: EditorState) {
  const { $from, $to } = state.selection;
  if ($from.depth < 1 || $to.depth < 1 || $from.before(1) !== $to.before(1) || $to.node(1).type.name !== "paragraph") return null;
  const placement = $to.after(1);
  let owner: string | null = null;
  state.doc.forEach((node, pos) => {
    if (pos >= placement || node.type.name !== "heading") return;
    const result = validatePlayableHeadingAttrs(node.attrs);
    if (result.status === "canonical") {
      owner = result.identity.kind === "scene" ? result.identity.id : null;
    } else if (node.attrs.level <= 2) {
      owner = null;
    }
  });
  return owner ? { sceneId: owner, placement } : null;
}

export function canInsertAfterSceneCue(editor: Editor | null) {
  return Boolean(editor?.isEditable && sceneCuePlacement(editor.state));
}

export function insertPreparedRollTable(editor: Editor, expected: EditorState, draft: {
  title: string; sides: number; rows: readonly { through: number; outcome: string }[];
}) {
  let next = 1;
  const rows = draft.rows.map(({ through, outcome }, index) => {
    const min = next;
    next = through + 1;
    return { row_id: `row:${index + 1}`, min, max: through, outcome: outcome.trim() };
  });
  const definition = JSON.stringify({
    schema_version: "dmb_roll_table_v1",
    table_id: `table:${crypto.randomUUID()}`,
    title: draft.title.trim(), die_sides: draft.sides, rows,
  });
  try { parseTableJson(definition); }
  catch { throw new Error("Give the table a name and cover every roll in order with a nonempty outcome."); }
  const source = ['```' + TABLE_LANGUAGE, definition, '```'].join("\n");
  insertAfterSceneCue(editor, expected, editor.schema.nodes.preparedTable.create({ source }));
}

export function insertSavedSceneStatblock(editor: Editor, expected: EditorState, worldId: string,
  label: string, target: SavedStatblockTarget) {
  const href = savedStatblockHref(target);
  const title = label.trim().replace(/\s+/g, " ");
  if (!title || target.worldId !== worldId || !admittedSavedStatblockTarget(href)) {
    throw new Error("Choose a saved statblock from this World.");
  }
  const { schema } = editor;
  const link = schema.marks.link.create({ href });
  const paragraph = schema.nodes.paragraph.create(null, schema.text(title, [link]));
  insertAfterSceneCue(editor, expected, paragraph);
}

export function insertSceneWorldReference(editor: Editor, expected: EditorState, worldId: string,
  pin: InspectionPin, nodeId: string, label: string) {
  const title = label.trim().replace(/\s+/g, " ");
  if (!title || !isValidGraphNodeId(nodeId) || pin.managed_world_id !== worldId
    || pin.scope_mode !== "world" || pin.campaign_id !== null) {
    throw new Error("Choose a reviewed object from this World.");
  }
  const { schema } = editor;
  const reference = schema.nodes.runbookReference.create({
    kind: "ref", refType: "graph-node", refId: nodeId, label: title,
  });
  insertAfterSceneCue(editor, expected, schema.nodes.paragraph.create(null, reference));
}

/** Change only the Plan-wide references, leaving the selected card untouched. */
export function updatePlanContextReference(editor: Editor, reference: WorldContextReference, mode: "add" | "remove") {
  if (editor.isDestroyed || !editor.isEditable || !isValidGraphNodeId(reference.nodeId) || !reference.label.trim()) {
    throw new Error("Open the editable Plan and choose a World reference.");
  }
  const { state, schema } = editor;
  const entries = planContextEntries(state.doc.toJSON().content ?? []);
  const transaction = state.tr;
  let offset = 0;
  let exists = false;
  entries.forEach((entry, index) => {
    const current = explicitWorldContextEntry(entry);
    const size = state.doc.child(index).nodeSize;
    if (current?.nodeId === reference.nodeId && current.role === reference.role) {
      exists = true;
      if (mode === "remove") transaction.delete(transaction.mapping.map(offset), transaction.mapping.map(offset + size));
    }
    offset += size;
  });
  if (mode === "add" && !exists) {
    const link = schema.nodes.runbookReference.create({
      kind: "ref", refType: "graph-node", refId: reference.nodeId, label: reference.label.trim(),
    });
    transaction.insert(offset, schema.nodes.paragraph.create(null, [schema.text(`${reference.role}: `), link]));
  }
  if (!transaction.docChanged) return;
  verifyRoundtrip(editor, transaction.doc);
  editor.view.dispatch(closeHistory(transaction.setMeta(planContextEdit, true)));
  if (!editor.state.doc.eq(transaction.doc)) throw new Error("Could not update the Plan context.");
}

/** Add a graph reference to the scene's own saved body with an explicit panel role. */
export function addSceneContextReference(editor: Editor, sceneId: string, worldId: string,
  pin: InspectionPin, nodeId: string, label: string, role: WorldContextRole) {
  if (editor.isDestroyed || !editor.isEditable || pin.managed_world_id !== worldId
    || pin.scope_mode !== "world" || pin.campaign_id !== null || !isValidGraphNodeId(nodeId) || !label.trim()) {
    throw new Error("Choose an object from this World.");
  }
  const state = editor.state;
  const scope = planCardScopeKey.getState(state);
  const range = planCardRange(state.doc, sceneId);
  if (!range || !scope?.active || scope.sceneId !== sceneId) throw new Error("Reopen the intended scene.");
  const content = state.doc.slice(range.from, range.to).content.toJSON();
  if (worldContextReferences(content ?? []).some(reference => reference.explicit && reference.nodeId === nodeId && reference.role === role)) return;
  const { schema } = editor;
  const reference = schema.nodes.runbookReference.create({
    kind: "ref", refType: "graph-node", refId: nodeId, label: label.trim(),
  });
  const entry = schema.nodes.paragraph.create(null, [schema.text(`${role}: `), reference]);
  const transaction = state.tr.insert(range.from, entry);
  verifyRoundtrip(editor, transaction.doc);
  editor.view.dispatch(closeHistory(transaction));
  if (!editor.state.doc.eq(transaction.doc)) throw new Error("Could not save the reference in this scene.");
}

export function removeSceneContextReference(editor: Editor, sceneId: string, reference: WorldContextReference) {
  if (editor.isDestroyed || !editor.isEditable) throw new Error("Reopen the editable Plan.");
  const state = editor.state;
  const scope = planCardScopeKey.getState(state);
  const range = planCardRange(state.doc, sceneId);
  if (!range || !scope?.active || scope.sceneId !== sceneId) throw new Error("Reopen the intended scene.");
  const transaction = state.tr;
  state.doc.forEach((node, pos) => {
    if (pos < range.from || pos >= range.to) return;
    const entry = explicitWorldContextEntry(node.toJSON());
    if (entry?.role !== reference.role || entry.nodeId !== reference.nodeId) return;
    transaction.delete(transaction.mapping.map(pos), transaction.mapping.map(pos + node.nodeSize));
  });
  if (!transaction.docChanged) throw new Error("The reference changed. Reopen the scene.");
  verifyRoundtrip(editor, transaction.doc);
  editor.view.dispatch(closeHistory(transaction));
  if (!editor.state.doc.eq(transaction.doc)) throw new Error("Could not remove this reference.");
}

/** Place a verified citation at the start of the intended scene body, independent of cursor position. */
export function attachSavedSceneCitation(editor: Editor, sceneId: string, refId: string, label: string) {
  if (!parseSavedTextCitationId(refId) && !parseAssertionPdfCitationId(refId)) {
    throw new Error("Open the exact source passage before adding it to a scene.");
  }
  const state = editor.state;
  const range = planCardRange(state.doc, sceneId);
  if (editor.isDestroyed || !editor.isEditable || !range) throw new Error("Reopen the intended scene before adding the passage.");
  let exists = false;
  state.doc.nodesBetween(range.from, range.to, node => {
    if (node.type.name === "runbookReference" && node.attrs.refType === "citation" && node.attrs.refId === refId) exists = true;
  });
  if (exists) return false;
  const reference = editor.schema.nodes.runbookReference.create({kind: "ref", refType: "citation", refId, label});
  const tr = state.tr.insert(range.from, editor.schema.nodes.paragraph.create(null, reference));
  verifyRoundtrip(editor, tr.doc);
  editor.view.dispatch(closeHistory(tr));
  if (!editor.state.doc.eq(tr.doc)) throw new Error("The editor refused the citation. Reopen the intended scene and try again.");
  return true;
}

function insertAfterSceneCue(editor: Editor, expected: EditorState, node: PMNode) {
  const state = editor.state;
  if (editor.isDestroyed || !editor.isEditable || !state.doc.eq(expected.doc) || !state.selection.eq(expected.selection)) {
    throw new Error("The Plan or cursor changed. Choose the scene insert action again.");
  }
  const location = sceneCuePlacement(state);
  if (!location) throw new Error("Place the cursor in a paragraph on the intended scene.");
  const tr = state.tr.insert(location.placement, node);
  verifyRoundtrip(editor, tr.doc);
  editor.view.dispatch(closeHistory(tr).scrollIntoView());
  if (!editor.state.doc.eq(tr.doc)) throw new Error("The editor refused the insert at this position.");
}
