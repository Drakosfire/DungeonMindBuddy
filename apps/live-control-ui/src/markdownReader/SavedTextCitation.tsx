import { SourceCitationEvidence } from '../planSurface/components/SourceCitationEvidence';
import { readSavedTextCitation } from '../planSurface/components/sourceCitationReads';

export function SavedTextCitation({ worldId, refId, label }: { worldId: string; refId: string; label: string }) {
  return <SourceCitationEvidence identity={`${worldId}:${refId}`} statements={[{ choices: [{
    key: refId, number: 0, buttonText: label, title: label, label, kind: 'passage',
    load: () => readSavedTextCitation(worldId, refId),
  }] }]} />;
}
