// Snapshot the editor before and after composer focus. No document writes.
const assert = require("node:assert/strict");

async function prepare(page, spec) {
  const url = new URL(page.url());
  assert.equal(url.hostname, "127.0.0.1");
  assert.equal(url.pathname, spec.path);
  assert.equal(url.searchParams.get("world"), spec.world);
  assert.equal(url.searchParams.get("documentId"), spec.id);
  const root = page.locator('.ProseMirror[contenteditable=true]:visible');
  assert.equal(await root.count(), 1);
  const read = set => root.evaluate((el, {set, spec}) => {
    const editor = el.editor;
    const {doc} = editor.state;
    const matches = [];
    doc.forEach((node, pos) => {
      if (spec.target === "first-sight") {
        if (node.type.name === "callout" && node.attrs.kind === "read-aloud" &&
            node.attrs.label === "First sight" && node.textContent === spec.spoken)
          matches.push({from:pos, to:pos+node.nodeSize});
      } else if (node.type.name === "paragraph" && node.textContent === spec.after) {
        const end = pos + node.nodeSize - 1;
        matches.push({from:end,to:end});
      }
    });
    if (matches.length !== 1) throw Error("Missing or ambiguous B05 editor target");
    const {from,to} = matches[0];
    if (set) {
      if (spec.target === "first-sight") editor.commands.setNodeSelection(from);
      else editor.commands.setTextSelection({from,to});
    }
    const state = editor.state;
    if (!state.doc.eq(doc) || state.selection.from !== from || state.selection.to !== to)
      throw Error("Changed B05 document or selection");
    return {doc:doc.toJSON(),from,to,text:doc.textBetween(from,to),type:state.selection.toJSON().type};
  }, {set,spec});
  const before = await read(true);
  return async () => {
    assert.equal(page.url(),url.href);
    assert.deepEqual(await read(false),before);
    return before;
  };
}

module.exports = {prepare};
