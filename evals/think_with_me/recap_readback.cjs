// A warmed citation may already be in the UI cache. Capture the actual panel,
// independently of the exact indexed API response retained by citations.py.
const assert = require("node:assert/strict");
const { completed } = require("./world.cjs");

async function passages(page, saved, timeout = 5000) {
  const row = completed(page, saved.sequence);
  const claims = saved.citation_preview?.answer_segments ?? [];
  const opened = {};
  const occurrences = new Map();
  for (const [index, claim] of claims.entries()) {
    if (claim.kind !== "related_page_claim") continue;
    const title = claim.page.title + " · saved revision " + claim.page.registry_revision;
    const label = "Read supporting passage · " + title;
    const n = occurrences.get(label) ?? 0;
    occurrences.set(label, n + 1);
    const marker = row.locator("[data-conversation-reply]")
      .getByRole("button", { name: label, exact: true }).nth(n);
    const panel = row.getByRole("region", { name: "Opened source passage", exact: true });
    try {
      await marker.click({ timeout });
      await panel.waitFor({ state: "visible", timeout });
      assert.equal(await marker.getAttribute("aria-expanded", { timeout }), "true");
      const id = await panel.getAttribute("id", { timeout });
      assert(id && id === await marker.getAttribute("aria-controls", { timeout }));
      const body = panel.locator(":scope > .world-plan-agent-answer");
      await body.waitFor({ state: "visible", timeout });
      const heading = panel.locator("header strong");
      await heading.waitFor({ state: "visible", timeout });
      opened[index] = {
        title: await heading.innerText({ timeout }),
        text: await body.innerText({ timeout }),
      };
    } catch (error) {
      opened[index] = { error: error.message };
    } finally {
      if (await panel.isVisible()) {
        await panel.getByRole("button", { name: "Close passage", exact: true }).click({ timeout });
        await panel.waitFor({ state: "hidden", timeout });
      }
    }
  }
  return { turn_id: saved.turn_id, sequence: saved.sequence, opened };
}
module.exports = { passages };
