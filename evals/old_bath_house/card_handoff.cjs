'use strict';

const assert = require('node:assert/strict');

const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i;
const kinds = ['burrower', 'golem', 'stalker'];

function checkPin(pin) {
  assert.match(pin.document_id, uuid);
  assert.match(pin.scene_id, /^scene:[\w.:-]+$/);
  assert.match(pin.work_revision_id, uuid);
  assert.ok(Number.isSafeInteger(pin.revision_n) && pin.revision_n > 0);
  assert.match(pin.content_sha256, /^[0-9a-f]{64}$/);
}

function checkStage(seed, capture, pin, added) {
  const { binding, encounter, scene_present, versions } = capture.view;
  assert.equal(scene_present, true);
  assert.deepEqual(capture.requestPin, pin);
  assert.deepEqual(binding.origin, seed.first);
  assert.equal(binding.world_id, seed.world);
  assert.match(binding.encounter_id, uuid);
  assert.equal(encounter.world_id, seed.world);
  assert.equal(encounter.encounter_id, binding.encounter_id);
  assert.ok(Number.isSafeInteger(encounter.revision) && encounter.revision > 0);
  assert.equal(versions[0].revision, encounter.revision);
  const url = new URL(capture.href, seed.origin);
  assert.equal(url.origin, seed.origin);
  assert.equal(url.pathname, '/combat');
  assert.deepEqual(url.searchParams.getAll('world'), [seed.world]);
  assert.deepEqual(url.searchParams.getAll('encounter'), [binding.encounter_id]);
  assert.deepEqual(capture.opened, encounter, 'Tracker readback differs from bound encounter');

  const draft = encounter.draft;
  assert.equal(draft.round, 1);
  assert.equal(draft.active_turn_entity_id, null);
  assert.equal(draft.round_start_entity_id, null);
  const actors = new Map();
  const counts = { burrower: 0, golem: 0, stalker: 0 };
  for (const actor of draft.entities) {
    assert.match(actor.id, /\S/);
    assert.ok(!actors.has(actor.id), 'duplicate actor');
    actors.set(actor.id, actor);
    assert.equal(actor.team, 'enemy');
    assert.equal(actor.init, null);
    assert.equal(actor.defeated, false);
    assert.equal(actor.waiting_to_enter ?? false, false);
    const snapshot = actor.mechanics_snapshot;
    const kind = kinds.find(k => seed[k].locator.statblock_id === snapshot.locator.statblock_id);
    assert.ok(kind, 'unexpected mechanics');
    counts[kind]++;
    assert.deepEqual(snapshot.locator, seed[kind].locator);
    assert.equal(snapshot.snapshot_digest, seed[kind].digest);
    assert.equal(actor.ac, seed[kind].ac);
    assert.equal(actor.hp, seed[kind].hp);
    assert.equal(actor.max_hp, seed[kind].hp);
  }
  assert.deepEqual(counts, { burrower: 4, golem: 2, stalker: added ? 3 : 2 });
  return actors;
}

// Compare independent owner readbacks. Browser interaction is graded separately.
function checkHandoff(seed, { prepared, retry, repeat, manual, updated }) {
  assert.match(seed.world, /^[a-z][a-z0-9_-]{0,62}$/);
  for (const key of kinds) {
    const sheet = seed[key];
    assert.match(sheet.locator.statblock_id, /^sb_[a-z0-9]+$/);
    assert.match(sheet.locator.revision_id, /^rev_[a-z0-9]+$/);
    assert.match(sheet.locator.definition_digest, /^sha256:[a-f0-9]{64}$/);
    assert.match(sheet.digest, /^sha256:[a-f0-9]{64}$/);
    assert.ok(Number.isInteger(sheet.ac) && Number.isInteger(sheet.hp) && sheet.hp > 0);
  }
  const { first, later } = seed;
  checkPin(first);
  checkPin(later);
  assert.equal(first.document_id, later.document_id);
  assert.equal(first.scene_id, later.scene_id);
  assert.ok(later.revision_n > first.revision_n);
  assert.notEqual(first.work_revision_id, later.work_revision_id);
  assert.notEqual(first.content_sha256, later.content_sha256);

  const initial = checkStage(seed, prepared, first, false);
  for (const stage of [retry, repeat, manual, updated]) {
    assert.deepEqual(stage.view.binding, prepared.view.binding);
  }
  for (const stage of [retry, repeat]) {
    checkStage(seed, stage, first, false);
    assert.deepEqual(stage.view.encounter, prepared.view.encounter);
  }
  const edited = checkStage(seed, manual, first, false);
  const final = checkStage(seed, updated, later, true);
  assert.deepEqual([...edited.keys()], [...initial.keys()]);
  assert.deepEqual([...final.keys()].slice(0, edited.size), [...edited.keys()]);
  const orders = [...final.values()].map(actor => actor.order);
  assert.ok(orders.every(order => Number.isSafeInteger(order) && order > 0));
  assert.equal(new Set(orders).size, orders.length);
  assert.equal(orders.at(-1), Math.max(...orders));
  assert.ok(manual.view.encounter.revision > prepared.view.encounter.revision);
  assert.ok(updated.view.encounter.revision > manual.view.encounter.revision);
  assert.match(seed.note, /\S/);
  assert.ok(initial.has(seed.actorId));
  for (const [id, actor] of initial) {
    const expected = { ...actor };
    if (id === seed.actorId) {
      assert.notEqual(actor.notes, seed.note);
      expected.notes = seed.note;
    }
    assert.deepEqual(edited.get(id), expected);
    assert.deepEqual(final.get(id), expected);
  }
}

module.exports = { checkHandoff };
