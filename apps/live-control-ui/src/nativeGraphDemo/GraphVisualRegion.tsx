import { useState } from "react";
import type { GraphDepiction, VisualEvidenceRegion } from "../api/nativeGraphInspection";
import { useSavedMediaImage } from "../media/useSavedMediaImage";

export function GraphVisualRegion({ depiction, region }: {
  depiction: GraphDepiction;
  region: VisualEvidenceRegion;
}) {
  const [magnified, setMagnified] = useState(false);
  const image = useSavedMediaImage(depiction.asset_id, true, depiction.content_sha256);
  const width = depiction.visual_width;
  const height = depiction.visual_height;
  if (!width || !height || region.left < 0 || region.top < 0
      || region.right > width || region.bottom > height
      || region.right <= region.left || region.bottom <= region.top) {
    return <p role="status">This image region is unavailable.</p>;
  }
  const cropWidth = region.right - region.left;
  const cropHeight = region.bottom - region.top;

  return <figure className="graph-visual-region">
    <figcaption>{region.text}</figcaption>
    <button type="button" aria-pressed={magnified} disabled={!image.url} onClick={() => setMagnified(value => !value)}>
      <span aria-hidden="true">{magnified ? "− " : "+ "}</span>
      {magnified ? "Show whole image" : "Zoom to region"}
    </button>
    {image.url ? <div className="graph-visual-region__view" style={{
      aspectRatio: magnified ? `${cropWidth} / ${cropHeight}` : `${width} / ${height}`,
    }}>
      <img src={image.url} alt={`Original image evidence for ${region.text}`} onError={image.onError} style={magnified ? {
        position: "absolute",
        width: `${100 * width / cropWidth}%`,
        height: `${100 * height / cropHeight}%`,
        left: `${-100 * region.left / cropWidth}%`,
        top: `${-100 * region.top / cropHeight}%`,
      } : undefined} />
      {!magnified && <span aria-hidden="true" className="graph-visual-region__bounds" style={{
        left: `${100 * region.left / width}%`,
        top: `${100 * region.top / height}%`,
        width: `${100 * cropWidth / width}%`,
        height: `${100 * cropHeight / height}%`,
      }} />}
    </div> : <p role="status">{image.status}</p>}
  </figure>;
}
