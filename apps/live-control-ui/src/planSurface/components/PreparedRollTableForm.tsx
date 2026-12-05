import { useState } from "react";
import "./PreparedRollTableForm.css";

type TableDraft = { title: string; sides: number; rows: { through: number; outcome: string }[] };

export function PreparedRollTableForm({ onInsert, onCancel }: {
  onInsert: (draft: TableDraft) => void;
  onCancel: () => void;
}) {
  const [rows, setRows] = useState([1, 2, 3, 4]);
  const [error, setError] = useState("");
  return <form aria-label="Insert roll table" className="plan-prepared-roll-form" onSubmit={event => {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    try {
      onInsert({
        title: String(values.get("title") ?? ""),
        sides: Number(values.get("sides")),
        rows: rows.map(id => ({
          through: Number(values.get(`through-${id}`)),
          outcome: String(values.get(`outcome-${id}`) ?? ""),
        })),
      });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not insert the roll table.");
    }
  }}>
    <h2>Insert roll table</h2>
    <p>Each outcome starts on the next roll after the previous row and includes its ending roll.</p>
    <label>Table name <input name="title" autoFocus required maxLength={160} /></label>
    <label>Die sides <input type="number" name="sides" min={2} defaultValue={4} required /></label>
    <ol>{rows.map((id, index) => <li key={id}>
      <label>Through roll <input aria-label={`Through roll for row ${index + 1}`} type="number"
        name={`through-${id}`} min={1} defaultValue={index + 1} required /></label>
      <label>Outcome <input aria-label={`Outcome for row ${index + 1}`} name={`outcome-${id}`} maxLength={600} required /></label>
      {rows.length > 1 && <button type="button" aria-label={`Remove row ${index + 1}`}
        onClick={() => setRows(rows.filter(row => row !== id))}>Remove row</button>}
    </li>)}</ol>
    <button type="button" onClick={() => setRows([...rows, Math.max(...rows) + 1])}>Add row</button>
    <button type="submit">Insert table</button>
    <button type="button" onClick={onCancel}>Cancel</button>
    {error && <p role="alert">{error}</p>}
  </form>;
}
