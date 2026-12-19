'use strict';

const assert = require('node:assert/strict');

// One atomic observation after the GM opens the link. No navigation, retry or repair.
async function observeRoster(page) {
  return page.evaluate(() => {
    function visible(element) {
      if (!element?.checkVisibility({opacityProperty: true, visibilityProperty: true})
          || !element.getClientRects().length) throw Error('Missing or hidden roster control');
      return element;
    }
    function one(root, selector) {
      const matches = root.querySelectorAll(selector);
      if (matches.length !== 1) throw Error('Expected one ' + selector);
      return visible(matches[0]);
    }
    const picker = one(document, 'select[aria-label="Encounter"]');
    const table = one(document, 'table.combat-roster-table');
    const rows = [...table.querySelectorAll('tbody > tr')].map(row => {
      const value = label => one(row, 'input[aria-label^="' + label + ' for "]').value;
      return {
        name: value('Name'), team: one(row, 'select[aria-label^="Team for "]').value,
        notes: one(row, 'textarea[aria-label^="Notes for "]').value,
        conditions: one(row, 'textarea[aria-label^="Conditions for "]').value,
        ac: value('AC'), hp: value('HP'), max: value('Maximum HP'),
        temp: value('Temp HP'), initiative: value('Initiative'),
        defeated: one(row, 'button[aria-label^="Defeated: "]').getAttribute('aria-pressed'),
        waiting: !!row.querySelector('.combat-roster-out')?.checkVisibility({
          opacityProperty: true, visibilityProperty: true,
        }),
      };
    });
    return {url: location.href, selected: picker.value,
      option: picker.selectedOptions[0]?.getAttribute('aria-label'), rows};
  });
}

// Use the independently retained scene-template owner response, never the picker as truth.
function checkRoster(origin, world, view, observation) {
  const {binding, encounter, scene_present} = view;
  assert.equal(scene_present, true);
  assert.equal(binding.world_id, world);
  assert.equal(encounter.world_id, world);
  assert.match(binding.encounter_id, /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i);
  assert.equal(binding.encounter_id, encounter.encounter_id);
  const url = new URL(observation.url);
  assert.equal(url.origin, origin);
  assert.equal(url.pathname, '/combat');
  assert.deepEqual(url.searchParams.getAll('world'), [world]);
  assert.deepEqual(url.searchParams.getAll('encounter'), [binding.encounter_id]);
  assert.equal(observation.selected, binding.encounter_id);
  const {draft, revision} = encounter;
  assert.ok(Number.isSafeInteger(revision) && revision > 0);
  assert.equal(observation.option, draft.title + ' · rev ' + revision);
  assert.ok(draft.entities.length > 0);
  const group = actor => actor.defeated ? 2 : actor.waiting_to_enter ? 1 : 0;
  const actors = [...draft.entities].sort((a, b) => group(a) - group(b));
  const display = value => String(value ?? '');
  assert.deepEqual(observation.rows, actors.map(actor => ({
    name: actor.name, team: actor.team, ac: display(actor.ac), hp: display(actor.hp),
    notes: actor.notes, conditions: actor.conditions.join(", "),
    max: display(actor.max_hp), temp: display(actor.temp_hp), initiative: display(actor.init),
    defeated: String(actor.defeated), waiting: !!actor.waiting_to_enter,
  })));
}

module.exports = {observeRoster, checkRoster};
