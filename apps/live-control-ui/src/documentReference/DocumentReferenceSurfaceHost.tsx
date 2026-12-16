import { type ReactNode } from 'react';
import { useWorkspacePrimaryNavigation } from '../chrome/WorkspacePrimaryNavigation';
import { useAgentInteraction } from '../agentInteraction/useAgentInteraction';
import { DocumentReferenceProvider } from './DocumentReferenceProvider';
import { resolveDocumentReference } from './resolveDocumentReference';

/** Subscribe to the owning publication; pushState alone is not a reactive lease. */
export function DocumentReferenceSurfaceHost({ children, worldId, worldName, surface, accountIdentity, editorAccount, load = resolveDocumentReference }: {
  children: ReactNode; worldId: string | null; worldName?: string; surface: string; accountIdentity?: string | null; editorAccount?: string | null;
  load?: typeof resolveDocumentReference;
}) {
  const { surfaceInteractionPublication: publication } = useAgentInteraction();
  const toolbar = useWorkspacePrimaryNavigation()?.documentHost;
  const enabled = surface !== 'pending';
  const current = publication?.identity.surfaceId === surface ? publication : null;
  // Identity only: content, selection, view and callback changes do not retire inspection.
  // No URL fallback while a source publisher is loading/retired.
  const sourceIdentity = JSON.stringify([accountIdentity, surface, current?.identity ?? null, current?.canvas?.workObject ?? null]);
  const searchIdentity = JSON.stringify([accountIdentity, surface]);
  return <DocumentReferenceProvider searchIdentity={searchIdentity} worldId={worldId} worldName={worldName} sourceIdentity={sourceIdentity} enabled={enabled} toolbar={toolbar} editorAccount={editorAccount} load={load}>
    {children}
  </DocumentReferenceProvider>;
}
