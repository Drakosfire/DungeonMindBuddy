import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import { markRecoveryStartup } from "./agentInteraction/recoveryStartupTiming";
import "./styles.css";

if (new URLSearchParams(window.location.search).get("surfaceTiming") === "1") {
  void import("./ui/surfaceResourceTiming").then(module => module.installSurfaceResourceTiming());
}
markRecoveryStartup("Application render requested");
createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
