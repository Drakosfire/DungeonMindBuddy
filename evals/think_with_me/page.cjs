// Private line protocol. Only the current message is supplied to the composer.
async function ensureComposer(composer, launcher, ready) {
  const reopened = !await composer.isVisible();
  if (reopened) await launcher.click({timeout:15000});
  await composer.waitFor({state:"visible", timeout:15000});
  await ready.waitFor({state:"attached",timeout:15000});
  if (await composer.inputValue()) throw new Error("Nonempty composer");
  return reopened;
}
async function sendSnapshot(page) {
  // Observe the regular controls after the enabled locator timed out.
  // Never open settings or copy message text into this diagnostic.
  const controls = page.locator('.world-plan-agent-conversation__composer button[aria-label="Send message"], ' +
    '.world-plan-agent-conversation__composer button[aria-label="Propose edit"]');
  const buttons = [];
  for (const button of await controls.all()) {
    buttons.push({visible:await button.isVisible(), enabled:await button.isEnabled({timeout:500})});
  }
  const waiting = await page.locator("details.buddy-readiness").evaluateAll(nodes =>
    nodes.flatMap(node => node.querySelector(":scope > summary")?.textContent === "Buddy · waiting"
      ? [node.querySelector(':scope > p[role="status"]')?.textContent ?? null] : []));
  return {buttons, waiting};
}

async function blockedSend(page, composer, message, reopened) {
  const sendState = await sendSnapshot(page).catch(() => null);
  const draft = await composer.inputValue({timeout:1000}).catch(() => null);
  if (draft !== message) {
    const error = new Error(draft === null ? "Unknown draft" : "Unexpected draft");
    error.sendState = sendState;
    throw error;
  }
  return {blockedBeforeActivation:true, reopened, draftPresent:Boolean(draft),sendState};
}

async function readyToSend(composer, send, message) {
  await send.waitFor({state:"visible",timeout:15000});
  if (!await send.isEnabled() || await composer.inputValue() !== message)
    throw new Error("Send unavailable or draft changed");
}
async function untilTruthy(page, predicate, arg, timeout, polling) {
  const end = performance.now()+timeout;
  while (performance.now()<end) {
    const handle = await page.waitForFunction(predicate,arg,{
      timeout:Math.max(1,Math.ceil(end-performance.now())),polling
    });
    const value = await handle.jsonValue();
    await handle.dispose();
    if (value) return value;
    await new Promise(resolve => setTimeout(resolve,polling));
  }
  throw Object.assign(new Error("Observation deadline exceeded"),{name:"TimeoutError"});
}
async function measureReply(page, launcher, sequence, started, timeout=10000) {
  if (!Number.isSafeInteger(sequence) || sequence < 1) throw new Error("Invalid sequence");
  const selector = (
    'article.world-plan-agent-conversation__turn--complete[data-turn-id][data-sequence="' + sequence + '"]'
  );
  const target = selector+" .world-plan-agent-conversation__message--assistant";
  const reply = page.locator(target);
  const button = launcher.filter({visible:true});
  let reopenedForReply = false;
  try {
    await reply.filter({visible:true}).or(button).first().waitFor({timeout});
    if (!await reply.isVisible() && await button.isVisible()) {
      await button.click({timeout});
      reopenedForReply = true;
    }
    const visibleTurn = await untilTruthy(page, async target => {
      const nodes = document.querySelectorAll(target);
      if (nodes.length !== 1) return false;
      const node = nodes[0];
      if (!node.checkVisibility({visibilityProperty:true,opacityProperty:true})) return false;
      return new Promise(resolve => {
        const observer = new IntersectionObserver(([entry]) => {
          observer.disconnect();
          const bounds = entry.intersectionRect;
          resolve(bounds.width > 0 && bounds.height > 0 && node.isConnected &&
            node.checkVisibility({visibilityProperty:true,opacityProperty:true}) &&
            node.closest("article")?.dataset.turnId);
        });
        observer.observe(node);
      });
    },target,timeout,40);
    if (visibleTurn) return {visibleTurn, visible_ms:performance.now()-started, reopenedForReply};
  } catch (error) {
    if (error.name !== "TimeoutError") throw error;
  }
  return {visibleTurn:null,visible_ms:null,reopenedForReply};
}
async function cleanBoundary(page) {
  const evidence = await page.evaluate(() => window.__twmEffects.drain());
  if (!evidence.complete || evidence.events.length)
    throw new Error("Unattributed browser effects: "+JSON.stringify(evidence));
  return evidence;
}
async function guardedReload(page) {
  const priorEffects = await cleanBoundary(page);
  await page.reload();
  return priorEffects;
}
function reviewBarrier(page) {
  const received = new Map();
  const matches = response => response.request().method() === "POST" &&
    /\/plan-proposals\/[^/]+\/review$/.test(new URL(response.url()).pathname);
  page.on("response", response => {
    if (matches(response)) received.set(new URL(response.url()).pathname, response);
  });
  return async ({world, action}, timeout=15000) => {
    const path = "/api/live/agent/worlds/"+encodeURIComponent(world)+
      "/plan-proposals/"+encodeURIComponent(action)+"/review";
    const response = received.get(path) || await page.waitForResponse(
      r => matches(r) && new URL(r.url()).pathname === path, {timeout});
    received.delete(path);
    const command = response.request().postDataJSON();
    const review = await response.json();
    if (!response.ok() || command.operation !== "open" || !command.command_id ||
        review.schema !== "dmb_plan_authoring_review_v1" || review.world_id !== world ||
        review.action_id !== action || review.last_command_id !== command.command_id ||
        !command.origin_sha256 || review.origin_sha256 !== command.origin_sha256)
      throw new Error("Mismatched Adventure review acknowledgment");
    return {action, command:command.command_id};
  };
}

