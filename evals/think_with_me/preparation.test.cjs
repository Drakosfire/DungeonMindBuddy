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

function conversation() {
  const p = sample();
  const thread = randomUUID();
  const message = 'Prepare the combat.';
  const world = p.world;
  const surface = { surface_id: 'plan', instance_id: 'original' };
  const history = {
    schema: 'dmb_active_conversation_messages_v5',
    world_id: world,
    active_conversation_id: thread,
    conversation_id: thread,
    messages: [],
  };
  for (const [i, step] of [p.create, p.repeat, p.update].entries()) {
    const client = randomUUID(),
      sequence = i + 1,
      turn_id = step.operation_id;
    const baseline = { expected_active_conversation_id: thread, expected_pointer_revision: 1 };
    const expected = { client, world, surface, message, baseline };
    const request = {
      turn_id: client,
      client_thread_id: client,
      owner_scope: { world_id: world },
      graph_request: { world_id: world },
      primary_work: null,
      client_work_state: 'none',
      message,
      surface,
      conversation_baseline: baseline,
      origin_work: {
        work: { kind: 'plan', object_id: p.firstPin.document_id },
        playable_target: { kind: 'scene', id: p.firstPin.scene_id },
      },
    };
    const { revision, encounter_id, roster_count, outcome } = step.result;
    const text = 'The combat is ready.';
    const saved = {
      turn_id,
      world_id: world,
      conversation_id: thread,
      sequence,
      status: 'completed',
      retry_lineage: null,
      trace_ref: { turn_id },
      client_thread_id: client,
      client_turn_id: client,
      user_text: message,
      assistant_text: text,
      provenance: {
        capability_reply: true,
        world_id: world,
        surface_id: 'plan',
        surface_resolution: 'resolved',
        surface_instance_id: 'original',
        primary_work: { resolution: 'absent' },
      },
      prepared_roster: {
        turn_id,
        document_id: p.firstPin.document_id,
        scene_id: p.firstPin.scene_id,
        revision,
        encounter_id,
        roster_count,
        outcome,
      },
    };
    const terminal = {
      turn_id: client,
      client_thread_id: client,
      owner_scope: { owner_id: world },
      surface: { ...surface, status: 'resolved' },
      conversation: { conversation_id: thread },
      answer: { text },
      saved_turn: structuredClone(saved),
    };
    const before = {
      message,
      sequence,
      text,
      rosterLabels: [
        [
          'Created a roster with 8 combatants.',
          'Reused a roster with 8 combatants.',
          'Updated a roster with 9 combatants.',
        ][i],
      ],
    };
    history.messages.push({
      ...structuredClone(saved),
      citation_preview: { status: 'details_required', reason: 'unsupported_completion' },
    });
    const pin = structuredClone(p.firstPin);
    if (i === 2)
      Object.assign(pin, {
        revision_n: 5,
        content_sha256: 'b'.repeat(64),
        work_revision_id: randomUUID(),
      });
    step.committed = { pin, revision: i === 2 ? 8 : 7 };
    Object.assign(request.origin_work.work, {
      expected_revision: step.committed.revision,
      expected_revision_n: pin.revision_n,
      expected_content_sha256: pin.content_sha256,
    });
    request.origin_work.scene_saved = true;
    delete history.messages.at(-1).retry_lineage;
    step.capture = {
      attemptRows: [
        {
          world_id: world,
          conversation_id: thread,
          turn_id: saved.turn_id,
          client_turn_id: client,
          sequence,
          status: 'completed',
          attempt: 1,
          predecessor_id: null,
          successor_id: null,
        },
      ],
      draftEvents: [],
      draftReplies: [],
      expected,
      request,
      terminal,
      saved,
      history,
      before,
      after: structuredClone(before),
    };
  }
  pending(p.create);
  p.retry.saved = structuredClone(p.create.capture.saved);
  return p;
}

