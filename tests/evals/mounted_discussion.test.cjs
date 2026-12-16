const {test} = require("node:test");
const assert = require("node:assert/strict");
const {chromium} = require(process.env.DMB_BENCHMARK_PLAYWRIGHT);
const {captureDiscussion} = require("../../evals/buddy_benchmark/browser_send.cjs");

test("capture all visible discussion sections from exactly one assistant message", async t => {
  const browser = await chromium.launch({executablePath: process.env.DMB_BENCHMARK_CHROMIUM});
  t.after(() => browser.close());
  const page = await browser.newPage();
  const message = '<div class="world-plan-agent-conversation__message--assistant">'
    + '<section><div class="world-plan-agent-answer">First</div></section>'
    + '<div hidden class="world-plan-agent-answer">Hidden</div>'
    + '<section><div class="world-plan-agent-answer">Second</div></section></div>';
  const turn = contents => '<article data-turn-id="a">' + contents + '</article>';
  await page.setContent(turn(message));
  assert.deepEqual(await captureDiscussion(page), {turn_id: "a", text: "First\nSecond"});
  await page.setContent(turn(message + message));
  assert.equal(await captureDiscussion(page), undefined);
  await page.setContent(turn(message) + turn(message).replace('id="a"', 'id="b"'));
  assert.equal(await captureDiscussion(page), undefined);
});
