import { SurfaceNavbarIconButton } from "../../surfaceInteraction/contextHost/SurfaceNavbarIconButton";

export function PlanDocumentNavbarControls({
  title, titleDisabled, saveDisabled, saving, onTitleChange, onSave, saved, savedAt, retry,
}: {
  title: string;
  titleDisabled: boolean;
  saveDisabled: boolean;
  saving: boolean;
  onTitleChange: (title: string) => void;
  onSave: () => void;
  saved: boolean;
  savedAt: string | null;
  retry: boolean;
}) {
  const saveTitle = savedAt ? `Saved · ${new Date(savedAt).toLocaleString()}` : "Saved";
  return (
    <div className="world-plan-document-navbar" role="group" aria-label="Plan document actions">
      <input aria-label="Plan title" value={title} disabled={titleDisabled}
        onChange={event => onTitleChange(event.target.value)} />
      <SurfaceNavbarIconButton icon="save" label={saving ? "Saving…" : retry ? "Retry save" : "Save Plan"} title={saved ? saveTitle : undefined}
        disabled={saveDisabled} onClick={onSave} />
    </div>
  );
}
