import { useState } from "react";
import { apiFetch } from "../api/liveTransport";
import { useHostedAuthStatus } from "../auth/HostedAuthGate";
import { OperationDiagnostics, type OperationTrace } from "../planSurface/components/TraceExplorer";

export type Sample = { document_id: string; revision: number; title: string; markdown: string };
type Exchange = { question: string; reply: string; draft: string | null };
type Response = { result: Omit<Exchange, "question"> | null; trace: OperationTrace };
const empty = { project: "", genres: [] as string[], mood: "", influences: "", names: "", unusual: "", avoid: "", paragraph: "" };
type Answers = typeof empty;
const chapters = ["Setting", "Atmosphere", "Details", "Your pitch"];
const genres = ["⚔ High fantasy", "✧ Folklore", "◉ Mystery", "☾ Horror", "☀ Comedy", "⚙ Science fiction", "♥ Romance", "♜ Intrigue"];

function resume(key: string) {
  const fresh = { step: 0, answers: empty };
  try {
    const data = JSON.parse(sessionStorage.getItem(key) || "null");
    if (Number.isInteger(data?.step) && chapters[data.step] && Array.isArray(data.answers.genres)
      && data.answers.genres.every((g: unknown) => typeof g === "string")
      && Object.keys(empty).every(k => k === "genres" || typeof data.answers[k] === "string")) return data as typeof fresh;
  } catch { /* Restricted storage. */ }
  return fresh;
}

