import { useState } from "react";

import { downloadBlob } from "../../shared/downloadBlob";

export function DownloadSavedPlan({
  title, markdown, disabled,
}: { title: string; markdown: string; disabled: boolean }) {
  const [status, setStatus] = useState<"idle" | "downloaded" | "error">("idle");

  function download() {
    const filename = title.replace(/[^\p{L}\p{N} _-]/gu, "-").trim().slice(0, 100) || "Plan";
    try {
      downloadBlob(new Blob([markdown], { type: "text/markdown;charset=utf-8" }), `${filename}.md`);
      setStatus("downloaded");
    } catch {
      setStatus("error");
    }
  }

  return <>
    <button
      type="button"
      disabled={disabled}
      title={disabled ? "Save the Plan before downloading it." : "Download the saved Plan as a Markdown file."}
      onClick={download}
    >Download Plan</button>
    {!disabled && status === "downloaded" ? <span role="status">
      To use this file in another World, paste its text into a new Plan in Markdown view. Check any links to the original World.
    </span> : null}
    {!disabled && status === "error" ? <span role="alert">Could not download the Plan. Try again.</span> : null}
  </>;
}