// Capture only the two speakers. Inspection controls and citation buttons
// can change on reload without changing either person's words.
function controlRows(nodes) {
  function words(node) {
    if (node.nodeType === 3) return node.textContent;
    if (node.nodeType !== 1 || node.matches(
      "button,[role=button],[aria-hidden=true],.world-plan-agent-conversation__speaker,.world-plan-agent-conversation__reply-heading"
    ) || !node.checkVisibility({visibilityProperty:true,opacityProperty:true})) return "";
    const text = Array.from(node.childNodes, words).join("");
    return node.matches("p,li,br,div,h1,h2,h3,h4,h5,h6,th,td,blockquote,pre") ? text + "\n" : text;
  }
  return nodes.map(n => {
    function speaker(role) {
      const matches = n.querySelectorAll(".world-plan-agent-conversation__message--" + role);
      return matches.length === 1 ? words(matches[0]).trim() : null;
    }
    return {id:n.dataset.turnId, text:n.innerText, message:speaker("user"), reply:speaker("assistant")};
  });
}
function checkEditorCommand(cmd, scope) {
  if (Object.hasOwn(cmd, "blockTurn") && (!cmd.blockTurn || cmd.agency || cmd.authoring ||
      Object.hasOwn(cmd, "checkOnly") || !scope?.target?.postReceipt ||
      scope.target.params.world !== cmd.blockTurn.world ||
      scope.target.params.documentId !== cmd.blockTurn.id ||
      scope.target.path !== cmd.blockTurn.path ||
      scope.target.postReceipt !== cmd.evidence + "/browser-posts.json"))
    throw Error("Unbound block turn");
  if (Object.hasOwn(cmd, "authoring") && (!cmd.authoring || cmd.agency || cmd.checkOnly !== true))
    throw Error("Expected one offline authoring fixture");
  if (cmd.checkOnly && !(cmd.agency || cmd.authoring)) throw Error("Missing editor fixture");
}
module.exports = { checkEditorCommand, controlRows, blockedSend, sendSnapshot, reviewBarrier, ensureComposer, readyToSend, measureReply, guardedReload };
const { createInterface } = require("node:readline");
const { performance } = require("node:perf_hooks");

