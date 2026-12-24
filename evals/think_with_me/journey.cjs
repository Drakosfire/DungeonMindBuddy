// Browser witnesses are independent of the server's retained request.
const assert = require("node:assert/strict");
const { reopen } = require("./world.cjs");

function journey(page, origin, composer, launcher, ready, ensureComposer, cleanBoundary) {
  let target;
  function route() {
    const url = new URL(page.url());
    assert.equal(url.origin, origin);
    assert.equal(url.pathname, target.path);
    for (const [key, value] of Object.entries(target.params)) {
      assert.equal(url.searchParams.get(key), value, key);
    }
    if (target.name === "Adventure Prep") assert.notEqual(url.searchParams.get("mode"), "run");
    return {path:url.pathname, params:Object.fromEntries(url.searchParams), name:target.name};
  }
  async function mounted() {
    await ensureComposer(composer, launcher, ready);
    if (["Build","Adventure Prep"].includes(target.name))
      await page.waitForFunction(()=>[...document.querySelectorAll(".ProseMirror")].some(n=>n.editor),null,{timeout:12000});
    await page.waitForLoadState("networkidle");
    if (target.name==="Combat Tracker") await checkEncounter(page, target.encounterTitle);
    const editors = await page.evaluate(() => window.__twmEffects.watchSurface());
    if (target.name==="Adventure Prep" && target.params.documentId) assert(editors>0);
    return route();
  }
  async function start(next) {
    target = next;
    const url = new URL(target.path, origin);
    assert.equal(url.origin, origin);
    url.search = new URLSearchParams(target.params);
    await page.goto(url.href);
    return mounted();
  }
  async function arrive({next, reload, previous}) {
    if (next.name !== target.name) {
      await cleanBoundary(page);
      await page.evaluate(()=>window.__twmEffects.leaveSurface());
      const link = page.getByRole("link", {name:next.link,exact:true}).first();
      if (!await link.isVisible()) await page.getByRole("button", {name:"Open navigation"}).click();
      await link.click();
      target=next;
      await page.waitForURL(url=>url.pathname===next.path);
      await mounted();
    }
    if (reload) {
      await cleanBoundary(page);
      await page.reload();
      await mounted();
    }
    if (previous) await ready.locator('li[data-conversation-sequence="'+previous+'"]').waitFor();
    const location=route();
    return {location,reload};
  }
  async function evidence(dir, response) {
    const submission=response.request().postDataJSON();
    const location=route();
    await page.screenshot({path:dir+"/reply.png"});
    return {submission,location};
  }
  async function sources(saved) {
    const opened={};
    for(const [index,claim] of (saved.citation_preview?.answer_segments??[]).entries()) {
      if (claim.kind!=="session_record_claim") continue;
      try { opened[index]=await reopen(page,saved,index,5000,target.quoteOnly === true); }
      catch(error) { opened[index]={error:error.message}; }
    }
    return {opened};
  }
  return {start,arrive,mounted,evidence,sources};
}
async function checkEncounter(page, title) {
  const field=page.locator(".combat-toolbar-scope");
  await field.waitFor({state:"visible",timeout:10000});
  assert.equal(await field.innerText(),title);
}
module.exports={journey,checkEncounter};
