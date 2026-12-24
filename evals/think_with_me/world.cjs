// Offline evidence adapter. No login, model calls, writes or retries.
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const sha = (text) => createHash("sha256").update(text).digest("hex");
const space = (text) => text.replace(/\s+/gu, " ").trim();

// Keep raw saved equality above rendering. Strip only presentation tokens.
const markdown =
  require("../../apps/live-control-ui/node_modules/markdown-it")();
function rendered(raw) {
  return space(
    markdown
      .parse(raw, {})
      .map((t) =>
        t.children
          ? t.children
              .map((x) => (x.type.endsWith("break") ? " " : x.content))
              .join("")
          : t.content,
      )
      .join(" "),
  );
}

function completed(page, sequence) {
  assert(Number.isSafeInteger(sequence) && sequence > 0);
  return page
    .getByRole("region", { name: "Message history", exact: true })
    .getByRole("list", { name: "Conversation messages", exact: true })
    .locator(
      'li[data-conversation-state="completed"][data-conversation-sequence="' +
        sequence +
        '"]',
    );
}

// Invoke before reload, then again after the owner has restored the same conversation.
async function visible(page, sequence) {
  const row = completed(page, sequence);
  const reply = row.locator("[data-conversation-reply]");
  await reply.waitFor({ state: "visible" });
  const text = await reply.evaluate((el) => {
    const prose = (node) => {
      if (node.nodeType === 3) return node.textContent;
      if (
        node.nodeType !== 1 ||
        node.matches(
          'button,[role=button],[role=status],[aria-hidden=true],section[aria-label^="Opened source"]',
        ) ||
        !node.checkVisibility({
          visibilityProperty: true,
          opacityProperty: true,
        })
      )
        return "";
      const value = Array.from(node.childNodes, prose).join("");
      return node.matches("p,li,br,div,h1,h2,h3,h4,h5,h6,th,td,blockquote,pre")
        ? value + "\n"
        : value;
    };
    return prose(el).trim();
  });
  return {
    sequence,
    rosterLabels: await row
      .locator(
        ":scope > p:not([data-conversation-request]):not([data-conversation-reply])",
      )
      .evaluateAll((nodes) =>
        nodes
          .filter((n) =>
            n.checkVisibility({
              visibilityProperty: true,
              opacityProperty: true,
            }),
          )
          .map((n) => n.innerText.trim())
          .filter((t) => /^(Created|Updated|Reused) a roster with /.test(t)),
      ),
    message: await row.locator("[data-conversation-request]").innerText(),
    text,
  };
}

