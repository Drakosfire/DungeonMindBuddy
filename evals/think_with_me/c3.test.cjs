const test = require("node:test");
const assert = require("node:assert/strict");
const { selectors, startTiming, finish } = require("./c3.cjs");
const {
  chromium,
} = require("../../apps/live-control-ui/node_modules/playwright");
test("shared entry binds actual answer rather than a Sending container", async (t) => {
  const browser = await chromium.launch({
    executablePath: process.env.DMB_BENCHMARK_CHROMIUM,
  });
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.setContent(`<section aria-label="Message history"><ol aria-label="Conversation messages"></ol></section>
 <form aria-label="Conversation composer" onsubmit="return false"><textarea aria-label="Message DungeonBuddy">How?</textarea><button>Send message</button></form>`);
  const dock = selectors(page);
  const timer = await startTiming(page);
  await dock.send.click();
  await dock.ready.evaluate(
    (el) =>
      (el.innerHTML =
        '<li data-conversation-state="local"><p data-conversation-request>How?</p><p data-conversation-reply></p></li>'),
  );
  await page.evaluate(
    () =>
      new Promise((r) =>
        requestAnimationFrame(() => requestAnimationFrame(() => r())),
      ),
  );
  await dock.ready.evaluate(
    (el) =>
      (el.innerHTML =
        '<li data-conversation-state="completed" data-conversation-sequence="1"><p data-conversation-request>How?</p><p data-conversation-reply>Try the wheel.</p><button>Trace</button></li>'),
  );
  const result = await finish(page, 1, timer);
  assert.equal(result.display.text, "Try the wheel.");
  assert.equal(result.first.text, "Try the wheel.");
  assert(result.visible_ms >= result.first.ms);
});
