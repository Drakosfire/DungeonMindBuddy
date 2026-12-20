'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {randomUUID} = require('node:crypto');
const {chromium} = require('../../apps/live-control-ui/node_modules/playwright');
const {waitForEncounter, observeRoster, checkRoster} = require('./roster.cjs');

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
  const draft = {title: 'Gate  Watch', entities: [guard, reserve, scout]};
  const view = {scene_present: true, binding, encounter: {...binding, revision: 3, draft}};
  const check = observed => checkRoster(origin, 'pool', view, observed);
  function row(name, hp, init, defeated) {
    const input = (label, value) => `<input aria-label="${label} for ${name}" value="${value}">`;
    return `<tr><th>${input('Name', name)}<select aria-label="Team for ${name}"><option>enemy</option></select></th>
      <td>${name === "Scout" ? "" : '<span class="combat-roster-out">Waiting</span>'}${input('AC', 15)}${input('HP', hp)}${input('Maximum HP', 12)}
      ${input('Temp HP', 0)}${input('Initiative', init)}
      <textarea aria-label="Notes for ${name}">Keep</textarea><button aria-label="Effects for ${name}" aria-description="Prone, Slow">◇ Prone +1</button>
      <button aria-label="Defeated: ${name}" aria-pressed="${defeated}">X</button></td></tr>`;
  }
  await page.route(origin + '/**', route => route.fulfill({contentType: 'text/html; charset=utf-8', body: `
    <div class="combat-roster-save-rail"><span class="combat-toolbar-scope">Gate  Watch</span></div>
    <script>fetch('/api/live/combat/encounters/${binding.encounter_id}?world_id=pool')</script>
    <table class="combat-roster-table"><tbody>${row('Scout', 8, 0, false)}${row("Reserve", 12, "", false)}${row('Guard', 0, '', true)}</tbody></table>`}));
  await page.route(origin + '/api/**', route => route.fulfill({json: view.encounter}));
  const opening = waitForEncounter(page, origin);
  await page.goto(origin + '/combat?world=pool&encounter=' + binding.encounter_id);
  const response = await opening;
  const first = await observeRoster(page, response);
  check(first);
  await page.getByLabel('Effects for Scout').evaluate(button=>button.setAttribute('aria-description','Prone'));
  const missingCondition=await observeRoster(page,response);
  assert.throws(()=>check(missingCondition));
  assert.throws(() => check({...first, url: first.url + '&world=other'}));
  assert.throws(() => check({...first, title: 'Wrong'}));
  assert.throws(() => check({...first, requestUrl: first.requestUrl.replace(binding.encounter_id, randomUUID())}));
  assert.throws(() => check({...first, requestUrl: first.requestUrl + '&world_id=other'}));
  assert.throws(() => check({...first, opened: {...first.opened, encounter_id: randomUUID()}}));
  assert.throws(() => check({...first, opened: {...first.opened, revision: 2}}));
  const reopening = waitForEncounter(page, origin);
  await page.reload();
  const fresh = await reopening;
  check(await observeRoster(page, fresh));
  await page.getByLabel('HP for Scout', {exact: true}).fill('9');
  const stale = await observeRoster(page, fresh);
  assert.throws(() => check(stale));
  await page.locator('tr').last().evaluate(row => row.style.opacity = '0');
  await assert.rejects(observeRoster(page, fresh), /hidden roster control/);
});

test('counted link belongs to Adventure card tools before the GM opens Tracker', async t => {
  const {observeCardLink, checkCardLink} = require('./roster.cjs');
  const browser = await chromium.launch({executablePath: process.env.DMB_BENCHMARK_CHROMIUM});
  t.after(() => browser.close());
  const page = await browser.newPage();
  const origin = 'https://example.org';
  const pin = {document_id: randomUUID(), scene_id: 'scene:gate', revision_n: 1,
    work_revision_id: randomUUID(), content_sha256: 'a'.repeat(64)};
  const ids = {world_id: 'pool', encounter_id: randomUUID()};
  const view = {scene_present: true, binding: {...ids, origin: pin},
    encounter: {...ids, draft: {entities: [{}, {}]}}};
  const href = '/combat?world=pool&encounter=' + ids.encounter_id;
  const link = '<a class="card-combat-link" href="' + href + '">Open combat (2)</a>';
  await page.route('**/*', route => route.fulfill({contentType: 'text/html',
    body: '<aside>' + link + '</aside><section class="plan-scene-encounter-entry">' + link + '</section>'}));
  await page.goto(origin + '/adventure?world=pool&documentId=' + pin.document_id);
  const check = observed => checkCardLink(origin, 'pool', pin, view, observed);
  const first = await observeCardLink(page);
  check(first);
  assert.throws(() => checkCardLink(origin, 'pool', {...pin, scene_id: 'scene:sibling'}, view, first));
  assert.throws(() => check({...first, url: first.url + '&documentId=other'}));
  const anchor = page.locator('section a');
  for (const bad of [href + '&card=other', href + '#unrelated',
    'https://user@example.org' + href, href + '&world=other', href + '&encounter=other',
    'https://other.example.org' + href, href.replace(ids.encounter_id, randomUUID())]) {
    await anchor.evaluate((a, url) => { a.href = url; }, bad);
    const observed = await observeCardLink(page);
    assert.throws(() => check(observed));
  }
  await anchor.evaluate((a, url) => { a.href = url; }, href);
  view.encounter.draft.entities.push({});
  assert.throws(() => check(first));
  await anchor.evaluate(a => { a.textContent = 'Open combat (3)'; });
  check(await observeCardLink(page));
  await anchor.evaluate(a => { a.style.opacity = '0'; });
  const hidden = await observeCardLink(page);
  assert.throws(() => check(hidden));
  await anchor.evaluate(a => a.remove());
  const chatOnly = await observeCardLink(page);
  assert.throws(() => check(chatOnly));
});
