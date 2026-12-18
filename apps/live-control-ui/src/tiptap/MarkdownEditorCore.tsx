import {WorkPlanNode} from "../surface/workPlans/WorkPlanNode";
import {PreparedTableNode} from "../preparedTables/PreparedTableNode";
import { useEffect, useMemo, useRef, type ReactNode } from "react";
import { Extension, type AnyExtension, type Content, type Editor, type JSONContent } from "@tiptap/core";
import { EditorContent, useEditor } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";

import { EditorBlockContextMenu } from "./EditorBlockContextMenu";
import { CalloutNode } from "./extensions/CalloutNode";
import { DECISION_CONSEQUENCE_EXTENSIONS } from "./extensions/DecisionConsequenceNode";
import { GraphNodeReferenceNode } from "./extensions/GraphNodeReferenceNode";
import { PLAN_TABLE_EXTENSIONS } from "./extensions/planTableExtensions";
import { PlayableElementHeadingAttributes } from "./extensions/PlayableElementHeadingAttributes";
import { RunbookReferenceNode } from "./extensions/RunbookReferenceNode";

import { WebSourceLink } from "./extensions/WebSourceLink";

import { MediaImageNode } from "./extensions/MediaImageNode";
import { StarterIllustration } from "./extensions/StarterIllustration";

export const blankPage = { type: "doc", content: [{ type: "paragraph" }] };

// Markdown headings cannot contain hard breaks. Use the editor's normal
// paragraph transition there and keep soft breaks everywhere else.
const HeadingLineBreak = Extension.create({
  name: "headingLineBreak",
  priority: 1100,
  addKeyboardShortcuts() {
    const newline = () => {
      const { $from, $to } = this.editor.state.selection;
      if (!this.editor.isEditable || !$from.sameParent($to) || $from.parent.type.name !== "heading") return false;
      return this.editor.commands.enter();
    };
    return { "Shift-Enter": newline, "Mod-Enter": newline };
  },
});

export const DEFAULT_MARKDOWN_EDITOR_EXTENSIONS: AnyExtension[] = [
  StarterKit,
  HeadingLineBreak,
  PreparedTableNode,
  WorkPlanNode,
  WebSourceLink,
  PlayableElementHeadingAttributes,
  CalloutNode,
  ...DECISION_CONSEQUENCE_EXTENSIONS,
  ...PLAN_TABLE_EXTENSIONS,
  RunbookReferenceNode,
  GraphNodeReferenceNode,
  MediaImageNode,
  StarterIllustration,
];

const NO_EXTRA_EXTENSIONS: AnyExtension[] = [];

export function useMarkdownEditorExtensions(extra: AnyExtension[] = NO_EXTRA_EXTENSIONS): AnyExtension[] {
  return useMemo(
    () => (extra.length === 0 ? DEFAULT_MARKDOWN_EDITOR_EXTENSIONS : [...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS, ...extra]),
    [extra],
  );
}

export type MarkdownEditorUpdateMeta = {
  programmatic: boolean;
};

export type MarkdownEditorCoreProps = {
  content: Content;
  editable?: boolean;
  editorBlockContextMenu?: boolean;
  sceneActions?: import("./EditorBlockContextMenu").SceneActions;
  addContextSceneButton?: (position: number) => void;
  openContextImage?: import("./EditorBlockContextMenu").OpenContextImage;
  /** Full override of the default StarterKit/callout/reference extension set. */
  baseExtensions?: AnyExtension[];
  /** Additional extensions appended after baseExtensions. */
  extensions?: AnyExtension[];
  /**
   * Stable identity for the document currently loaded into the editor.
   * TipTap does not treat `content` as a controlled prop; change this key when
   * the caller intentionally replaces the whole document (import/reset/load).
   */
  documentKey?: string | number;
  onUpdate?: (json: JSONContent, editor: Editor, meta: MarkdownEditorUpdateMeta) => void;
  onEditorChange?: (editor: Editor | null) => void;
  className?: string;
  dataTestId?: string;
  ariaLabel?: string;
  children?: (editor: Editor) => ReactNode;
};

export function MarkdownEditorCore({
  content,
  editable = true,
  editorBlockContextMenu = false,
  openContextImage,
  addContextSceneButton,
  sceneActions,
  baseExtensions = DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,
  extensions = NO_EXTRA_EXTENSIONS,
  documentKey = "default",
  onUpdate,
  onEditorChange,
  className,
  dataTestId,
  ariaLabel,
  children,
}: MarkdownEditorCoreProps) {
  const resolvedExtensions = useMemo(
    () => (extensions.length === 0 ? baseExtensions : [...baseExtensions, ...extensions]),
    [baseExtensions, extensions],
  );
  // Only the synchronous create/hydration update (if TipTap emits one) is
  // programmatic. Arm during render when documentKey changes (not in a later
  // effect) so a post-paint re-arm cannot suppress the first real user edit.
  const hydrationPendingRef = useRef(true);
  const documentKeyRef = useRef(documentKey);
  if (documentKeyRef.current !== documentKey) {
    documentKeyRef.current = documentKey;
    hydrationPendingRef.current = true;
  }

  const editor = useEditor(
    {
      extensions: resolvedExtensions,
      content,
      editable,
      editorProps: ariaLabel ? { attributes: { role: "textbox", "aria-label": ariaLabel, "aria-multiline": "true" } } : undefined,
      onUpdate: ({ editor: nextEditor }) => {
        const programmatic = hydrationPendingRef.current;
        if (hydrationPendingRef.current) {
          hydrationPendingRef.current = false;
        }
        onUpdate?.(nextEditor.getJSON(), nextEditor, { programmatic });
      },
    },
    [documentKey],
  );

  useEffect(() => {
    if (!editor) return;
    let cancelled = false;
    queueMicrotask(() => {
      if (!cancelled) {
        hydrationPendingRef.current = false;
      }
    });
    return () => {
      cancelled = true;
    };
  }, [editor]);

  useEffect(() => {
    onEditorChange?.(editor);
    return () => onEditorChange?.(null);
  }, [editor, onEditorChange]);

  useEffect(() => {
    // Editable-state hydration/toggles do not change the document. TipTap
    // otherwise emits an update that can serialize untouched saved source.
    editor?.setEditable(editable, false);
  }, [editable, editor]);

  if (!editor) {
    return (
      <div className={className} data-testid={dataTestId} data-markdown-editor-status="initializing" />
    );
  }

  const contentView = children ? children(editor) : <EditorContent editor={editor} />;
  return (
    <div className={className} data-testid={dataTestId} data-markdown-editor-status="ready">
      {editorBlockContextMenu ? <EditorBlockContextMenu key={documentKey} editor={editor} editable={editable} openImage={openContextImage} sceneActions={sceneActions} addSceneButton={addContextSceneButton}>{contentView}</EditorBlockContextMenu> : contentView}
    </div>
  );
}