test('reloaded historical counts remain bound to the original preparation turn', () => {
  const { checkConversationPreparation } = require('./preparation.cjs');
  assert.equal(checkConversationPreparation(conversation()).updated, 9);
  for (const mutate of [
    (p) => {
      const c = p.repeat.capture;
      c.saved.citation_preview = c.terminal.saved_turn.citation_preview =
        c.history.messages[1].citation_preview;
    },
    (p) => {
      const c = p.repeat.capture;
      const id = c.saved.turn_id;
      c.expected.client = id;
      for (const x of [c.request, c.terminal]) x.turn_id = x.client_thread_id = id;
      for (const x of [c.saved, c.terminal.saved_turn]) x.client_turn_id = x.client_thread_id = id;
    },
    (p) => {
      const c = p.repeat.capture;
      const question_turn = randomUUID();
      c.request.conversation_baseline.question_answer = { question_turn };
      c.saved.previous_question = c.terminal.saved_turn.previous_question = question_turn;
    },
    (p) =>
      (p.repeat.capture.saved.previous_question =
        p.repeat.capture.terminal.saved_turn.previous_question =
          randomUUID()),
    (p) => (p.update.capture.history.messages[2].citation_preview.reason = 'invalid_presentation'),
    (p) => delete p.update.capture.history.messages[2].citation_preview,

    (p) =>
      (p.create.capture.history = {
        ...p.create.capture.history,
        messages: p.create.capture.history.messages.slice(0, 1),
      }),
    (p) => p.update.capture.history.messages.push({ ...p.update.capture.saved, sequence: 4 }),
    (p) => (p.create.capture.after.rosterLabels = ['Created a roster with 9 combatants.']),
    (p) => (p.update.capture.before.rosterLabels = []),
    (p) => (p.repeat.capture.terminal.saved_turn.prepared_roster.outcome = 'created'),
    (p) => (p.retry.saved.prepared_roster.roster_count = 9),
    (p) => (p.update.capture.request.origin_work.playable_target.id = 'scene:sibling'),
    (p) => (p.repeat.capture.history.messages[1].prepared_roster.revision = 3),
    (p) => (p.create.capture.history.messages[0].prepared_roster.roster_count = 9),
    (p) => (p.create.capture.history.messages[0].user_question = {}),
    (p) => (p.repeat.capture.history.messages[1].provenance.capability_reply = false),
    (p) => delete p.update.capture.history.messages[2].prepared_roster,
    (p) => {
      const c = p.repeat.capture;
      for (const t of [c.saved, c.terminal.saved_turn, c.history.messages[1]])
        t.prepared_roster.encounter_id = p.firstPin.document_id;
    },
  ]) {
    const p = conversation();
    mutate(p);
    assert.throws(() => checkConversationPreparation(p), String(mutate));
  }
});

function pending(step) {
  const { expected, request, draftEvents, draftReplies } = step.capture;
  const {
    revision,
    pin: { document_id, scene_id, ...fields },
  } = step.committed;
  delete request.origin_work;
  expected.generation = 5;
  request.pending_scene = { document_id, scene_id, generation: 5 };
  const ids = {
    client_turn_id: expected.client,
    request_id: randomUUID(),
    turn_id: step.operation_id,
    attempt: 1,
    surface_id: 'plan',
    instance_id: 'original',
    purpose: 'saved_scene',
  };
  draftEvents.push({
    schema: 'dmb_build_turn_stream_v1',
    kind: 'draft_requested',
    world_id: expected.world,
    ...ids,
  });
  draftReplies.push({
    method: 'POST',
    path: '/api/live/agent/worlds/pool/conversation/draft-reply',
    status: 204,
    body: {
      ...ids,
      draft: null,
      saved_scene: { target: { ...request.pending_scene }, revision, ...fields },
    },
  });
}

test('only the committed edit can authorize preparation before autosave', () => {
  const { checkConversationPreparation: check } = require('./preparation.cjs');
  const p = conversation();
  pending(p.update);
  const earlier = structuredClone(p.repeat.capture.request.origin_work);
  p.update.capture.request.origin_work = earlier;
  for (const flag of [true, false]) {
    earlier.scene_saved = flag;
    assert.throws(() => check(p));
  }
  delete earlier.scene_saved;
  check(p);
  p.update.capture.draftReplies[0].body.saved_scene.revision = 7;
  assert.throws(() => check(p));
  for (const change of [
    (c) => delete c.request.pending_scene,
    (c) => c.draftEvents.push(c.draftEvents[0]),
    (c) => c.draftReplies.push(c.draftReplies[0]),
    (c) => c.draftReplies.pop(),
    (c) => (c.draftEvents[0].purpose = 'draft'),
    (c) => (c.draftEvents[0].world_id = 'other'),
    (c) => c.expected.generation++,
    (c, b) => (b.request_id = randomUUID()),
    (c, b) => (b.draft = 'text'),
    (c, b) => (b.saved_scene = null),
    (c, b) => (b.saved_scene.target.scene_id = 'scene:other'),
    (c, b) => b.saved_scene.target.generation++,
    (c, b) => (b.saved_scene.work_revision_id = randomUUID()),
    (c, b) => (b.saved_scene.content_sha256 = 'c'.repeat(64)),
    (c, b) => b.saved_scene.revision_n--,
    (c, b, x) => x.repeat.capture.request.origin_work.work.expected_revision--,
    (c, b, x) => (x.update.committed = structuredClone(x.create.committed)),
  ]) {
    const x = conversation(),
      c = x.create.capture;
    change(c, c.draftReplies[0].body, x);
    assert.throws(() => check(x), String(change));
  }
});
