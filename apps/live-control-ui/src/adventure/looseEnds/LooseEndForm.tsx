import type { FormEvent } from "react";

import type { DecisionAction, LedgerCommand, Thread, ThreadText } from "./looseEndsApi";

export type Editor =
  | { kind: "create" | "split"; newId: string }
  | { kind: "edit" | "attach_evidence" | "merge" }
  | { kind: "decision"; decision: DecisionAction };

export const decisionLabels: Record<DecisionAction, string> = {
  track: "Track", set_aside: "Set aside", dismiss: "Dismiss", close: "Close", reopen: "Reopen",
};

const formLabels = {
  create: "New loose end", edit: "Edit loose end", attach_evidence: "Attach evidence",
  split: "Split loose end", merge: "Merge loose ends",
};

function Fieldset({ legend, prefix, initial }: {
  legend: string; prefix: string; initial?: ThreadText;
}) {
  return <fieldset>
    <legend>{legend}</legend>
    <label>Title<input name={prefix + "title"} defaultValue={initial?.title} required maxLength={300} /></label>
    <label>What needs attention?<textarea name={prefix + "description"} rows={3} defaultValue={initial?.description} maxLength={6000} /></label>
    <label>Actors<input name={prefix + "actors"} defaultValue={initial?.actors} maxLength={300} /></label>
    <label>Scope label<input name={prefix + "scope_label"} defaultValue={initial?.scope_label} maxLength={300}
      placeholder="Campaign or storyline" /></label>
  </fieldset>;
}

function text(fields: FormData, prefix = ""): ThreadText {
  return {
    title: String(fields.get(prefix + "title") ?? ""),
    description: String(fields.get(prefix + "description") ?? ""),
    actors: String(fields.get(prefix + "actors") ?? ""),
    scope_label: String(fields.get(prefix + "scope_label") ?? ""),
  };
}

export function LooseEndForm({ editor, thread, candidates, busy, onSave, onCancel, onDirty }: {
  editor: Editor;
  thread?: Thread;
  candidates: Thread[];
  busy: boolean;
  onSave: (command: LedgerCommand) => void;
  onCancel: () => void;
  onDirty: () => void;
}) {
  const eligible = candidates.filter(item => item.thread_id !== thread?.thread_id && item.status !== "merged");
  const label = editor.kind === "decision" ? decisionLabels[editor.decision] : formLabels[editor.kind];

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const reason = String(fields.get("reason") ?? "");
    if (editor.kind === "create") {
      onSave({ ...text(fields), action: "create", thread_id: editor.newId });
      return;
    }
    if (!thread) return;
    const current = { thread_id: thread.thread_id, version: thread.version };
    switch (editor.kind) {
      case "edit":
        onSave({ ...current, ...text(fields), action: "edit" });
        break;
      case "decision":
        onSave({ ...current, action: editor.decision, reason });
        break;
      case "attach_evidence":
        onSave({ ...current, action: "attach_evidence",
          source_label: String(fields.get("source") ?? ""), excerpt: String(fields.get("excerpt") ?? "") });
        break;
      case "split":
        onSave({ ...current, action: "split", reason, remaining: text(fields), separated: text(fields, "new_"),
          new_thread_id: editor.newId });
        break;
      case "merge": {
        const source = eligible.find(item => item.thread_id === fields.get("source"));
        if (source) onSave({ ...current, action: "merge", reason, source_id: source.thread_id, source_version: source.version });
        break;
      }
    }
  }

  return <form className="loose-ends-form" onSubmit={submit} onChange={onDirty}>
    {editor.kind !== "create" && <h4>{label}</h4>}
    <fieldset disabled={busy}>
      {(editor.kind === "create" || editor.kind === "edit" || editor.kind === "split") &&
        <Fieldset legend={editor.kind === "split" ? "Keep on this loose end" : "Details"} prefix="" initial={thread} />}
      {editor.kind === "split" && <>
        <Fieldset legend="Move to a new loose end" prefix="new_"
          initial={{ title: "", description: "", scope_label: thread?.scope_label ?? "", actors: thread?.actors ?? "" }} />
        <p>Existing evidence stays on the original. Both records link to the split.</p>
      </>}
      {editor.kind === "attach_evidence" && <>
        <label>Source or location<input name="source" required maxLength={300} /></label>
        <label>Excerpt<textarea name="excerpt" required rows={4} maxLength={12000} /></label>
      </>}
      {editor.kind === "merge" && <>
        <label>Merge into {thread?.title} from
          <select name="source" required defaultValue="">
            <option value="">Choose a loose end</option>
            {eligible.map(item => <option key={item.thread_id} value={item.thread_id}>
              {item.title}{item.scope_label && ` · ${item.scope_label}`}
            </option>)}
          </select>
        </label>
        <p>The selected record stays in history. Its evidence carries over to this loose end.</p>
      </>}
      {(editor.kind === "merge" || editor.kind === "split" || editor.kind === "decision") &&
        <label>Reason<textarea name="reason" required={editor.kind === "merge" || editor.kind === "decision" && editor.decision === "close"}
          rows={3} maxLength={6000} /></label>}
      <div className="loose-ends-actions">
        <button type="submit" className="loose-ends-primary">{editor.kind === "edit" ? "Save changes" : editor.kind === "create" ? "Create loose end" : label}</button>
        <button type="button" onClick={onCancel}>Cancel</button>
      </div>
    </fieldset>
  </form>;
}
