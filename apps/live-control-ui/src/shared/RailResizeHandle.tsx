import { useLayoutEffect, useRef, useState } from "react";
import "./railResizeHandle.css";

export function RailResizeHandle({ label, owner, property, edge = "right", min = 144, max = 360, fraction = .32, track }: {
  label: string;
  owner: string;
  property: string;
  edge?: "left" | "right";
  min?: number;
  max?: number;
  fraction?: number;
  track?: string;
}) {
  const drag = useRef<{ x: number; width: number } | null>(null);
  const handleRef = useRef<HTMLDivElement>(null);
  const [measurement, setMeasurement] = useState({ width: min, limit: max });
  const limit = (layout: HTMLElement) => Math.min(max, Math.floor(layout.clientWidth * fraction) || max);
  const direction = edge === "right" ? 1 : -1;
  const trackElement = (handle: HTMLElement) => track ? handle.closest<HTMLElement>(track) : handle.parentElement;
  const currentWidth = (handle: HTMLElement) => trackElement(handle)?.getBoundingClientRect().width ?? min;
  const resize = (handle: HTMLElement, requested: number) => {
    const layout = handle.closest<HTMLElement>(owner);
    if (!layout) return;
    const available = limit(layout);
    const next = Math.round(Math.min(available, Math.max(Math.min(min, available), requested)));
    layout.style.setProperty(property, `${next}px`);
    setMeasurement({ width: next, limit: available });
  };
  useLayoutEffect(() => {
    const handle = handleRef.current;
    const layout = handle?.closest<HTMLElement>(owner);
    if (!handle || !layout || !handle.parentElement) return;
    const measure = () => setMeasurement({ width: Math.round(currentWidth(handle)) || min, limit: limit(layout) });
    measure();
    const observer = typeof ResizeObserver === "function" ? new ResizeObserver(measure) : null;
    observer?.observe(layout);
    const rail = trackElement(handle);
    if (rail) observer?.observe(rail);
    return () => observer?.disconnect();
  }, [owner, min, max, fraction, track]);
  return <div ref={handleRef} className="rail-resize-handle" data-edge={edge}
    role="separator" aria-orientation="vertical" aria-label={label}
    aria-valuemin={Math.min(min, measurement.limit)} aria-valuemax={measurement.limit} aria-valuenow={measurement.width} tabIndex={0}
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
