import { parseMarkdownAst } from "../tiptap/markdown/parseMarkdownAst";
import { stripLeadingYamlFrontmatter } from "../tiptap/markdown/stripLeadingYamlFrontmatter";
import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { markdownDocumentHeadings } from "../markdownReader/MarkdownDocumentOutline";
import { MarkdownDocumentReader } from "../markdownReader/MarkdownDocumentReader";
import { findDocumentGraphTag } from "../documentReference/documentReference";
import { followSavedTagLayout } from "../documentReference/followSavedTagLayout";

export type BuildSourceNavigationTargetStatus =
  | "none"
  | "pending"
  | "exact"
  | "stale"
  | "document_mismatch"
  | "error";

export interface BuildSourceNavigationTarget {
  status: BuildSourceNavigationTargetStatus;
  startLine?: number;
  endLine?: number;
  message?: string;
  /** Stable A:S identity for scroll-once in the markdown reader. */
  targetKey?: string;
}

export interface BuildSourceReaderProps {
  /** Exact accepted workspace-document title. */
  title: string;
  showOutline?: boolean;
  showTitle?: boolean;
  showSavedMedia?: boolean;
  statblockWorldId?: string;
  /** Keep section navigation inside an overlay without changing the workspace URL. */
  localOutline?: boolean;
  /** Exact saved `snapshot.markdown` — never TipTap serialization. */
  markdown: string;
  /** When true, Read is showing saved source while local edits exist. */
  dirty: boolean;
  /** Server re-resolved graph evidence target; never trusted from URL alone. */
  navigationTarget?: BuildSourceNavigationTarget;
  graphTag?: string;
}

function navigationStatusMessage(target: BuildSourceNavigationTarget): string | null {
  switch (target.status) {
    case "pending":
      return "Resolving cited source passage…";
    case "stale":
      return target.message
        ?? "Source has changed since this evidence was admitted. The cited line range cannot be highlighted exactly.";
    case "document_mismatch":
      return target.message
        ?? "This source passage belongs to a different Build document than the one currently open.";
    case "error":
      return target.message ?? "Source navigation could not be resolved.";
    default:
      return null;
  }
}

/**
 * Build binding of exact session snapshot/title/dirty truth to the generic Markdown reader.
 */
export function BuildSourceReader({
  title,
  showOutline = true,
  showTitle = true,
  showSavedMedia = false,
  statblockWorldId,
  localOutline = false,
  markdown,
  dirty,
  navigationTarget = { status: "none" },
  graphTag,
}: BuildSourceReaderProps) {
  const outlineRef = useRef<HTMLDetailsElement>(null);
  const readerRef = useRef<HTMLElement>(null);
  const [missingTag, setMissingTag] = useState(false);
  useLayoutEffect(() => {
    const reader = readerRef.current;
    if (!reader || !graphTag) return;
    const tag = findDocumentGraphTag(reader, graphTag);
    setMissingTag(!tag);
    if (!tag) return;
    tag.setAttribute("data-reference-target", "");
    tag.scrollIntoView?.({ block: "center" });
    const stopFollowing = followSavedTagLayout(reader, reader, () => {
      tag.scrollIntoView?.({ block: "nearest" });
    });
    return () => {
      stopFollowing?.();
      tag.removeAttribute("data-reference-target");
    };
  }, [graphTag, markdown]);
  const parsedBody = useMemo(() => parseMarkdownAst(stripLeadingYamlFrontmatter(markdown).markdown), [markdown]);
  const outline = useMemo(() => markdownDocumentHeadings(markdown, parsedBody), [markdown, parsedBody]);
  const minimumDepth = Math.min(...outline.map(heading => heading.depth));
  const statusMessage = navigationStatusMessage(navigationTarget);
  const canPassHighlight =
    navigationTarget.status === "exact"
    && navigationTarget.startLine != null
    && navigationTarget.endLine != null
    && navigationTarget.targetKey != null;

  const sourceLineTarget = canPassHighlight
    ? {
        startLine: navigationTarget.startLine!,
        endLine: navigationTarget.endLine!,
        targetKey: navigationTarget.targetKey!,
      }
    : null;

  return (
    <article ref={readerRef} className="build-source-reader" data-testid="build-source-reader">
      <header className="build-source-reader__header">
        {showTitle && <h1 className="build-source-reader__title">{title}</h1>}
        {graphTag && missingTag && <p role="status">The linked tag could not be found in this saved document.</p>}
        {dirty ? (
          <p
            className="build-source-reader__dirty-warning"
            role="status"
            data-testid="build-source-reader-dirty-warning"
          >
            Reading the last saved source. Unsaved edits are not shown.
          </p>
        ) : null}
        {navigationTarget.status !== "none" && dirty ? (
          <p
            className="build-source-reader__navigation-dirty-notice"
            role="status"
            data-testid="build-source-reader-navigation-dirty-notice"
          >
            Graph evidence refers to the last saved source.
          </p>
        ) : null}
        {statusMessage ? (
          <p
            className={[
              "build-source-reader__navigation-status",
              navigationTarget.status === "stale" || navigationTarget.status === "document_mismatch"
                ? "build-source-reader__navigation-status--stale"
                : null,
              navigationTarget.status === "error"
                ? "build-source-reader__navigation-status--error"
                : null,
            ].filter(Boolean).join(" ")}
            role="status"
            data-testid="build-source-reader-navigation-status"
            data-navigation-status={navigationTarget.status}
          >
            {statusMessage}
          </p>
        ) : null}
      </header>
      {showOutline && outline.length >= 3 ? (
        <details ref={outlineRef} className="build-source-reader__outline">
          <summary>On this page <span>{outline.length} sections</span></summary>
          <nav aria-label="Source sections">
            <ol>{outline.map(heading => (
              <li key={heading.id} style={{ paddingInlineStart: `${Math.min(heading.depth - minimumDepth, 2) * 0.75}rem` }}>
                <a href={`#${heading.id}`} onClick={event => {
                  if (outlineRef.current) outlineRef.current.open = false;
                  if (localOutline) {
                    event.preventDefault();
                    const target = readerRef.current?.querySelector<HTMLElement>(`[id="${heading.id}"]`);
                    if (target) {
                      target.tabIndex = -1;
                      target.focus({ preventScroll: true });
                      target.scrollIntoView?.({ block: "nearest" });
                    }
                  }
                }}>{heading.text || "Untitled section"}</a>
              </li>
            ))}</ol>
          </nav>
        </details>
      ) : null}
      <MarkdownDocumentReader markdown={markdown} parsedBody={parsedBody} sourceLineTarget={sourceLineTarget}
        showSavedMedia={showSavedMedia} statblockWorldId={statblockWorldId} />
    </article>
  );
}