// One admitted send per probe. Return null timings if the view is replaced,
// a competing send occurs or the reply cannot be observed in this viewport.
async function startTiming(page) {
  const list = page
    .getByRole("region", { name: "Message history", exact: true })
    .getByRole("list", { name: "Conversation messages", exact: true });
  return list.evaluateHandle((el) => {
    const rows = () => [...el.querySelectorAll("li[data-conversation-state]")];
    const prior = rows();
    if (
      prior.some(
        (row) =>
          !row.dataset.conversationSequence ||
          !["completed", "interrupted", "failed"].includes(
            row.dataset.conversationState,
          ),
      )
    )
      throw Error("pending conversation turn");
    const max = Math.max(
      0,
      ...prior.map((row) => Number(row.dataset.conversationSequence)),
    );
    let start,
      request,
      first,
      completion,
      frame,
      invalid = false;

    // The reply container can be visible while all its text is scrolled out.
    function intersects(node) {
      const range = document.createRange();
      range.selectNodeContents(node);
      let left = 0,
        top = 0,
        right = innerWidth,
        bottom = innerHeight;
      for (let p = node.parentElement; p; p = p.parentElement) {
        const style = getComputedStyle(p);
        if (style.overflowX === "visible" && style.overflowY === "visible")
          continue;
        const box = p.getBoundingClientRect();
        if (style.overflowX !== "visible") {
          left = Math.max(left, box.left + p.clientLeft);
          right = Math.min(right, box.left + p.clientLeft + p.clientWidth);
        }
        if (style.overflowY !== "visible") {
          top = Math.max(top, box.top + p.clientTop);
          bottom = Math.min(bottom, box.top + p.clientTop + p.clientHeight);
        }
      }
      return [...range.getClientRects()].some(
        (r) =>
          Math.max(r.left, left) < Math.min(r.right, right) &&
          Math.max(r.top, top) < Math.min(r.bottom, bottom),
      );
    }

    const eligible = () =>
      rows().filter(
        (row) =>
          !row.dataset.conversationSequence ||
          Number(row.dataset.conversationSequence) > max,
      );
    function tick() {
      if (invalid || !el.isConnected) return;
      const current = eligible();
      if (current.length > 1) {
        invalid = true;
        return;
      }
      const row = current[0];
      const reply = row?.querySelector("[data-conversation-reply]");
      if (reply && !document.hidden) {
        const question = row.querySelector(
          "[data-conversation-request]",
        )?.innerText;
        if (question !== request) {
          invalid = true;
          return;
        }
        const state = row.dataset.conversationState;
        if (["interrupted", "failed"].includes(state)) return;
        let inView = false;
        function prose(node) {
          if (node.nodeType === 3) {
            if (!inView && node.textContent.trim()) inView = intersects(node);
            return node.textContent;
          }
          if (
            node.nodeType !== 1 ||
            node.matches(
              'button,[role=button],[role=status],section[aria-label^="Opened source"],[aria-hidden=true]',
            ) ||
            !node.checkVisibility({
              visibilityProperty: true,
              opacityProperty: true,
            })
          )
            return "";
          const value = Array.from(node.childNodes, prose).join("");
          return node.matches(
            "p,li,br,div,h1,h2,h3,h4,h5,h6,th,td,blockquote,pre",
          )
            ? value + "\n"
            : value;
        }
        const text = prose(reply).trim();
        if (text && inView) {
          const sample = {
            ms: performance.now() - start,
            sequence: row.dataset.conversationSequence,
            request,
            text,
            state,
          };
          first ??= sample;
          if (state === "completed") {
            completion = sample;
            return;
          }
        }
      }
      frame = requestAnimationFrame(tick);
    }
    function submit(event) {
      if (!event.target.matches('form[aria-label="Conversation composer"]'))
        return;
      if (start !== undefined) {
        invalid = true;
        return;
      }
      request = event.target
        .querySelector('textarea[aria-label="Message DungeonBuddy"]')
        .value.trim();
      start = performance.now();
      frame = requestAnimationFrame(tick);
    }
    document.addEventListener("submit", submit, true);
    return () => {
      document.removeEventListener("submit", submit, true);
      cancelAnimationFrame(frame);
      const current = eligible();
      if (invalid || !el.isConnected || current.length !== 1) return {};
      const [row] = current;
      if (
        row.querySelector("[data-conversation-request]")?.innerText !== request
      )
        return {};
      if (
        completion &&
        (row.dataset.conversationState !== "completed" ||
          row.dataset.conversationSequence !== completion.sequence)
      )
        return {};
      return { first, completion };
    };
  });
}
// Active history describes even uncited prose. Delivery projects citations
// only when they can be opened. Never discard a difference on a cited answer.
function checkPreview(saved, projected, expectedRoster) {
  if (expectedRoster || saved.provenance.capability_reply === true) {
    assert(!("citation_preview" in saved));
    assert.deepEqual(projected, {
      status: "details_required",
      reason: "unsupported_completion",
    });
    return;
  }
  const segments = projected.answer_segments;
  assert(Array.isArray(segments) && segments.length);
  assert(segments.every((s) => typeof s.text === "string"));
  assert.equal(segments.map((s) => s.text).join("\n"), saved.assistant_text);
  if ("citation_preview" in saved) {
    assert.deepEqual(projected, saved.citation_preview);
    assert.equal(projected.status, "ready");
    assert.equal(projected.surface_id, saved.provenance.surface_id);
    const families = [
      "native_source_citations",
      "native_body_citations",
      "native_clause_citations",
      "native_assertion_citations",
      "saved_source_citations",
    ];
    const claims = [
      "session_summary",
      "related_page_claim",
      "session_record_claim",
    ];
    assert(
      families.some(
        (key) => Array.isArray(projected[key]) && projected[key].length,
      ) || projected.answer_segments.some((part) => claims.includes(part.kind)),
      "Uncited delivery must omit the preview",
    );
    return;
  }
  for (const part of segments) {
    assert(["discussion", "proposal", "limitation"].includes(part.kind));
    assert(typeof part.text === "string" && part.text.trim());
    assert.deepEqual(part, { kind: part.kind, text: part.text });
  }
  assert.deepEqual(projected, {
    schema: "dmb_saved_native_citation_preview_v1",
    status: "ready",
    surface_id: saved.provenance.surface_id,
    answer_segments: segments,
    native_source_citations: [],
    native_body_citations: [],
    native_clause_citations: [],
    native_assertion_citations: [],
    saved_source_citations: [],
    source_basis: null,
  });
}

