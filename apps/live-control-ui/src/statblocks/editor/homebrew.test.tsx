import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { baseCandidateDefinition } from "../../test/statblockEditorFixtures";
import { changeBonus, displayedBonus, homebrewTrait, toggleHomebrew, suggestedRating } from "../homebrew";
import { buildDraftStatblockViewModel } from "../render/statblockViewModel";
import { StatblockDefinitionEditor } from "./StatblockDefinitionEditor";
import { createEditorStateFromOutput, markValidationAssociated } from "./statblockEditorState";

function example() {
  const d = baseCandidateDefinition();
  d.challenge = { rating: "37", proficiency_bonus: 9, xp_override: 123 };
  const attack = d.rule_elements[0];
  const combo = (key: string, target: string) => ({
    ...attack,
    key,
    name: key,
    mechanic: {
      kind: "multiattack" as const,
      sequences: [{ count: 2, element_key: target, choice_group: null }],
    },
  });
  d.rule_elements.push(
    combo("extra", "pair"),
    combo("pair", attack.key),
    combo("second", "pair"),
    combo("third", "pair"),
  );
  return d;
}

it("handles custom CR and nested attacks in one reversible edit and invalidates the old receipt", () => {
  const output = example();
  let state = markValidationAssociated(createEditorStateFromOutput(output), "validated_with_errors");
  render(
    <StatblockDefinitionEditor
      output={output}
      editorState={state}
      onEditorStateChange={(next) => {
        state = next;
      }}
    />,
  );
  fireEvent.click(screen.getByRole("switch", { name: "Homebrew" }));
  expect(state.validatedRevision).toBeNull();
  expect(state.undoStack).toEqual([output]);
  const d = state.workingCopy;
  expect(d.challenge).toEqual({ ...output.challenge, rating: "30" });
  expect(homebrewTrait(d)?.rules_text).toBe("37");
  expect(d.rule_elements[2]).toEqual(output.rule_elements[2]);
  for (const i of [1, 3, 4]) {
    expect(d.rule_elements[i].automation_support).toBe("manual");
    expect(d.rule_elements[i].rules_text).toBe(output.rule_elements[i].rules_text);
    expect(d.rule_elements[i].mechanic.kind).toBe("human_adjudicated");
  }
  expect(toggleHomebrew(d)).toEqual(output);
});

it("shows the authored CR and manual bonus when reopened, including after editing the label", () => {
  const original = example();
  original.challenge.proficiency_bonus = 11;
  const d = toggleHomebrew(original);
  expect(d.challenge.proficiency_bonus).toBeNull();
  expect(displayedBonus(d)).toBe(11);
  const changed = changeBonus(d, 5);
  expect(changed.challenge).toMatchObject({rating:"16", proficiency_bonus:5});
  expect(displayedBonus(changed)).toBe(5);
  expect(displayedBonus(changeBonus(changed, 12))).toBe(12);
  expect(buildDraftStatblockViewModel(d).challengeSummary).toBe("CR 37 · Homebrew (PB +11)");
  expect(toggleHomebrew(d)).toEqual(original);
  render(<StatblockDefinitionEditor output={d} />);
  fireEvent.change(screen.getByLabelText("Homebrew CR"), { target: { value: "Mythic" } });
  expect(screen.getByLabelText("Homebrew CR")).toHaveValue("Mythic");
  fireEvent.click(screen.getByRole("switch", { name: "Homebrew" }));
  expect(screen.getByText(/Keep CR Mythic/)).toBeVisible();
});

it("keeps unresolved and self-referencing actions for validation and preserves order after sorting", () => {
  const d = example();
  const m = d.rule_elements[1].mechanic;
  if (m.kind !== "multiattack") throw Error();
  m.sequences.push({ count: 1, element_key: "pair", choice_group: "choice A" });
  for (const i of [3, 4]) {
    d.rule_elements[i].mechanic = {
      kind: "multiattack",
      sequences: [{ count: 1, element_key: i === 3 ? "second" : "missing" }],
    };
  }
  const custom = toggleHomebrew(d);
  expect(custom.rule_elements.slice(3, 5)).toEqual(d.rule_elements.slice(3, 5));
  const changed = custom.rule_elements[1].mechanic;
  if (changed.kind !== "human_adjudicated") throw Error();
  changed.adjudication_tags?.reverse();
  expect(toggleHomebrew(custom)).toEqual(d);
  expect(suggestedRating({ rating: "0.5", proficiency_bonus: 2 })).toBe("1/2");
});
