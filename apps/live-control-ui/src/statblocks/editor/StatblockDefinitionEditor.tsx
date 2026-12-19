import {homebrewTrait, manualBonus, marker, nestedActions, referenceRatings, suggestedRating, toggleHomebrew} from "../homebrew";
import type { AbilityName, RuleSection, StatblockDefinitionV1_Input } from "../../contracts/dungeonbuddy-statblocks-v1/client";
import { useState } from "react";
import { ProtectedStructureBlock } from "./ProtectedStructureBlock";
import {
  createEditorStateFromOutput,
  getUiStatus,
  identityProtectedRemainder,
  primaryArmorClassIndexForDisplay,
  readHitPointsMax,
  setAbility,
  setHitPointsMax,
  setIdentityName,
  setPrimaryArmorClassValue,
  setRuleElementName,
  setRuleElementRulesText,
  updateWorkingCopy,
  type StatblockEditorState,
  type EditableStatblockDefinition,
} from "./statblockEditorState";
import "./StatblockDefinitionEditor.css";

const ABILITY_NAMES: AbilityName[] = [
  "strength",
  "dexterity",
  "constitution",
  "intelligence",
  "wisdom",
  "charisma",
];

export type StatblockDefinitionEditorProps<D extends EditableStatblockDefinition = StatblockDefinitionV1_Input> = {
  output: D;
  recoveryHint?: string;
  editRuleMechanics?: boolean;
  editorState?: StatblockEditorState<D>;
  onEditorStateChange?: (state: StatblockEditorState<D>) => void;
};

function readPrimaryArmorClassValue(defenses: StatblockEditorState["workingCopy"]["defenses"]): number {
  const index = primaryArmorClassIndexForDisplay(defenses);
  return defenses.armor_classes[index]?.value ?? 0;
}

/** Full defenses JSON for disclosure; primary AC value is also editable above. */
function defensesDisclosureValue(defenses: StatblockEditorState["workingCopy"]["defenses"]) {
  return defenses;
}

/** Full vitality JSON for disclosure; one HP scalar is also editable above. */
function vitalityDisclosureValue(vitality: StatblockEditorState["workingCopy"]["vitality"]) {
  return vitality;
}

function ruleElementProtectedStructure(
  element: StatblockEditorState["workingCopy"]["rule_elements"][number],
  order: number,
): Record<string, unknown> {
  const structure: Record<string, unknown> = {
    key: element.key,
    section: element.section,
    order,
    automation_support: element.automation_support,
  };
  if (element.summary !== undefined) {
    structure.summary = element.summary;
  }
  if (element.tags !== undefined) {
    structure.tags = element.tags;
  }
  return structure;
}

