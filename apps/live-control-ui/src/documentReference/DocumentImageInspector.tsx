import { useRef, useState } from 'react';
import './documentImageInspector.css';

const zoomLevels = [1, 1.5, 2, 3, 4];

/** The document window owns Back and the saved image's authorized URL. */
export function DocumentImageInspector({ src, alt, onUnavailable }: {
  src: string;
  alt: string;
  onUnavailable: () => void;
}) {
  const [level, setLevel] = useState(0);
  const viewport = useRef<HTMLDivElement>(null);
  const drag = useRef<{ id: number; x: number; y: number; left: number; top: number } | null>(null);
  const pan = (left: number, top: number) => {
    const box = viewport.current;
    if (!box) return;
    box.scrollLeft += left;
    box.scrollTop += top;
  };
  const reset = () => {
    setLevel(0);
    if (viewport.current) { viewport.current.scrollLeft = 0; viewport.current.scrollTop = 0; }
  };
  return <div className="document-image-inspector">
    <div className="document-image-inspector__controls">
      <button type="button" aria-label="Zoom out" disabled={!level} onClick={() => setLevel(level - 1)}>−</button>
      <output aria-label="Image zoom">{zoomLevels[level] * 100}%</output>
      <button type="button" aria-label="Zoom in" disabled={level === zoomLevels.length - 1} onClick={() => setLevel(level + 1)}>+</button>
      <button type="button" onClick={reset}>Reset view</button>
    </div>
    <div ref={viewport} className="document-image-inspector__viewport"
      aria-label={alt ? `Inspect image: ${alt}. Arrow keys pan.` : 'Inspect image. Arrow keys pan.'}
      role="region" tabIndex={0} data-zoomed={level > 0}
      onKeyDown={event => {
        const shifts = { ArrowLeft: [-80, 0], ArrowRight: [80, 0], ArrowUp: [0, -80], ArrowDown: [0, 80] };
        const shift = shifts[event.key as keyof typeof shifts];
        if (!shift) return;
        event.preventDefault();
        pan(shift[0], shift[1]);
      }}
      onPointerDown={event => {
        if (!level || event.button !== 0 || event.pointerType === 'touch') return;
        const box = event.currentTarget;
        drag.current = { id: event.pointerId, x: event.clientX, y: event.clientY, left: box.scrollLeft, top: box.scrollTop };
        box.setPointerCapture(event.pointerId);
      }}
      onPointerMove={event => {
        const start = drag.current;
        if (start?.id !== event.pointerId) return;
        event.currentTarget.scrollLeft = start.left + start.x - event.clientX;
        event.currentTarget.scrollTop = start.top + start.y - event.clientY;
      }}
      onLostPointerCapture={() => { drag.current = null; }}>
      <img src={src} alt={alt} draggable={false} onError={onUnavailable}
        style={{ width: `${zoomLevels[level] * 100}%`, maxBlockSize: `${zoomLevels[level] * 65}dvh` }} />
    </div>
  </div>;
}