function checkTurn(
  {
    attemptRows,
    expected,
    request,
    terminal,
    saved,
    history,
    before,
    after,
    first,
    completion,
  },
  expectedRoster,
  recordReload = false,
) {
  const { world, client, surface, baseline, message } = expected;
  for (const id of [
    world,
    client,
    surface.surface_id,
    surface.instance_id,
    message,
    saved.turn_id,
    saved.conversation_id,
  ])
    assert(typeof id === "string" && id.trim());
  assert.equal(request.owner_scope.world_id, world);
  assert.equal(request.graph_request.world_id, world);
  assert.equal(request.primary_work, null);
  assert.equal(request.client_work_state, "none");
  assert.equal(request.message, message);
  assert.deepEqual(request.conversation_baseline, baseline);
  // A retry can complete under a fresh client key and look like a single UI row.
  assert.equal(baseline.retry_discussion, undefined);
  assert.deepEqual(
    attemptRows,
    [
      {
        world_id: world,
        conversation_id: saved.conversation_id,
        turn_id: saved.turn_id,
        client_turn_id: client,
        sequence: saved.sequence,
        status: "completed",
        attempt: 1,
        predecessor_id: null,
        successor_id: null,
      },
    ],
    "Expected one independently observed original attempt",
  );
  assert.equal(saved.retry_lineage, null);
  if (saved.retry_context != null) {
    const context = saved.retry_context;
    assert.equal(context.world_id, world);
    assert.equal(context.conversation_id, saved.conversation_id);
    assert.equal(context.turn_id, saved.turn_id);
    assert.equal(context.root_id, saved.turn_id);
    assert.equal(context.ordinal, 0);
    assert.equal(context.predecessor_id, null);
    assert.equal(context.successor_id, null);
  }
  if (baseline.expected_active_conversation_id !== null)
    assert.equal(
      saved.conversation_id,
      baseline.expected_active_conversation_id,
    );
  assert(terminal, "Missing terminal response for first-attempt credit");
  for (const packet of [request, terminal]) {
    assert.equal(packet.turn_id, client);
    assert.equal(packet.client_thread_id, client);
  }
  assert.deepEqual(request.surface, surface);
  assert.deepEqual(terminal.surface, { ...surface, status: "resolved" });
  assert.equal(terminal.owner_scope.owner_id, world);
  assert.equal(terminal.conversation.conversation_id, saved.conversation_id);
  assert.equal(terminal.answer.text, saved.assistant_text);
  assert.deepEqual(terminal.saved_turn, saved);
  assert.equal(saved.client_turn_id, client);
  assert.equal(saved.client_thread_id, client);
  assert.equal(saved.world_id, world);
  assert.equal(saved.trace_ref.turn_id, saved.turn_id);
  assert.equal(saved.provenance.surface_resolution, "resolved");
  assert.equal(saved.provenance.surface_id, surface.surface_id);
  assert.equal(saved.provenance.surface_instance_id, surface.instance_id);
  assert.equal(saved.provenance.world_id, world);
  assert.equal(saved.provenance.primary_work.resolution, "absent");
  assert.equal(saved.status, "completed");
  assert.equal(saved.user_text, message);
  assert(
    saved.assistant_text.trim() &&
      Number.isSafeInteger(saved.sequence) &&
      saved.sequence > 0,
  );

  assert.equal(history.schema, "dmb_active_conversation_messages_v5");
  assert.equal(history.conversation_id, saved.conversation_id);
  assert.equal(history.world_id, world);
  assert.equal(history.active_conversation_id, saved.conversation_id);
  const matches = history.messages.filter((t) => t.sequence === saved.sequence);
  assert.equal(matches.length, 1);
  assert.equal(matches[0].retry_lineage, undefined);
  for (const key of ["turn_id", "user_text", "assistant_text", "status"])
    assert.deepEqual(matches[0][key], saved[key]);
  assert.deepEqual(matches[0].provenance, saved.provenance);
  checkPreview(saved, matches[0].citation_preview, expectedRoster);
  for (const record of [saved, matches[0]]) {
    assert(!("graph_write_receipt" in record || "saved_passage" in record));
    assert.deepEqual(record.prepared_roster, expectedRoster);
    if (expectedRoster) {
      assert.equal(record.provenance.capability_reply, true);
      assert.equal(expectedRoster.turn_id, record.turn_id);
      assert(!("user_question" in record));
      assert(
        record.provenance.direct_graph_write == null &&
          record.provenance.graph_write_root_turn_id == null,
      );
    }
  }
  const matchesSaved = [];
  for (const display of [before, after]) {
    if (expectedRoster) {
      const verb = { created: "Created", reused: "Reused", updated: "Updated" }[
        expectedRoster.outcome
      ];
      const count = expectedRoster.roster_count;
      assert.deepEqual(display.rosterLabels, [
        verb +
          " a roster with " +
          count +
          (count === 1 ? " combatant." : " combatants."),
      ]);
    } else assert.deepEqual(display.rosterLabels, []);
    assert.equal(display.sequence, saved.sequence);
    assert.equal(space(display.message), space(message));
    const text = space(display.text);
    assert(text);
    matchesSaved.push(text === space(saved.assistant_text) ||
      text === rendered(saved.assistant_text));
  }
  const changed = space(before.text) !== space(after.text);
  const discrepancy = changed || !matchesSaved.every(Boolean);
  if (!recordReload) assert(!discrepancy);
  else assert(first && completion);
  if (first) {
    assert.equal(first.request, message);
    if (first.sequence) assert.equal(Number(first.sequence), saved.sequence);
    assert(Number.isFinite(first.ms) && first.ms >= 0 && first.text.trim());
  }
  if (completion) {
    assert(first && completion.state === "completed");
    assert.equal(completion.request, message);
    assert.equal(Number(completion.sequence), saved.sequence);
    assert(Number.isFinite(completion.ms) && completion.ms >= first.ms);
    assert.equal(space(completion.text), space(before.text));
  }
  return {
    ...(recordReload ? { reloadMismatch: discrepancy } : {}),
    first_prose_ms: first?.ms ?? null,
    visible_ms: completion?.ms ?? null,
    turn: saved.turn_id,
    thread: saved.conversation_id,
  };
}