export function StatblockDefinitionEditor<D extends EditableStatblockDefinition>({
  output,
  editorState: controlledState,
  onEditorStateChange,
  recoveryHint,
  editRuleMechanics,
}: StatblockDefinitionEditorProps<D>) {
  const [uncontrolledState, setUncontrolledState] = useState(() => createEditorStateFromOutput(output));
  const state = controlledState ?? uncontrolledState;
  const workingCopy = state.workingCopy;
  const uiStatus = getUiStatus(state);

  const commit = (next: StatblockEditorState<D>) => {
    if (controlledState !== undefined) {
      onEditorStateChange?.(next);
      return;
    }
    setUncontrolledState(next);
    onEditorStateChange?.(next);
  };

  const acIndex = primaryArmorClassIndexForDisplay(workingCopy.defenses);
  const primaryAcEntry = workingCopy.defenses.armor_classes[acIndex];
  const primaryAcLabel = primaryAcEntry?.default
    ? "Primary AC value (default armor_classes entry)"
    : "Primary AC value (armor_classes[0]; no default flagged)";
  const hp = workingCopy.vitality.hit_points;
  const custom = homebrewTrait(workingCopy);
  const manualPB = manualBonus(workingCopy);
  const options = referenceRatings(workingCopy.challenge.proficiency_bonus);
  const suggested = suggestedRating(workingCopy.challenge);
  const nested = nestedActions(workingCopy);
  const conflict = !custom && workingCopy.rule_elements.some(e=>e.key===marker);

  return (
    <div className="statblock-definition-editor" data-testid="statblock-definition-editor">
      <p className="statblock-definition-editor__disclosure">
        {recoveryHint ?? "Session-only working copy. Changes are unsaved and will be lost on refresh."}
      </p>
      <p className="statblock-definition-editor__status" data-testid="editor-ui-status">
        Status: {uiStatus}
      </p>

      <section className="statblock-definition-editor__section homebrew-settings" aria-label="Challenge rating">
        <label className="homebrew-toggle">
          <input type="checkbox" role="switch" checked={!!custom} disabled={!custom && conflict}
            onChange={()=>commit(updateWorkingCopy(state, toggleHomebrew))}/>
          Homebrew
        </label>
        {custom ? <>
          <div className="statblock-definition-editor__grid">
            <label>Homebrew CR
              <input value={custom.rules_text} onChange={e=>commit(setRuleElementRulesText(state,custom.key,e.target.value))}/>
            </label>
            <label>Standard CR stored for compatibility
              <select value={workingCopy.challenge.rating} onChange={e=>{
                const rating=e.currentTarget.value;
                commit(updateWorkingCopy(state,d=>({...d,challenge:{...d.challenge,rating}})));
              }}>
                {options.map(r=><option key={r}>{r}</option>)}
              </select>
            </label>
          </div>
          <small>Nested multiattacks use manual resolution. Validate again before saving.</small>
        </> : <>
          <small>{conflict ? "A rule already uses the reserved homebrew CR key." :
            <>Keep CR {workingCopy.challenge.rating} on the sheet and use standard CR {suggested} for compatibility.
              {!!nested.length && <> Resolve manually in play — {nested.map(e=>e.name).join(", ")}.</>}</>}</small>
        </>}
        {manualPB!=null && <small>Homebrew keeps PB +{manualPB} as a manual value. The standard proficiency bonus is unspecified.</small>}
      </section>

      <section className="statblock-definition-editor__section" aria-label="Identity">
        <h3>Identity</h3>
        <label>
          Name
          <input
            aria-label="Creature name"
            value={workingCopy.identity.name}
            onChange={(event) => commit(setIdentityName(state, event.target.value))}
          />
        </label>
      </section>

      <section className="statblock-definition-editor__section" aria-label="Abilities">
        <h3>Ability scores</h3>
        <div className="statblock-definition-editor__grid">
          {ABILITY_NAMES.map((ability) => (
            <label key={ability}>
              {ability}
              <input
                type="number"
                aria-label={`${ability} score`}
                value={workingCopy.abilities[ability]}
                onChange={(event) => commit(setAbility(state, ability, Number(event.target.value)))}
              />
            </label>
          ))}
        </div>
      </section>

      <section className="statblock-definition-editor__section" aria-label="Defenses">
        <h3>Armor class</h3>
        <label>
          {primaryAcLabel}
          <input
            type="number"
            aria-label="Primary armor class"
            value={readPrimaryArmorClassValue(workingCopy.defenses)}
            onChange={(event) => commit(setPrimaryArmorClassValue(state, Number(event.target.value)))}
          />
        </label>
      </section>

      <section className="statblock-definition-editor__section" aria-label="Vitality">
        <h3>Hit points</h3>
        <label>
          Maximum hit points
          <input
            type="number"
            aria-label="Hit points"
            value={readHitPointsMax(hp)}
            disabled={hp.method === "formula" && !hp.formula}
            onChange={(event) => commit(setHitPointsMax(state, Number(event.target.value)))}
          />
        </label>
        {hp.method === "formula" && hp.formula && <p>
          Formula: {hp.formula.count}d{hp.formula.die} {(hp.formula.modifier ?? 0) < 0 ? "−" : "+"} {Math.abs(hp.formula.modifier ?? 0)}.
          Changing maximum HP adjusts the modifier; the number and type of dice stay the same.
        </p>}
      </section>

      <section className="statblock-definition-editor__section" aria-label="Rule elements">
        <h3>Rule elements</h3>
        {workingCopy.rule_elements.filter(e=>e!==custom).map((element) => (
          <article key={element.key} className="statblock-definition-editor__rule-element">
            <label>
              Element name ({element.key})
              <input
                aria-label={`Rule element name ${element.key}`}
                value={element.name}
                onChange={(event) => commit(setRuleElementName(state, element.key, event.target.value))}
              />
            </label>
            {editRuleMechanics && <>
              <label>Section for {element.name}
                <select value={element.section} onChange={event => {
                  const section = event.currentTarget.value as RuleSection;
                  commit(updateWorkingCopy(state, current => ({
                    ...current,
                    rule_elements: current.rule_elements.map(rule =>
                      rule.key === element.key ? { ...rule, section } : rule),
                  })));
                }}>
                  <option value="trait">Trait</option>
                  <option value="action">Action</option>
                  <option value="bonus_action">Bonus action</option>
                  <option value="reaction">Reaction</option>
                  <option value="legendary_action">Legendary action</option>
                  <option value="lair_action">Lair action</option>
                  <option value="regional_effect">Regional effect</option>
                </select>
              </label>
              {"attack_type" in element.mechanic && element.mechanic.reach != null &&
                <button type="button" onClick={() => commit(updateWorkingCopy(state, current => ({
                  ...current,
                  rule_elements: current.rule_elements.map(rule =>
                    rule.key === element.key && "attack_type" in rule.mechanic
                      ? { ...rule, mechanic: { ...rule.mechanic, reach: null } }
                      : rule),
                })))}>Remove typed reach from {element.name}</button>}
              {"attack_type" in element.mechanic && element.mechanic.hit_effects?.map((effect, index) =>
                "phase_key" in effect && !workingCopy.phases?.some(phase => phase.key === effect.phase_key) &&
                <button key={index} type="button" onClick={() => commit(updateWorkingCopy(state, current => ({
                  ...current,
                  rule_elements: current.rule_elements.map(rule =>
                    rule.key === element.key && "attack_type" in rule.mechanic
                      ? { ...rule, mechanic: { ...rule.mechanic, hit_effects: rule.mechanic.hit_effects?.filter(
                        (_, effectIndex) => effectIndex !== index,
                      ) } }
                      : rule),
                })))}>Remove unresolved phase “{effect.phase_key}” from {element.name}</button>
              )}
            </>}
            <label>
              Rules text
              <textarea
                aria-label={`Rule element rules text ${element.key}`}
                value={element.rules_text}
                onChange={(event) => commit(setRuleElementRulesText(state, element.key, event.target.value))}
              />
            </label>
          </article>
        ))}
      </section>

      <details
        className="statblock-definition-editor__advanced"
        data-testid="editor-advanced-structure"
      >
        <summary>Advanced — full data structure</summary>
        <p className="statblock-definition-editor__disclosure">
          Protected contract fields. Dedicated controls above edit named targets; everything else is
          review-only here.
        </p>

        <ProtectedStructureBlock
          path="identity.protected"
          title="Identity (protected fields)"
          value={identityProtectedRemainder(workingCopy.identity)}
          editableFieldsAbove="name"
        />
        <ProtectedStructureBlock
          path="defenses"
          title="Defenses (full structure)"
          value={defensesDisclosureValue(workingCopy.defenses)}
          editableFieldsAbove="primary AC value"
        />
        <ProtectedStructureBlock
          path="vitality"
          title="Vitality (full structure)"
          value={vitalityDisclosureValue(workingCopy.vitality)}
          editableFieldsAbove="maximum HP and matching formula modifier"
        />
        <ProtectedStructureBlock path="ruleset" title="Ruleset" value={workingCopy.ruleset} />
        <ProtectedStructureBlock path="movement" title="Movement" value={workingCopy.movement} />
        <ProtectedStructureBlock path="proficiencies" title="Proficiencies" value={workingCopy.proficiencies} />
        <ProtectedStructureBlock path="senses" title="Senses" value={workingCopy.senses} />
        <ProtectedStructureBlock path="communication" title="Communication" value={workingCopy.communication} />
        <ProtectedStructureBlock path="challenge" title="Challenge" editableFieldsAbove={custom?"standard CR":undefined} value={workingCopy.challenge} />

        {workingCopy.resources !== undefined ? (
          <ProtectedStructureBlock path="resources" title="Resources" value={workingCopy.resources} />
        ) : null}

        {workingCopy.phases !== undefined ? (
          <ProtectedStructureBlock path="phases" title="Phases" value={workingCopy.phases} />
        ) : null}

        {workingCopy.lair !== undefined ? (
          <ProtectedStructureBlock path="lair" title="Lair profile" value={workingCopy.lair} />
        ) : null}

        {workingCopy.flavor_text !== undefined ? (
          <ProtectedStructureBlock path="flavor_text" title="Flavor text" value={workingCopy.flavor_text} />
        ) : null}

        {workingCopy.rule_elements.map((element, index) => (
          <section
            key={`advanced-${element.key}`}
            className="statblock-definition-editor__rule-element"
            aria-label={`Protected structure for ${element.key}`}
          >
            <h4>{element.name || element.key}</h4>
            <ProtectedStructureBlock
              path={`rule_elements[${index}].structure`}
              title="Element structure (key, section, order, summary, tags, automation_support)"
              value={ruleElementProtectedStructure(element, index)}
              editableFieldsAbove="name and rules_text"
            />
            <ProtectedStructureBlock
              path={`rule_elements[${index}].summary`}
              title="Element summary"
              value={"summary" in element ? element.summary : "(property omitted)"}
              editableFieldsAbove="name and rules_text"
            />
            <ProtectedStructureBlock
              path={`rule_elements[${index}].activation`}
              title="Activation"
              value={element.activation}
            />
            <ProtectedStructureBlock
              path={`rule_elements[${index}].usage`}
              title="Usage"
              value={element.usage}
            />
            <ProtectedStructureBlock
              path={`rule_elements[${index}].costs`}
              title="Costs"
              value={"costs" in element ? element.costs : "(property omitted)"}
            />
            <ProtectedStructureBlock
              path={`rule_elements[${index}].mechanic`}
              title="Mechanic"
              value={element.mechanic}
            />
          </section>
        ))}
      </details>
    </div>
  );
}
