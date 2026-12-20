import { RailResizeHandle } from "./RailResizeHandle";
import { isReadableBodyContent } from "../markdownReader/ReadOnlyBodyContent";
import { memo, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import type { RefObject } from "react";
import type { JSONContent } from "@tiptap/core";
import { useSavedMediaImage } from "../media/useSavedMediaImage";
import { AdventureFlow } from "./AdventureFlow";
import "./Contents.css";

function textOf(nodes: readonly JSONContent[]): string {
  return nodes.map(node => node.text ?? (typeof node.attrs?.label === "string" ? node.attrs.label
    : textOf(node.content ?? []))).join(" ").replace(/\s+/g, " ").trim();
}

function firstMedia(nodes: readonly JSONContent[]): JSONContent | undefined {
  for (const node of nodes) {
    if (node.type === "mediaImage") return node;
    const child = firstMedia(node.content ?? []);
    if (child) return child;
  }
}

function ThumbnailImage({ assetId }: { assetId: string }) {
  const image = useSavedMediaImage(assetId);
  return image.url ? <img src={image.url} alt="" loading="lazy" draggable={false} onError={image.onError} />
    : <span className="surface-contents__image-placeholder">Image preview</span>;
}

/** Shared native disclosure control for surface Contents panels. */
export function ContentsToggle({ expanded, onToggle, controls, buttonRef, testId,
  label, className = "", onKeyDown }: {
  expanded: boolean; onToggle: () => void; controls?: string;
  buttonRef?: RefObject<HTMLButtonElement | null>; testId?: string;
  label?: string; className?: string;
  onKeyDown?: React.KeyboardEventHandler<HTMLButtonElement>;
}) {
  const action = `${expanded ? "Collapse" : "Expand"} Contents`;
  return <button ref={buttonRef} type="button" className={`surface-contents__toggle ${className}`}
    data-testid={testId} aria-label={label ?? action} title={action}
    aria-expanded={expanded} aria-controls={controls} onClick={onToggle} onKeyDown={onKeyDown}>
    <span aria-hidden="true">📖</span>
  </button>;
}

/** A presentation cursor over the current Plan draft; never an editor or writer. */
export type ContentsEntry = {
  id: string;
  title: string;
  bodyContent?: readonly JSONContent[];
  bodyText?: string;
  groupTitle?: string;
  groupId?: string;
  current?: boolean;
  paths?: readonly { optionId: string; targetId: string; label: string; sceneId: string; sceneTitle: string }[];
};

const ScenePreview = memo(function ScenePreview({ title, bodyContent, bodyText, visible, card }:
  Pick<ContentsEntry, "title" | "bodyContent" | "bodyText"> & { visible: boolean; card: boolean }) {
  const admitted = bodyContent === undefined || isReadableBodyContent(bodyContent);
  const media = admitted && visible ? firstMedia(bodyContent ?? []) : undefined;
  const preview = !admitted ? "Preview unavailable" : (bodyContent !== undefined
    ? textOf(bodyContent) : bodyText ?? "").slice(0, 240);
  return <span className="surface-contents__page" aria-hidden="true">
    <strong>{title || "Untitled scene"}</strong>
    {typeof media?.attrs?.assetId === "string" ? <ThumbnailImage assetId={media.attrs.assetId} /> : null}
    <span className="surface-contents__preview">{preview || (card ? "" : "Open scene to read its content")}</span>
  </span>;
});

export type OutlineControls = {
  onAdd: () => void;
  onRename: (id: string) => void;
  editingGroup?: { id: string; input: React.ReactNode };
  onMenu: (event: React.MouseEvent, id: string) => void;
  disabled: boolean;
};

export function Contents({ outline, entries, selectedId, onSelect, visible, expanded: controlledExpanded,
  onInsertOnPath, onOpenFlowScene, flowMemoryKey, showPathsInList = true, onExpandedChange, toggleRef: externalToggleRef,
  toggleTestId, bodyId, bodyTestId, compact, resizeOwner, dismissFocusRef, fallbackDismissFocusRef }: {
  outline?: OutlineControls;
  entries: readonly ContentsEntry[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  visible: boolean;
  flowMemoryKey?: string;
  showPathsInList?: boolean;
  onOpenFlowScene?: (id: string) => void;
  onInsertOnPath?: (path: NonNullable<ContentsEntry["paths"]>[number]) => void;
  expanded?: boolean;
  onExpandedChange?: (expanded: boolean) => void;
  toggleRef?: RefObject<HTMLButtonElement | null>;
  toggleTestId?: string;
  bodyId?: string;
  bodyTestId?: string;
  compact?: boolean;
  resizeOwner?: string;
  dismissFocusRef?: RefObject<HTMLButtonElement | null>;
  fallbackDismissFocusRef?: RefObject<HTMLButtonElement | null>;
}) {
  const [collapsed, setCollapsed] = useState<Set<string>>(() => new Set());
  const selectedGroup = entries.find(item => item.id === selectedId)?.groupId;
  useLayoutEffect(() => {
    if (selectedGroup) setCollapsed(previous => {
      if (!previous.has(selectedGroup)) return previous;
      const next = new Set(previous);
      next.delete(selectedGroup);
      return next;
    });
  }, [selectedGroup, selectedId]);
  const [localExpanded, setLocalExpanded] = useState(() => !(window.matchMedia?.("(max-width: 700px)").matches ?? false));
  const expanded = controlledExpanded ?? localExpanded;
  const setExpanded = (next: boolean) => {
    if (controlledExpanded === undefined) setLocalExpanded(next);
    onExpandedChange?.(next);
  };
  const lastRevealedScene = useRef<string | null | undefined>(undefined);
  const localToggleRef = useRef<HTMLButtonElement>(null);
  const toggleRef = externalToggleRef ?? localToggleRef;
  const generatedId = useId();
  const contentsId = bodyId ?? `surface-contents-${generatedId}`;
  const dismiss = () => {
    setExpanded(false);
    const opener = dismissFocusRef?.current;
    const target = opener?.getClientRects().length ? opener
      : fallbackDismissFocusRef?.current ?? opener ?? toggleRef.current;
    target?.focus();
  };
  const select = (action: () => void) => {
    action();
    if (compact ?? window.matchMedia?.("(max-width: 700px)").matches) dismiss();
  };
  const listRef = useRef<HTMLUListElement>(null);
  const scrollTop = useRef(0);
  useLayoutEffect(() => {
    if (expanded && listRef.current) listRef.current.scrollTop = scrollTop.current;
  }, [expanded]);
  useEffect(() => {
    if (controlledExpanded !== undefined) return;
    const media = window.matchMedia?.("(max-width: 700px)");
    const change = () => setExpanded(!media?.matches);
    media?.addEventListener?.("change", change);
    return () => media?.removeEventListener?.("change", change);
  }, [controlledExpanded]);
  useEffect(() => {
    if (!expanded || !visible || lastRevealedScene.current === selectedId) return;
    lastRevealedScene.current = selectedId;
    // Scroll only the deck, never the page or the mounted document editor.
    const list = listRef.current;
    const selected = list?.querySelector<HTMLElement>('[aria-current="true"]');
    if (!list || !selected) return;
    const item = selected.closest("li")!;
    const top = item.getBoundingClientRect().top - list.getBoundingClientRect().top + list.scrollTop;
    if (top < list.scrollTop) list.scrollTop = top;
    else if (top + item.offsetHeight > list.scrollTop + list.clientHeight) {
      list.scrollTop = top + item.offsetHeight - list.clientHeight;
    }
  }, [expanded, selectedId, visible]);
  return <nav className="surface-contents" data-expanded={expanded} aria-label="Contents"
    onKeyDown={event => {
      if (event.key === "Escape" && expanded) {
        event.preventDefault(); event.stopPropagation(); dismiss();
      }
    }}>
    {expanded && !compact && <RailResizeHandle label="Resize Contents" owner={resizeOwner ?? ".plan-cards-workspace"} property="--contents-width" fraction={resizeOwner ? .22 : .27} track={resizeOwner ? ".play-outline" : undefined} />}
    <div className="surface-contents__toolbar">
      <ContentsToggle buttonRef={toggleRef} expanded={expanded}
        controls={contentsId} testId={toggleTestId} onToggle={() => expanded ? dismiss() : setExpanded(true)} />
      {expanded && outline && <>
        <strong className="plan-outline-label">Outline</strong>
        <button type="button" className="plan-outline-add" aria-label="Add card to outline" title="Add card"
          disabled={outline.disabled} onClick={outline.onAdd}>+</button>
      </>}
      {expanded && visible && flowMemoryKey && <AdventureFlow cards={!!outline} entries={entries} selectedId={selectedId}
        memoryKey={flowMemoryKey} onSelect={id => select(() => (onOpenFlowScene ?? onSelect)(id))} onInsert={onInsertOnPath} />}
    </div>
    <div id={contentsId} data-testid={bodyTestId} hidden={!expanded} className="surface-contents__contents">
      {expanded && entries.length === 0 ? <p>No scenes</p> : null}
      {expanded && <ul ref={listRef} className="surface-contents__list"
        onScroll={event => { scrollTop.current = event.currentTarget.scrollTop; }}>
        {entries.map((scene, index) => {
          const group = outline && scene.groupId;
          const first = group && entries[index - 1]?.groupId !== group;
          const hidden = group && collapsed.has(group);
          if (hidden && !first) return null;
          return <li key={scene.id}>
            {first && <div className="plan-outline-group">
              <button type="button" aria-expanded={!hidden} aria-label={`Toggle parent card: ${scene.groupTitle}`}
                onClick={() => setCollapsed(previous => {
                  const next = new Set(previous);
                  if (hidden) next.delete(group); else next.add(group);
                  return next;
                })}>{hidden ? "▸" : "▾"}</button>
              {outline.editingGroup?.id === group ? outline.editingGroup.input : <button type="button" title="Rename parent card" onClick={() => outline.onRename(group)}
                onContextMenu={event => outline.onMenu(event, group)}
                onKeyDown={event => { if (event.key === "F2" || event.key === "Enter") outline.onRename(group); }}>
                {scene.groupTitle}
              </button>}
            </div>}
            {!hidden && <>
            <button type="button" className="surface-contents__card" data-current={scene.current ? "true" : undefined} aria-label={`Show ${outline ? "card" : "scene"}: ${scene.title || "Untitled card"}`}
              onContextMenu={outline ? event => outline.onMenu(event, scene.id) : undefined}
              onDoubleClick={outline ? () => outline.onRename(scene.id) : undefined}
              onKeyDown={event => { if (event.key === "F2") outline?.onRename(scene.id); }}
              aria-current={scene.id === selectedId ? "true" : undefined} onClick={() => {
                select(() => onSelect(scene.id));
              }}>
              <ScenePreview card={!!outline} title={scene.title} bodyContent={scene.bodyContent} bodyText={scene.bodyText} visible={visible} />
              {!outline && <span className="surface-contents__label">{index + 1}. {scene.title || "Untitled scene"}</span>}
              {!outline && scene.groupTitle ? <span className="surface-contents__beat">{scene.groupTitle}</span> : null}
              {scene.current ? <span className="surface-contents__beat">Current scene</span> : null}
            </button>
            {showPathsInList && scene.paths?.length ? <ul className="surface-contents__paths" aria-label={`Paths from ${scene.title}`}>
              {scene.paths.map(path => <li key={`${path.optionId}:${path.targetId}`}>
                <button type="button" className="surface-contents__path-link" title={`${path.label} → ${path.sceneTitle}`} onClick={() => select(() => onSelect(path.sceneId))}>
                  {path.label} → {path.sceneTitle}
                </button>
                {onInsertOnPath && <button type="button" aria-label={`Insert ${outline ? "card" : "scene"} on ${path.label} to ${path.sceneTitle}`}
                  onClick={() => onInsertOnPath(path)}>{outline ? "Insert card" : "Insert scene"}</button>}
              </li>)}
            </ul> : null}
            </>}
          </li>;
        })}
      </ul>}
    </div>
  </nav>;
}
