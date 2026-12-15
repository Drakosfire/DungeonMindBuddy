import type { NativeGraphNode } from "./nativeGraphDemoApi";

const DISPLAY_KINDS: Readonly<Record<string, string>> = {
  "dnd5e:npc": "npc",
  "dnd5e:pc": "pc",
  "dnd5e:creature": "creature",
  "dnd5e:player_character": "pc",
  "dnd5e:item": "item",
  "dungeonbuddy:item": "item",
  "dnd5e:event": "event",
  "dungeonbuddy:event": "event",
  "dnd5e:location": "location",
  "dungeonbuddy:character": "character (role unspecified)",
  "dungeonbuddy:session_beat": "session beat",
};

/** Read-only labels, never a source for create kinds or identity decisions. */
export function nativeGraphPresentation(node: NativeGraphNode): {
  displayName: string;
  displayKind: string;
  recordedNames: readonly string[];
  classificationTerms: readonly string[];
} {
  // Code-unit sorting is deterministic and retains case/spacing distinctions.
  const recordedNames = [...new Set(node.presentation?.recorded_names ?? [])].sort();
  const classificationTerms = [...new Set(node.presentation?.classification_terms ?? [])].sort();
  const visibleNames = recordedNames.filter((name) => name.trim().length > 0);
  const displayName = visibleNames.length === 0 ? node.name
    : visibleNames.slice(0, 2).join(" / ") + (visibleNames.length > 2 ? ` (+${visibleNames.length - 2} more)` : "");
  const displayKind = nativeGraphDisplayKind(node);
  return { displayName, displayKind, recordedNames, classificationTerms };
}

export function nativeGraphDisplayKind(node: NativeGraphNode): string {
  return node.presentation ? displayClassification(node.presentation.classification_terms) : node.kind;
}

export function displayClassification(terms: readonly string[]): string {
  if (terms.length === 0) return "object (classification unspecified)";
  const term = terms[0]!;
  for (let i = 1; i < terms.length; i++) {
    if (terms[i] !== term) return "object (mixed classifications)";
  }
  return Object.hasOwn(DISPLAY_KINDS, term) ? DISPLAY_KINDS[term]! : "object (unsupported classification)";
}
