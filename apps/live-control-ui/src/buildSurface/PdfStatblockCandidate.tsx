import {useMemo, useState} from "react";
import type {PdfLocator} from "../api/retainedPdfRegions";

const abilities = ["STR", "DEX", "CON", "INT", "WIS", "CHA"];

function normalizeExtractedText(text: string): string {
  return text
    .replace(/<\/(?:td|th)\s*>\s*(?=<(?:td|th)\b)/gi, "\t")
    .replace(/<\/(?:td|th)\s*>/gi, "\t")
    .replace(/<\/tr\s*>/gi, "\n")
    .replace(/<br\s*\/?>/gi, "\n")
    .replace(/<[^>]*>/g, " ")
    .replace(/&nbsp;|&#160;/gi, " ")
    .replace(/&amp;/gi, "&")
    .replace(/&lt;/gi, "<")
    .replace(/&gt;/gi, ">")
    .replace(/\n[ \t]*\n/g, "\n");
}

function readAbilityScores(text: string): string[] {
  const rows = [...text.matchAll(/^[ 	]*STR[ 	]+DEX[ 	]+CON[ 	]+INT[ 	]+WIS[ 	]+CHA[ 	]*\r?\n(?:[ \t]*\r?\n)?([ 	0-9()+-]+)$/gim)];
  if (rows.length !== 1) return [];
  const row = rows[0][1].trim();
  const scoredCells = /([0-9](?:[ \t]*[0-9])*)[ \t]*\([ \t]*[+-]?[0-9]+[ \t]*\)/g;
  const cells = [...row.matchAll(scoredCells)];
  const scores = cells.length > 0
    ? (row.replace(scoredCells, "").trim() ? [] : cells.map(cell => cell[1].replace(/[ \t]/g, "")))
    : row.split(/[ \t]+/);
  return scores.length === abilities.length && scores.every(score => /^\d+$/.test(score)) ? scores : [];
}

function readRulesSections(text: string) {
  const heading = /^[ \t]*(Traits|Actions|Bonus Actions|Reactions|Legendary Actions|Regional Effects|Lair Actions(?: \(Cont\.\))?)[ \t]*$/gim;
  const headings = [...text.matchAll(heading)];
  return headings.flatMap((match, index) => {
    const start = match.index + match[0].length;
    const end = headings[index + 1]?.index ?? text.length;
    const body = text.slice(start, end).trim();
    return body ? [{ title: match[1], body }] : [];
  });
}

function looksLikePdfStatblock(text: string): boolean {
  return /^\s*Armor Class\s*:?[ \t]*\d/im.test(text)
    || /^\s*Hit Points\s*:?[ \t]*\d/im.test(text)
    || /^\s*STR\s+DEX\s+CON\s+INT\s+WIS\s+CHA\s*$/im.test(text);
}

function parseFields(text: string) {
  const armor = Array.from(text.matchAll(/^[ \t]*Armor Class[ \t]*:?[ \t]*(\d(?:[ \t]*\d)*)/gim));
  const hp = Array.from(text.matchAll(/^[ \t]*Hit Points[ \t]*:?[ \t]*(\d(?:[ \t]*\d)*)(?:[ \t]*\(([ \t]*\d(?:[ \t]*\d)*[ \t]*d[ \t]*\d(?:[ \t]*\d)*(?:[ \t]*[+−-][ \t]*\d(?:[ \t]*\d)*)?[ \t]*)\))?/gim));
  if (armor.length !== 1 || hp.length !== 1) return;
  const scores = readAbilityScores(text);
  if (!scores.length) return;
  const lines = text.split(/\r?\n/).map(line => line.trim()).filter(Boolean);
  const armorIndex = lines.findIndex(line => /^Armor Class\s*:?[ \t]*\d/i.test(line));
  const creatureType = /^(\w+)\b.+,\s*[^,]+$/i;
  const sizes = ["tiny", "small", "medium", "large", "huge", "gargantuan"];
  const typeLines = lines.slice(0, Math.max(0, armorIndex)).filter(line => {
    const size = creatureType.exec(line)?.[1].toLowerCase();
    if (!size) return false;
    return sizes.some(expected => expected.length === size.length &&
      [...expected].filter((character, position) => character !== size[position]).length <= 1);
  });
  const hpIndex = lines.findIndex(line => /^Hit Points\s*:?[ \t]*\d/i.test(line));
  const abilityIndex = lines.findIndex(line => /^STR\s+DEX\s+CON\s+INT\s+WIS\s+CHA$/i.test(line));

  if (typeLines.length !== 1 || hpIndex <= armorIndex || abilityIndex <= hpIndex) return;
  return { armor: armor[0], hp: hp[0], scores };
}

export function PdfStatblockCandidate({text, locator, requireComplete = false}: {
  text: string; locator: PdfLocator; requireComplete?: boolean;
}) {
  const [opened, setOpened] = useState(false);
  const normalized = useMemo(() => normalizeExtractedText(text), [text]);
  const needsFields = requireComplete || opened;
  const fields = useMemo(() => needsFields ? parseFields(normalized) : undefined, [needsFields, normalized]);
  if (requireComplete ? !fields : !looksLikePdfStatblock(normalized)) return null;
  if (!opened) return <button type="button" onClick={() => setOpened(true)}>Preview statblock fields</button>;

  const sections = fields ? readRulesSections(normalized) : [];
  return <section aria-label="Extracted statblock fields">
    <h4>Statblock candidate</h4>
    <p>Page {locator.page} · {locator.source_revision_id}</p>
    {fields ? <dl>
      <dt>Armor Class</dt><dd>{fields.armor[1].replace(/\s/g, "")}</dd>
      <dt>Hit Points</dt><dd>{fields.hp[1].replace(/\s/g, "")}{fields.hp[2] && ` (${fields.hp[2].trim().replace(/(\d)[ \t]+(?=\d)/g, "$1")})`}</dd>
      {fields.scores.map((score, index) => <div key={abilities[index]}>
        <dt>{abilities[index]}</dt><dd>{score}</dd>
      </div>)}
    </dl> : <p>Select a region containing a creature type, Armor Class, Hit Points and all six ability scores.</p>}
    {sections.map(({ title, body }, index) => (
      <details key={index}>
        <summary>{title} · captured text</summary>
        <p style={{ whiteSpace: "pre-wrap" }}>{body}</p>
      </details>
    ))}
  </section>;
}
