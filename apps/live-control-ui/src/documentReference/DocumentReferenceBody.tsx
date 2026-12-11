import { useLayoutEffect, useMemo } from 'react';
import { BuildSourceReader } from '../buildSurface/BuildSourceReader';
import '../buildSurface/buildSurface.css';
import { MarkdownDocumentReader } from '../markdownReader/MarkdownDocumentReader';
import { ReadOnlyBodyContent } from '../markdownReader/ReadOnlyBodyContent';
import { markdownToTiptapDoc } from '../tiptap/markdown/markdownToTiptap';

/** Presentation only; the provider owns reference admission, history and scroll. */
export default function DocumentReferenceBody({ markdown, onReady, buildTitle, worldId }: { markdown: string; onReady: (bundleUrl: string) => void | (() => void); buildTitle?: string; worldId?: string }) {
  // Suspense can temporarily shorten the pane and clamp its scroll position.
  // Restore only after the current body has actually committed its DOM.
  useLayoutEffect(() => onReady(import.meta.url), [markdown, onReady]);
  if (buildTitle) return <BuildSourceReader title={buildTitle} markdown={markdown} dirty={false} showTitle={false} showSavedMedia localOutline statblockWorldId={worldId} />;
  return <PlanReferenceBody markdown={markdown} worldId={worldId} />;
}

function PlanReferenceBody({ markdown, worldId }: { markdown: string; worldId?: string }) {
  const imported = useMemo(() => markdownToTiptapDoc(markdown), [markdown]);
  return imported.diagnostics.length === 0
    ? <ReadOnlyBodyContent content={imported.doc.content} sceneWorldId={worldId} />
    : <><p role="status">Some content uses source rendering.</p><MarkdownDocumentReader markdown={markdown} showSavedMedia statblockWorldId={worldId} /></>;
}
