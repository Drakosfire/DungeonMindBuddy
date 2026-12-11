import { createPortal } from "react-dom";
import { useWorkspacePrimaryNavigation } from "../chrome/WorkspacePrimaryNavigation";

export function BuildOpening({ testId }: { testId?: string }) {
  const chrome = useWorkspacePrimaryNavigation();
  if (chrome) {
    return chrome.loadingStatusHost && createPortal(
      <p className="workspace-loading-status__message" data-testid={testId} role="status">Opening page…</p>,
      chrome.loadingStatusHost,
    );
  }
  return <main className="app-status" data-testid={testId} role="status"><p>Opening page…</p></main>;
}
