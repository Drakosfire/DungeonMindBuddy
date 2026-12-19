'use strict';

const assert = require('node:assert/strict');
const { test } = require('node:test');
const { randomUUID } = require('node:crypto');
const { checkHandoff } = require('./card_handoff.cjs');

function sheet(n) {
  const digest = 'sha256:' + String(n).repeat(64);
  const locator = { statblock_id: 'sb_' + n, revision_id: 'rev_' + n, definition_digest: digest };
  return { ac: 10 + n, hp: 20 + n, digest, locator };
}

function fixture() {
  const first = { document_id: randomUUID(), scene_id: 'scene:pool', work_revision_id: randomUUID(),
    revision_n: 1, content_sha256: 'a'.repeat(64) };
  const later = { ...first, work_revision_id: randomUUID(), revision_n: 2, content_sha256: 'b'.repeat(64) };
  const seed = { first, later, world: 'test', origin: 'https://example.org', actorId: '0',
    note: 'Guard the stairs', burrower: sheet(1), golem: sheet(2), stalker: sheet(3) };
  const encounter_id = randomUUID();
  function stage(revision) {
    const entities = Array.from({ length: revision === 3 ? 9 : 8 }, (_, i) => {
      const { ac, hp, locator, digest } = i < 4 ? seed.burrower : i < 6 ? seed.golem : seed.stalker;
      return { id: String(i), order: 2 * (i + 1), team: 'enemy', init: null, defeated: false, ac, hp, max_hp: hp,
        notes: revision > 1 && !i ? seed.note : '', mechanics_snapshot: { locator, snapshot_digest: digest } };
    });
    const draft = { round: 1, active_turn_entity_id: null, round_start_entity_id: null, entities };
    const encounter = { encounter_id, world_id: seed.world, revision, draft };
    const binding = { encounter_id, world_id: seed.world, origin: first };
    return { requestPin: revision === 3 ? later : first, opened: structuredClone(encounter),
      href: '/combat?world=test&encounter=' + encounter_id,
      view: structuredClone({ binding, encounter, scene_present: true, versions: [{ revision }] }) };
  }
  return [seed, { prepared: stage(1), retry: stage(1), repeat: stage(1), manual: stage(2), updated: stage(3) }];
}

test('preserves the original binding across the ninth opponent update', () => checkHandoff(...fixture()));

for (const [label, change] of Object.entries({
  sibling: s => { s.prepared.view.binding.origin.scene_id = 'scene:sibling'; },
  stale: s => { s.updated.requestPin = s.prepared.requestPin; },
  source: s => { s.retry.href = '/combat?world=test&encounter=' + randomUUID(); },
  duplicate: s => { s.repeat.href += '&world=test'; },
  external: s => { s.updated.href = 'https://other.example' + s.updated.href; },
  tracker: s => { s.updated.opened.encounter_id = randomUUID(); },
  missing: s => { delete s.manual.opened; },
  revision: s => { s.updated.view.versions[0].revision--; },
})) {
  test('rejects ' + label, () => {
    const [seed, stages] = fixture();
    change(stages);
    assert.throws(() => checkHandoff(seed, stages), assert.AssertionError);
  });
}

for (const [label, change] of Object.entries({
  prepended: rows => { rows.unshift(rows.pop()); },
  earlier: rows => { rows[8].order = 1; },
  rolled: rows => { rows[8].init = 14; },
  armor: rows => { rows[8].ac++; },
  mechanics: rows => { rows[8].mechanics_snapshot.locator.revision_id = 'rev_wrong'; },
  lost: rows => { rows[0].notes = ''; },
  reused: rows => { rows[8].id = '0'; },
  count: rows => { rows.pop(); },
})) {
  test('rejects matching owner and Tracker records with bad ' + label, () => {
    const [seed, stages] = fixture();
    change(stages.updated.view.encounter.draft.entities);
    stages.updated.opened = structuredClone(stages.updated.view.encounter);
    assert.throws(() => checkHandoff(seed, stages), assert.AssertionError);
  });
}
