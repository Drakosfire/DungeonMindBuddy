import type { Claim } from "./graphPaths";

// A navigation label for one event. It never joins identities or changes inventory.
export function handoffPhrase(c: Claim): string | undefined {
  if (c.kind !== "event" || c.semantic?.rule !== "preserve_event_roles"
    || !["observed", "reported"].includes(c.standing ?? "")
    || !/^(?:completed|gift|payment|transfer|supplied|(?:observed )?handoff|(?:instruction and )?handover)$/i.test(c.modality ?? "")
    || !c.roles.some(([, role]) => role === "actor")
    || !c.roles.some(([, role]) => role === "target")) return;

  const match = /^(?:(?:gives|hands) (.+) to|leaves (.+) with)$/i.exec(c.predicate ?? "");
  const phrase = match?.[1] ?? match?.[2];
  if (!phrase || !/^[\p{L}\d'-]+(?: [\p{L}\d'-]+){0,5}$/u.test(phrase)
    || /\b(?:no|not|never|without|and|or|of|to|with|if|promised|imaginary|fake|illusory|for|about|from|any|their|nothing)\b/i.test(phrase)) return;
  if (/(?:^| )(?:gold|silver|copper|supplies|badges|(?:coin|gem|ring|necklace|amulet|charm|key|scroll|book|letter|map|deed|sword|shield|dagger|arrow|dart|potion|flask|ration|mushroom|tool|token|bag)s?)$/i.test(phrase)) return phrase;
}
