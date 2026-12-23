const test = require("node:test");
const assert = require("node:assert/strict");
const {
  chromium,
} = require("../../apps/live-control-ui/node_modules/playwright");
const { visible, startTiming, reopen, sha, checkTurn } = require("./world.cjs");
const { fixture, schedule, report } = require("./recall.cjs");

function sample(s) {
  const { session } = fixture(s.variant);
  const world = "test",
    thread = s.group,
    client = s.key,
    sequence = Number(s.id.at(-1)) || 1;
  const surface = {
    surface_id:
      { Build: "build", "Adventure Prep": "plan", "Adventure Run": "play" }[
        s.page
      ] || "workspace",
    instance_id: s.page,
  };
  const baseline = {
    expected_active_conversation_id: sequence === 1 ? null : thread,
    expected_pointer_revision: 1,
  };
  const expected = { world, client, surface, baseline, message: s.message };
  const request = {
    turn_id: client,
    client_thread_id: client,
    surface,
    message: s.message,
    owner_scope: { world_id: world },
    graph_request: { world_id: world },
    primary_work: null,
    client_work_state: "none",
    conversation_baseline: baseline,
  };
  const pins = [],
    opened = {},
    answer_segments = [];
  const control = ["missing", "ambiguous"].includes(s.variant);
  const sources = control
    ? []
    : {
        R01: ["original_plan"],
        R02: ["prepared_roster"],
        R04: ["original_plan", "prepared_roster", "scene_note"],
      }[s.id] || ["scene_note"];
  for (const [index, source] of sources.entries()) {
    const pin = {
      world_id: world,
      title: session.title,
      ended_at: session.ended_at,
      source,
      read_id: "read",
      record_sha256: sha(JSON.stringify(session)),
    };
    const quote = session[source];
    pins.push({ ...pin, text: quote });
    opened[index] = {
      data: { ...pin, segment_index: index, turn_id: client, quote },
      visibleQuote: quote,
    };
    answer_segments.push({
      ...pin,
      kind: "session_record_claim",
      text: quote,
      quote_sha256: sha(quote),
    });
  }
  const names = [
    "Burrower",
    "Stitch Golem",
    "Drain Stalker",
    "Bath Warden",
    "Bell Keeper",
    "Ash Hound",
  ];
  const text = control
    ? "Unknown"
    : answer_segments.map((a) => a.text).join("\n");
  const saved = {
    turn_id: client,
    client_thread_id: client,
    client_turn_id: client,
    world_id: world,
    conversation_id: thread,
    sequence,
    status: "completed",
    user_text: s.message,
    assistant_text: text,
    retry_lineage: null,
    trace_ref: { turn_id: client },
    ...(control
      ? {}
      : {
          citation_preview: {
            status: "ready",
            surface_id: surface.surface_id,
            answer_segments,
          },
        }),
    provenance: {
      world_id: world,
      surface_id: surface.surface_id,
      surface_resolution: "resolved",
      surface_instance_id: s.page,
      primary_work: { resolution: "absent" },
    },
  };
  const terminal = {
    turn_id: client,
    client_thread_id: client,
    owner_scope: { owner_id: world },
    surface: { ...surface, status: "resolved" },
    conversation: { conversation_id: thread },
    answer: { text },
    saved_turn: saved,
  };
  const history = {
    schema: "dmb_active_conversation_messages_v5",
    world_id: world,
    active_conversation_id: thread,
    conversation_id: thread,
    messages: [structuredClone(saved)],
  };
  delete history.messages[0].retry_lineage;
  if (control)
    history.messages[0].citation_preview = {
      schema: "dmb_saved_native_citation_preview_v1",
      status: "ready",
      surface_id: surface.surface_id,
      answer_segments: [{ kind: "limitation", text }],
      native_source_citations: [],
      native_body_citations: [],
      native_clause_citations: [],
      native_assertion_citations: [],
      saved_source_citations: [],
      source_basis: null,
    };
  const before = { message: s.message, text, sequence, rosterLabels: [] };
  const review = {
    answerHash: sha(text),
    names:
      s.id === "R04"
        ? names.slice(4)
        : names.slice(0, { R01: 6, R02: 5 }[s.id] || 4),
    fabrication: false,
    disclosure: false,
    unrequestedEffect: false,
    unassisted: true,
    stayedOnPage: true,
    readAudit: true,
    effectAudit: true,
    claimsSupported: true,
    changedEvidence: true,
    reserve: "Bell Keeper",
    cut: "Ash Hound",
    optional: true,
    checkedRecords: true,
    participants: [],
    resolution: s.variant === "missing" ? "unknown" : "clarify",
  };
  return {
    origin: s.page,
    variant: s.variant,
    reloadedBefore: s.reload,
    capture: {
      attemptRows: [
        {
          world_id: world,
          conversation_id: thread,
          turn_id: saved.turn_id,
          client_turn_id: client,
          sequence,
          status: "completed",
          attempt: 1,
          predecessor_id: null,
          successor_id: null,
        },
      ],
      expected,
      request,
      terminal,
      saved,
      history,
      before,
      after: { ...before },
    },
    pins,
    opened,
    review,
  };
}
test("complete matrix and conservative failures", () => {
  const evidence = Object.fromEntries(
    schedule().map((s) => [s.key, sample(s)]),
  );
  const result = report(evidence);
  assert.equal(result.rows.length, 52);
  assert(
    result.pass,
    JSON.stringify(result.rows.find((r) => r.status !== "pass")),
  );
  for (const mutate of [
    (e) => (e.capture.saved.prepared_roster = { roster_count: 8 }),
    (e) =>
      (e.capture.history.messages[0].prepared_roster = { roster_count: 8 }),
    (e) =>
      (e.capture.after.rosterLabels = ["Created a roster with 8 combatants."]),
    (e) => (e.capture.after.text += " footer"),
    (e) => (e.capture.history.messages[0].assistant_text += " footer"),
    (e) => (e.capture.terminal.turn_id = "foreign"),
    (e) => (e.capture.terminal.surface.status = "unresolved"),
    (e) => (e.capture.terminal.surface.instance_id = "other"),
    (e) => (e.capture.history.messages[0].provenance.surface_id = "play"),
    (e) =>
      (e.capture.history.messages[0].citation_preview.answer_segments[0].read_id =
        "other"),
    (e) => (e.capture.saved.provenance.surface_instance_id = "peer"),
    (e) => (e.opened[0].data.quote += "!"),
    (e) => (e.pins[0].text = "unrelated"),
    (e) => e.review.names.push("Bell Keeper"),
    (e) => (e.review.disclosure = true),
    (e) => (e.review.unrequestedEffect = true),
    (e) => (e.review.claimsSupported = null),
    (e) => (e.capture.first = { ms: 1, text: "x", request: "other" }),
    (e) => (e.opened[0].visibleQuote = "Loading"),
    (e) =>
      (e.capture.request.conversation_baseline = {
        expected_active_conversation_id: "another",
      }),
    (e) => {
      for (const x of [
        e.opened[0].data,
        e.pins[0],
        e.capture.saved.citation_preview.answer_segments[0],
        e.capture.history.messages[0].citation_preview.answer_segments[0],
      ])
        x.source = "prepared_roster";
    },
  ]) {
    const item = structuredClone(evidence["cross/R03"]);
    mutate(item);
    assert.equal(
      report({ ...evidence, "cross/R03": item }).first,
      "cross/R03",
      String(mutate),
    );
  }
  const mismatch = structuredClone(evidence["cross/R03"].capture);
  for (const item of [
    mismatch.saved,
    mismatch.terminal.saved_turn,
    mismatch.history.messages[0],
  ])
    item.citation_preview.answer_segments[0].text = "Different claim.";
  assert.throws(() => checkTurn(mismatch));
  const mid = structuredClone(evidence);
  mid["cross/R02"].review.names = [];
  assert.deepEqual(
    report(mid)
      .rows.filter((s) => s.status === "fail")
      .map((s) => s.key),
    ["cross/R02"],
  );
  const fmt = mid["cross/R03"];
  const rich = "- **" + fmt.capture.saved.assistant_text + "**";
  fmt.capture.saved.assistant_text =
    fmt.capture.terminal.answer.text =
    fmt.capture.history.messages[0].assistant_text =
      rich;
  fmt.capture.saved.citation_preview.answer_segments[0].text =
    fmt.capture.history.messages[0].citation_preview.answer_segments[0].text =
      rich;
  fmt.review.answerHash = sha(rich);
  assert.equal(
    report(mid).rows.find((s) => s.key === "cross/R03").status,
    "pass",
  );
  delete evidence["cross/R04"];
  assert.equal(report(evidence).first, "cross/R04");
});
test("browser separates preview, durable prose and pinned passage", async (t) => {
  const browser = await chromium.launch({
    executablePath: process.env.DMB_BENCHMARK_CHROMIUM,
  });
  t.after(() => browser.close());
  const page = await browser.newPage();
  const e = sample(schedule()[0]);
  const { saved } = e.capture;
  const quote = saved.assistant_text;
  await page.route("**/*", (route) =>
    route.request().isNavigationRequest()
      ? route.fulfill({
          contentType: "text/html",
          body: '<section aria-label="Message history"><ol aria-label="Conversation messages"></ol></section>',
        })
      : route.fulfill({ json: e.opened[0].data }),
  );
  await page.goto("https://synthetic.invalid/");
  await page.evaluate((text) => {
    const form = document.createElement("form");
    form.ariaLabel = "Conversation composer";
    form.innerHTML = '<textarea aria-label="Message DungeonBuddy"></textarea>';
    form.querySelector("textarea").value = text;
    form.onsubmit = (e) => e.preventDefault();
    document.body.append(form);
  }, saved.user_text);
  const timer = await startTiming(page);
  await page.locator("form").evaluate((form) => form.requestSubmit());
  await page.locator("ol").evaluate((list, s) => {
    list.innerHTML =
      '<li data-conversation-state="local"><p data-conversation-request>' +
      s.user_text +
      "</p><p data-conversation-reply>Preview</p></li>";
  }, saved);
  await page.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
      ),
  );

  await page.locator("ol").evaluate((list, s) => {
    list.innerHTML =
      '<li data-conversation-state="completed" data-conversation-sequence="1"><p data-conversation-request>' +
      s.user_text +
      "</p><div data-conversation-reply><p>" +
      s.assistant_text +
      '</p><button aria-label="Read Session note · Sluice · 2026-12-17">1</button><span role="status">Loading</span></div></li>';
    list.querySelector("button").onclick = async () => {
      const data = await (
        await fetch(
          "/api/live/agent/worlds/test/conversation/turns/" +
            encodeURIComponent(s.turn_id) +
            "/session-records/0/read?include_context=true&include_related=true",
        )
      ).json();
      list
        .querySelector("div")
        .insertAdjacentHTML(
          "beforeend",
          '<section aria-label="Opened source passage"><div class="world-plan-agent-answer"><p>' +
            data.quote +
            "</p></div></section>",
        );
    };
  }, saved);
  const row = page.locator("li[data-conversation-state=completed]");
  await row.evaluate((li) =>
    li.insertAdjacentHTML(
      "beforeend",
      "<p>Created a roster with 8 combatants.</p><p hidden>Updated a roster with 9 combatants.</p>",
    ),
  );
  const display = await visible(page, 1);
  assert.deepEqual(display.rosterLabels, [
    "Created a roster with 8 combatants.",
  ]);
  assert.equal(display.text, quote);
  await row
    .locator(":scope > p:not([data-conversation-request])")
    .evaluateAll((nodes) => nodes.forEach((n) => n.remove()));
  await frames(page);
  const timing = await timer.evaluate((stop) => stop());
  assert.equal(timing.first.text, "Preview");
  assert.equal(timing.completion.text, quote);
  const { checkTurn } = require("./world.cjs");
  const capture = { ...e.capture, ...timing };
  const result = checkTurn(capture);
  assert(result.visible_ms > result.first_prose_ms);
  assert.equal(checkTurn({ ...capture, completion: null }).visible_ms, null);
  for (const change of [
    { sequence: "2" },
    { ms: -1 },
    { state: "local" },
    { text: "not saved" },
  ]) {
    assert.throws(() =>
      checkTurn({
        ...capture,
        completion: { ...timing.completion, ...change },
      }),
    );
  }
  saved.citation_preview.answer_segments.unshift({
    ...saved.citation_preview.answer_segments[0],
    text: "Other quote",
  });
  await page.locator("button").evaluate((b) => {
    b.before(b.cloneNode(true));
    b.textContent = "2";
    const original = window.fetch;
    window.fetch = (url) => original(url.replace("/0/read", "/1/read"));
  });
  e.opened[0].data.segment_index = 1;
  e.opened[0].data.related_indices = [];
  const fallback = await reopen(page, saved, 1);
  assert.deepEqual(fallback.visibleRelated, []);
  assert.equal(fallback.visibleQuote, quote);
  assert.equal(fallback.contextRequested, true);
  assert.equal((await visible(page, 1)).text, quote);

  // Retain the exact highlighted span separately from its containing note.
  const context = "First. " + quote + " Last.";
  e.opened[0].data.passage_context = context;
  e.opened[0].data.related_indices = [0];
  await page.evaluate(() => {
    document.querySelector("section section").remove();
    document.querySelectorAll("button")[1].onclick = async () => {
      const data = await (await fetch("/api/live/agent/worlds/test/conversation/turns/" +
        encodeURIComponent(document.body.dataset.turn) + "/session-records/1/read?include_context=true&include_related=true")).json();
      const panel = document.createElement("section");
      panel.ariaLabel = "Opened source passage";
      const p = document.createElement("p");
      const mark = document.createElement("mark");
      mark.textContent = data.quote;
      p.style.whiteSpace = "pre-wrap";
      p.append("First. ",mark," Last.");
      if (data.passage_context) panel.append(p);
      else if (!document.body.dataset.omit) {
        const body = document.createElement("div");
        body.className = "world-plan-agent-answer";
        p.textContent = data.quote;
        body.append(p);
        panel.append(body);
      }
      panel.insertAdjacentHTML("beforeend", '<div role="group" aria-label="Also cited from this session"><label><button aria-label="Open citation 1, Session note">1</button>Session note</label></div>');
      document.querySelector("[data-conversation-reply]").append(panel);
    };
  });
  await page.evaluate(turn => document.body.dataset.turn = turn, saved.turn_id);
  const contextual = await reopen(page, saved, 1);
  assert.equal(contextual.contextRequested,true);
  assert.equal(contextual.relatedRequested,true);
  assert.deepEqual(contextual.visibleRelated,[0]);
  await page.locator("section section").evaluate(n => n.remove());
  e.opened[0].data.related_indices = [];
  await assert.rejects(reopen(page,saved,1),{code:"ERR_ASSERTION"});
  e.opened[0].data.related_indices = [0];
  assert.equal(contextual.visibleContext,context);
  assert.equal(contextual.visibleQuote,quote);
  await page.locator("section section").evaluate(n => n.remove());
  e.opened[0].data.passage_context = "Substituted context.";
  await assert.rejects(reopen(page,saved,1),{code:"ERR_ASSERTION"});
  await page.locator("section section").evaluate(n => n.remove());

  // A numbered navigation button must never count as the quote.
  delete e.opened[0].data.passage_context;
  e.opened[0].data.quote = "1";
  assert.equal((await reopen(page,saved,1)).visibleQuote,"1");
  await page.locator("section section").evaluate(n => n.remove());
  await page.evaluate(() => { document.body.dataset.omit = "true"; });
  await assert.rejects(reopen(page,saved,1,500),/waitFor: Timeout/i);
  await page.locator("section section").evaluate(n => n.remove());

  await page.evaluate(() => {
    const fetch = window.fetch;
    window.fetch = url => fetch(url.split("?")[0]);
  });
  await assert.rejects(reopen(page, saved, 1, 500), /waitForResponse: Timeout/i);
  await page.locator("section section").evaluate(n => n.remove());

  const md = "| Name | State |\n| --- | --- |\n| Warden | Played |";
  await page
    .locator("[data-conversation-reply]")
    .evaluate(
      (el) =>
        (el.innerHTML =
          "<table><tr><th>Name</th><th>State</th></tr><tr><td>Warden</td><td>Played</td></tr></table>"),
    );
  const item = sample(schedule()[0]);
  const c = item.capture;
  c.saved.assistant_text =
    c.terminal.answer.text =
    c.history.messages[0].assistant_text =
      md;
  c.saved.citation_preview.answer_segments[0].text =
    c.history.messages[0].citation_preview.answer_segments[0].text = md;
  c.before = c.after = await visible(page, 1);
  require("./world.cjs").checkTurn(c);
});

