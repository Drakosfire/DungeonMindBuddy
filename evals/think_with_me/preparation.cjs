'use strict';

// Fixed development case only. The GM rehearsal has no prescribed lineup.
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const names = ['Burrower', 'Stitch Golem', 'Drain Stalker'];
const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

function pinSheets(world, sheets) {
  const pins = new Map();
  for (const name of names) {
    const { snapshot, ac, hp } = sheets[name];
    assert.equal(snapshot.origin, 'buddy_saved_mechanics_override_v1');
    assert.equal(snapshot.managed_world_id, world);
    assert.equal(snapshot.resource.definition.identity.name, name);
    assert.match(snapshot.draft_id, uuid);
    assert.match(snapshot.locator.statblock_id, /^sb_[a-z0-9]+$/);
    assert.match(snapshot.locator.revision_id, /^rev_[a-z0-9]+$/);
    assert.match(snapshot.locator.definition_digest, /^sha256:[a-f0-9]{64}$/);
    assert.match(snapshot.snapshot_digest, /^sha256:[a-f0-9]{64}$/);
    assert(Number.isSafeInteger(ac) && Number.isSafeInteger(hp) && hp > 0);
    pins.set(snapshot.locator.statblock_id, { name, ac, hp, snapshot });
  }
  assert.equal(pins.size, 3);
  for (const key of ['ac', 'hp']) assert.equal(new Set([...pins.values()].map((p) => p[key])).size, 3);
  return pins;
}

function checkActors(draft, pins, expected, retained = new Map()) {
  assert.equal(draft.round, 1);
  assert.equal(draft.active_turn_entity_id, null);
  assert.equal(draft.round_start_entity_id, null);
  assert.deepEqual(draft.groups, []);
  const counts = new Map(names.map((name) => [name, 0]));
  const ids = new Set();
  const orders = new Set();
  const labels = new Set();
  for (const actor of draft.entities) {
    assert.match(actor.id, uuid);
    assert(!ids.has(actor.id));
    ids.add(actor.id);
    assert(Number.isSafeInteger(actor.order) && actor.order > 0 && !orders.has(actor.order));
    orders.add(actor.order);
    const pin = pins.get(actor.mechanics_snapshot.locator.statblock_id);
    assert(pin, 'unexpected creature');
    assert.deepEqual(actor.mechanics_snapshot, pin.snapshot);
    assert(
      actor.name.startsWith(pin.name + ' ') &&
        /^\d+$/.test(actor.name.slice(pin.name.length + 1)) &&
        !labels.has(actor.name),
    );
    labels.add(actor.name);
    counts.set(pin.name, counts.get(pin.name) + 1);
    assert.equal(actor.team, 'enemy');
    assert.equal(actor.init, null);
    assert.equal(actor.defeated, false);
    assert.equal(actor.waiting_to_enter ?? false, false);
    assert.equal(actor.ac, pin.ac);
    assert.equal(actor.max_hp, pin.hp);
    if (retained.has(actor.id)) assert.deepEqual(actor, retained.get(actor.id));
    else {
      assert.equal(actor.hp, pin.hp);
      assert.equal(actor.temp_hp, 0);
      assert.equal(actor.notes, '');
      assert.deepEqual(actor.conditions, []);
    }
  }
  for (const id of retained.keys()) assert(ids.has(id), 'lost existing actor');
  assert.deepEqual([...counts.values()], expected);
}

