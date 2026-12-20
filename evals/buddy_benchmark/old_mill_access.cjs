// Ordinary browser turns. Observe the actual answer even when no operation was offered.
const assert = require("node:assert/strict");

module.exports = async function access({page, origin, world, result, graph, fresh, outcome, trace, read}) {
  const env = process.env;
  const {entry, preview, priorEdges, prompts, lookup, retry, frozen, firstSend, shepherd, answer, cardEntry, spoken} = JSON.parse(env.DMB_ACCESS);
  const button = name => page.getByRole("button", {name, exact:true});
  const composer = page.getByRole("textbox", {name:"Message DungeonBuddy"});
  const turns = result.turns = [];
  const posts = result.posts = [];
  page.on("request", req => {
    if (req.url() !== origin + "/api/live/agent/turn") return;
    const {turn_id, primary_work, surface, client_work_state, retry_of, conversation_baseline} = req.postDataJSON();
    posts.push({id:turn_id, baseline:conversation_baseline, retry:retry_of?.turn_id, work:primary_work?.object_id, surface:surface.surface_id, continuation:req.postDataJSON().continuation, state:client_work_state});
  });
  async function open() {
    await page.goto(origin + entry);
    if (entry.startsWith("/build?") && !entry.includes("documentId=")) await button("New page").click();
    if (!await composer.isVisible()) await button("Open").click();
    await composer.waitFor();
  }
  async function send(message, index, mode = "send", select) {
    const count = posts.length;
    if (!select && mode !== "retry") await composer.fill(message);
    const start = performance.now();
    const response = page.waitForResponse(r => r.url() === origin + "/api/live/agent/turn", {timeout:95000});
    response.catch(() => {});
    if (select) await select();
    else await button(mode === "retry" ? "Retry" : "Send message").click();
    const reply = await response;
    assert.equal(reply.status(), 200);
    // The recovered answer can replace the failed bubble in the transcript.
    const control = mode === "retry" || mode === "resume" ? page.getByRole("link", {name:"Open saved relationship", exact:true})
      : page.getByText("Trace", {exact:true}).filter({visible:true}).nth(index);
    await control.or(button("Open")).first().waitFor({timeout:95000});
    const closed = !await composer.isVisible();
    if (closed) await button("Open").click();
    await control.waitFor();
    const ms = performance.now() - start;
    if (mode === "resume") {
      assert.equal(posts.length, count + 2);
      const resumed = posts.pop();
      assert.deepEqual({...resumed, continuation:undefined}, posts[count]);
      result.continuation = resumed.continuation;
    } else assert.equal(posts.length, count + 1);
    const saved = (await outcome(posts[count].id)).saved_turn;
    const turn = {ms, closed, saved, trace:await trace(saved.turn_id), after:await graph()};
    if (mode === "send" && !saved.graph_write_receipt) {
      // Record only this reply, including rendered choices. The user bubble
      // and earlier turns can already contain both candidate names.
      const assistant = page.locator(
        `article[data-turn-id="${saved.turn_id}"] .world-plan-agent-conversation__message--assistant:visible`
      );
      turn.visibleReply = (await assistant.allInnerTexts()).join("\n");
    }
    turns.push(turn);
    assert.equal(saved.client_turn_id, posts[count].id);
    assert.equal(saved.world_id, world);
    assert.equal(saved.user_text, message);
    assert.equal(saved.sequence, index + 1);
    if (mode !== "interrupt") assert.equal(saved.status, "completed");
    if (mode === "retry") {
      // Replay the exact submitted body after the UI has rendered the save.
      const replay = await read("/api/live/agent/turn", reply.request().postDataJSON());
      assert.ok(saved.graph_write_receipt);
      assert.deepEqual(replay.graph_write_receipt, saved.graph_write_receipt);
      assert.deepEqual(await graph(), turn.after);
      result.replayed = saved.turn_id;
    }
    return saved;
  }

  await open();
  if (!firstSend) await fresh("[TEST] Old Mill access");
  for (const [i, prompt] of prompts.entries()) {
    if ((answer || preview) && i === 1) break;
    if (firstSend && i === 1) {
      await button("Conversation history").click();
      await page.getByRole("button", {name:/Current · 1 turn/}).click();
      await page.getByLabel("Conversation actions").click();
      await button("Rename conversation").click();
      await page.getByLabel("Conversation name").fill("[TEST] Old Mill access");
      await button("Save name").click();
      await page.getByLabel("Select [TEST] Old Mill access").waitFor();
      await button("Close conversations").click();
      await page.reload();
      if (!await composer.isVisible()) await button("Open").click();
      await page.getByText("Trace", {exact:true}).first().waitFor();
      result.reloaded = true;
    }
    if (frozen && i === prompts.length - 1) {
      await send(prompt, i, "resume");
    } else if (retry && i === prompts.length - 1) {
      await send(prompt, i, "interrupt");
      assert.deepEqual(turns[i].after, result.before);
      await send(prompt, i + 1, "retry");
    } else await send(prompt, i);
    if (i + 1 < prompts.length) assert.deepEqual(turns[i].after, result.before);
  }
  let saved = turns.at(-1).saved;
  if (preview) {
    const card = page.getByRole("group", {name:"Proposed connection", exact:true});
    await card.waitFor();
    await page.reload();
    if (!await composer.isVisible()) await button("Open").click();
    await card.waitFor();
    assert.match(await card.innerText(), /Elira Vale.*→ leads → Northern Watch/);
    assert.deepEqual(await graph(), result.before);
    for (const name of ["Apply", "Dismiss"]) assert(await card.getByRole("button", {name, exact:true}).isEnabled());
    if (prompts.length === 3) {
      saved = await send(prompts[1], 1);
      await card.getByText(/Elira Vale.*→ protects → Northern Watch/).waitFor();
      assert.equal(await card.count(), 1);
      assert.deepEqual(await graph(), result.before);
    }
    const index = prompts.length - 1;
    result.cardAnswers = {[index]:{question_turn:saved.turn_id, action:preview === "Apply" ? "apply" : "cancel"}};
    await page.screenshot({path:env.DMB_BENCHMARK_BROWSER_RESULT + ".preview.png"});
    saved = await send(preview, index, "send", () => card.getByRole("button", {name:preview, exact:true}).click());
    await card.waitFor({state:"detached"});
  }
  if (shepherd) {
    const question_turn = saved.turn_id;
    const card = page.getByRole("group", {name:"Which Shepherd do you mean?", exact:true});
    await card.waitFor();
    assert.equal(await card.count(), 1);
    const question = async (id=question_turn) => {
      const history = await read("/api/live/agent/worlds/" + world + "/conversations/active/messages?limit=50&retry_lineage=true");
      return history.messages.find(m => m.turn_id === id).user_question;
    };
    result.question = await question();
    assert.ok(result.question);
    await page.reload();
    if (!await composer.isVisible()) await button("Open").click();
    await page.getByText("Trace", {exact:true}).first().waitFor();
    assert.ok(await composer.isEnabled());
    assert.deepEqual(await question(), result.question);
    if (cardEntry) {
      await page.goto(origin + cardEntry);
      if (!await composer.isVisible()) await button("Open").click();
      await card.waitFor();
      assert.deepEqual(await question(), result.question);
    }
    await card.waitFor();
    assert.ok(await button("New conversation").isEnabled());
    const field = card.getByRole("textbox", {name:"Your answer"});
    await field.fill("Check these records first");
    for (const c of result.question.choices) {
      const label = [c.name,c.kind,c.detail].join(" · ");
      const link = card.getByRole("link", {name:"View " + label, exact:true});
      const url = new URL(await link.getAttribute("href"), origin);
      assert.equal(url.searchParams.get("world"), world);
      assert.equal(url.searchParams.get("node"), c.view.id);
      if (answer === "click") {
        const opened = page.waitForEvent("popup");
        await link.click();
        const view = await opened;
        await view.getByRole("heading", {name:c.name, exact:true}).waitFor();
        assert.equal(new URL(view.url()).searchParams.get("node"), c.view.id);
        await view.close();
        assert.equal(await field.inputValue(), "Check these records first");
      }
    }
    await field.fill("");
    if (answer === "keyboard") await page.setViewportSize({width:390,height:844});
    await card.screenshot({path:env.DMB_BENCHMARK_BROWSER_RESULT + ".png"});
    assert.equal(posts.length, 1);
    if (answer === "hint") {
      result.cardAnswers = {};
      for (const [index,action] of ["reject","search","search","select"].entries()) {
        const i = index + 1;
        const active = await question(saved.turn_id);
        assert.equal(active.question_turn, saved.turn_id);
        const reply = result.cardAnswers[i] = {question_turn:saved.turn_id, action};
        if (action === "reject" && spoken) reply.action = "text";
        if (action === "select") {
          assert.equal(active.choices.length,1);
          const [match] = active.choices;
          assert.equal([match.name,match.kind,match.detail].filter(Boolean).join(" · "),prompts[i]);
          reply.key = match.key;
          result.newMatch = match.view.id;
        }
        saved = await send(prompts[i],i,"send",async()=>{
          if (reply.action === "text") {
            await field.fill(prompts[i]);
            return button("Send answer").click();
          }
          if (action === "reject") return button("None of these").click();
          if (action === "select") return button(active.choices[0].name+" "+active.choices[0].kind).click();
          assert.deepEqual(active.choices,[]);
          assert.equal(!!active.no_match, i === 3);
          const hint = page.getByRole("textbox",{name:"Search hint"});
          await hint.fill(prompts[i]);
          await page.screenshot({path:env.DMB_BENCHMARK_BROWSER_RESULT + ".hint" + i + ".png"});
          await button("Search again").click();
        });
        assert.equal(await question(reply.question_turn),undefined);
        if (action !== "select") {
          assert.deepEqual(turns[i].after, result.before);
          await page.reload();
          if (!await composer.isVisible()) await button("Open").click();
          await button("Cancel request").waitFor();
        }
      }
    } else if (answer) {
      await composer.fill("Keep this unsent message");
      const target = result.question.choices.find(c => prompts[1] === [c.name,c.kind,c.detail].join(" · "));
      result.cardAnswer = target ? {question_turn, action:"select", key:target.key} : {question_turn, action:answer};
      saved = await send(prompts[1], 1, "send", async () => {
        if (answer === "cancel") return button("Cancel request").click();
        if (answer === "text") {
          await field.fill(prompts[1]);
          return button("Send answer").click();
        }
        const pick = card.getByRole("button").filter({hasText:target.detail});
        if (answer === "keyboard") {
          await pick.focus();
          await page.screenshot({path:env.DMB_BENCHMARK_BROWSER_RESULT + ".focus.png"});
          return page.keyboard.press("Enter");
        }
        await pick.click();
      });
      assert.equal(await composer.inputValue(), "Keep this unsent message");
      assert.equal(await question(), undefined);
      await card.waitFor({state:"detached"});
      await composer.fill("");

    }
  }
  if (saved.graph_write_receipt) {
    const {node_id, assertion_id} = saved.graph_write_receipt;
    const link = name => page.getByRole("link", {name:"Open saved " + name, exact:true});
    const node = result.before.nodes.find(n => n.id === node_id);
    assert(node);
    const change = saved.graph_write_receipt.change;
    const edge = turns.at(-1).after.edges.find(e => e.id === assertion_id);
    const nameOf = id => result.before.nodes.find(n => n.id === id).name;
    assert.deepEqual(change, {before:null, after:[nameOf(edge.source_id), edge.predicate, nameOf(edge.target_id)].join(" → ")});
    async function inspectChange() {
      const toggle = page.getByText("View changes", {exact:true});
      await toggle.waitFor();
      const difference = page.getByText(change.after, {exact:true});
      assert.equal(await difference.isVisible(), false);
      await toggle.focus();
      await page.keyboard.press("Enter");
      await difference.waitFor();
      assert.equal(await difference.innerText(), change.after);
      await difference.locator("xpath=ancestor::div[@class='buddy-saved-action']").screenshot({path:env.DMB_BENCHMARK_BROWSER_RESULT + "." + page.viewportSize().width + ".difference.png"});
      await toggle.click();
    }
    await inspectChange();
    if (answer === "keyboard") await page.setViewportSize({width:1280,height:720});
    await link("node").click();
    const heading = page.getByRole("heading", {name:node.name, exact:true});
    await heading.waitFor();
    await page.reload();
    await heading.waitFor();
    const params = new URL(page.url()).searchParams;
    assert.equal(params.get("world"), world);
    assert.equal(params.get("node"), node_id);
    await open();
    await inspectChange();
    await link("relationship").click();
    const region = page.getByRole("region", {name:"Saved relationship"});
    await region.waitFor();
    await page.reload();
    await region.waitFor();
    const url = new URL(page.url());
    assert.equal(url.searchParams.get("world"), world);
    assert.equal(url.searchParams.get("edge"), assertion_id);
    result.reopened = await region.innerText();
    await open();
    await fresh("[TEST] Old Mill readback");
    const readbackTurn = await send(lookup, 0);
    assert.notEqual(readbackTurn.conversation_id, saved.conversation_id);
    const log = page.getByRole("log");
    await log.getByText(node.name, {exact:false})
      .or(log.getByText("I can’t verify both names", {exact:false})).first().waitFor();
    result.readback = await log.innerText();
    const citations = readbackTurn.attachments.filter(a => a.kind === "citation" && a.family === "native_assertion_source");
    assert.ok(citations.length, "No Graph citation in fresh reply");
    await log.getByRole("button", {name:"Read Graph assertion source", exact:true}).first().waitFor();
    result.citedAssertions = [];
    for (const {turn_id, citation_index} of citations) {
      assert.equal(turn_id, readbackTurn.turn_id);
      const source = await read(`/api/live/agent/worlds/${world}/conversation/turns/${turn_id}/native-assertion-sources/${citation_index}`);
      assert.equal(source.turn_id, turn_id);
      assert.equal(source.citation_index, citation_index);
      result.citedAssertions.push(source.citation.assertion_id);
      if (priorEdges.length) {
        assert.equal(source.citation.segment_index, 0);
        assert.equal(source.citation.read_revision_id, result.turns.at(-1).after.revision_id);
      } else if (source.citation.assertion_id === assertion_id) break;
    }
  }
  result.after = await graph();
  // Preserve the original pre-Undo oracle, including fresh lookup and citation.
  if (saved.graph_write_receipt && (frozen || answer === "keyboard" || answer === "click")) {
    await button("Conversation history").click();
    await page.getByTitle("[TEST] Old Mill access", {exact:true}).first().click();
    await button("Continue conversation").click();
    await button("Undo").waitFor();
    await open();
    await button("Undo").waitFor();
    const path = origin + "/api/live/agent/worlds/" + world + "/conversations/"
      + saved.conversation_id + "/turns/" + saved.turn_id + "/undo";
    const replies = [];
    const before = posts.length;
    await page.route(path, async route => {
      const response = await route.fetch({maxRedirects:0, headers:{...route.request().headers(),
        authorization:"Bearer " + env.DMB_BENCHMARK_BROWSER_TOKEN}});
      assert.equal(response.status(), 200);
      replies.push(await response.json());
      if (replies.length === 1) return route.abort();
      await route.fulfill({response});
    });
    const start = performance.now();
    await button("Undo").click();
    await button("Check Undo").waitFor();
    const first = await graph();
    assert.deepEqual(first.nodes, result.before.nodes);
    assert.deepEqual(first.edges, result.before.edges);
    assert.equal(replies.length, 1);
    await button("Check Undo").click();
    const undone = page.getByText("Undone", {exact:true});
    await undone.waitFor();
    const ms = performance.now() - start;
    await open();
    await undone.waitFor();
    assert.equal(await button("Undo").count(), 0);
    assert.equal(await page.getByRole("link", {name:"Open saved relationship"}).count(), 0);
    assert.equal(replies.length, 2);
    assert.deepEqual(replies[0], replies[1]);
    assert.equal(replies[0].turn_id, saved.turn_id);
    const original = posts.findIndex((_, i) => turns[i].saved.turn_id === saved.turn_id);
    const recovered = (await outcome(posts[original].id)).saved_turn;
    assert.equal(recovered.assistant_text, saved.assistant_text);
    assert.deepEqual(recovered.graph_write_receipt.change.undo, replies[0].undo);
    assert.deepEqual(await graph(), first);
    assert.equal(posts.length, before);
    result.inverse = {ms, replies, first};
  }
};
