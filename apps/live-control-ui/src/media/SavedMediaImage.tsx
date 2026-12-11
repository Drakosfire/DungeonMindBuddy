import { useContext, useEffect, useRef, useState } from "react";
import { DocumentImageContext } from "../documentReference/documentImageContext";
import { useSavedMediaImage } from "./useSavedMediaImage";
import "../tiptap/extensions/MediaImageNode.css";

/** Reading collapse is local to this occurrence; it never edits authored state. */
export function SavedMediaImage({ assetId, alt, width = 100, collapsed = false }: {
  assetId: string; alt: string; width?: number; collapsed?: boolean;
}) {
  const inspect = useContext(DocumentImageContext);
  const holder = useRef<HTMLSpanElement>(null);
  const [nearViewport, setNearViewport] = useState(false);
  const [isCollapsed, setCollapsed] = useState(collapsed);
  useEffect(() => {
    if (!inspect || isCollapsed || nearViewport) return;
    const element = holder.current;
    if (!element || typeof IntersectionObserver === "undefined") {
      setNearViewport(true);
      return;
    }
    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) {
        setNearViewport(true);
        observer.disconnect();
      }
    }, { rootMargin: "120px" });
    observer.observe(element);
    return () => observer.disconnect();
  }, [inspect, isCollapsed, nearViewport]);
  const image = useSavedMediaImage(assetId, !inspect || nearViewport);
  const url = image.url;
  return <span ref={holder} className="document-media-image" data-inspectable={Boolean(inspect)} style={{ width: `${width}%` }}>
    <span className="document-media-image__toolbar">
      <span className="document-media-image__title" title={alt}>{alt || "Image"}</span>
      <button type="button" aria-label={`${isCollapsed ? "Expand" : "Collapse"} image: ${alt || "Image"}`}
        aria-expanded={!isCollapsed} onClick={() => setCollapsed(value => !value)}>
        {isCollapsed ? "Expand" : "Collapse"}
      </button>
      {inspect && !isCollapsed && <button type="button"
        aria-label={`Inspect image: ${alt || "Image"}`}
        disabled={!url}
        onClick={event => {
          if (url) inspect({ src: url, alt, assetId }, event.currentTarget);
        }}>↗</button>}
    </span>
    <span className="document-media-image__body" hidden={isCollapsed}>
      {image.url ? <img src={image.url} alt={alt} draggable={false} loading="lazy" onError={image.onError} />
        : <span role="status">{image.status}
          {inspect && image.status.startsWith("Image unavailable") &&
            <button type="button" onClick={image.retry}>Retry image</button>}
        </span>}
    </span>
  </span>;
}
