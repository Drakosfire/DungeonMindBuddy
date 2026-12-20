import { editorExcerpt } from "../agentInteraction/workingTarget";
import { indexPlayableStructureV2 } from "../tiptap/playable/playableStructureIndex";
import { sceneStatblockWidget } from "./sceneStatblockWidget";
import { explicitWorldContextEntry } from "../worldContext/worldContextReferences";
import { preserveLeadingYamlFrontmatter, splitLeadingYamlFrontmatter } from "../tiptap/markdown/stripLeadingYamlFrontmatter";
import { parseMarkdownAst } from "../tiptap/markdown/parseMarkdownAst";
import { parsePlayableHtmlComment } from "../tiptap/playable/playableElementIdentity";
import { tiptapJsonToSemanticMarkdown } from "../tiptap/markdown/calloutMarkdown";
import { markdownToTiptapDoc, type MarkdownImportResult } from "../tiptap/markdown/markdownToTiptap";
import { Extension, type Editor, type JSONContent } from "@tiptap/core";
import type { Node as PMNode } from "@tiptap/pm/model";
import { Plugin, PluginKey, TextSelection } from "@tiptap/pm/state";
import { Decoration, DecorationSet } from "@tiptap/pm/view";
import { closeHistory, isHistoryTransaction } from "@tiptap/pm/history";

export type CardScope = { active: boolean; sceneId: string | null };
export const planCardScopeKey = new PluginKey<CardScope>("planCardScope");
const unscoped: CardScope = { active: false, sceneId: null };
const structuralHistory = new WeakMap<Editor, { before: PMNode; after: PMNode }[]>();

// ProseMirror nodes are immutable. Only ignore the exact untouched placeholder,
// never arbitrary empty paragraphs authored elsewhere.
const paperTypingLines = new WeakSet<PMNode>();

const normalizedHistory = new WeakMap<PMNode, PMNode>();
const normalizedMarkdown = new WeakMap<PMNode, PMNode>();

// Markdown omits a card's empty typing line. Keep all text, marks and other blocks exact.
export function withoutEmptySceneLines(doc: PMNode, includeOpeningLines = true) {
  const cache = includeOpeningLines ? normalizedMarkdown : normalizedHistory;
  const cached = cache.get(doc);
  if (cached) return cached;
  const blocks = doc.content.content;
  const normalized = doc.type.create(doc.attrs, blocks.filter((node, i) =>
    !(node.eq(doc.type.schema.nodes.paragraph.create())
      && (paperTypingLines.has(node) || (includeOpeningLines && blocks[i - 1]?.attrs.playableElementKind === "scene")))));
  cache.set(doc, normalized);
  return normalized;
}

function isRecordedStructureChange(editor: Editor, from: PMNode, to: PMNode, fromMarkdown = false): boolean {
  // Caret-only clicks are outside undo history. Ignore their untouched lines
  // on either side, but only imported Markdown can also lack opening lines.
  const matches = (doc: PMNode, actual: PMNode) => doc.eq(actual)
    || withoutEmptySceneLines(doc, fromMarkdown && actual === from).eq(withoutEmptySceneLines(actual, false));
  return structuralHistory.get(editor)?.some(({ before, after }) =>
    (matches(after, to) && matches(before, from)) || (matches(before, to) && matches(after, from))) ?? false;
}

/** Resolve on every transaction. Ordinary headings and Choices stay in the scene. */
export function planCardRange(doc: PMNode, sceneId: string | null) {
  if (!sceneId) return null;
  const matches: Array<{ heading: number; from: number; to: number }> = [];
  let current: (typeof matches)[number] | null = null;
  doc.forEach((node, pos) => {
    if (node.type.name !== "heading") return;
    const kind = node.attrs.playableElementKind;
    if (kind !== "scene" && kind !== "beat") return;
    if (current) { current.to = pos; current = null; }
    if (kind === "scene" && node.attrs.playableElementId === sceneId) {
      current = { heading: pos, from: pos + node.nodeSize, to: doc.content.size };
      matches.push(current);
    }
  });
  return matches.length === 1 ? matches[0]! : null;
}
/** Only the visible scene can answer a private discussion request. */
export function readFocusedCardDraft(editor: Editor, sceneId: string) {
  if (editor.isDestroyed || !editor.isEditable || editor.view.composing) return null;
  const scope = planCardScopeKey.getState(editor.state);
  if (!scope?.active || scope.sceneId !== sceneId) return null;
  const {doc} = editor.state;
  const range = planCardRange(doc, sceneId);
  if (!range) return null;
  return editorExcerpt(editor, doc.nodeAt(range.heading)!.textContent, range);
}

