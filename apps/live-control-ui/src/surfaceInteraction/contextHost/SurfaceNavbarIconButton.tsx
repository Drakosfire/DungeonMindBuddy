import type { ComponentPropsWithRef } from "react";
import "./surfaceNavbar.css";

/** Shared compact authoring actions; owners retain callbacks and admission rules. */
export function SurfaceNavbarIconButton({ icon, label, showLabel = false, visibleLabel, className = "", title, ...props }: Omit<ComponentPropsWithRef<"button">, "children" | "aria-label"> & {
  icon: "toolbox" | "save" | "new" | "import" | "play" | "stop" | "reset" | "move" | "remove" | "trash" | "lookup" | "statblock" | "link" | "image" | "outline" | "history";
  label: string;
  showLabel?: boolean;
  visibleLabel?: string;
}) {
  return <button {...props} type="button" className={`surface-context-action surface-navbar-icon surface-navbar-icon--${icon} ${showLabel ? "surface-navbar-icon--labeled" : ""} ${className}`}
    aria-label={label} title={title ?? label}>
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {icon === "toolbox" ? <path d="M8 7V4h8v3M2 10l2-3h16l2 3v10H2zM2 12h20M7 11v3m10-3v3" />
        : icon === "lookup" ? <><circle cx="10" cy="10" r="5" /><path d="m14 14 5 5" /></>
        : icon === "statblock" ? <><rect x="5" y="3" width="14" height="18" rx="2" /><path d="M9 8h6M9 12h6M9 16h4" /></>
        : icon === "link" ? <><path d="m10 13 4-4m-6 5-1 1a3 3 0 0 0 4 4l3-3a3 3 0 0 0 0-4m2-2 1-1a3 3 0 0 0-4-4l-3 3a3 3 0 0 0 0 4" /></>
        : icon === "image" ? <><rect x="3" y="4" width="18" height="16" rx="2" /><circle cx="8" cy="9" r="1.3" /><path d="m4 17 5-4 3 3 4-5 4 5" /></>
        : icon === "trash" ? <path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5m4-5v5" />
        : icon === "history" ? <path d="M3 4v6h6M3.4 10a9 9 0 1 1 1.2 7M12 7v5l3 2" />
        : icon === "outline" ? <path d="M9 6h10M9 12h10M9 18h10M5 6h.01M5 12h.01M5 18h.01" />
        : icon === "stop" ? <rect x="6" y="6" width="12" height="12" fill="currentColor" stroke="none" />
        : icon === "reset" ? <path d="M4 4v6h6M4.5 10a8 8 0 1 1 1.6 7.8" />
        : icon === "move" ? <g fill="currentColor" stroke="none">{[6,12,18].flatMap(y=>[8,16].map(x=><circle key={`${x}-${y}`} cx={x} cy={y} r="1.5"/>))}</g> : icon === "remove" ? <path d="M5 12h14"/> : icon === "play" ? <path d="m8 4 12 8-12 8Z" fill="currentColor" stroke="none" /> : icon === "new" ? <path d="M12 5v14M5 12h14" /> : icon === "import" ? <path d="M12 3v12M7 8l5-5 5 5M4 15v6h16v-6" /> : <><path d="M4 3h13l4 4v14H3V3h1ZM7 3v6h10V3M7 21v-8h10v8" /><path d="M14 5v2" /></>}
    </svg>
    {showLabel && <span aria-hidden="true">{visibleLabel ?? label}</span>}
  </button>;
}