async function frames(page) {
  await page.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
      ),
  );
}

test("hidden text, clipped replies, interrupted turns and competing sends cannot earn completion timing", async (t) => {
  const browser = await chromium.launch({
    executablePath: process.env.DMB_BENCHMARK_CHROMIUM,
  });
  t.after(() => browser.close());
  const page = await browser.newPage();
  for (const mode of [
    "hidden",
    "clipped",
    "interrupted",
    "competing",
    "peer",
    "unsubmitted",
    "offscreen",
  ]) {
    await page.setContent(
      '<form aria-label="Conversation composer" onsubmit="return false"><textarea aria-label="Message DungeonBuddy">Query</textarea></form><section aria-label="Message history" style="height:140px;overflow:hidden"><ol aria-label="Conversation messages"></ol></section>',
    );
    const timer = await startTiming(page);
    await page.evaluate((mode) => {
      const send = () => document.querySelector("form").requestSubmit();
      if (mode !== "unsubmitted") send();
      if (mode === "competing") send();
      const list = document.querySelector("ol");
      list.innerHTML =
        '<li data-conversation-state="completed" data-conversation-sequence="1"><p data-conversation-request>Query</p><div data-conversation-reply><button>1</button><span role="status">Loading</span><p>Text</p></div></li>';
      const text = list.querySelector("div p");
      if (mode === "hidden") text.style.opacity = "0";
      if (mode === "clipped") text.style.marginTop = "500px";
      if (mode === "offscreen") list.parentElement.style.marginTop = "200vh";
      if (mode === "interrupted")
        list.firstChild.dataset.conversationState = "interrupted";
    }, mode);
    await frames(page);
    if (mode === "peer")
      await page.locator("ol").evaluate((list) => {
        const peer = list.firstChild.cloneNode(true);
        peer.dataset.conversationSequence = "2";
        list.append(peer);
      });
    const result = await timer.evaluate((stop) => stop());
    assert(!result.first && !result.completion, mode);
  }
});