// Input is private, independently retained evidence. Deliberately require the
// actual saved draft and binding in addition to the operation result.
function checkPreparation({ world, firstPin, sheets, create, retry, repeat, manual, update, edit }) {
  assert(typeof world === 'string' && world.trim());
  assert.match(firstPin.document_id, uuid);
  assert.match(firstPin.scene_id, /^scene:.+/);
  assert.match(firstPin.work_revision_id, uuid);
  assert.match(firstPin.content_sha256, /^[a-f0-9]{64}$/);
  assert(Number.isSafeInteger(firstPin.revision_n) && firstPin.revision_n > 0);
  const pins = pinSheets(world, sheets);
  const { binding, encounter } = create.view;
  assert.equal(binding.world_id, world);
  assert.deepEqual(binding.origin, firstPin);
  assert.match(binding.encounter_id, uuid);
  assert.equal(binding.operation_id, create.operation_id);
  function viewAt(view, revision) {
    assert.equal(view.scene_present, true);
    assert.deepEqual(view.binding, binding);
    assert.equal(view.encounter.world_id, world);
    assert.equal(view.encounter.encounter_id, binding.encounter_id);
    assert.equal(view.encounter.revision, revision);
    return view.encounter.draft;
  }
  function operation(step, outcome, revision, count) {
    assert.match(step.operation_id, uuid);
    assert.equal(step.result.outcome, outcome);
    assert.deepEqual(step.result.binding, binding);
    assert.equal(step.result.encounter_id, binding.encounter_id);
    assert.equal(step.result.revision, revision);
    assert.equal(step.result.roster_count, count);
    return viewAt(step.view, revision);
  }
  checkActors(operation(create, 'created', 1, 8), pins, [4, 2, 2]);
  assert.equal(retry.operation_id, create.operation_id);
  assert.deepEqual(retry.result, create.result);
  assert.deepEqual(retry.view, create.view);
  operation(repeat, 'reused', 1, 8);
  assert.deepEqual(repeat.view, create.view);
  assert.equal(new Set([create.operation_id, repeat.operation_id, update.operation_id]).size, 3);

  // One deliberately saved manual change, specified by the operator in advance.
  const expected = structuredClone(encounter.draft);
  const actor = expected.entities.find((a) => a.id === edit.id);
  assert(actor && typeof edit.notes === 'string' && edit.notes.trim());
  assert(Number.isSafeInteger(edit.hp) && edit.hp > 0 && edit.hp < actor.max_hp);
  Object.assign(actor, { notes: edit.notes, hp: edit.hp });
  const revision = manual.encounter.revision;
  assert(Number.isSafeInteger(revision) && revision > 1 && Number.isSafeInteger(revision + 1));
  assert.deepEqual(viewAt(manual, revision), expected);
  const updated = operation(update, 'updated', revision + 1, 9);
  const retained = new Map(expected.entities.map((a) => [a.id, a]));
  checkActors(updated, pins, [4, 2, 3], retained);
  assert.deepEqual(
    updated.entities.filter((a) => retained.has(a.id)),
    expected.entities,
  );
  assert.deepEqual({ ...updated, entities: expected.entities }, expected);
  return { encounter: binding.encounter_id, initial: 8, updated: 9 };
}