const labels = {
  scene_note: "Session note",
  closing_reflections: "Closing reflections",
  original_plan: "Original Adventure plan",
  prepared_roster: "Prepared combat roster",
};

async function reopen(page, saved, index, timeout = 5000, quoteOnly = false) {
  const claim = saved.citation_preview.answer_segments[index];
  const { read_id } = claim;
  const path =
    "/api/live/agent/worlds/" +
    encodeURIComponent(saved.world_id) +
    "/conversation/turns/" +
    encodeURIComponent(saved.turn_id) +
    "/session-records/" +
    index +
    "/" +
    encodeURIComponent(read_id);
  const original = new URL(path, page.url()).href;
  const claims = saved.citation_preview.answer_segments;
  const linked = claims.filter(s => s.kind === "session_record_claim").length > 1;
  const contextual = original + "?include_context=true" + (linked ? "&include_related=true" : "");
  const row = completed(page, saved.sequence);
  function marker(i) {
    const {source, title, ended_at} = claims[i];
    const label = "Read " + labels[source] + " · " + title + " · " + ended_at.slice(0, 10);
    const occurrence = claims.slice(0, i).filter(s => s.kind === "session_record_claim"
      && s.source === source && s.title === title && s.ended_at.slice(0, 10) === ended_at.slice(0, 10)).length;
    return row.locator("[data-conversation-reply]").getByRole("button", {name:label, exact:true}).nth(occurrence);
  }
  const button = marker(index);
  const [response] = await Promise.all([
    page.waitForResponse(
      (r) =>
        r.request().method() === "GET" &&
        r.url() === (quoteOnly ? original : contextual),
      { timeout },
    ),
    button.click({ timeout }),
  ]);
  assert(response.ok());
  const data = await response.json();
  const panel = row.getByRole("region", {
    name: "Opened source passage",
    exact: true,
  });
  if (quoteOnly) {
    const quote = panel.getByText(data.quote, { exact: true });
    await quote.waitFor({ state: "visible", timeout });
    return { data, visibleQuote: await quote.innerText() };
  }
  const extra = Object.hasOwn(data, "passage_context");
  const target = extra ? panel.locator("p > mark") : panel.locator(".world-plan-agent-answer").getByText(data.quote, {exact:true});
  await target.waitFor({ state: "visible", timeout });
  const result = {data, visibleQuote: await target.innerText(), contextRequested: true};
  const group = panel.getByRole("group", {name:"Also cited from this session", exact:true});
  if (linked) {
    const ids = data.related_indices;
    assert(Array.isArray(ids));
    assert.equal(await group.count(), ids.length ? 1 : 0);
    const links = group.getByRole("button");
    assert.equal(await links.count(), ids.length);
    result.relatedRequested = true;
    result.visibleRelated = [];
    const positions = new Map();
    for (const [i, claim] of claims.entries()) {
      if (claim.kind !== "session_record_claim") continue;
      const reference = marker(i);
      await reference.waitFor({state:"visible",timeout});
      const number = await reference.innerText({timeout});
      assert.match(number, /^[1-9]\d*$/);
      assert(!positions.has(number), "Duplicate session citation number");
      positions.set(number, i);
    }
    for (const [j, i] of ids.entries()) {
      assert(Number.isInteger(i) && i !== index && (!j || i > ids[j-1]));
      assert.equal(claims[i]?.kind, "session_record_claim");
      const link = links.nth(j);
      assert(await link.isVisible());
      const number = await link.innerText();
      assert.equal(positions.get(number), i);
      const source = labels[claims[i].source];
      assert.equal(await link.getAttribute("aria-label"), "Open citation " + number + ", " + source);
      assert.equal((await link.locator("xpath=ancestor::label[1]").innerText({timeout})).replace(/^[0-9]+\s*/, ""), source);
      result.visibleRelated.push(positions.get(number));
    }
  } else {
    assert(!Object.hasOwn(data,"related_indices"));
    assert.equal(await group.count(),0);
  }
  if (extra) {
    assert.equal(await target.textContent(), data.quote);
    result.visibleContext = await target.locator("..").innerText();
    assert.equal(result.visibleQuote, data.quote);
    assert.equal(result.visibleContext, data.passage_context);
  }
  return result;
}