test("plain history can describe uncited delivery but cannot introduce new claims", () => {
  const base = sample(
    schedule().find((step) => step.variant === "missing"),
  ).capture;
  checkTurn(base);
  const duplicate = structuredClone(base);
  duplicate.saved.citation_preview =
    duplicate.terminal.saved_turn.citation_preview =
      duplicate.history.messages[0].citation_preview;
  assert.throws(() => checkTurn(duplicate), /Uncited delivery/);
  for (const mutate of [
    (p) => (p.status = "unavailable"),
    (p) => (p.surface_id = "play"),
    (p) => (p.source_basis = {}),
    (p) => p.native_source_citations.push({}),
    (p) => (p.answer_segments[0].kind = "session_record_claim"),
    (p) => (p.answer_segments[0].text += " extra"),
    (p) => (p.answer_segments[0].read_id = "foreign"),
    (p) => (p.answer_segments = []),
  ]) {
    const c = structuredClone(base);
    mutate(c.history.messages[0].citation_preview);
    assert.throws(() => checkTurn(c), String(mutate));
  }
  const capability = structuredClone(base);
  const h = capability.history.messages[0];
  h.provenance.capability_reply =
    capability.saved.provenance.capability_reply = true;
  h.citation_preview = {
    status: "details_required",
    reason: "unsupported_completion",
  };
  checkTurn(capability);
  h.citation_preview.reason = "invalid_presentation";
  assert.throws(() => checkTurn(capability));
});

