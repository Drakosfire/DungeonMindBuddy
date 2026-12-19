// Private line protocol. Only the current message is supplied to the composer.
async function ensureComposer(composer, launcher, ready) {
  const reopened = !await composer.isVisible();
  if (reopened) await launcher.click({timeout:15000});
  await composer.waitFor({state:"visible", timeout:15000});
  await ready.waitFor({state:"attached",timeout:15000});
  if (await composer.inputValue()) throw new Error("Nonempty composer");
  return reopened;
}
async function readyToSend(composer, send, message) {
  await send.waitFor({state:"visible",timeout:15000});
  if (!await send.isEnabled() || await composer.inputValue() !== message)
    throw new Error("Send unavailable or draft changed");
}
module.exports = { ensureComposer, readyToSend };
const { createInterface } = require("node:readline");
const { performance } = require("node:perf_hooks");

async function main() {
  const { chromium } = require(process.env.DMB_BENCHMARK_PLAYWRIGHT);
  const browser = await chromium.launch({
    executablePath: process.env.DMB_BENCHMARK_CHROMIUM, headless: true,
  });
  try {
    const context = await browser.newContext({ serviceWorkers: "block" });
    const page = await context.newPage();
    const composer = page.getByLabel("Message DungeonBuddy", { exact: true });
    const send = page.getByRole("button", { name: /^(Send message|Propose edit)$/, disabled:false });
    const turns = page.locator("article[data-turn-id]");
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    page.on("response", r => {
      if (r.status() >= 400) errors.push([new URL(r.url()).pathname, r.status()]);
    });
    async function mount(body) {
      await page.getByText(body, {exact: false}).first().waitFor({timeout:20000});
      await ensureComposer(composer, launcher, ready);
    }
    const ready = page.locator('[aria-label="World conversation transcript"][aria-busy="false"]');
    const launcher = page.locator(".plan-conversation-dock__launcher").getByRole("button");
    async function command(cmd) {
      if (cmd.open) {
        const { origin, token, world, documentId } = cmd.open;
        await context.route("**/*", route => {
          if (new URL(route.request().url()).origin !== origin) return route.abort();
          return route.continue({ headers: { ...route.request().headers(), authorization: "Bearer " + token } });
        });
        await page.goto(origin + "/adventure?" + new URLSearchParams({world,documentId}));
        await mount(cmd.body);
        return {version:browser.version(), path:new URL(page.url()).pathname};
      }
      if (cmd.reload) {
        await page.reload();
        await mount(cmd.body);
        await page.locator('article[data-turn-id="' + cmd.reload + '"]').waitFor();
      }
      if (cmd.message) {
        const reopened = await ensureComposer(composer, launcher, ready);
        await composer.fill(cmd.message);
        try {
          await readyToSend(composer, send, cmd.message);
        } catch (error) {
          if (error.name !== "TimeoutError") throw error;
          const draft = await composer.inputValue();
          if (draft && draft !== cmd.message) throw new Error("Unexpected draft");
          return {blockedBeforeActivation:true, reopened, draftPresent:Boolean(draft)};
        }
        const before = await turns.count();
        const started = performance.now();
        const [response] = await Promise.all([
          page.waitForResponse(r => new URL(r.url()).pathname === "/api/live/agent/turn" &&
            r.request().method() === "POST", {timeout:90000}),
          send.press("Enter", {timeout:15000}),
        ]);
        await page.waitForFunction(async () =>
          await (await fetch("/__benchmark/retained", {cache:"no-store"})).text() === "yes",
          null, {polling:150,timeout:150000});
        const latest = turns.nth(before);
        let visible_ms = null;
        try {
          await latest.locator(".world-plan-agent-conversation__message--assistant, [data-proposal-turn-id]").first()
            .waitFor({timeout:10000});
          visible_ms = performance.now() - started;
        } catch { /* Retain missing rendered replies for independent inspection. */ }
        return {status:response.status(),visible_ms,reopened};
      }
      return {};
    }
    const input = createInterface({ input: process.stdin });
    for await (const line of input) {
      try {
        const result = await command(JSON.parse(line));
        result.turns = await turns.evaluateAll(nodes => nodes.map(n => ({id:n.dataset.turnId,text:n.innerText})));
        result.errors = errors.splice(0);
        result.alerts = await page.getByRole("alert").allTextContents();
        console.log(JSON.stringify(result));
      } catch (error) {
        console.log(JSON.stringify({error:String(error),errors,body:(await page.locator("body").innerText()).slice(-1500)}));
        break;
      }
    }
  } finally { await browser.close(); }
}
if (require.main === module) main().catch(error => { console.error(error); process.exitCode = 1; });
