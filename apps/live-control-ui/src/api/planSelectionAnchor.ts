import type {WorldPlanSelectionAnchorV1} from "./types";

export function exactSelectionAnchor(value: unknown): value is WorldPlanSelectionAnchorV1 {
  const anchor = value as WorldPlanSelectionAnchorV1;
  if (!anchor || typeof anchor !== "object"
    || Object.keys(anchor).sort().join(",") !== "anchor,editor_format,editor_json_sha256,from,head,schema_version,section,to"
    || anchor.schema_version !== "dmb_plan_selection_anchor_v1"
    || anchor.editor_format !== "world-plan-tiptap-json-v1"
    || !/^[0-9a-f]{64}$/.test(anchor.editor_json_sha256)
    || ![anchor.anchor, anchor.head, anchor.from, anchor.to].every((value) =>
      Number.isInteger(value) && value >= 0 && value <= 1_000_000)
    || anchor.anchor === anchor.head
    || anchor.from !== Math.min(anchor.anchor, anchor.head)
    || anchor.to !== Math.max(anchor.anchor, anchor.head)) return false;
  const section = anchor.section;
  if (section !== null && (!section || typeof section !== "object"
    || Object.keys(section).sort().join(",") !== "apply_from,apply_to,id"
    || !/^heading:(0|[1-9][0-9]{0,6}):[1-6]$/.test(section.id)
    || ![section.apply_from, section.apply_to].every((value) =>
      Number.isInteger(value) && value >= 0 && value <= 1_000_000)
    || Number(section.id.split(":")[1]) !== section.apply_from
    || !(section.apply_from <= anchor.from && anchor.to <= section.apply_to))) return false;
  const canonical = JSON.stringify(anchor, (_key, value) => value && typeof value === "object" && !Array.isArray(value)
    ? Object.fromEntries(Object.entries(value).sort(([left], [right]) => left.localeCompare(right)))
    : value);
  return new TextEncoder().encode(canonical).length <= 512;
}