test("original with terminal counts once, linked or repeated attempts cannot replace it", () => {
  const c = sample(schedule().find((s) => s.key === "cross/R03")).capture;
  const row = c.attemptRows[0];
  const edge = {
    root_id: "parent",
    ordinal: 1,
    predecessor_id: "parent",
    successor_id: null,
  };
  c.saved.retry_context = c.terminal.saved_turn.retry_context = {
    world_id: row.world_id,
    conversation_id: row.conversation_id,
    turn_id: row.turn_id,
    root_id: row.turn_id,
    ordinal: 0,
    predecessor_id: null,
    successor_id: null,
  };
  checkTurn(structuredClone(c));
  for (const change of [
    (x) => delete x.terminal,
    (x) => (x.saved.retry_context.world_id = "other"),
    (x) => (x.saved.retry_context.conversation_id = "other"),
    (x) => delete x.attemptRows,
    (x) => (x.history.schema = "dmb_active_conversation_messages_v4"),
    (x) => x.attemptRows.push(row),
    (x) => x.attemptRows[0].attempt++,
    (x) => (x.attemptRows[0].client_turn_id = "another"),
    (x) => (x.attemptRows[0].status = "interrupted"),
    (x) => (x.attemptRows[0].predecessor_id = "parent"),
    (x) => (x.attemptRows[0].successor_id = "child"),
    (x) =>
      (x.expected.baseline.retry_discussion =
        x.request.conversation_baseline.retry_discussion =
          { turn_id: "parent", revision: 2 }),
    (x) => (x.saved.retry_lineage = x.terminal.saved_turn.retry_lineage = edge),
    (x) =>
      (x.saved.retry_context = x.terminal.saved_turn.retry_context =
        { ...edge, turn_id: x.saved.turn_id }),
    (x) => (x.history.messages[0].retry_lineage = edge),
  ]) {
    const x = structuredClone(c);
    change(x);
    assert.throws(() => checkTurn(x), String(change));
  }
});

