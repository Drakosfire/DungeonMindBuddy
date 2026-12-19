const test = require("node:test");
const assert = require("node:assert/strict");
const {chromium} = require("../../apps/live-control-ui/node_modules/playwright");
const {measureReply} = require("./page.cjs");

test("only a visible completed reply at the requested sequence can be timed", async t => {
  const browser = await chromium.launch({executablePath:process.env.DMB_BENCHMARK_CHROMIUM});
  t.after(() => browser.close());
  const page = await browser.newPage();
  const article = (state, id, sequence) =>
    `<article class="world-plan-agent-conversation__turn--${state}" data-turn-id="${id}" data-sequence="${sequence}">
      <div class="world-plan-agent-conversation__message--assistant">Reply</div>
    </article>`;
  await page.setContent(article("complete","old",1) + article("pending","preview",2) +
    '<section hidden>' + article("complete","saved",2) + '</section>' +
    '<button hidden onclick="document.querySelector(\'section\').hidden=false;this.hidden=true">Open</button>');
  const launcher = page.getByRole("button");
  const probe = timeout => measureReply(page,launcher,2,performance.now(),timeout);
  assert.equal((await probe(100)).visible_ms,null);
  await page.locator("button").evaluate(button => button.hidden=false);
  const result = await probe(2000);
  assert.equal(result.visibleTurn,"saved");
  assert.equal(result.reopenedForReply,true);
  assert.ok(result.visible_ms>0);
  assert.equal((await probe(2000)).reopenedForReply,false);
  await page.locator("section").evaluate(node => node.style.opacity="0");
  assert.equal((await probe(500)).visible_ms,null);
  await page.locator("section").evaluate(node => {
    setTimeout(() => node.style.opacity="1",100);
  });
  assert.equal((await probe(2000)).visibleTurn,"saved");
  await page.locator("section").evaluate(node => {
    node.style.cssText="height:40px;overflow:auto";
    node.firstElementChild.style.marginTop="200px";
  });
  assert.equal((await probe(250)).visible_ms,null);
  await page.locator("section").evaluate(node => node.scrollTop=200);
  assert.equal((await probe(2000)).visibleTurn,"saved");
});
