import { useRef, useState } from "react";
import "./railResizeHandle.css";

export function RailResizeHandle({ label, owner, property, edge = "right", min = 144, max = 360 }: {
  label: string;
  owner: string;
  property: string;
  edge?: "left" | "right";
  min?: number;
  max?: number;
}) {
  const drag = useRef<{ x: number; width: number } | null>(null);
  const [width, setWidth] = useState<number>();
  const direction = edge === "right" ? 1 : -1;
  const currentWidth = (handle: HTMLElement) => handle.parentElement?.getBoundingClientRect().width ?? min;
  const resize = (handle: HTMLElement, requested: number) => {
    const layout = handle.closest<HTMLElement>(owner);
    if (!layout) return;
    const available = Math.min(max, Math.max(min, layout.clientWidth * .4 || max));
    const next = Math.round(Math.min(available, Math.max(min, requested)));
    layout.style.setProperty(property, `${next}px`);
    setWidth(next);
  };
  return <div className="rail-resize-handle" data-edge={edge}
    role="separator" aria-orientation="vertical" aria-label={label}
    aria-valuemin={min} aria-valuemax={max} aria-valuenow={width} tabIndex={0}
    onFocus={event => setWidth(Math.round(currentWidth(event.currentTarget)))}
    onPointerDown={event => {
      if (event.button !== 0) return;
      event.preventDefault();
      event.currentTarget.focus();
      drag.current = { x: event.clientX, width: currentWidth(event.currentTarget) };
      event.currentTarget.setPointerCapture(event.pointerId);
    }}
    onPointerMove={event => {
      if (drag.current) resize(event.currentTarget, drag.current.width + (event.clientX - drag.current.x) * direction);
    }}
    onLostPointerCapture={() => { drag.current = null; }}
    onKeyDown={event => {
      const delta = event.key === "ArrowLeft" ? -16 : event.key === "ArrowRight" ? 16 : 0;
      if (!delta && event.key !== "Home" && event.key !== "End") return;
      event.preventDefault();
      resize(event.currentTarget, event.key === "Home" ? min : event.key === "End" ? max : currentWidth(event.currentTarget) + delta * direction);
    }}
  />;
}
