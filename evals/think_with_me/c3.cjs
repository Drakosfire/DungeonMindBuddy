// Ordinary shared dock only. No additional Send or proposal activation.
const { visible, startTiming, checkTurn } = require("./world.cjs");
const assert = require("node:assert/strict");

function selectors(page) {
  const ready = page
    .getByRole("region", { name: "Message history", exact: true })
    .getByRole("list", { name: "Conversation messages", exact: true });
  return {
    launcher: page.getByRole("button", {
      name: "Open conversation",
      exact: true,
    }),
    send: page.getByRole("button", {
      name: "Send message",
      exact: true,
      disabled: false,
    }),
    ready,
    turns: ready.locator("li[data-conversation-state]"),
  };
}
async function snapshot(page, sequence) {
  const value = await visible(page, sequence);
  assert(value.text.trim(), "Missing completed prose");
  return value;
}
async function finish(page, sequence, handle) {
  try {
    const display = await snapshot(page, sequence);
    await page.evaluate(
      () =>
        new Promise((resolve) =>
          requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
        ),
    );
    const timing = await handle.evaluate((stop) => stop());
    return { display, reopenedForReply: false, ...timing, visible_ms: timing.completion?.ms ?? null };
  } finally {
    await handle.dispose();
  }
}
module.exports = { selectors, startTiming, finish, snapshot, checkTurn: packet => checkTurn(packet, undefined, true) };