export function DirectionWizard({ world, path, sample, text, disabled, apply, start, setBusy }: {
  world: string; path: string; sample?: Sample; text: string; disabled: boolean;
  apply: (value: string) => void; start: boolean; setBusy: (waiting: boolean) => void;
}) {
  const auth = useHostedAuthStatus();
  const key = "buddy:direction:v1:" + JSON.stringify([auth.status, auth.subject, world]);
  const [{step, answers}, setState] = useState(() => resume(key));
  const [mode, setMode] = useState<"guide" | "chat" | null>(start ? "guide" : null);
  const [local, setLocal] = useState(true);
  const [question, ask] = useState("");
  const [history, remember] = useState<Exchange[]>([]);
  const [trace, inspect] = useState<OperationTrace>();
  const [error, warn] = useState("");
  const [waiting, wait] = useState(false);
  const [choice, pick] = useState("");
  const [proposal, propose] = useState<string>();
  const [basis, setBasis] = useState("");
  const selected = sample && choice && sample.markdown.split(/\n\s*\n/).includes(choice)
    ? { document_id: sample.document_id, revision: sample.revision, excerpt: choice } : undefined;
  const started = Object.values(answers).flat().some(value => value.trim());

  function update(fields: Partial<Answers>, page = step, reset = false) {
    const state = { step: page, answers: reset ? empty : {...answers, ...fields} };
    setState(state);
    try {
      if (reset) sessionStorage.removeItem(key);
      else sessionStorage.setItem(key, JSON.stringify(state));
      setLocal(true);
    } catch { setLocal(false); }
  }
  function field(k: Exclude<keyof Answers,"genres">, label: string, hint: string) {
    return <label>{label}<textarea rows={k === "paragraph" ? 5 : 2} value={answers[k]}
      placeholder={hint} onChange={e => update({[k]:e.target.value})}/></label>;
  }
  function chip(label: string, active: boolean, toggle: () => void) {
    return <button key={label} type="button" aria-pressed={active} onClick={toggle}>{label}</button>;
  }

  async function draft() {
    if (disabled || waiting) return;
    const prompt = question.trim() || "Draft my Creative Direction from these answers and examples.";
    wait(true); setBusy(true); warn(""); inspect(undefined);
    try {
      const result = await apiFetch<Response>(path + "/draft", {method: "POST", cache: "no-store",
        body: JSON.stringify({ answers, question: prompt, example: selected, markdown: text, history })});
      if (result.trace?.world_id !== world || result.trace.schema !== "buddy_operation_trace_v1") throw Error();
      inspect(result.trace);
      if (!result.result?.reply) throw Error();
      remember([...history, {question: prompt, ...result.result}]);
      if (result.result.draft) { propose(result.result.draft); setBasis(text); }
      ask(""); setMode("chat");
    } catch { warn("Couldn’t draft this. Check your example and try again. No changes saved."); }
    finally { wait(false); setBusy(false); }
  }

  return <>
    <div className="direction-controls">
      <button type="button" disabled={disabled} aria-expanded={mode === "guide"}
        onClick={() => setMode(mode === "guide" ? null : "guide")}>{mode === "guide" ? "Hide wizard" : started ? "Resume wizard" : "Worldbuilding wizard"}</button>
      <button type="button" disabled={disabled} aria-expanded={mode === "chat"}
        onClick={() => setMode(mode === "chat" ? null : "chat")}>Develop with Buddy</button>
    </div>
    {mode && <fieldset className="direction-guide" disabled={disabled}>
      {mode === "guide" && <>
        <legend>{step+1} / 4 · {chapters[step]}</legend>
        <small>A word is enough. Skip anything. {local ? "Resume in this tab. Answers go to Buddy when you ask." : "Storage unavailable. Keep this open."}</small>
        {step === 0 && <>
          <h3>What are we creating?</h3>
          <div className="choices">{["World","Campaign","One-shot","Story","Other"].map(item =>
            chip(item, answers.project === item, () => update({project: answers.project === item ? "" : item})))}</div>
          <h3>Which genres belong together?</h3>
          <div className="choices">{genres.map(g => {
            const value = g.slice(2), on = answers.genres.includes(value);
            return chip(g, on, () => update({genres: on ? answers.genres.filter(x => x!==value) : [...answers.genres,value]}));
          })}</div>
        </>}
        {step === 1 && <>
          <h3>How should it feel?</h3>
          <div className="choices">{["Cozy","Eerie","Wry","Wild","Tender","Bleak","Luminous"].map(word => {
            const words = answers.mood.split(",").map(w => w.trim()).filter(Boolean), on = words.includes(word);
            return chip(word,on,() => update({mood: (on ? words.filter(w => w!==word) : [...words,word]).join(", ")}));
          })}</div>
          {field("mood","Your own words","Sunlit, unsettling, hopeful")}
          {field("influences","What inspires you?","Books, films, games, art…")}
        </>}
        {step === 2 && <>
          {field("names","What do names sound like here?","A person, a place, a creature…")}
          {field("unusual","What makes it unusual?","The moon is a public utility.")}
          {field("avoid","What should Buddy avoid?","Chosen ones, speeches before a fight…")}
        </>}
        {step === 3 && field("paragraph","Tell me about your World","Give me a paragraph, a sentence or a single image.")}
        <footer>
          {step>0 && <button type="button" onClick={() => update({},step-1)}>← Back</button>}
          {step<3 && <button type="button" onClick={() => update({},step+1)}>Next →</button>}
          <button type="button" onClick={() => setMode(null)}>Pause</button>
          {started && <button type="button" onClick={() => update({},0,true)}>Clear answers</button>}
        </footer>
      </>}
      {(mode === "chat" || step === 3) && <>
        {history.map((h,i) => <div key={i}>
          <p><strong>You</strong> · {h.question}</p><p><strong>Buddy</strong> · {h.reply}</p>
          {h.draft && <details open={i===history.length-1 || h.draft === proposal}><summary>Proposed text</summary><pre>{h.draft}</pre></details>}
        </div>)}
        {proposal && <button type="button" disabled={text !== basis} onClick={() => {
          apply(proposal); propose(undefined); setMode(null);
        }}>{text ? "Replace editor text with draft" : "Use draft in editor"}</button>}
        {proposal && text !== basis && <p>The editor changed. Ask Buddy to revise the new text.</p>}
        {sample && <label>Example from {sample.title}
          <select value={selected?.excerpt ?? ""} onChange={e => pick(e.target.value)}>
            <option value="">No saved example</option>
            {sample.markdown.split(/\n\s*\n/).map((line,i) => line.trim() &&
              <option value={line} key={i}>{line.trim().slice(0,75)}</option>)}
          </select></label>}
        {selected && <pre>{selected.excerpt}</pre>}
        <label>Ask Buddy<textarea rows={2} value={question} onChange={e => ask(e.target.value)}
          placeholder="Keep the humor dry. What would that sound like?"/></label>
        <small>Uses your editor text, wizard answers, selected example and this discussion. Only Save changes the World.</small>
        <footer>
          <button type="button" disabled={!started && !question.trim() && !selected} onClick={draft}>
            {waiting ? "Working…" : question.trim() ? "Ask Buddy" : "Draft direction"}</button>
          <button type="button" onClick={() => setMode(null)}>Back to editor</button>
        </footer>
        {error && <p role="alert">{error}</p>}
        {trace && <OperationDiagnostics trace={trace}/>}
      </>}
    </fieldset>}
  </>;
}
