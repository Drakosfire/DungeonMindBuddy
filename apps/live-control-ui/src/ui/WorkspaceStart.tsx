import { useId, type ReactNode } from "react";
import { adventureHref } from "../chrome/appNavigation";
import "./WorkspaceStart.css";

export const starts = {
  build: ["Build", "Start with a page", "Write the moment the party arrives. What do they notice, and what can they do?"],
  plan: ["Adventure · Prep", "Prepare an opening scene", "Decide where the adventure begins and give the party a choice to make."],
  play: ["Adventure · Run", "Start at the table", "Choose a prepared adventure to run its first scene."],
  graph: ["Graph", "Start with a connection", "Think of a person and a place they care about. Connect them as your World takes shape."],
  ingest: ["Ingest", "Start with your notes", "Bring in a page of adventure notes to review the people, places and connections it describes."],
  combat: ["Combat Tracker", "Prepare an encounter", "Start with the characters and creatures that will take part in the encounter."],
} as const;

export type WorkspaceStartRoute = keyof typeof starts;

export function workspaceStartHref(route: WorkspaceStartRoute): string {
  return route === "plan" ? adventureHref("prep") : route === "play" ? adventureHref("run") : `/${route}`;
}

export function isWorkspaceStartRoute(route: string): route is WorkspaceStartRoute {
  return Object.prototype.hasOwnProperty.call(starts, route);
}

export function WorkspaceStart({ route, children, status, focusTarget }: {
  route: WorkspaceStartRoute;
  children: ReactNode;
  status?: string;
  focusTarget?: string;
}) {
  const id = useId();
  const [surface, title, prompt] = starts[route];
  return (
    <main className="workspace-start" aria-labelledby={id} id={focusTarget} tabIndex={focusTarget ? -1 : undefined}>
      <p className="workspace-start__surface">{surface}</p>
      <h1 id={id}>{title}</h1>
      <p>{prompt}</p>
      {status && <p className="workspace-start__status" role="status">{status}</p>}
      <div className="workspace-start__actions">{children}</div>
    </main>
  );
}
