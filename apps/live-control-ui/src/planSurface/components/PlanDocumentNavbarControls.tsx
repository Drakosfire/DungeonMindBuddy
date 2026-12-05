import { SurfaceNavbarIconButton } from "../../surfaceInteraction/contextHost/SurfaceNavbarIconButton";

export function PlanDocumentNavbarControls({
  title, titleDisabled, saveDisabled, saving, onTitleChange, onSave,
}: {
  title: string;
  titleDisabled: boolean;
  saveDisabled: boolean;
  saving: boolean;
  onTitleChange: (title: string) => void;
  onSave: () => void;
}) {
  return (
    <div className="world-plan-document-navbar" role="group" aria-label="Plan document actions">
      <input aria-label="Plan title" value={title} disabled={titleDisabled}
        onChange={event => onTitleChange(event.target.value)} />
      <SurfaceNavbarIconButton icon="save" label={saving ? "Saving…" : "Save Plan"}
        disabled={saveDisabled} onClick={onSave} />
    </div>
  );
}
