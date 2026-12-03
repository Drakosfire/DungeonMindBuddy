import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import { markRecoveryStartup } from "./agentInteraction/recoveryStartupTiming";
import "./styles.css";

markRecoveryStartup("Application render requested");
createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
