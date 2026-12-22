const assert = require("node:assert/strict");

// Only inspect the persisted suggestion. Never accept, discard or resend.
exports.exercise = async (page, scope, action) => {
  const {world, documentId} = scope.target.params;
  const location = new URL(page.url());
  assert.equal(location.origin, scope.origin);
  assert.equal(location.hostname, "127.0.0.1");
  assert.equal(location.pathname, "/adventure");
  assert.equal(world, "test-right-action-plan-cards");
  assert.equal(location.searchParams.get("world"), world);
  assert.equal(location.searchParams.get("documentId"), documentId);
  assert.match(action, /^[a-f0-9-]{36}$/);
  const button = name => page.getByRole("button", {name, exact:true});
  const open = button("Review Adventure suggestion");
  if (!await open.isVisible()) return {missing:true};
  const path = "/api/live/agent/worlds/"+world+"/plan-proposals/"+action+"/suggestion";
  const [response] = await Promise.all([
    page.waitForResponse(r=>r.url().split("?")[0]===scope.origin+path && r.request().method()==="GET",{timeout:12000}),
    open.click({timeout:12000})]);
  const review = page.getByRole("region",{name:"Suggestion review"});
  const text = review.getByRole("textbox",{name:"Suggestion text"});
  await text.waitFor({timeout:7000}).catch(err=>{if(err.name!=="TimeoutError") throw err;});
  const visible = await text.isVisible();
  const save = review.getByRole("button",{name:"Save",exact:true});
  return {status:response.status(),proposal:await response.json(),visible,
    text:visible?await text.innerText():null,
    enabled:visible && await save.isVisible() && await save.isEnabled()};
};
