import "./DurableSaveStatus.css";

export type DurableSaveState = "checking" | "saving" | "unsaved" | "saved" | "draft" | "needs-attention";

const LABELS: Record<DurableSaveState, string> = {
  checking: "Checking save status",
  saving: "Saving",
  unsaved: "Unsaved changes",
  saved: "Saved",
  draft: "Draft on this device",
  "needs-attention": "Save needs attention",
};

function parsedTimestamp(value: string | null): Date | null {
  if (!value) return null;
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

function formatTimestamp(value: Date): string {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(value);
}

export function DurableSaveStatus({
  state,
  savedAt,
  compact = false,
  focusable = true,
}: {
  state: DurableSaveState;
  savedAt: string | null;
  compact?: boolean;
  focusable?: boolean;
}) {
  const timestamp = parsedTimestamp(savedAt);
  const label = state === "saved" && !timestamp ? "Saved time unavailable" : LABELS[state];
  const showLastSaved = state !== "saved" && timestamp !== null;

  return (
    <span className="durable-save-status" role="status" data-save-state={state} data-compact={compact || undefined}
      tabIndex={focusable ? 0 : undefined} title={timestamp ? `${label} · ${showLastSaved ? "Last saved " : ""}${formatTimestamp(timestamp)}` : label}>
      {compact && state === "saved" && <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
        strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M4 3h13l4 4v14H3V3h1ZM7 3v6h10V3M7 21v-8h10v8M14 5v2" />
      </svg>}
      <span className="durable-save-status__label">{label}</span>
      {timestamp ? (
        <time className="durable-save-status__time" dateTime={timestamp.toISOString()}>
          {showLastSaved ? "Last saved " : ""}{formatTimestamp(timestamp)}
        </time>
      ) : null}
    </span>
  );
}