/** Blank paper belongs to the visible card, even when more cards follow in the document. */
export function focusCardTail(editor: Editor, sceneId: string, target: EventTarget, clientY: number) {
  if (editor.isDestroyed || !editor.isEditable || editor.view.composing) return false;
  const { state, view } = editor;
  const scope = planCardScopeKey.getState(state);
  if (!scope?.active || scope.sceneId !== sceneId || !(target instanceof Element)
    || !target.contains(view.dom)) return false;

  // Only the editor and its surrounding paper can hit this path. Leave clicks
  // inside text, callouts, media and controls to their normal handlers.
  for (let child = view.dom.lastElementChild; child; child = child.previousElementSibling) {
    if (child.classList.contains("plan-card-outside")) continue;
    const rect = child.getBoundingClientRect();
    if (!rect.height) continue;
    if (clientY < rect.bottom) return false;
    break;
  }

  const range = planCardRange(state.doc, sceneId);
  if (!range) return false;
  const { tr, schema } = state;
  const last = state.doc.resolve(range.to).nodeBefore;
  const reuse = last?.eq(schema.nodes.paragraph.create());
  if (!reuse) {
    // Positioning the caret alone must not autosave a reformatted document.
    const line = schema.nodes.paragraph.create();
    paperTypingLines.add(line);
    tr.insert(range.to, line).setMeta("preventUpdate", true).setMeta("addToHistory", false);
  }
  tr.setSelection(TextSelection.create(tr.doc, reuse ? range.to - 1 : range.to + 1));
  view.dispatch(tr);
  view.focus();
  return true;
}

function anchors(doc: PMNode, from: number, to: number) {
  const result: unknown[] = [];
  doc.nodesBetween(from, to, node => {
    if (node.attrs.playableElementKind || node.attrs.playableElementId) result.push([node.type.name, node.attrs]);
  });
  return JSON.stringify(result);
}
export function planCardChangeAllowed(before: PMNode, after: PMNode, sceneId: string | null, rename = false) {
  const old = planCardRange(before, sceneId), next = planCardRange(after, sceneId);
  return Boolean(old && next
    && before.slice(0, rename ? old.heading : old.from).eq(after.slice(0, rename ? next.heading : next.from))
    && (!rename || (before.slice(old.from, old.to).eq(after.slice(next.from, next.to))
      && Boolean(after.nodeAt(next.heading)?.textContent.trim())))
    && before.slice(old.to).eq(after.slice(next.to))
    // The slices above already protect every node outside the edited body or title.
    && anchors(before, rename ? old.heading : old.from, rename ? old.from : old.to)
      === anchors(after, rename ? next.heading : next.from, rename ? next.from : next.to));
}
const cardTitleEdit = new PluginKey("planCardTitleEdit");

export const cardSceneButtonEdit = new PluginKey("cardSceneButtonEdit");

export const planContextEdit = new PluginKey("planContextEdit");

function planContextPrefix(doc: PMNode) {
  const rows: JSONContent[] = [];
  let end = 0;
  for (const node of doc.content.content) {
    if (node.type.name !== "paragraph" || node.childCount !== 2) break;
    const row = node.toJSON();
    if (!explicitWorldContextEntry(row)) break;
    rows.push(row);
    end += node.nodeSize;
  }
  return { rows, end };
}

function planContextChangeAllowed(before: PMNode, after: PMNode) {
  return before.slice(planContextPrefix(before).end).eq(after.slice(planContextPrefix(after).end));
}