// Compare wire evidence with an independent read of the committed Adventure.
function checkSceneSave(step, { world, create, repeat, firstPin }) {
  const { committed, capture, operation_id } = step;
  const { request, expected, draftEvents, draftReplies } = capture;
  const { revision, pin } = committed;
  const { document_id, scene_id } = firstPin;
  assert(Number.isSafeInteger(revision) && revision > 0);
  if (step === create) assert.deepEqual(pin, firstPin);
  else if (step === repeat) assert.deepEqual(committed, create.committed);
  else {
    assert.equal(pin.document_id, document_id);
    assert.equal(pin.scene_id, scene_id);
    assert(revision > create.committed.revision);
    assert(Number.isSafeInteger(pin.revision_n) && pin.revision_n > firstPin.revision_n);
    assert.match(pin.work_revision_id, uuid);
    assert.notEqual(pin.work_revision_id, firstPin.work_revision_id);
    assert.match(pin.content_sha256, /^[a-f0-9]{64}$/);
    assert.notEqual(pin.content_sha256, firstPin.content_sha256);
  }
  const origin = request.origin_work;
  if (origin) {
    assert.equal(origin.work.kind, 'plan');
    assert.equal(origin.work.object_id, document_id);
    if (origin.playable_target) {
      assert.equal(origin.playable_target.kind, 'scene');
      assert.equal(origin.playable_target.id, scene_id);
    }
  }
  if (!request.pending_scene) {
    assert.notEqual(step, create);
    assert.equal(origin.scene_saved, true);
    assert.equal(origin.playable_target.id, scene_id);
    assert.equal(origin.work.expected_revision, revision);
    assert.equal(origin.work.expected_revision_n, pin.revision_n);
    assert.equal(origin.work.expected_content_sha256, pin.content_sha256);
    assert.deepEqual(draftEvents, []);
    assert.deepEqual(draftReplies, []);
    return;
  }
  assert.notEqual(step, repeat);
  assert.equal(origin?.scene_saved ?? false, false);
  const { generation } = expected;
  assert(Number.isSafeInteger(generation) && generation >= 0);
  const target = { document_id, scene_id, generation };
  assert.deepEqual(request.pending_scene, target);
  const request_id = draftEvents[0]?.request_id;
  assert.match(request_id, uuid);
  const exchange = {
    client_turn_id: expected.client,
    request_id,
    turn_id: operation_id,
    attempt: 1,
    surface_id: 'plan',
    instance_id: expected.surface.instance_id,
    purpose: 'saved_scene',
  };
  assert.deepEqual(draftEvents, [
    { schema: 'dmb_build_turn_stream_v1', kind: 'draft_requested', world_id: world, ...exchange },
  ]);
  const { revision_n, content_sha256, work_revision_id } = pin;
  assert.deepEqual(draftReplies, [
    {
      method: 'POST',
      path: '/api/live/agent/worlds/' + encodeURIComponent(world) + '/conversation/draft-reply',
      status: 204,
      body: {
        ...exchange,
        draft: null,
        saved_scene: { target, revision, revision_n, content_sha256, work_revision_id },
      },
    },
  ]);
}

// Only the fixed direct-request case. Never infer authorization from a receipt.
function checkConversationPreparation(packet) {
  const { checkTurn } = require('./world.cjs');
  const summary = checkPreparation(packet);
  const { world, firstPin, create, retry, repeat, update } = packet;
  const clients = new Set();
  const thread = create.capture.saved.conversation_id;
  let sequence = create.capture.saved.sequence;
  const history = update.capture.history;
  const observed = history.messages.filter((m) => m.sequence >= sequence);
  assert.deepEqual(
    observed.map((m) => m.turn_id),
    [create, repeat, update].map((s) => s.operation_id),
  );
  for (const step of [create, repeat, update]) {
    const { capture, operation_id, result } = step;
    const { request, expected, saved } = capture;
    assert.deepEqual(capture.history, history);
    assert.equal(expected.world, world);
    assert.equal(expected.surface.surface_id, 'plan');
    assert.equal(saved.conversation_id, thread);
    assert.equal(saved.sequence, sequence++);
    assert.equal(expected.message, 'Prepare the combat.');
    assert.match(expected.client, uuid);
    assert(![create, repeat, update].some((s) => s.operation_id === expected.client));
    assert.equal(request.conversation_baseline.question_answer, undefined);
    assert.equal(saved.previous_question, undefined);
    assert(!clients.has(expected.client));
    clients.add(expected.client);
    checkSceneSave(step, packet);
    const { encounter_id, revision, roster_count, outcome } = result;
    checkTurn(capture, {
      turn_id: operation_id,
      document_id: firstPin.document_id,
      scene_id: firstPin.scene_id,
      encounter_id,
      revision,
      roster_count,
      outcome,
    });
  }
  // Recovery is a read of the same saved turn, never an extra creative Send.
  assert.deepEqual(retry.saved, create.capture.saved);
  return summary;
}

module.exports = { checkPreparation, checkConversationPreparation };
if (require.main === module) {
  const check = process.argv[3] === '--conversation' ? checkConversationPreparation : checkPreparation;
  assert(
    process.argv.length === 3 || (process.argv.length === 4 && process.argv[3] === '--conversation'),
  );
  console.log(JSON.stringify(check(JSON.parse(readFileSync(process.argv[2], 'utf8')))));
}
