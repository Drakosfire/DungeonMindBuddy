const assert = require("node:assert/strict");
const { writeFileSync } = require("node:fs");
const env = process.env;
const { chromium } = require(env.DMB_BENCHMARK_PLAYWRIGHT);

async function run() {
  const origin = env.ORIGIN;
  assert.match(origin, /^http:\/\/127\.0\.0\.1:\d+$/);
  const browser = await chromium.launch({executablePath:env.DMB_BENCHMARK_CHROMIUM});
  const context = await browser.newContext({serviceWorkers:"block"});
  const page = await context.newPage();
  page.setDefaultTimeout(10000);
  const headers = {authorization: "Bearer " + env.LOCAL_TOKEN};
  const posts = [];
  const result = {surface:env.SURFACE, posts, turns:[]};
  const button = name => page.getByRole("button", {name, exact:true});
  const composer = page.getByRole("textbox", {name:"Message DungeonBuddy"});
  const api = origin + "/api/live/agent/worlds/" + env.WORLD;
  async function read(path) {
    const response = await context.request.get(api + path,{headers,maxRedirects:0});
    assert.equal(response.status(),200);
    return response.json();
  }
  try {
    await context.route("**/*", route => {
      if (new URL(route.request().url()).origin !== origin) return route.abort();
      return route.continue({headers:{...route.request().headers(), ...headers}});
    });
    page.on("request", request => {
      if (request.url() !== origin + "/api/live/agent/turn") return;
      const {turn_id, surface, primary_work, plan_authoring_capture, client_work_state} = request.postDataJSON();
      posts.push({turn_id,capture:!!plan_authoring_capture,surface:surface.surface_id,work:primary_work?.object_id,state:client_work_state});
    });
    await page.goto(origin + env.ENTRY);
    if (env.SURFACE === "world") await page.getByRole("heading", {name:"New Adventure",exact:true}).waitFor();
    if (env.SURFACE === "blank") await button("New page").click();
    if (!await composer.isVisible()) await button("Open").click();
    await composer.waitFor();
    let sequence;
    async function fresh(title) {
      sequence = 0;
      await button("New conversation").click();
      await page.getByRole("button", {name:"New conversation",exact:true,disabled:false}).waitFor();
      await button("Conversation history").click();
      await page.getByRole("button",{name:/^Untitled conversation Current · 0 turns/}).click();
      await page.getByLabel("Conversation actions").click();
      await button("Rename conversation").click();
      await page.getByLabel("Conversation name").fill(title);
      await button("Save name").click();
      await page.getByLabel("Select " + title).waitFor();
      await button("Close conversations").click();
    }
    await fresh("[TEST] DO-IT " + env.SURFACE);
    async function send(text) {
      const start = performance.now();
      const index = posts.length;
      await composer.fill(text);
      const response = page.waitForResponse(r => r.url() === origin + "/api/live/agent/turn", {timeout:95000});
      response.catch(() => {});
      await button("Send message").click();
      const alert = page.getByRole("alert").filter({visible:true}).first();
      if (!posts[index] && await alert.isVisible()) throw Error(await alert.innerText());
      const reply = await response;
      assert.equal(reply.status(),200);
      const traceControl = page.getByText("Trace",{exact:true}).filter({visible:true}).nth(sequence);
      await traceControl.or(button("Open")).first().waitFor({timeout:95000});
      // Prep can move the user to a proposal instead of leaving the transcript open.
      if (!await composer.isVisible()) {
        result.closedAfter = index + 1;
        await button("Open").click();
      }
      await page.getByText("Trace",{exact:true}).filter({visible:true}).nth(sequence).waitFor({timeout:10000});
      const ms = performance.now() - start;
      assert.equal(posts.length,index+1);
      const outcome = await read("/conversations/turn-outcome?client_turn_id=" + posts[index].turn_id);
      const saved = outcome.saved_turn;
      assert.equal(saved.user_text,text);
      assert.equal(saved.sequence,++sequence);
      const trace = await read("/conversation/turns/" + saved.turn_id + "/context-trace");
      result.turns.push({ms,saved,trace});
      assert.equal(saved.status,"completed");
      return saved;
    }
    await send("What do we know about the founding of Mirathorn?");
    if (env.SURFACE === "empty") return;
    await send("Airships were neither common nor rare in Lundeyll. The founders were gnomish rebels who used long-haul voyages to search for a place to escape the Empire.");
    await send("Do it.");
    const link = page.getByRole("link",{name:/^Open saved passage in /});
    if (await link.count()) {
      result.href = await link.getAttribute("href");
      const opened = context.waitForEvent("page");
      await link.click();
      const target = await opened;
      await target.waitForLoadState("domcontentloaded");
      await target.reload();
      const editor = target.locator(".ProseMirror:visible").first();
      await editor.waitFor();
      result.reopened = await editor.innerText();
      const highlight = target.locator(".build-source-evidence .markdown-reader-source-highlight");
      await highlight.waitFor();
      result.highlight = await highlight.innerText();
      await fresh("[TEST] DO-IT readback " + env.SURFACE);
      const answer = await send("What does the founding account say about the founders of Mirathorn and airships in Lundeyll?");
      assert.notEqual(answer.conversation_id,result.turns[0].saved.conversation_id);
    }
  } catch (error) {
    console.error((await page.locator("body").ariaSnapshot()).slice(-890));
    throw error;
  } finally {
    writeFileSync(env.TMPDIR + "/browser.json",JSON.stringify(result));
    await browser.close();
  }
}
run().catch(e=>{console.error(e);process.exitCode=1;});
