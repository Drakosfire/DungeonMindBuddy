import type { VerifiedChange } from "../api/types";
import "./SavedAction.css";

interface Props {
  summary: string | null;
  destinations: readonly {label: string; href: string}[];
  change?: VerifiedChange;
}

export function SavedAction({summary, destinations, change}: Props) {
  return <div className="buddy-saved-action">
    <p>{summary}</p>
    <div className="world-plan-agent-conversation__source-actions">
      {destinations.map(({href, label}) => <a key={href} href={href}>{label}</a>)}
    </div>
    {change && <details>
      <summary>View changes</summary>
      <dl>
        {change.before !== null && <><dt>Before</dt><dd>{change.before}</dd></>}
        <dt>{change.before === null ? "Added" : "After"}</dt>
        <dd>{change.after}</dd>
      </dl>
    </details>}
  </div>;
}
