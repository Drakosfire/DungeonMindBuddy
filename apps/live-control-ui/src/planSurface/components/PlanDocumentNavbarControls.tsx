import { SurfaceNavbarIconButton } from "../../surfaceInteraction/contextHost/SurfaceNavbarIconButton";

export function PlanDocumentNavbarControls({
  titleInput, title, titleDisabled, saveDisabled, saving, onTitleChange, onSave, saved, savedAt, retry,
}: {
  titleInput?: React.RefObject<HTMLInputElement | null>;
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
    <div className="world-plan-document-navbar" role="group" aria-label="Adventure document actions">
      <input ref={titleInput} aria-label="Adventure title" placeholder="Adventure title" value={title} disabled={titleDisabled}
        onChange={event => onTitleChange(event.target.value)} />
      <SurfaceNavbarIconButton icon="save" label={saving ? "Saving…" : retry ? "Retry save" : "Save Adventure"} title={saved ? saveTitle : undefined}
        disabled={saveDisabled} onClick={onSave} />
    </div>
  );
}