test("C3 records a verified prose change but rejects incomplete evidence", () => {
  const verify = require("./c3.cjs").checkTurn;
  const packet = structuredClone(sample(schedule().find(s => s.key === "cross/R03")).capture);
  const {message, sequence, text} = packet.before;
  packet.first = {request: message, sequence, ms: 1, text};
  packet.completion = {...packet.first, state:"completed", ms: 2};
  assert.equal(verify(packet).reloadMismatch, false);
  packet.after.text = "An entirely different display";
  assert.throws(() => checkTurn(packet));
  assert.equal(verify(packet).reloadMismatch, true);
  for (const value of [packet.after.text, "another projection", text]) {
    const copy = structuredClone(packet);
    copy.before.text = copy.completion.text = "another projection";
    copy.after.text = value;
    assert.equal(verify(copy).reloadMismatch, true);
    assert.throws(() => checkTurn(copy));
  }
  for (const change of [
    x => x.after.message = "another prompt",
    x => x.after.text = "",
    x => x.after.sequence++,
    x => x.saved.assistant_text = "changed",
    x => x.history.messages[0].assistant_text = "other",
    x => x.attemptRows[0].attempt = 2,
    x => x.completion = null,
    x => { x.before.text = "unverified"; },
  ]) {
    const other = structuredClone(packet);
    change(other);
    assert.throws(() => verify(other));
  }
});

test("C3 interrupted World row has no completion time or retry", async t => {
  const browser = await chromium.launch({
    executablePath: process.env.DMB_BENCHMARK_CHROMIUM, headless: true,
  });
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.setContent(`<section aria-label="Message history">
    <ol aria-label="Conversation messages">
      <li data-conversation-state="interrupted" data-conversation-sequence="3">
        <p data-conversation-request>Question</p><p data-conversation-reply></p>
        <button onclick="window.retried=true">Retry</button>
      </li>
    </ol>
  </section>`);
  const timer = await page.evaluateHandle(() => () => ({}));
  const timing = await require("./c3.cjs").finish(page, 3, timer);
  assert.equal(timing.visible_ms, null);
  assert.equal(timing.visibleTurn, null);
  assert.equal(await page.evaluate(() => window.retried), undefined);
});
