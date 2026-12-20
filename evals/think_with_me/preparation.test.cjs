'use strict';
const { randomUUID } = require('node:crypto');
const assert = require('node:assert/strict');
const test = require('node:test');
const { checkPreparation } = require('./preparation.cjs');

function sample() {
  const world = 'pool',
    encounter_id = randomUUID(),
    operation_id = randomUUID();
  const firstPin = {
    document_id: randomUUID(),
    scene_id: 'scene:pool',
    work_revision_id: randomUUID(),
    revision_n: 4,
    content_sha256: 'a'.repeat(64),
  };
  const binding = { world_id: world, origin: structuredClone(firstPin), encounter_id, operation_id };
  const sheets = {},
    entities = [];
  function add(name, n) {
    const { ac, hp, snapshot } = sheets[name];
    entities.push({
      id: randomUUID(),
      name: name + ' ' + n,
      team: 'enemy',
      order: entities.length + 1,
      init: null,
      ac,
      hp,
      max_hp: hp,
      temp_hp: 0,
      notes: '',
      conditions: [],
      defeated: false,
      mechanics_snapshot: structuredClone(snapshot),
    });
  }
  for (const [i, name] of ['Burrower', 'Stitch Golem', 'Drain Stalker'].entries()) {
    const hash = 'sha256:' + String(i).repeat(64);
    sheets[name] = {
      ac: 12 + i,
      hp: 8 + 3 * i,
      snapshot: {
        origin: 'buddy_saved_mechanics_override_v1',
        managed_world_id: world,
        draft_id: randomUUID(),
        locator: { statblock_id: 'sb_' + i, revision_id: 'rev_' + i, definition_digest: hash },
        snapshot_digest: hash,
        resource: { definition: { identity: { name } } },
      },
    };
    for (let n = 1; n <= (i === 0 ? 4 : 2); n++) add(name, n);
  }
  const draft = {
    title: 'Gate',
    entities,
    round: 1,
    active_turn_entity_id: null,
    round_start_entity_id: null,
    groups: [],
  };
  function view(revision) {
    return structuredClone({
      binding,
      scene_present: true,
      encounter: { draft, encounter_id, world_id: world, revision },
    });
  }
  function step(outcome, revision, op = randomUUID()) {
    return {
      operation_id: op,
      view: view(revision),
      result: {
        outcome,
        revision,
        roster_count: entities.length,
        encounter_id,
        binding: structuredClone(binding),
      },
    };
  }
  const create = step('created', 1, operation_id),
    retry = structuredClone(create),
    repeat = step('reused', 1);
  const edit = { id: entities[0].id, hp: 3, notes: 'Red scarf' };
  Object.assign(entities[0], edit);
  const manual = view(2);
  add('Drain Stalker', 3);
  const update = step('updated', 3);
  return { world, firstPin, sheets, create, retry, repeat, edit, manual, update };
}

test('fixed case preserves a manual wound and note when the ninth opponent joins', () => {
  const packet = sample();
  assert.deepEqual(checkPreparation(packet), {
    encounter: packet.create.view.encounter.encounter_id,
    initial: 8,
    updated: 9,
  });
  packet.manual.encounter.revision = 3;
  packet.update.result.revision = packet.update.view.encounter.revision = 4;
  assert.equal(checkPreparation(packet).updated, 9);
});

test('reject wrong preparations even if every retry and owner read agrees', () => {
  const mutations = [
    (p) => (p.firstPin.scene_id = 'scene:sibling'),
    (p) => (p.sheets.Burrower.snapshot.locator.revision_id = 'rev_late'),
    (p) => p.sheets.Burrower.ac++,
    (p) => p.sheets.Burrower.hp++,
    (p) => (p.sheets.Burrower.snapshot.managed_world_id = 'other'),
    (p) => (p.create.view.encounter.draft.entities[0].init = 0),
    (p) => p.create.view.encounter.draft.entities[0].hp--,
    (p) => (p.create.view.encounter.draft.active_turn_entity_id = p.edit.id),
    (p) => p.create.view.encounter.draft.round++,
    (p) => (p.create.view.encounter.draft.entities[1].id = p.edit.id),
    (p) => (p.create.view.encounter.draft.entities[1].order = 1),
    (p) => (p.create.view.encounter.draft.entities[0].team = 'pc'),
    (p) => (p.create.view.encounter.draft.entities[0].name = 'House 1'),
    (p) => p.create.view.encounter.draft.entities[0].max_hp++,
    (p) =>
      (p.create.view.encounter.draft.entities[0].mechanics_snapshot.snapshot_digest =
        'sha256:' + 'e'.repeat(64)),
    (p) => {
      const a = p.create.view.encounter.draft.entities;
      a[3] = { ...structuredClone(a[4]), id: a[3].id, order: 4, name: 'Stitch Golem 3' };
    },
  ];
  for (const change of mutations) {
    const p = sample();
    change(p);
    p.retry = structuredClone(p.create);
    p.repeat.view = structuredClone(p.create.view);
    // Carry the same error through every later read so a mismatch between
    // views cannot stand in for checking the independent sheet and defaults.
    const edited = structuredClone(p.create.view.encounter.draft);
    Object.assign(edited.entities[0], p.edit);
    p.manual.encounter.draft = edited;
    const ninth = p.update.view.encounter.draft.entities[8];
    p.update.view.encounter.draft = structuredClone(edited);
    p.update.view.encounter.draft.entities.push(ninth);
    assert.throws(() => checkPreparation(p), String(change));
  }
});

test('reject a substituted receipt, duplicated operation, lost edit or replaced actor', () => {
  for (const change of [
    (p) => (p.retry.operation_id = randomUUID()),
    (p) => (p.retry.result.outcome = 'reused'),
    (p) => (p.repeat.operation_id = p.create.operation_id),
    (p) => p.repeat.view.encounter.revision++,
    (p) => (p.update.result.roster_count = 8),
    (p) => (p.manual.encounter.revision = 1),
    (p) => (p.update.result.revision = p.update.view.encounter.revision = 4),
    (p) => (p.update.result.encounter_id = randomUUID()),
    (p) => (p.update.view.binding.origin.scene_id = 'scene:sibling'),
    (p) => (p.update.view.encounter.draft.entities[0].notes = ''),
    (p) => (p.update.view.encounter.draft.entities[0].hp = 8),
    (p) => (p.update.view.encounter.draft.entities[1].id = randomUUID()),
    (p) => p.update.view.encounter.draft.entities.pop(),
    (p) => (p.update.view.encounter.draft.entities[8].init = 10),
    (p) =>
      (p.update.view.encounter.draft.entities[8].mechanics_snapshot.locator.revision_id = 'rev_late'),
    (p) => p.update.view.encounter.draft.entities.reverse(),
    (p) => (p.manual.encounter.draft.entities[0].hp = 8),
  ]) {
    const p = sample();
    change(p);
    assert.throws(() => checkPreparation(p), String(change));
  }
});
