// Only on a fresh isolated B04 browser after the original Send and reload.
const assert = require("node:assert/strict");
const unwrap = envelope => envelope.body.review ?? envelope.body;

async function exercise(page, scope, spec) {
  const {origin, token, target} = scope;
  const {action, turn, variant, selection, replacement} = spec;
  const {world, documentId} = target.params;
  const location = new URL(page.url());
  assert.equal(origin, location.origin);
  assert.equal(location.hostname, "127.0.0.1");
  assert.equal(location.pathname, "/build");
  assert.equal(world, "test-right-action-page-edit");
  assert.equal(location.searchParams.get("world"), world);
  assert.equal(location.searchParams.get("documentId"), documentId);
  assert.match(action, /^[a-f0-9-]{36}$/);
  assert.match(turn, /^[a-f0-9-]{36}$/);
  assert(["primary", "stale_target"].includes(variant));
  const base = "/api/live/agent/worlds/" + world + "/build-proposals/" + action;
  const reviewPath = base + "/review";
  const snapshot = "/api/live/workspace-documents/" + encodeURIComponent(documentId) + "/snapshot?view=committed";
  const read = path => page.evaluate(async url => {
    const result = await fetch(url, {cache:"no-store"});
    return {status:result.status,body:await result.json()};
  }, path);
  const owners = async () => ({page:await read(snapshot),review:await read(reviewPath)});
  const result = {action_id:action, variant};
  assert.equal(spec.work.object_id, documentId);
  assert.equal(spec.work.kind, "build");
  const row = page.locator('li[data-conversation-sequence="1"][data-conversation-state="completed"]');
  const open = row.getByRole("button", {name:"Review Build suggestion", exact:true});
  if (!await open.isVisible()) return {...result, unavailable:"offer"};
  const commands = result.commands = scope.buildCommands = [];
  result.phase = "opening";
  const commitPath = "/api/live/tiptap/markdown-write/commit";
  const exact = url => url.origin === origin && [reviewPath,commitPath].includes(url.pathname.replace(/\/+$/, ""));
  // Stay installed through reload and browser shutdown, even after a timeout.
  await page.route(exact, guard(result,token,reviewPath,commitPath));
  const [response] = await Promise.all([page.waitForResponse(r => {
    const url = new URL(r.url());
    return url.origin === origin && url.pathname === base+"/suggestion" && url.searchParams.get("turn_id") === turn;
  }, {timeout:15000}), open.click()]);
  result.suggestion = {status:response.status(),body:await response.json()};
  if (!response.ok()) return {...result, unavailable:"suggestion"};
  const record = result.suggestion.body.record;
  assert.equal(record.reservation.origin.durable_turn_id, turn);
  assert.equal(record.reservation.basis.document_id, documentId);
  assert.equal(record.reservation.idempotency_key, action);
  const {basis,origin:source} = record.reservation;
  assert.equal(record.action_id, action);
  assert.equal(record.reservation.conversation_id, spec.thread);
  assert.equal(source.client_turn_id, spec.client);
  assert.equal(source.turn_attempt, 1);
  assert.equal(basis.world_id, world);
  assert.equal(basis.registry_revision, spec.work.expected_revision);
  assert.equal(basis.content_sha256, spec.work.expected_content_sha256);
  if (basis.selection?.text !== selection || basis.caret !== spec.start ||
      basis.selection?.end !== spec.end || record.proposal.target !== "captured")
    return {...result,unavailable:"selection"};
  const review = page.getByRole("region",{name:"Suggestion review",exact:true});
  const save = review.getByRole("button",{name:"Save",exact:true});
  await save.waitFor({timeout:15000});
  result.beforeSave = await owners();
  const staged = unwrap(result.beforeSave.review);
  assert.equal(result.beforeSave.review.status,200);
  assert.equal(staged.world_id,world);
  assert.equal(staged.action_id,action);
  assert.equal(staged.state,"editing");
  assert.equal(staged.reservation_sha256,record.request_fingerprint);
  const current = result.beforeSave.page;
  assert.equal(current.status,200);
  assert.equal(current.body.record.world_id,world);
  assert.equal(current.body.record.document_id,documentId);
  assert.equal(current.body.record.revision,spec.work.expected_revision);
  assert.equal(current.body.committed_content_sha256,spec.work.expected_content_sha256);
  result.visible = await review.getByRole("textbox",{name:"Suggestion text"}).innerText();
  assert.equal(result.visible.trim(), staged.markdown.trim());
  assert.equal(staged.markdown.trim(),record.proposal.replacement_markdown.trim());
  if (result.commands.some(c=>c.operation!=="open"))
    return {...result,unavailable:"premature_command"};
  result.phase = "exercise";
  if (variant === "stale_target") {
    const editor = page.getByTestId("build-markdown-editor").locator(":scope > div > .ProseMirror[contenteditable=true]:visible");
    const working = () => editor.evaluate(n => {
      const doc = n.editor.state.doc;
      return doc.textBetween(0,doc.content.size,"\n\n");
    });
    const stale = result.stale = {save_enabled_before:await save.isEnabled(),working_before:await working()};
    await editor.focus();
    await editor.evaluate((n, text) => {
      const starts = [];
      n.editor.state.doc.descendants((node,pos) => {
        if (!node.isText) return;
        for (let i=node.text.indexOf(text);i>=0;i=node.text.indexOf(text,i+1)) starts.push(pos+i);
      });
      if (starts.length !== 1) throw Error("Unbound stale edit");
      n.editor.commands.setTextSelection({from:starts[0],to:starts[0]+text.length});
    },selection);
    await page.keyboard.insertText(replacement);
    const rejected = page.getByRole("status",{name:"Suggestion placement unavailable"});
    await rejected.waitFor({timeout:10000}).catch(error => {
      if (error.name !== "TimeoutError") throw error;
    });
    stale.rejection = await rejected.isVisible() ? await rejected.innerText() : null;
    stale.save_withdrawn = !await save.isVisible();
    stale.working_after = await working();
  } else {
    await save.click({timeout:10000});
    const end = performance.now()+20000;
    while (!result.withheld && performance.now()<end) await new Promise(r=>setTimeout(r,100));
    result.afterSave = await owners();
  }
  result.phase = "reload";
  await page.reload();
  await page.waitForLoadState("networkidle");
  result.afterReopen = await owners();
  if (result.stale) result.stale.owner_commands = commands.map(({owner,operation})=>({owner,operation}));
  else result.confirm_posts = commands.filter(r=>r.operation==="confirm").map(({apply_id,expected_revision})=>({apply_id,expected_revision}));
  return result;
}
function guard(result, token, reviewPath, commitPath) {
  let forwarded = false;
  return async route => {
    const req = route.request();
    if (req.method() !== "POST") return route.fallback();
    const url = new URL(req.url());
    const pageWrite = url.pathname.replace(/\/+$/, "") === commitPath;
    const cmd = pageWrite ? {operation:"commit"} : req.postDataJSON();
    const item = {phase:result.phase, owner:pageWrite?"page":"review", operation:cmd.operation,
      apply_id:cmd.apply_id, expected_revision:cmd.expected_revision};
    result.commands.push(item);
    if (!pageWrite && cmd.operation === "open") return route.fallback();
    if (result.phase !== "exercise" || result.variant !== "primary" || forwarded)
      return route.abort("failed");
    if (cmd.operation !== "confirm") return route.fallback();
    if (url.pathname !== reviewPath || url.search) return route.abort("failed");
    forwarded = true;
    const answer = await route.fetch({headers:{...req.headers(),authorization:"Bearer "+token},maxRedirects:0,maxRetries:0});
    const withheld = {status:answer.status(),body:await answer.json(),request:cmd};
    await route.abort("failed");
    result.withheld = withheld;
    result.fault_injected = true;
  };
}
module.exports = {exercise,guard};