function cardSceneButtonInsertion(before: PMNode, after: PMNode, sceneId: string | null) {
  const range = planCardRange(before, sceneId);
  if (!range) return false;
  const added = after.childCount - before.childCount;
  if (added < 1 || added > 2) return false;
  let start = 0;
  while (start < before.childCount && before.child(start).eq(after.child(start))) start++;
  const position = after.content.content.slice(0, start).reduce((size, node) => size + node.nodeSize, 0);
  if (position < range.from || position > range.to) return false;
  const option = after.child(start + added - 1);
  if (option.type.name !== "bulletList" || option.childCount !== 1
    || option.firstChild?.attrs.playableElementKind !== "option") return false;
  if (added === 2 && after.child(start).attrs.playableElementKind !== "choice") return false;
  if (!before.content.content.slice(start).every((node, index) => node.eq(after.child(start + added + index)))) return false;
  const structure = indexPlayableStructureV2(after.toJSON());
  if (structure.status !== "ready") return false;
  const addedOption = structure.index.options.find(entry => entry.optionId === option.firstChild?.attrs.playableElementId);
  return Boolean(addedOption?.activates.length === 1 && !addedOption.suppresses.length
    && structure.index.choices.some(choice => choice.choiceId === addedOption.choiceId && choice.sceneId === sceneId));
}

export function renameFocusedPlanCard(editor: Editor, sceneId: string, title: string) {
  const scope = planCardScopeKey.getState(editor.state);
  const name = title.trim().replace(/\s+/g, " ");
  if (!editor.isEditable || editor.isDestroyed || !scope?.active || scope.sceneId !== sceneId
    || !name || name.length > 120) return false;
  const range = planCardRange(editor.state.doc, sceneId);
  if (!range) return false;
  if (editor.state.doc.nodeAt(range.heading)?.textContent === name) return true;
  const transaction = editor.state.tr.replaceWith(range.heading + 1, range.from - 1, editor.schema.text(name))
    .setMeta(cardTitleEdit, true);
  editor.view.dispatch(closeHistory(transaction));
  return editor.state.doc.eq(transaction.doc);
}

export function planCardSelectionAllowed(editor: Editor, placementPosition?: number) {
  const scope = planCardScopeKey.getState(editor.state);
  if (!scope?.active) return true;
  const range = planCardRange(editor.state.doc, scope.sceneId);
  if (!range) return false;
  if (placementPosition !== undefined) {
    const point = editor.state.doc.resolve(placementPosition);
    const after = point.depth ? point.after(1) : placementPosition;
    return placementPosition >= range.heading && after >= range.from && after <= range.to;
  }
  return editor.state.selection.from >= range.from && editor.state.selection.to <= range.to;
}
export function setPlanCardScope(editor: Editor, scope: CardScope) {
  const old = planCardScopeKey.getState(editor.state);
  if (old?.active === scope.active && old.sceneId === scope.sceneId) return;
  let tr = closeHistory(editor.state.tr).setMeta(planCardScopeKey, scope).setMeta("addToHistory", false);
  const range = scope.active ? planCardRange(tr.doc, scope.sceneId) : null;
  if (range && (tr.selection.from < range.from || tr.selection.to > range.to)) {
    tr = tr.setSelection(TextSelection.near(tr.doc.resolve(range.from), 1));
  }
  editor.view.dispatch(tr);
}
/** Structured card actions validate the complete graph and write synchronously. */
export function withPlanStructureEditing<T>(editor: Editor, edit: () => T): T {
  const scope = planCardScopeKey.getState(editor.state);
  if (!scope?.active) return edit();
  const before = editor.state.doc;
  setPlanCardScope(editor, { active: false, sceneId: null });
  try {
    const result = edit();
    const after = editor.state.doc;
    if (!before.eq(after)) {
      const history = structuralHistory.get(editor) ?? [];
      structuralHistory.set(editor, [...history.slice(-99), { before, after }]);
    }
    return result;
  } finally {
    setPlanCardScope(editor, scope);
  }
}

