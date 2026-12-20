import { useState } from "react";

import { interceptPrimaryNavigationClick } from "../chrome/appNavigation";
import { worldScopedSurfaceHref } from "../selectedWorld/worldSelectionNavigation";
import { SurfaceContextAction } from "../surfaceInteraction/contextHost";

export function BuildCopyForPlan({
  worldId, markdown, disabled,
}: { worldId: string; markdown: string; disabled: boolean }) {
  const [status, setStatus] = useState<"idle" | "copying" | "copied" | "error">("idle");

  async function copySavedPage() {
    setStatus("copying");
    try {
      await navigator.clipboard.writeText(markdown);
      setStatus("copied");
    } catch {
      setStatus("error");
    }
  }

  return <>
    <SurfaceContextAction
      disabled={disabled || status === "copying"}
      title={disabled ? "Save the page before copying it into an Adventure." : "Copy this saved page as Markdown."}
      onClick={() => void copySavedPage()}
    >Copy for Adventure</SurfaceContextAction>
    {!disabled && status === "copied" ? <span role="status">
      Page copied. <a href={worldScopedSurfaceHref("/adventure", worldId)} onClick={interceptPrimaryNavigationClick}>Open Adventure</a>, choose New Adventure, then paste the Markdown.
    </span> : null}
    {!disabled && status === "error" ? <span role="alert">
      Could not copy the page. Try again or select and copy the passage in Build.
    </span> : null}
  </>;
}
