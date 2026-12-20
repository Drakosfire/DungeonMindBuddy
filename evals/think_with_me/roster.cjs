'use strict';

const assert = require('node:assert/strict');

// Arm immediately before each same-tab open or reload. Never issue a substitute fetch.
function waitForEncounter(page, origin) {
  return page.waitForResponse(response => {
    const url = new URL(response.url());
    return url.origin === origin && /^\/api\/live\/combat\/encounters\/[0-9a-f-]{36}$/i.test(url.pathname)
      && response.request().method() === 'GET' && response.frame() === page.mainFrame();
  });
}

// One atomic DOM observation after rendering. No navigation, retry or repair.
async function observeRoster(page, response) {
  assert.equal(response.frame(), page.mainFrame());
  assert.equal(response.request().method(), 'GET');
  assert.equal(response.status(), 200);
  const opened = await response.json();
  const dom = await page.evaluate(() => {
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
    const scope = one(document, '.combat-roster-save-rail .combat-toolbar-scope');
    const table = one(document, 'table.combat-roster-table');
    const rows = [...table.querySelectorAll('tbody > tr')].map(row => {
      const value = label => one(row, 'input[aria-label^="' + label + ' for "]').value;
      return {
        name: value('Name'), team: one(row, 'select[aria-label^="Team for "]').value,
        notes: one(row, 'textarea[aria-label^="Notes for "]').value,
        conditions: one(row, 'button[aria-label^="Effects for "]').getAttribute('aria-description'),
        ac: value('AC'), hp: value('HP'), max: value('Maximum HP'),
        temp: value('Temp HP'), initiative: value('Initiative'),
        defeated: one(row, 'button[aria-label^="Defeated: "]').getAttribute('aria-pressed'),
        waiting: !!row.querySelector('.combat-roster-out')?.checkVisibility({
          opacityProperty: true, visibilityProperty: true,
        }),
      };
    });
    return {url: location.href, title: scope.textContent, rows};
  });
  return {...dom, requestUrl: response.url(), opened};
}

// Use the independently retained scene-template owner response, independent of the Tracker GET.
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
  const request = new URL(observation.requestUrl);
  assert.equal(request.origin, origin);
  assert.equal(request.pathname, '/api/live/combat/encounters/' + binding.encounter_id);
  assert.deepEqual(request.searchParams.getAll('world_id'), [world]);
  assert.deepEqual(observation.opened, encounter);
  const {draft, revision} = encounter;
  assert.ok(Number.isSafeInteger(revision) && revision > 0);
  assert.equal(observation.title, draft.title);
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

// Observe before navigation. The selected card and first saved pin come from
// independent evidence of the GM's interaction, never from link text.
async function observeCardLink(page) {
  return page.evaluate(() => ({
    url: location.href,
    links: [...document.querySelectorAll('.plan-scene-encounter-entry a.card-combat-link[href]')]
      .map(a => ({
        href: a.href,
        label: a.innerText.trim(),
        visible: a.checkVisibility({opacityProperty: true, visibilityProperty: true})
          && a.offsetWidth > 0 && a.offsetHeight > 0 && !a.closest('[inert]'),
      })),
  }));
}

function checkCardLink(origin, world, firstPin, view, observation) {
  const url = new URL(observation.url);
  assert.equal(url.origin, origin);
  assert.equal(url.pathname, '/adventure');
  assert.deepEqual(url.searchParams.getAll('world'), [world]);
  assert.deepEqual(url.searchParams.getAll('documentId'), [firstPin.document_id]);
  assert.equal(view.scene_present, true);
  assert.deepEqual(view.binding.origin, firstPin);
  assert.equal(view.binding.world_id, world);
  const {encounter_id, world_id, draft} = view.encounter;
  assert.equal(world_id, world);
  assert.equal(view.binding.encounter_id, encounter_id);
  assert.ok(Array.isArray(draft.entities) && draft.entities.length > 0);
  assert.equal(observation.links.length, 1);
  const [link] = observation.links;
  assert.equal(link.visible, true);
  assert.equal(link.label, 'Open combat (' + draft.entities.length + ')');
  const target = new URL(link.href);
  assert.equal(target.origin, origin);
  assert.equal(target.pathname, '/combat');
  assert.equal(target.hash, '');
  assert.equal(target.username + target.password, '');
  assert.deepEqual([...target.searchParams.keys()].sort(), ['encounter', 'world']);
  assert.deepEqual(target.searchParams.getAll('world'), [world]);
  assert.deepEqual(target.searchParams.getAll('encounter'), [encounter_id]);
}

module.exports = {observeCardLink, checkCardLink, waitForEncounter, observeRoster, checkRoster};