export const PlanCardEditing = Extension.create<{ onBlocked: () => void; worldId: string | null; onFollowScene: (id: string) => void; onEditSceneButton: (id: string, label: string) => void }>({
  name: "planCardEditing",
  addOptions: () => ({ onBlocked: () => {}, worldId: null, onFollowScene: () => {}, onEditSceneButton: () => {} }),
  addProseMirrorPlugins() {
    const { worldId, onFollowScene, onEditSceneButton } = this.options;
    const editor = this.editor;
    // Selection transactions retain the immutable document. Keep only this editor's last scene.
    let cached: { doc: PMNode; sceneId: string | null; editable: boolean; set: DecorationSet } | undefined;
    return [new Plugin<CardScope>({
      key: planCardScopeKey,
      state: { init: () => unscoped, apply: (tr, state) => {
        // Carry the typing line through text edits, including typing then erasing.
        if (tr.docChanged) tr.before.forEach((node, pos) => {
          if (!paperTypingLines.has(node)) return;
          const mapped = tr.mapping.mapResult(pos);
          const next = !mapped.deleted && tr.doc.nodeAt(mapped.pos);
          if (next && next.type === node.type) paperTypingLines.add(next);
        });
        return tr.getMeta(planCardScopeKey) ?? state;
      } },
      filterTransaction: (tr, state) => {
        const scope = planCardScopeKey.getState(state);
        if (!tr.docChanged || !scope?.active) return true;
        if (planCardChangeAllowed(state.doc, tr.doc, scope.sceneId)) return true;
        if (isHistoryTransaction(tr) && isRecordedStructureChange(editor, state.doc, tr.doc)) return true;
        if ((tr.getMeta(planContextEdit) === true || isHistoryTransaction(tr))
          && planContextChangeAllowed(state.doc, tr.doc)) return true;
        if ((tr.getMeta(cardTitleEdit) === true || isHistoryTransaction(tr))
          && planCardChangeAllowed(state.doc, tr.doc, scope.sceneId, true)) return true;
        if ((tr.getMeta(cardSceneButtonEdit) === true || isHistoryTransaction(tr))
          && cardSceneButtonInsertion(state.doc, tr.doc, scope.sceneId)) return true;
        if (isHistoryTransaction(tr) && cardSceneButtonInsertion(tr.doc, state.doc, scope.sceneId)) return true;
        queueMicrotask(this.options.onBlocked);
        return false;
      },
      props: {
        decorations(state) {
          const scope = planCardScopeKey.getState(state);
          if (!scope?.active) {
            cached = undefined;
            return null;
          }
          const editable = editor.isEditable;
          if (cached?.doc === state.doc && cached.sceneId === scope.sceneId && cached.editable === editable) {
            return cached.set;
          }
          const range = planCardRange(state.doc, scope.sceneId);
          const decorations: Decoration[] = [];
          if (range && range.from === range.to) {
            decorations.push(Decoration.widget(range.from, view => {
              const button = view.dom.ownerDocument.createElement("button");
              button.type = "button";
              button.className = "plan-card-start-writing";
              button.textContent = "Start writing";
              button.addEventListener("click", () => {
                const active = planCardScopeKey.getState(view.state);
                if (!view.editable || !active?.active || active.sceneId !== scope.sceneId) return;
                const current = planCardRange(view.state.doc, active.sceneId);
                if (!current || current.from !== current.to) return;
                const transaction = view.state.tr.insert(current.from, view.state.schema.nodes.paragraph.create());
                transaction.setSelection(TextSelection.create(transaction.doc, current.from + 1));
                view.dispatch(transaction);
                view.focus();
              });
              return button;
            }, { side: -1, key: `start-writing:${scope.sceneId}`, stopEvent: () => true }));
          }
          const items: { node: PMNode; pos: number }[] = [];
          if (range) state.doc.nodesBetween(range.from, range.to, (node, pos) => {
            if (node.type.name !== "listItem") return;
            if (node.attrs.playableElementId) items.push({ node, pos });
            // Only root list items can own routes. The full index validates their targets.
            return false;
          });
          const structure = items.length ? indexPlayableStructureV2(state.doc.toJSON()) : null;
          if (structure?.status === "ready") {
            const { options, choices, scenes } = structure.index;
            const destinations = new Map<string, string>();
            const titles = new Map<string, string>();
            state.doc.forEach(node => {
              if (node.type.name === "heading" && node.attrs.playableElementKind === "scene") {
                titles.set(node.attrs.playableElementId, node.textContent);
              }
            });
            for (const scene of scenes) {
              destinations.set(scene.sceneId, scene.sceneId);
              if (!destinations.has(scene.beatId)) destinations.set(scene.beatId, scene.sceneId);
            }
            const sceneChoices = new Set(choices.filter(choice => (
              choice.sceneId ?? destinations.get(choice.beatId)
            ) === scope.sceneId).map(choice => choice.choiceId));
            const sceneOptions = new Map(options.filter(option => sceneChoices.has(option.choiceId)).map(option => [option.optionId, option]));
            for (const { node, pos } of items) {
              const option = sceneOptions.get(node.attrs.playableElementId);
              const label = node.firstChild?.textContent.trim();
              if (!option || !label) continue;
              const targets = [...new Set(option.activates.flatMap(id => destinations.get(id) ?? []))];
              if (!targets.length) continue;
              const plainLabel = node.firstChild?.childCount === 1 && node.firstChild.firstChild?.isText
                && !node.firstChild.firstChild.marks.length;
              decorations.push(Decoration.node(pos, pos + node.nodeSize, {
                class: plainLabel ? "plan-card-scene-option plan-card-scene-option--plain" : "plan-card-scene-option",
              }));
              const labels = targets.map(id => targets.length === 1 ? label : `${label} → ${titles.get(id) ?? "Scene"}`);
              decorations.push(Decoration.widget(pos + 1, view => {
                const doc = view.dom.ownerDocument;
                const group = doc.createElement("span");
                group.className = "plan-card-scene-buttons";
                targets.forEach((id, index) => {
                  const button = doc.createElement("button");
                  button.type = "button";
                  button.className = "plan-card-scene-button";
                  button.textContent = labels[index];
                  button.addEventListener("click", () => onFollowScene(id));
                  group.append(button);
                });
                if (plainLabel && view.editable) {
                  const edit = doc.createElement("button");
                  edit.type = "button";
                  edit.className = "plan-card-scene-button plan-card-scene-button--edit";
                  edit.textContent = "✎";
                  edit.title = "Edit label";
                  edit.setAttribute("aria-label", `Edit label for ${label}`);
                  edit.addEventListener("click", () => onEditSceneButton(option.optionId, label));
                  group.append(edit);
                }
                return group;
              }, { side: -1, key: JSON.stringify([option.optionId, targets, labels, plainLabel, editable]), stopEvent: () => true }));
            }
          }
          state.doc.forEach((node, pos) => {
            if (!range || pos < range.heading || pos >= range.to) {
              decorations.push(Decoration.node(pos, pos + node.nodeSize, { class: "plan-card-outside", "aria-hidden": "true" }));
            } else if (pos === range.heading) {
              decorations.push(Decoration.node(pos, pos + node.nodeSize, { contenteditable: "false", class: "plan-card-title" }));
            } else if (worldId) {
              const widget = sceneStatblockWidget(node, pos, worldId);
              if (widget) decorations.push(widget);
            }
          });
          const set = DecorationSet.create(state.doc, decorations);
          cached = { doc: state.doc, sceneId: scope.sceneId, editable, set };
          return set;
        },
        handleKeyDown(view, event) {
          const scope = planCardScopeKey.getState(view.state);
          if (!scope?.active) return false;
          const all = (event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "a";
          const home = (event.ctrlKey || event.metaKey) && event.key === "Home";
          const end = (event.ctrlKey || event.metaKey) && event.key === "End";
          if (!all && !home && !end) return false;
          const range = planCardRange(view.state.doc, scope.sceneId);
          if (!range) return false;
          const start = TextSelection.near(view.state.doc.resolve(range.from), 1).from;
          const finish = TextSelection.near(view.state.doc.resolve(range.to), -1).to;
          view.dispatch(view.state.tr.setSelection(TextSelection.create(view.state.doc, end ? finish : start, all ? finish : end ? finish : start)));
          return true;
        },
      },
    })];
  },
});

function verifyCardExport(markdown: string, canonical: string, failure: string) {
  const imported = markdownToTiptapDoc(markdown);
  const normalized = tiptapJsonToSemanticMarkdown(imported.doc);
  if (markdown !== canonical && normalized
    !== tiptapJsonToSemanticMarkdown(markdownToTiptapDoc(canonical).doc)) {
    throw new Error(failure);
  }
  return { markdown, imported };
}

/** Preserve every byte outside the edited scene, including noncanonical spacing. */
export function exportPlanCardMarkdown(
  editor: Editor, source: string, canonical: string,
  scope: CardScope | undefined = planCardScopeKey.getState(editor.state),
  rendered?: { markdown: string; imported: MarkdownImportResult },
  pendingCards: readonly string[] = [],
): { markdown: string; imported?: MarkdownImportResult } {
  if (!scope?.active) return { markdown: preserveLeadingYamlFrontmatter(source, canonical) };
  // A second transaction can arrive before React renders the previous edit.
  const original = rendered?.markdown === source ? rendered.imported : markdownToTiptapDoc(source);
  const sourceDoc = editor.schema.nodeFromJSON(original.doc);
  if (isRecordedStructureChange(editor, sourceDoc, editor.state.doc, true)) {
    return { markdown: preserveLeadingYamlFrontmatter(source, canonical) };
  }
  const { rows: originalContext, end: oldEnd } = planContextPrefix(sourceDoc);
  const { rows: updatedContext, end: newEnd } = planContextPrefix(editor.state.doc);
  if (JSON.stringify(originalContext) !== JSON.stringify(updatedContext)
    && sourceDoc.slice(oldEnd).eq(editor.state.doc.slice(newEnd))) {
    const { frontmatter, markdown } = splitLeadingYamlFrontmatter(source);
    const firstOther = parseMarkdownAst(markdown).children[originalContext.length];
    const offset = originalContext.length ? firstOther?.position?.start.offset ?? markdown.length : 0;
    const prefix = updatedContext.length
      ? tiptapJsonToSemanticMarkdown({ type: "doc", content: updatedContext }).trimEnd() + "\n\n"
      : "";
    const result = frontmatter + prefix + markdown.slice(offset);
    return verifyCardExport(result, canonical, "Could not preserve the Plan context edit.");
  }

  // While one card has an unfinished edit the writer may also receive edits
  // to other cards. Patch every touched range, then verify the whole result.
  let result = source;
  for (const id of new Set([...pendingCards, scope.sceneId])) {
    result = replaceCardBody(editor, result, sourceDoc, id);
  }
  return verifyCardExport(result, canonical, "The scene edit cannot preserve this document. Open Document.");
}

function replaceCardBody(editor: Editor, source: string, sourceDoc: PMNode, sceneId: string | null) {
  const range = planCardRange(editor.state.doc, sceneId);
  if (!range) throw new Error("The selected scene cannot be resolved. Open Document.");
  const nodes = parseMarkdownAst(source).children;
  const markers = nodes.map((node, index) => ({ node, index, parsed: node.type === "html" ? parsePlayableHtmlComment(node.value) : null }))
    .filter(item => item.parsed?.status === "canonical");
  const matches = markers.filter(item => item.parsed?.status === "canonical" && item.parsed.identity.kind === "scene" && item.parsed.identity.id === sceneId);
  if (matches.length !== 1) throw new Error("The source scene is ambiguous. Open Document.");
  const match = matches[0]!;
  const heading = nodes[match.index + 1];
  if (heading?.type !== "heading" || heading.position?.end.offset == null) throw new Error("The source scene heading is unavailable. Open Document.");
  const next = markers.find(item => item.index > match.index && item.parsed?.status === "canonical" && ["scene", "beat"].includes(item.parsed.identity.kind));
  const end = next?.node.position?.start.offset ?? source.length;
  const body = tiptapJsonToSemanticMarkdown({type:"doc",content:editor.state.doc.slice(range.from,range.to).content.toJSON()}).trimEnd();
  const updatedHeading = editor.state.doc.nodeAt(range.heading)!;
  const sourceRange = planCardRange(sourceDoc, sceneId);
  const headingChanged = sourceRange && !updatedHeading.eq(sourceDoc.nodeAt(sourceRange.heading)!);
  const start = heading.position.start.offset;
  const headingMarkdown = headingChanged
    ? tiptapJsonToSemanticMarkdown({ type: "doc", content: [updatedHeading.toJSON()] }).split("\n").slice(1).join("\n").trimEnd()
    : null;
  const prefix = headingMarkdown != null && start != null
    ? source.slice(0, start) + headingMarkdown
    : source.slice(0, heading.position.end.offset);
  const scene = prefix + (body ? "\n\n" + body : "");
  // Separate adjacent markers, but match the authoring writer's single final LF.
  return scene + (next ? "\n\n" + source.slice(end) : "\n");
}
