// Bound editor observation only. Do not insert the selected text in the request.
const assert = require("node:assert/strict");

async function prepare(page, spec) {
  const url = new URL(page.url());
  assert.equal(url.pathname, spec.path);
  assert.equal(url.searchParams.get("world"), spec.world);
  assert.equal(url.searchParams.get("documentId"), spec.id);
  const root = page.locator('.ProseMirror[contenteditable=true]:visible');
  assert.equal(await root.count(), 1);
  const snapshot = set => root.evaluate((n, {text, set}) => {
    const editor = n.editor;
    const matches = [];
    editor.state.doc.descendants((node, pos) => {
      if (!text || !node.isText) return;
      for (let i = node.text.indexOf(text); i >= 0; i = node.text.indexOf(text, i + 1))
        matches.push(pos + i);
    });
    if (text) {
      if (matches.length !== 1) throw Error("Expected one matching passage");
      const from = matches[0], to = from + text.length;
      if (set) editor.commands.setTextSelection({from, to});
      if (editor.state.selection.from !== from || editor.state.selection.to !== to)
        throw Error("Changed selection");
    }
    const {doc, selection: {from, to}} = editor.state;
    if (!text && from !== to) throw Error("Unexpected selection");
    return {body:n.innerText, from, to, text:doc.textBetween(from,to)};
  }, {text:spec.text, set});
  const before = await snapshot(true);
  assert.equal(before.body, spec.body);
  assert.equal(before.text, spec.text);
  return async () => {
    assert.equal(page.url(), url.href);
    assert.deepEqual(await snapshot(false), before);
    return before;
  };
}

module.exports = {prepare};

// Disposable browser only. The mount must stay unarmed as a second barrier.
async function intercept(page, send) {
  const path = "**/api/live/agent/turn";
  const intercepted = [];
  await page.route(path, route => {
    intercepted.push(route.request());
    return route.fulfill({status:409, body:"Offline fixture check"});
  });
  const [response] = await Promise.all([
    page.waitForResponse(path, {timeout:15000}),
    send.press("Enter", {timeout:15000}),
  ]);
  assert.equal(response.status(), 409);
  const request = response.request();
  assert.equal(intercepted.length, 1);
  assert.equal(intercepted[0], request);
  assert.equal(request.method(), "POST");
  assert.equal(await response.text(), "Offline fixture check");
  return {submission:request.postDataJSON(), prefer:request.headers().prefer};
}
module.exports.intercept = intercept;
