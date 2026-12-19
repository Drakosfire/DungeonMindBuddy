'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {randomUUID} = require('node:crypto');
const {chromium} = require('../../apps/live-control-ui/node_modules/playwright');
const {observeRoster, checkRoster} = require('./roster.cjs');

test('compare the rendered Tracker with the bound record on open and reload', async t => {
  const browser = await chromium.launch({executablePath: process.env.DMB_BENCHMARK_CHROMIUM});
  t.after(() => browser.close());
  const page = await browser.newPage();
  const origin = 'https://example.org';
  const binding = {world_id: 'pool', encounter_id: randomUUID()};
  const guard = {name: 'Guard', team: 'enemy', ac: 15, hp: 0, max_hp: 12,
    conditions: ["Prone", "Slow"], notes: "Keep", temp_hp: 0, init: null, defeated: true, waiting_to_enter: true};
  const scout = {...guard, name: "Scout", waiting_to_enter: false, defeated: false, hp: 8, init: 0};
  const reserve = {...guard, name: "Reserve", hp: 12, defeated: false};
  const draft = {title: 'Watch', entities: [guard, reserve, scout]};
  const view = {scene_present: true, binding, encounter: {...binding, revision: 3, draft}};
  const check = observed => checkRoster(origin, 'pool', view, observed);
  function row(name, hp, init, defeated) {
    const input = (label, value) => `<input aria-label="${label} for ${name}" value="${value}">`;
    return `<tr><th>${input('Name', name)}<select aria-label="Team for ${name}"><option>enemy</option></select></th>
      <td>${name === "Scout" ? "" : '<span class="combat-roster-out">Waiting</span>'}${input('AC', 15)}${input('HP', hp)}${input('Maximum HP', 12)}
      ${input('Temp HP', 0)}${input('Initiative', init)}
      <textarea aria-label="Notes for ${name}">Keep</textarea><textarea aria-label="Conditions for ${name}">Prone, Slow</textarea>
      <button aria-label="Defeated: ${name}" aria-pressed="${defeated}">X</button></td></tr>`;
  }
  await page.route(origin + '/**', route => route.fulfill({contentType: 'text/html; charset=utf-8', body: `
    <select aria-label="Encounter"><option value="${binding.encounter_id}" aria-label="Watch · rev 3">Watch</option>
    <option value="${randomUUID()}" aria-label="Watch · rev 3">Watch</option></select>
    <table class="combat-roster-table"><tbody>${row('Scout', 8, 0, false)}${row("Reserve", 12, "", false)}${row('Guard', 0, '', true)}</tbody></table>`}));
  await page.goto(origin + '/combat?world=pool&encounter=' + binding.encounter_id);
  const first = await observeRoster(page);
  check(first);
  assert.throws(() => check({...first, url: first.url + '&world=other'}));
  assert.throws(() => check({...first, option: 'Watch · rev 2'}));
  await page.locator('select[aria-label="Encounter"]').selectOption({index: 1});
  const wrong = await observeRoster(page);
  assert.throws(() => check(wrong));
  await page.reload();
  check(await observeRoster(page));
  await page.getByLabel('HP for Scout', {exact: true}).fill('9');
  const stale = await observeRoster(page);
  assert.throws(() => check(stale));
  await page.locator('tr').last().evaluate(row => row.style.opacity = '0');
  await assert.rejects(observeRoster(page), /hidden roster control/);
});
