// Run with the benchmark's pinned Playwright and Chromium.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { chromium } = require(process.env.DMB_BENCHMARK_PLAYWRIGHT);
const { passages } = require("./recap_readback.cjs");

test("separate duplicate markers and close each warmed panel", async () => {
  const browser = await chromium.launch({ executablePath: process.env.DMB_BENCHMARK_CHROMIUM });
  try {
    const page = await browser.newPage();
    const title = "Ferry · saved revision 3";
    const marker = '<button aria-label="Read supporting passage · ' + title + '">1</button>';
    await page.setContent(`
      <section aria-label="Message history"><ol aria-label="Conversation messages">
      <li data-conversation-state="completed" data-conversation-sequence="1">
        <div data-conversation-reply>${marker}${marker}</div>
        <section hidden id="support" aria-label="Opened source passage">
          <header><strong>${title}</strong><button>Close passage</button></header>
          <div class="world-plan-agent-answer"></div>
        </section>
      </li></ol></section>`);
    await page.evaluate(() => {
      const panel = document.getElementById("support");
      document.querySelectorAll("[data-conversation-reply] button").forEach((button, i) => {
        button.onclick = () => {
          button.setAttribute("aria-expanded", "true");
          button.setAttribute("aria-controls", "support");
          panel.querySelector("div").textContent = ["Névé", "Penn"][i];
          panel.hidden = false;
          panel.querySelector("button").onclick = () => {
            panel.hidden = true;
            button.setAttribute("aria-expanded", "false");
          };
        };
      });
    });
    const claim = {kind:"related_page_claim", page:{title:"Ferry", registry_revision:3}};
    const saved = {turn_id:"a",sequence:1,citation_preview:{answer_segments:[claim, {kind:"discussion"}, claim]}};
    const result = await passages(page, saved);
    assert.deepEqual(result.opened, {0:{title,text:"Névé"},2:{title,text:"Penn"}});
    assert.equal(await page.locator("#support").isVisible(), false);
    saved.sequence = 2;
    const missing = await passages(page, saved, 150);
    assert(missing.opened[0].error && missing.opened[2].error);
  } finally {
    await browser.close();
  }
});
