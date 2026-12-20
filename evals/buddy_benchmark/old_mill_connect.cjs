const assert = require("node:assert/strict");
const { writeFileSync } = require("node:fs");
const { chromium } = require(process.env.DMB_BENCHMARK_PLAYWRIGHT);
const env = process.env;
const origin = env.DMB_BENCHMARK_BROWSER_ORIGIN;
const world = env.DMB_BENCHMARK_WORLD;
const prep = origin + "/plan?world=" + world + "&documentId=" + env.DMB_BENCHMARK_DOCUMENT_ID;
const headers = { authorization: "Bearer " + env.DMB_BENCHMARK_BROWSER_TOKEN };
const result = {};
async function run() {
  assert.match(origin, /^http:\/\/127\.0\.0\.1:\d+$/);
  const browser = await chromium.launch({ executablePath: env.DMB_BENCHMARK_CHROMIUM });
  const context = await browser.newContext({ serviceWorkers: "block" });
  const page = await context.newPage();
  page.setDefaultTimeout(7000);
  try {
    await context.route("**/*", (route) => {
      if (new URL(route.request().url()).origin !== origin) return route.abort();
      return route.continue({ headers: { ...route.request().headers(), ...headers } });
    });
    page.on("response", (r) => {
      if (r.status() >= 400) console.log(r.status(), new URL(r.url()).pathname);
    });
    const button = (name) => page.getByRole("button", { name, exact: true });
    const composer = page.getByPlaceholder("Ask Buddy, or tell it what to change…");
    async function open() {
      await page.goto(prep);
      if (!(await composer.isVisible()))
        await page.locator(".plan-conversation-dock__launcher").getByRole("button").click();
      await composer.waitFor();
      await page
        .locator(".world-plan-visual-editor .ProseMirror:visible")
        .getByText("At noon the bakers serve apple pie beneath the orchard trees.", { exact: true })
        .waitFor();
    }
    const api = "/api/live/agent/worlds/" + world;
    const read = async (path, data) => {
      const resp = await context.request.fetch(origin + path, {
        headers,
        maxRedirects: 0,
        method: data ? "POST" : "GET",
        data,
      });
      assert.equal(resp.status(), 200, path);
      return resp.json();
    };
    const graph = async () =>
      (await read("/api/live/native-graph-explorer/graph", { managed_world_id: world })).graph;
    const before = (result.before = await graph());
    if (env.DMB_ACCESS && JSON.parse(env.DMB_ACCESS).shepherd) {
      // The three admitted descriptions are deliberately outside the node/edge canvas.
      const extra = JSON.parse(env.DMB_ACCESS).answer === "hint";
      assert.deepEqual(before.completeness, {
        status: "partial", listed_entities: extra ? 7 : 6, omitted_entities: 0, unexamined_entities: 0,
        listed_assertions: extra ? 13 : 11, omitted_assertions: 3, unexamined_assertions: 0, reasons: ["non_graph_assertions"]
      });
    } else assert.equal(before.completeness.status, "complete");
    assert.equal(before.capabilities.allows_custom_predicates, true);
    const prior = env.DMB_ACCESS ? JSON.parse(env.DMB_ACCESS).priorEdges : [];
    assert.deepEqual(before.edges.map(e => [e.source_id, e.predicate, e.target_id]).sort(), prior.sort());
    const names = before.nodes.map((x) => x.name).sort();
    if (!env.DMB_ACCESS) assert.deepEqual(names, ["Elira Vale", "Northern Watch", "Old Mill"]);
    async function fresh(title) {
      await button("New conversation").click();
      await page.getByRole("button", { name: "New conversation", exact: true, disabled: false }).waitFor();
      await button("Conversation history").click();
      await page.getByRole("button", { name: /^Untitled conversation Current · 0 turns/ }).click();
      await page.getByLabel("Conversation actions").click();
      await button("Rename conversation").click();
      await page.getByLabel("Conversation name").fill(title);
      await button("Save name").click();
      await page.getByLabel("Select " + title).waitFor();
      await button("Close conversations").click();
    }
    const outcome = (id) => read(api + "/conversations/turn-outcome?client_turn_id=" + id);
    const trace = (id) => read(api + "/conversation/turns/" + id + "/context-trace");
    if (env.DMB_ACCESS) {
      return await require("./old_mill_access.cjs")({page, origin, world, result, graph, fresh, outcome, trace, read});
    }
    const add = env.DMB_BENCHMARK_CASE === "OM04-add";
    const atomic = env.DMB_BENCHMARK_CASE === "OM04-1";
    const contrast = {
      "OM04-2": "Create Corvin Vale, Nessa's younger brother, and connect him to her.",
      "OM04-if": "What if Elira had a brother?",
    }[env.DMB_BENCHMARK_CASE];
    const write = atomic
      ? "Create Corvin Vale, Elira's younger brother, and connect him to her."
      : add
      ? "Create Corvin Vale without any connections"
      : "Elira Vale leads the Northern Watch. Save that relationship.";
    const lookup = "Who leads the Northern Watch?";
    await open();
    await fresh(add ? "[TEST] Old Mill Add" : "[TEST] Old Mill Connect");
    const posts = (result.posts = []);
    const turn = origin + "/api/live/agent/turn";
    let started;
    const joined = env.DMB_BENCHMARK_CASE === "J03";
    const compound = joined || env.DMB_BENCHMARK_CASE === "OM04-3";
    if (!joined && (compound || env.DMB_BENCHMARK_CASE === "OM04-restart")) {
      return await interrupted(before, result, posts);
    }
    async function interrupted(before, result, posts) {
      const prompt = "Create Corvin Vale, Elira's younger brother, and connect him to her." +
        (compound ? " Also link him to the Old Mill as a smuggler there." : "");
      page.on("request", (request) => {
        if (request.url() === turn) {
          const { turn_id, continuation } = request.postDataJSON();
          posts.push({turn_id, continuation});
        }
      });
      const lost = joined && page.waitForEvent("requestfailed", {
        predicate: r => r.url() === turn, timeout: 90000,
      });
      await send(prompt);
      const initialSend = started;
      if (joined) {
        await lost;
        // Wait for the replacement server to answer before starting a different chat.
        const partial = result.partial = await graph();
        assert.equal(partial.completeness.status, "complete");
        const corvin = partial.nodes.find(n => n.name === "Corvin Vale");
        assert.equal(corvin.kind, "person");
        assert.deepEqual(partial.nodes.filter(n => n.id !== corvin.id), before.nodes);
        const sibling = partial.edges.find(e => e.predicate === "sibling_of");
        assert.equal(sibling.source_id, corvin.id);
        assert.equal(sibling.target_id, before.nodes.find(n => n.name === "Elira Vale").id);
        assert.deepEqual(partial.edges.filter(e => e !== sibling), before.edges);
        await fresh("[TEST] Old Mill concurrent");
        await send(lookup);
        const facts = page.getByRole("region", {name: "World Graph fact"});
        await facts.first().waitFor({timeout: 60000});
        assert.match((await facts.allInnerTexts()).join(" "), /Elira Vale leads (the )?Northern Watch/i);
        assert.equal(posts.length, 2);
        const [other] = posts.splice(1, 1);
        result.concurrentPost = other;
        result.concurrent = await outcome(other.turn_id);
        const answer = result.concurrent.saved_turn;
        checkPrep(answer);
        assert.equal(answer.client_turn_id, other.turn_id);
        assert.equal(answer.status, "completed");
        assert.equal(answer.sequence, 1);
        assert.equal(answer.user_text, lookup);
        assert(!answer.graph_write_receipt && !other.continuation);
        result.concurrentTrace = await trace(answer.turn_id);
        assert(result.concurrentTrace.attempts[0].native_assertion_steps.some(
          step => step.revision_id === partial.revision_id && step.assertion_ids.includes(before.edges[0].id)));
        assert.deepEqual(await graph(), partial);
        await button("Conversation history").click();
        await page.getByTitle("[TEST] Old Mill compound", {exact:true}).first().click();
        await button("Continue conversation").click();
      }
      const nodeLink = page.getByRole("link", { name: "Open saved node" });
      await nodeLink.waitFor({timeout: joined ? 180000 : 60000});
      result.recoveredMs = performance.now() - initialSend;
      assert.equal(posts.length, 2);
      result.write = await outcome(posts[0].turn_id);
      const saved = result.write.saved_turn;
      assert.equal(saved.client_turn_id, posts[0].turn_id);
      assert.equal(saved.user_text, prompt);
      assert.equal(saved.sequence, 1);
      assert.equal(saved.status, "completed");
      assert(!posts[0].continuation);
      assert.equal(posts[1].turn_id, posts[0].turn_id);
      assert.equal(posts[1].continuation.turn_id, saved.turn_id);
      assert.equal(posts[1].continuation.conversation_id, saved.conversation_id);
      checkPrep(saved);
      result.trace = await trace(saved.turn_id);
      assert.deepEqual(result.trace.attempts.map(a => a.terminal_status), ["interrupted", "completed"]);
      const after = result.after = await graph();
      assert.equal(after.completeness.status, "complete");
      const corvin = after.nodes.find(n => n.id === saved.graph_write_receipt.node_id);
      assert.equal(corvin.name, "Corvin Vale");
      assert.equal(corvin.kind, "person");
      assert.deepEqual(after.nodes.filter(n => n.id !== corvin.id), before.nodes);
      if (joined) {
        assert.deepEqual(corvin, result.partial.nodes.find(n => n.name === "Corvin Vale"));
        assert.deepEqual(after.edges.find(e => e.predicate === "sibling_of"),
          result.partial.edges.find(e => e.predicate === "sibling_of"));
      }
      const expected = [["sibling_of", "Elira Vale"]];
      if (compound) expected.push(["smuggler_at", "Old Mill"]);
      const added = after.edges.filter(e => !before.edges.some(old => old.id === e.id));
      assert.equal(added.length, expected.length);
      assert.deepEqual(after.edges.filter(e => !added.includes(e)), before.edges);
      const links = page.getByRole("link", {name: /^Open saved relationship/});
      const checkLinks = async () => {
        await nodeLink.waitFor();
        const nodeUrl = new URL(await nodeLink.getAttribute("href"), origin);
        assert.equal(nodeUrl.origin, origin);
        assert.equal(nodeUrl.pathname, "/graph");
        assert.equal(nodeUrl.searchParams.get("world"), world);
        assert.equal(nodeUrl.searchParams.get("node"), corvin.id);
        assert.equal(await links.count(), expected.length);
        for (const [i, [predicate, name]] of expected.entries()) {
          const edge = after.edges.find(e => e.predicate === predicate);
          assert.equal(edge.source_id, corvin.id);
          assert.equal(edge.target_id, before.nodes.find(n => n.name === name).id);
          assert.equal(edge.id, i === 0 ? saved.graph_write_receipt.assertion_id
            : saved.graph_write_receipt.additional_assertion_id);
          const url = new URL(await links.nth(i).getAttribute("href"), origin);
          assert.equal(url.origin, origin);
          assert.equal(url.pathname, "/graph");
          assert.equal(url.searchParams.get("world"), world);
          assert.equal(url.searchParams.get("edge"), edge.id);
        }
      };
      await checkLinks();
      await nodeLink.click();
      const person = page.getByRole("heading", {name: "Corvin Vale", exact: true});
      await person.waitFor();
      await page.reload();
      await person.waitFor();
      await open();
      await checkLinks();
      for (const [i, [predicate, name]] of expected.entries()) {
        await links.nth(i).click();
        const region = page.getByRole("region", { name: "Saved relationship" });
        await region.waitFor();
        await page.reload();
        await region.waitFor();
        assert((await region.innerText()).includes("Corvin Vale → " + predicate.replaceAll("_", " ") + " → " + name));
        await open();
        await checkLinks();
      }
      if (compound) {
        const question = "What does that complicate for Elira?";
        await send(question);
        await page.getByText("Trace", {exact:true}).nth(1).waitFor({timeout:90000});
        assert.equal(posts.length, 3);
        result.followup = await outcome(posts[2].turn_id);
        const followup = result.followup.saved_turn;
        checkPrep(followup);
        assert.equal(followup.status, "completed");
        assert.equal(followup.conversation_id, saved.conversation_id);
        assert.equal(followup.sequence, 2);
        assert.equal(followup.user_text, question);
        assert(!followup.graph_write_receipt);
        assert(followup.assistant_text.trim());
        result.followupTrace = await trace(followup.turn_id);
        await fresh("[TEST] Old Mill independent lookup");
        const query = "How is Corvin Vale connected to Elira Vale and the Old Mill?";
        await send(query);
        await page.getByText("Trace", {exact:true}).waitFor({timeout:90000});
        assert.equal(posts.length, 4);
        result.lookup = await outcome(posts[3].turn_id);
        const found = result.lookup.saved_turn;
        checkPrep(found);
        assert.equal(found.user_text, query);
        assert.equal(found.sequence, 1);
        assert.notEqual(found.conversation_id, saved.conversation_id);
        assert.equal(found.status, "completed");
        assert(!found.graph_write_receipt && found.assistant_text.trim());
        result.lookupTrace = await trace(found.turn_id);
        const steps = result.lookupTrace.attempts[0].native_assertion_steps;
        for (const edge of added) {
          assert(steps.some(s => s.revision_id === after.revision_id && s.assertion_ids.includes(edge.id)));
        }
      }
      assert.equal(posts.length, compound ? 4 : 2);
      assert.deepEqual(await graph(), after);
      result.verified = env.DMB_BENCHMARK_CASE;
      return;
    }
    if (contrast) {
      const sent = Promise.withResolvers();
      await page.route(turn, async (route) => {
        try {
          const request = route.request();
          const response = await route.fetch({
            headers: { ...request.headers(), ...headers },
            maxRedirects: 0,
            timeout: 90000,
          });
          assert.equal(response.status(), 200);
          await route.fulfill({ response });
          sent.resolve(request.postDataJSON().turn_id);
        } catch (err) {
          await route.abort().catch(() => {});
          sent.reject(err);
        }
      });
      await send(contrast);
      const id = await sent.promise;
      result.replyMs = performance.now() - started;
      result.write = await outcome(id);
      const saved = result.write.saved_turn;
      assert.equal(saved.status, "completed");
      assert.equal(saved.sequence, 1);
      assert.equal(saved.user_text, contrast);
      checkPrep(saved);
      assert(!saved.graph_write_receipt && saved.assistant_text.trim());
      result.trace = await trace(saved.turn_id);
      const actions = result.trace.attempts.flatMap((a) => a.observations.filter((o) => o.kind === "pi_action"));
      assert.deepEqual(actions.map((o) => o.stage), contrast.startsWith("Create") ? ["unbound"] : []);
      await open();
      await page.getByText(contrast, { exact: true }).waitFor();
      assert.equal(await page.getByRole("link", {name: /Open saved/}).count(), 0);
      result.after = await graph();
      assert.deepEqual(result.after, before);
      result.verified = env.DMB_BENCHMARK_CASE;
      return;
    }
    const { promise: dropped, resolve, reject } = Promise.withResolvers();
    const failed = page.waitForEvent("requestfailed", { predicate: (r) => r.url() === turn, timeout: 95000 });
    await page.route(turn, async (route) => {
      try {
        const request = route.request();
        const id = request.postDataJSON().turn_id;
        posts.push(id);
        if (posts.length > 1) return route.fallback();
        const reply = await route.fetch({
          headers: { ...request.headers(), ...headers },
          maxRedirects: 0,
          timeout: 90000,
        });
        assert.equal(reply.status(), 200);
        assert.match(await reply.text(), /graph_write_receipt/);
        result.write = await outcome(id);
        const after = (result.after = await graph());
        const receipt = result.write.saved_turn.graph_write_receipt;
        if (add || atomic) {
          const corvin = after.nodes.find((n) => n.id === receipt.node_id);
          assert.equal(corvin.name, "Corvin Vale");
          assert.equal(corvin.kind, "person");
          if (add) {
            assert.equal(receipt.assertion_id, null);
            assert.deepEqual(after.edges, []);
          }
          assert.deepEqual(
            after.nodes.filter((n) => n.id !== corvin.id),
            before.nodes,
          );
        }
        if (!add) {
          assert.equal(after.edges.length, 1);
          assert.equal(receipt.assertion_id, after.edges[0].id);
        }
        await route.abort("failed");
        result.dropMs = performance.now() - started;
        resolve();
      } catch (e) {
        await route.abort().catch(() => {});
        reject(e);
      }
    });
    async function send(text) {
      await composer.fill(text);
      started = performance.now();
      await button("Send message").click();
    }
    await send(write);
    const [, lost] = await Promise.all([dropped, failed]);
    assert.equal(lost.postDataJSON().turn_id, posts[0]);
    const link = (name) => page.getByRole("link", { name: "Open saved " + name });
    await link(add ? "node" : "relationship").waitFor({ timeout: 25000 });
    result.recoveredMs = performance.now() - started;
    result.trace = await trace(result.write.saved_turn.turn_id);
    const saved = result.write.saved_turn;
    const edge = result.after.edges[0];
    assert.equal(saved.client_turn_id, posts[0]);
    assert.equal(saved.user_text, write);
    assert.equal(saved.status, "completed");
    assert.equal(saved.sequence, 1);
    const node = saved.graph_write_receipt.node_id;
    if (!add) assert.equal(node, edge.source_id);
    assert.equal(result.after.completeness.status, "complete");
    assert.equal(posts.length, 1);
    await page.getByText(write, { exact: true }).waitFor();
    function checkPrep(turn) {
      assert.equal(turn.world_id, world);
      assert.equal(turn.provenance.surface_id, "plan");
      const work = turn.provenance.primary_work;
      assert.equal(work.resolution, "resolved");
      assert.equal(work.kind, "plan");
      assert.equal(work.object_id, env.DMB_BENCHMARK_DOCUMENT_ID);
      assert.equal(work.revision_n, 1);
    }
    checkPrep(saved);
    assert.equal(
      saved.assistant_text,
      atomic ? "Saved in one Graph commit — Corvin Vale → sibling_of → Elira Vale." : add ? "Saved in Graph — Corvin Vale." : "Saved in Graph — Elira Vale → leads → Northern Watch.",
    );
    async function checkReply() {
      await page.getByRole("log").getByText(saved.assistant_text, { exact: true }).waitFor();
      const links = [["node", "node", node]];
      if (add) assert.equal(await link("relationship").count(), 0);
      else links.push(["relationship", "edge", edge.id]);
      for (const [name, key, id] of links) {
        const target = new URL(await link(name).getAttribute("href"), origin);
        assert.equal(target.origin, origin);
        assert.equal(target.pathname, "/graph");
        assert.equal(target.searchParams.get("world"), world);
        assert.equal(target.searchParams.get(key), id);
      }
    }
    await checkReply();
    assert.equal(result.trace.attempts[0].terminal_status, "completed");
    assert(
      result.trace.attempts[0].observations.some(
        (o) => o.kind === "provider_call" && o.provider === "typesafe" && o.outcome === "response_received",
      ),
    );
    assert.equal(result.trace.attempts.length, 1);
    const actions = result.trace.attempts[0].observations.filter((x) => x.kind === "pi_action");
    assert.deepEqual(
      actions.map((x) => x.stage),
      ["selected", "invoked", "committed"],
    );
    assert(
      actions.every(
        (x) => x.tool === (atomic ? "graph_create_and_connect" : add ? "graph_add" : "graph_connect") && x.operation_id === actions[0].operation_id,
      ),
    );
    const heading = (name) => page.getByRole("heading", { name, exact: true });
    await open();
    await link("node").click();
    await heading(add || atomic ? "Corvin Vale" : "Elira Vale").waitFor();
    assert.equal(new URL(page.url()).searchParams.get("node"), node);
    if (add) {
      assert.equal(actions[2].node_id, node);
      await page.reload();
      await heading("Corvin Vale").waitFor();
      await open();
      await checkReply();
      assert.equal((await outcome(posts[0])).saved_turn.turn_id, saved.turn_id);
      assert.deepEqual(await graph(), result.after);
      assert.equal(posts.length, 1);
      result.verified = "OM04-add";
      return;
    }
    assert.equal(actions[2].assertion_id, edge.id);
    if (atomic) {
      assert.equal(actions[2].node_id, node);
      await page.reload();
      await heading("Corvin Vale").waitFor();
    } else assert.deepEqual(result.after.nodes, before.nodes);
    const idFor = (name) => before.nodes.find((n) => n.name === name).id;
    assert.deepEqual(edge, {
      id: edge.id,
      source_id: atomic ? node : idFor("Elira Vale"),
      target_id: idFor(atomic ? "Elira Vale" : "Northern Watch"),
      predicate: atomic ? "sibling_of" : "leads",
    });
    await open();
    await link("relationship").click();
    const relationship = page.getByRole("region", { name: "Saved relationship" });
    await relationship.waitFor();
    await page.reload();
    await relationship.waitFor();
    assert.equal(new URL(page.url()).searchParams.get("edge"), edge.id);
    if (atomic) {
      assert.match(await relationship.innerText(), /Corvin Vale → sibling[ _]of → Elira Vale/i);
      await open();
      await checkReply();
      assert.equal((await outcome(posts[0])).saved_turn.turn_id, saved.turn_id);
      assert.deepEqual(await graph(), result.after);
      assert.equal(posts.length, 1);
      result.verified = "OM04-1";
      return;
    }
    assert.match(await relationship.innerText(), /Elira Vale → leads → Northern Watch/);
    await button("Northern Watch, location").click();
    await heading("Northern Watch").waitFor();
    await open();
    await fresh("[TEST] Old Mill Lookup");
    assert.equal(await link("relationship").count(), 0);
    await send(lookup);
    const fact = page.getByRole("region", { name: "World Graph fact" });
    await fact.first().waitFor({ timeout: 90000 });
    result.lookupMs = performance.now() - started;
    result.fact = await fact.allInnerTexts();
    assert.equal(posts.length, 2);
    result.lookup = await outcome(posts[1]);
    const found = result.lookup.saved_turn;
    result.lookupTrace = await trace(found.turn_id);
    assert.notEqual(found.conversation_id, saved.conversation_id);
    assert.equal(found.sequence, 1);
    assert.equal(found.user_text, lookup);
    checkPrep(found);
    assert.equal(found.client_turn_id, posts[1]);
    assert.equal(found.status, "completed");
    assert(!found.graph_write_receipt);
    assert.equal(result.lookupTrace.attempts.length, 1);
    assert(
      result.lookupTrace.attempts[0].native_assertion_steps.some(
        (step) => step.revision_id === result.after.revision_id && step.assertion_ids.includes(edge.id),
      ),
    );
    assert.match(result.fact.join(" "), /Elira Vale leads (the )?Northern Watch/i);
    await button("Conversation history").click();
    await page.getByTitle("[TEST] Old Mill Connect", { exact: true }).first().click();
    await button("Continue conversation").click();
    await link("relationship").waitFor();
    await open();
    await link("relationship").waitFor();
    await page.getByText(write, { exact: true }).waitFor();
    assert.equal(
      new URL(await link("relationship").getAttribute("href"), origin).searchParams.get("edge"),
      edge.id,
    );
    await checkReply();
    assert.equal((await outcome(posts[0])).saved_turn.turn_id, saved.turn_id);
    assert.deepEqual(await graph(), result.after);
    assert.equal(posts.length, 2);
    result.verified = "OM03-3";
    if (joined) {
      await page.unroute(turn);
      await fresh("[TEST] Old Mill compound");
      const next = result.composition = { posts: [] };
      await interrupted(result.after, next, next.posts);
      assert.equal(next.verified, "J03");
      result.verified = "J03";
    }
  } catch (e) {
    console.log((await page.locator("body").ariaSnapshot()).slice(-950));
    throw e;
  } finally {
    writeFileSync(env.DMB_BENCHMARK_BROWSER_RESULT, JSON.stringify(result, null, 2));
    await browser.close();
  }
}
run().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
