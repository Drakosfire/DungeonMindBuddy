import type { ReactNode } from "react";


export type MarkdownEditorToolAction = {
  id: string;
  label: string;
  eyebrow?: string;
  onClick: () => void;
  disabled?: boolean;
  disabledReason?: string;
  pressed?: boolean;
};

export type MarkdownEditorToolSection = {
  id: string;
  title: string;
  defaultOpen?: boolean;
  actions: MarkdownEditorToolAction[];
  panel?: ReactNode;
};

export type MarkdownEditorToolbarModel = {
  pinnedActions?: MarkdownEditorToolAction[];
  sections?: MarkdownEditorToolSection[];
};

export function MarkdownEditorToolbar({
  model,
  hiddenSections,
  "aria-label": ariaLabel = "Markdown editor toolbar",
}: {
  model: MarkdownEditorToolbarModel;
  hiddenSections?: readonly string[];
  "aria-label"?: string;
}) {
  const pinned = model.pinnedActions ?? [];
  const sections = model.sections?.filter(section => !hiddenSections?.includes(section.id)) ?? [];

  if (!pinned.length && !sections.length) return null;

  return (
    <div className="markdown-editor-toolbar" aria-label={ariaLabel} data-testid="markdown-editor-toolbar">
      {pinned.length > 0 ? (
        <div className="markdown-editor-toolbar__pinned" role="group" aria-label="Pinned actions">
          {pinned.map((action) => (
            <button
              key={action.id}
              type="button"
              onClick={action.onClick}
              disabled={action.disabled}
              aria-pressed={action.pressed}
            >
              {action.eyebrow ? <span>{action.eyebrow}</span> : null}
              <strong>{action.label}</strong>
            </button>
          ))}
        </div>
      ) : null}
      {sections.map((section) => (
        <details key={section.id} className="markdown-editor-toolbar__section" open={section.defaultOpen}>
          <summary>{section.title}</summary>
          <div className="markdown-editor-toolbar__actions">
            {section.actions.map((action) => (
              <button
                key={action.id}
                type="button"
                onClick={action.onClick}
                disabled={action.disabled}
                aria-pressed={action.pressed}
              >
                {action.eyebrow ? <span>{action.eyebrow}</span> : null}
                <strong>{action.label}</strong>
              </button>
            ))}
          </div>
          {section.panel}
        </details>
      ))}
    </div>
  );
}
