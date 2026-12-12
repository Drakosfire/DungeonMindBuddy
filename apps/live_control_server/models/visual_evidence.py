"""Image-reader output bound to the displayed raster of one immutable original."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


MAX_VISUAL_REGIONS = 32
READER_VERSION = "visual-evidence-v1"

Coordinate = Annotated[int, Field(ge=0, le=1000)]
EvidenceText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]


class VisualRegionCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    kind: Literal["visible_text", "observation"]
    text: EvidenceText
    left: Coordinate
    top: Coordinate
    right: Coordinate
    bottom: Coordinate

    @model_validator(mode="after")
    def has_area(self):
        if self.left >= self.right or self.top >= self.bottom:
            raise ValueError("A visual region must have positive area.")
        return self


class VisualReadingCandidates(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    regions: list[VisualRegionCandidate] = Field(max_length=MAX_VISUAL_REGIONS)


def visual_pixel_regions(reading: VisualReadingCandidates, *, width: int, height: int) -> list[dict]:
    """Express normalized bounds as half-open pixels in the original display orientation."""
    if width <= 0 or height <= 0:
        raise ValueError("The image dimensions must be positive.")
    results = []
    seen = set()
    for region in reading.regions:
        left = region.left * width // 1000
        top = region.top * height // 1000
        right = (region.right * width + 999) // 1000
        bottom = (region.bottom * height + 999) // 1000
        signature = (region.kind, region.text, left, top, right, bottom)
        if signature in seen:
            continue
        seen.add(signature)
        results.append({
            "kind": region.kind,
            "text": region.text,
            "left": left,
            "top": top,
            "right": right,
            "bottom": bottom,
        })
    return results