async function main() {
  const { chromium } = require(process.env.DMB_BENCHMARK_PLAYWRIGHT);
  const browser = await chromium.launch({
    executablePath: process.env.DMB_BENCHMARK_CHROMIUM, headless: true,
  });
  let receiptPath;
  let agencyScope;
  const turnPosts = [];
  try {
    const context = await browser.newContext({ serviceWorkers: "block" });
    await context.addInitScript(require("./effects.cjs").installEffects);
    const page = await context.newPage();
    const awaitReview = reviewBarrier(page);
    const composer = page.getByLabel("Message DungeonBuddy", { exact: true });
    const shared = process.argv[2] === "candidate" ? require("./c3.cjs") : null;
    const dock = shared?.selectors(page);
    const send = dock?.send ?? page.getByRole("button", { name: /^(Send message|Propose edit)$/, disabled:false });
    const turns = dock?.turns ?? page.locator("article[data-turn-id]");
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    page.on("response", r => {
      if (r.status() >= 400) errors.push([new URL(r.url()).pathname, r.status()]);
    });
    let journey;
    async function mount(body) {
      if (journey) return journey.mounted();
      await page.getByText(body, {exact: false}).first().waitFor({timeout:20000});
      await ensureComposer(composer, launcher, ready);
      await page.evaluate(() => window.__twmEffects.watch());
    }
    const ready = dock?.ready ?? page.locator('[aria-label="World conversation transcript"][aria-busy="false"]');
    const launcher = dock?.launcher ?? page.locator(".plan-conversation-dock__launcher").getByRole("button");
    async function command(cmd) {
      if (cmd.open) {
        const { origin, token, world, documentId } = cmd.open;
        const assets = cmd.open.staticInventory
          ? require("./bundle_route.cjs").snapshot(cmd.open.staticFolder, cmd.open.staticInventory)
          : null;
        if (assets) page.on("requestfailed", request => {
          const url = new URL(request.url());
          if (url.origin === origin && assets(request))
            errors.push([url.pathname, request.failure()?.errorText]);
        });
        await context.route("**/*", route => {
          if (new URL(route.request().url()).origin !== origin) return route.abort();
          const asset = assets && assets(route.request());
          if (asset) return route.fulfill(asset);
          return route.continue({ headers: { ...route.request().headers(), authorization: "Bearer " + token } });
        });
        if (cmd.open.target?.postReceipt) {
          receiptPath = cmd.open.target.postReceipt;
          agencyScope = cmd.open;
          context.on("request", request => {
            const url = new URL(request.url());
            if (request.method() === "POST" && url.pathname.replace(/\/+$/, "") === "/api/live/agent/turn") {
              const body = request.postData();
              turnPosts.push(url.origin === origin && body ? JSON.parse(body) : null);
            }
          });
        }
        if (cmd.open.target) {
          journey = require("./journey.cjs").journey(page, origin, composer, launcher, ready, ensureComposer, cleanBoundary);
          return journey.start(cmd.open.target);
        }
        await page.goto(origin + "/adventure?" + new URLSearchParams({world,documentId}));
        await mount(cmd.body);
        return {version:browser.version(), path:new URL(page.url()).pathname};
      }
      const blockSpec=cmd.blockPlan??cmd.blockBuild;
      if (blockSpec && agencyScope?.blockTurn?.path === (cmd.blockPlan?"/adventure":"/build") && !agencyScope.blockOpened) {
        agencyScope.blockOpened=true;
        return {review:await require("../families/authoring_build.cjs").exercise(page,agencyScope,blockSpec)};
      }
      if (agencyScope?.finishReview && (agencyScope.blockTurn.path==="/build"?cmd.finishBlockBuild:cmd.finishBlockPlan)===true) {
        const finish=agencyScope.finishReview;
        delete agencyScope.finishReview;
        return {review:await finish()};
      }
      if (cmd.agencyPlan && agencyScope) return {review:await require("../families/agency_plan.cjs").exercise(page, agencyScope, cmd.agencyPlan)};
      if (cmd.agencyBuild && agencyScope) return {confirmation:await require("../families/agency_build.cjs").exercise(page, agencyScope, cmd.agencyBuild)};
      if (cmd.arrive) return journey.arrive(cmd.arrive);
      if (cmd.savedPages) return require("./recap_readback.cjs").passages(page, cmd.savedPages);
      if (cmd.sources) return journey.sources(cmd.sources);
      if (cmd.verify) return {measurement:shared.checkTurn(cmd.verify)};
      if (cmd.snapshot) return {displays:await Promise.all(cmd.snapshot.map(n=>shared.snapshot(page,n)))};
      if (cmd.review) return {review:await awaitReview(cmd.review)};
      if (cmd.drain) return {effects:await page.evaluate(() => window.__twmEffects.drain())};
      if (cmd.reload) {
        const priorEffects = await guardedReload(page);
        await mount(cmd.body);
        if (shared) {
          await turns.filter({has:page.locator("[data-conversation-request]")}).last().waitFor();
          return {priorEffects};
        }
        await page.locator('article[data-turn-id="' + cmd.reload + '"]').waitFor();
        return {priorEffects};
      }
      if (cmd.message) {
        checkEditorCommand(cmd, agencyScope);
        await cleanBoundary(page);
        const reopened = await ensureComposer(composer, launcher, ready);
        const agency = cmd.authoring || cmd.blockTurn
          ? await require("../families/authoring_browser.cjs").prepare(page, cmd.authoring || cmd.blockTurn)
          : cmd.agency && await require("../families/agency_browser.cjs").prepare(page, cmd.agency);
        if (cmd.checkOnly && !agency) throw Error("Missing editor fixture");
        await composer.fill(cmd.message);
        try {
          await readyToSend(composer, send, cmd.message);
        } catch (error) {
          if (error.name !== "TimeoutError") throw error;
          return blockedSend(page, composer, cmd.message, reopened);
        }
        if (cmd.blockTurn) agencyScope.blockTurn = cmd.blockTurn;
        if (agency) require("node:fs").writeFileSync(cmd.evidence + "/editor-selection.json",
          JSON.stringify(await agency()), {flag:"wx", mode:0o600});
        if (agency && cmd.checkOnly) return require("../families/agency_browser.cjs").intercept(page, send);
        const observation = shared && await shared.startTiming(page);
        const started = performance.now();
        const [response] = await Promise.all([
          page.waitForResponse(r => new URL(r.url()).pathname === "/api/live/agent/turn" &&
            r.request().method() === "POST", {timeout:90000}),
          send.press("Enter", {timeout:15000}),
        ]);
        await untilTruthy(page, async () =>
          await (await fetch("/__benchmark/retained", {cache:"no-store"})).text() === "yes",
          null,150000,150);
        const timing = shared ? await shared.finish(page,cmd.sequence,observation)
          : await measureReply(page, launcher, cmd.sequence, started);
        const observationData = journey ? await journey.evidence(cmd.evidence, response) : {};
        return {status:response.status(),reopened,...timing,...observationData};
      }
      return {};
    }
    const input = createInterface({ input: process.stdin });
    for await (const line of input) {
      try {
        const result = await command(JSON.parse(line));
        result.turns = await turns.evaluateAll(shared ? nodes => nodes.map(n => ({id:n.dataset.turnId,sequence:n.dataset.conversationSequence,state:n.dataset.conversationState,text:n.innerText,
          message:n.querySelector("[data-conversation-request]")?.textContent,
          reply:n.querySelector("[data-conversation-reply]")?.textContent})) : controlRows);
        result.errors = errors.splice(0);
        result.alerts = await page.getByRole("alert").allTextContents();
        console.log(JSON.stringify(result));
      } catch (error) {
        const effects = await page.evaluate(() => window.__twmEffects?.drain()).catch(()=>null);
        console.log(JSON.stringify({error:String(error),sendState:error.sendState,effects,errors,body:(await page.locator("body").innerText()).slice(-1500)}));
        break;
      }
    }
  } finally {
    await browser.close();
    if (agencyScope?.blockCommands) require("node:fs").writeFileSync(
      require("node:path").join(require("node:path").dirname(receiptPath),"block-commands.json"),
      JSON.stringify(agencyScope.blockCommands),{flag:"wx",mode:0o600});
    if (receiptPath) require("node:fs").writeFileSync(receiptPath,
      JSON.stringify({turnPosts,buildCommands:agencyScope.buildCommands}), {flag:"wx", mode:0o600});
  }
}
if (require.main === module) main().catch(error => { console.error(error); process.exitCode = 1; });