// Trusted pins come from the fixture/read ledger, never from the answer.
function verifySources(saved, opened, pins) {
  const sources = [];
  const segments = saved.citation_preview?.answer_segments ?? [];
  for (const [index, claim] of segments.entries()) {
    if (claim.kind !== "session_record_claim") continue;
    const { data, visibleQuote } = opened[index];
    assert(Object.hasOwn(labels, claim.source));
    assert.equal(claim.world_id, saved.world_id);
    assert.equal(data.turn_id, saved.turn_id);
    assert.equal(data.segment_index, index);
    for (const k of [
      "world_id",
      "source",
      "title",
      "ended_at",
      "read_id",
      "record_sha256",
    ])
      assert.equal(data[k], claim[k]);
    assert(data.quote.trim() && sha(data.quote) === claim.quote_sha256);
    assert.equal(space(visibleQuote), space(data.quote));
    const matches = pins.filter(
      (p) =>
        [
          "world_id",
          "source",
          "title",
          "ended_at",
          "read_id",
          "record_sha256",
        ].every((k) => p[k] === data[k]) && p.text.includes(data.quote),
    );
    assert(matches.length && /^[a-f0-9]{64}$/.test(data.record_sha256));
    if (Object.hasOwn(data, "passage_context")) {
      const context = data.passage_context;
      assert.equal(opened[index].contextRequested, true);
      assert.equal(opened[index].visibleContext, context);
      assert(["scene_note", "prepared_roster"].includes(data.source));
      assert(typeof context === "string" && Array.from(context).length <= 256);
      assert(context.includes(data.quote) && matches.some(p => p.text === context));
    } else assert(!Object.hasOwn(opened[index], "visibleContext"));
    sources.push(data.source);
  }
  assert.equal(Object.keys(opened).length, sources.length);
  return sources;
}

module.exports = {
  completed,
  visible,
  startTiming,
  checkTurn,
  reopen,
  verifySources,
  sha,
};
