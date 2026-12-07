import { AppChrome } from "../chrome/AppChrome";
import { RunWorkspace } from "./PlaySurfacePage";

export function PlaySurfacePage() {
  return <AppChrome activeRoute="play"><RunWorkspace /></AppChrome>;
}
