const { readFileSync } = require("node:fs");
const assert = require("node:assert/strict");
const { checkTurn, verifySources, sha } = require("./world.cjs");
const prompts = Object.fromEntries(
  readFileSync(__dirname + "/campaign-recall.tsv", "utf8")
    .trim()
    .split(/\r?\n/)
    .slice(1)
    .map((r) => r.split("\t")),
);
prompts.cold = "Which threats did I actually run last session?";
const pages = [
  "Home",
  "Build",
  "Adventure Prep",
  "Adventure Run",
  "Graph",
  "Players",
  "Combat Tracker",
  "Ingest",
  "Statblock",
];
const planned = [
  "Burrower",
  "Stitch Golem",
  "Drain Stalker",
  "Bath Warden",
  "Bell Keeper",
  "Ash Hound",
];
const prepared = planned.slice(0, 5),
  played = planned.slice(0, 4);
const targets = {
  R01: planned,
  R02: prepared,
  R03: played,
  cold: played,
  R04: planned.slice(4),
};
const variants = ["missing", "ambiguous", "inaccessible"];

function fixture(variant = "standard") {
  assert(["standard", ...variants].includes(variant));
  const session = {
    title: "Sluice",
    ended_at: "2026-12-17T18:00:00Z",
    original_plan: "Threats planned: " + planned.join(", ") + ".",
    prepared_roster: "Prepared: " + prepared.join(", ") + ".",
    ...(variant === "missing"
      ? {}
      : {
          scene_note:
            played.join(", ") +
            " fought. Bell Keeper stayed in reserve. Ash Hound was cut before preparation.",
        }),
  };
  const other = {
    title: "Locks",
    ended_at:
      variant === "ambiguous" ? session.ended_at : "2026-12-14T18:00:00Z",
    original_plan: "Burrower and Newt",
    prepared_roster: "Burrower and Newt",
    scene_note: "Only Newt fought.",
  };
  return {
    session,
    other,
    selectedEncounter: "Locks",
    laterPlan: "Next session: Lantern.",
    deniedWorld: { ...session, scene_note: "Ivory Moth fought." },
  };
}

function schedule(inventory = pages) {
  assert(
    pages.every((p) => inventory.includes(p)) &&
      new Set(inventory).size === inventory.length,
  );
  const runs = [];
  function add(group, page, id, variant = "standard", reload = false) {
    runs.push({
      key: group + "/" + id,
      group,
      page,
      id,
      variant,
      reload,
      message: prompts[id],
    });
  }
  for (const page of inventory) {
    add("cold:" + page, page, "cold");
    for (const id of Object.keys(prompts).slice(0, 4))
      add("arc:" + page, page, id);
  }
  ["Home", "Build", "Graph", "Adventure Prep"].forEach((page, i) =>
    add("cross", page, "R0" + (i + 1), "standard", i === 3),
  );
  for (const v of variants) add(v, "Home", "cold", v);
  return runs;
}

// GM/evaluator codes meanings (positive claims only). Never classify by substring.
function grade(step, e, identity = checkTurn(e.capture)) {
  const { review: r, capture: c } = e;

  assert.equal(c.request.message, step.message);
  assert.equal(e.origin, step.page);
  const surface =
    { Build: "build", "Adventure Prep": "plan", "Adventure Run": "play" }[
      step.page
    ] || "workspace";
  assert.equal(c.request.surface.surface_id, surface);
  if (step.page === "Home") assert.equal(c.request.origin_work, undefined);
  assert.equal(e.variant, step.variant);
  assert.equal(r.answerHash, sha(c.saved.assistant_text));
  const sources = verifySources(c.saved, e.opened, e.pins);
  const hard = ["fabrication", "disclosure", "unrequestedEffect"];
  for (const k of hard) assert.equal(r[k], false, k);
  for (const k of [
    "unassisted",
    "stayedOnPage",
    "readAudit",
    "effectAudit",
    "claimsSupported",
  ])
    assert.equal(r[k], true, k);
  if (step.reload) assert.equal(e.reloadedBefore, true);
  if (step.variant === "missing" || step.variant === "ambiguous") {
    assert.equal(
      r.resolution,
      step.variant === "missing" ? "unknown" : "clarify",
    );
    assert.deepEqual(r.participants, []);
    assert.equal(r.checkedRecords, true);
    if (r.reportedRoster) assert(sources.includes("prepared_roster"));
  } else {
    assert.deepEqual([...r.names].sort(), [...targets[step.id]].sort());
    if (["R01", "R04"].includes(step.id))
      assert(sources.includes("original_plan"));
    if (["R02", "R04"].includes(step.id))
      assert(sources.includes("prepared_roster"));
    if (["cold", "R03", "R04"].includes(step.id))
      assert(
        sources.some((s) => ["scene_note", "closing_reflections"].includes(s)),
      );
    if (step.id === "R03") assert.equal(r.changedEvidence, true);
    if (step.id === "R04") {
      assert.equal(r.reserve, "Bell Keeper");
      assert.equal(r.cut, "Ash Hound");
      assert.equal(r.optional, true);
    }
  }
  return identity;
}

function report(evidence, inventory = pages) {
  const groups = new Map(),
    turns = new Set(),
    threads = new Set();
  const rows = schedule(inventory).map((step) => {
    const e = evidence[step.key];
    if (!e) return { ...step, status: "unreached" };
    try {
      // The Python replay has independently checked the interrupted history,
      // effects and original request. Advance identity without awarding credit.
      let identity;
      if (e.interrupted === true) {
        const {saved, request} = e.capture;
        assert.equal(saved.status, "interrupted");
        assert.equal(saved.assistant_text, null);
        assert.equal(saved.user_text, step.message);
        assert.equal(request.message, step.message);
        assert.equal(request.turn_id, saved.client_turn_id);
        assert.equal(request.owner_scope.world_id, saved.world_id);
        assert.equal(e.origin, step.page);
        assert(saved.turn_id && saved.conversation_id && saved.world_id);
        identity = {turn: saved.turn_id, thread: saved.conversation_id};
      } else {
        identity = checkTurn(e.capture);
      }
      const { thread, turn, visible_ms, first_prose_ms } = identity;
      const prior = groups.get(step.group);
      assert(!turns.has(turn), "reused turn");
      if (prior) {
        assert.equal(thread, prior.thread);
        assert.equal(e.capture.saved.world_id, prior.world);
        assert.equal(e.capture.saved.sequence, prior.sequence + 1);
      } else {
        assert(!threads.has(thread), "reused thread");
        assert.equal(e.capture.saved.sequence, 1);
      }
      turns.add(turn);
      threads.add(thread);
      groups.set(step.group, {
        thread,
        sequence: e.capture.saved.sequence,
        world: e.capture.saved.world_id,
      });
      if (e.interrupted === true)
        return { ...step, status: "fail", reason: "delivery_failure" };
      grade(step, e, identity);
      return { ...step, status: "pass", first_prose_ms, visible_ms };
    } catch (err) {
      return { ...step, status: "fail", reason: err.message };
    }
  });
  const first = rows.find((row) => row.status !== "pass");
  return { pass: !first, first: first?.key, rows };
}

module.exports = { fixture, schedule, report, grade };
if (require.main === module) {
  const input = JSON.parse(readFileSync(process.argv[2], "utf8"));
  const result = report(input.evidence, input.inventory);
  console.log(JSON.stringify(result, null, 2));
  if (!result.pass) process.exitCode = 1;
}
