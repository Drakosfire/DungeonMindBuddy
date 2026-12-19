import type { ElementUse, RuleElement_Input as Rule } from "../contracts/dungeonbuddy-statblocks-v1/client";
import type { EditableStatblockDefinition as Definition } from "./editor/statblockEditorState";

// V1 has a fixed CR table. Keep the authored rating in an explicit manual
// trait so the same definition can be validated, saved and opened again.
export const marker = "buddy_homebrew_cr";
export const ratings = ["0", "1/8", "1/4", "1/2", ...Array.from({ length: 30 }, (_, i) => String(i + 1))];
export function referenceRatings(bonus: number | null) {
  if (bonus == null || bonus < 2 || bonus > 9) return ratings;
  return ratings.filter((r) => 2 + Math.floor(Math.max(0, Number(r.split("/")[0]) - 1) / 4) === bonus);
}
export function suggestedRating({ rating, proficiency_bonus }: Definition["challenge"]) {
  const options = referenceRatings(proficiency_bonus);
  const numeric = (value: string) => {
    const [n, d = "1"] = value.split("/");
    return Number(n) / Number(d);
  };
  const target = numeric(rating.trim().replace(/^CR\s*/i, ""));
  return options.reduce(
    (best, r) => (Math.abs(numeric(r) - target) < Math.abs(numeric(best) - target) ? r : best),
    options[0],
  );
}
export function homebrewTrait(d: Definition) {
  return d.rule_elements.find(
    (e) =>
      e.key === marker &&
      e.section === "trait" &&
      e.mechanic.kind === "human_adjudicated" &&
      e.tags?.includes("homebrew_cr"),
  );
}

export function manualBonus(d: Definition) {
  const bonus = d.challenge.proficiency_bonus;
  if (bonus != null) return bonus < 2 || bonus > 9 ? bonus : null;
  const saved = homebrewTrait(d)?.summary?.match(/^Homebrew PB \+(\d+)$/);
  return saved ? Number(saved[1]) : null;
}

export function nestedActions(d: Definition) {
  const rules = new Map(d.rule_elements.map((e) => [e.key, e]));
  return d.rule_elements.filter((e) => {
    const m = e.mechanic;
    return (
      m.kind === "multiattack" &&
      m.sequences.every((s) => s.element_key !== e.key && rules.has(s.element_key)) &&
      m.sequences.some((s) => rules.get(s.element_key)?.mechanic.kind === "multiattack")
    );
  });
}

// Adjudication tags are set-like on the server. Number the steps so the
// manual instructions retain their order and repeated uses on a round trip.
function manual(rule: Rule): Rule {
  if (rule.mechanic.kind !== "multiattack") return rule;
  const steps = rule.mechanic.sequences.map(
    (s, i) =>
      `${i + 1}. ${s.count} × ${s.element_key}` + (s.choice_group == null ? "" : " · " + s.choice_group),
  );
  return {
    ...rule,
    automation_support: "manual",
    mechanic: {
      kind: "human_adjudicated",
      adjudication_tags: [`Homebrew multiattack · ${rule.automation_support}`, ...steps],
    },
  };
}

function restore(rule: Rule): Rule {
  if (rule.mechanic.kind !== "human_adjudicated") return rule;
  const tags = rule.mechanic.adjudication_tags ?? [];
  const prefix = "Homebrew multiattack · ";
  const support = tags.find((t) => t.startsWith(prefix))?.slice(prefix.length);
  if (support !== "full" && support !== "partial" && support !== "manual") return rule;
  const sequences: ElementUse[] = [];
  for (const t of tags.filter((t) => !t.startsWith(prefix)).sort((a, b) => parseInt(a) - parseInt(b))) {
    const match = /^(\d+)\. (\d+) × ([a-z][a-z0-9_]*)(?: · ([\s\S]*))?$/.exec(t);
    if (!match || Number(match[1]) !== sequences.length + 1) return rule;
    sequences.push({ count: Number(match[2]), element_key: match[3], choice_group: match[4] ?? null });
  }
  if (!sequences.length) return rule;
  return { ...rule, automation_support: support, mechanic: { kind: "multiattack", sequences } };
}

export function toggleHomebrew<D extends Definition>(d: D): D {
  const trait = homebrewTrait(d);
  const pb = manualBonus(d);
  if (trait)
    return {
      ...d,
      challenge: {
        ...d.challenge,
        rating: trait.rules_text,
        proficiency_bonus: pb ?? d.challenge.proficiency_bonus,
      },
      rule_elements: d.rule_elements.filter((e) => e !== trait).map(restore),
    };
  const rating = suggestedRating(d.challenge);
  if (!rating || d.rule_elements.some((e) => e.key === marker)) return d;
  const nested = new Set(nestedActions(d));
  const cr: Rule = {
    key: marker,
    name: "Homebrew challenge rating",
    section: "trait",
    activation: { kind: "passive" },
    usage: { kind: "manual" },
    tags: ["homebrew_cr"],
    summary: pb == null ? null : `Homebrew PB +${pb}`,
    rules_text: d.challenge.rating,
    automation_support: "manual",
    mechanic: { kind: "human_adjudicated" },
  };
  return {
    ...d,
    challenge: {
      ...d.challenge,
      rating,
      proficiency_bonus: pb == null ? d.challenge.proficiency_bonus : null,
    },
    rule_elements: [...d.rule_elements.map((e) => (nested.has(e) ? manual(e) : e)), cr],
  };
}

export function displayedBonus(d: Definition) {
  return d.challenge.proficiency_bonus ?? manualBonus(d);
}

// An explicitly supplied off-table bonus is resolved for review, even though
// V1 cannot use it for automatic derivations.
export function changeBonus<D extends Definition>(d: D, bonus: number | null): D {
  const trait = homebrewTrait(d);
  const challenge = { ...d.challenge, proficiency_bonus: bonus };
  if (!trait) return { ...d, challenge };
  const manualPB = bonus != null && (bonus < 2 || bonus > 9);
  return {
    ...d,
    challenge: {
      ...challenge,
      rating: suggestedRating(challenge),
      proficiency_bonus: manualPB ? null : bonus,
    },
    rule_elements: d.rule_elements.map((e) =>
      e === trait ? { ...e, summary: manualPB ? `Homebrew PB +${bonus}` : null } : e,
    ),
  };
}
