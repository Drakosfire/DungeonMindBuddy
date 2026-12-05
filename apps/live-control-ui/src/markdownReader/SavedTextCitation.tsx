import { SourceCitationEvidence } from '../planSurface/components/SourceCitationEvidence';
import { readSavedTextCitation } from '../planSurface/components/sourceCitationReads';

export function SavedTextCitation({ worldId, refId, label, onClose }: {
  worldId: string; refId: string; label: string; onClose?: () => void;
}) {
  return <SourceCitationEvidence identity={`${worldId}:${refId}`} inspectOnMount={Boolean(onClose)} onClose={onClose} statements={[{ choices: [{
    key: refId, number: 0, buttonText: label, title: label, label, kind: 'passage',
    load: () => readSavedTextCitation(worldId, refId),
  }] }]} />;
}
