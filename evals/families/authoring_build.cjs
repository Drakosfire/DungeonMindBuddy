// B05 only. Inspect the actual persisted suggestion before clicking the owner UI.
const assert = require("node:assert/strict");

async function exercise(page, scope, spec) {
  const {world,documentId} = scope.target.params;
  const location = new URL(page.url());
  assert.equal(location.origin, scope.origin);
  assert.equal(location.hostname, "127.0.0.1");
  assert(["build","plan"].includes(spec.work.kind));
  const plan=spec.work.kind==="plan";
  assert.equal(location.pathname,plan?"/adventure":"/build");
  assert.equal(scope.blockTurn.path,location.pathname);
  assert.equal(world,"test-tower-crossing");
  assert.equal(location.searchParams.get("world"),world);
  assert.equal(location.searchParams.get("documentId"),documentId);
  assert.equal(documentId,spec.work.object_id);
  assert.match(spec.action,/^[a-f0-9-]{36}$/);
  assert(["save","dismiss"].includes(spec.choice));
  const base="/api/live/agent/worlds/"+world+(plan?"/plan-proposals/":"/build-proposals/")+spec.action;
  const snapshot="/api/live/workspace-documents/"+documentId+(plan?"/committed-revision":"/snapshot?view=committed");
  const read=path=>page.evaluate(async url=>{
    const r=await fetch(url,{cache:"no-store"});
    return {status:r.status,body:await r.json()};
  },path);
  const owners=async()=>({page:await read(snapshot),review:await read(base+"/review")});
  const main=plan?page.locator(".ProseMirror[contenteditable=true]:visible").and(page.locator(':not([aria-label="Suggestion text"])')):page.getByTestId("build-markdown-editor").locator(":scope > div > .ProseMirror[contenteditable=true]:visible");
  const nodes=locator=>locator.evaluate(n=>n.editor.getJSON());
  const row=page.locator('li[data-conversation-sequence="1"][data-conversation-state="completed"]');
  const open=row.getByRole("button",{name:plan?"Review Adventure suggestion":"Review Build suggestion",exact:true});
  const result={spec,commands:[]};
  scope.blockCommands=result.commands;
  if(!await open.isVisible())return {...result,unavailable:"offer"};
  let phase="opening";
  page.on("request",req=>{
    const path=new URL(req.url()).pathname;
    if(req.method()!=="POST")return;
    if(path===base+"/review")result.commands.push({phase,body:req.postDataJSON()});
    if(path==="/api/live/tiptap/markdown-write/commit")result.commands.push({phase,body:{operation:"commit"}});
  });
  const [response]=await Promise.all([
    page.waitForResponse(r=>new URL(r.url()).pathname===base+"/suggestion" &&
      new URL(r.url()).searchParams.get("turn_id")===spec.turn,{timeout:12000}),open.click()]);
  result.suggestion={status:response.status(),body:await response.json()};
  if(plan){
    const query=new URL(response.url()).searchParams;
    assert.equal(query.size,4);
    result.suggestion.query=Object.fromEntries(query);
  }
  if(!response.ok())return {...result,unavailable:"suggestion"};
  const panel=page.getByRole("region",{name:"Suggestion review",exact:true});
  const text=panel.getByRole("textbox",{name:"Suggestion text",exact:true});
  const button=panel.getByRole("button",{name:spec.choice==="save"?"Save":"Dismiss suggestion",exact:true});
  await text.waitFor({timeout:8000}).catch(e=>{if(e.name!=="TimeoutError")throw e;});
  if(!await text.isVisible()||!await button.isVisible()||!await button.isEnabled())return {...result,unavailable:"placement"};
  result.original=await nodes(main);
  result.preview=await nodes(text);
  result.before=await owners();
  scope.finishReview=async()=>{
    phase="choice";
    await button.click({timeout:8000});
    result.panelClosed=await panel.waitFor({state:"hidden",timeout:12000}).then(()=>true).catch(e=>{if(e.name!=="TimeoutError")throw e;return false;});
    await page.waitForLoadState("networkidle");
    const deadline=performance.now()+20000;
    do {
      result.after=await owners();
      const body=result.after.review.body;
      if(["applied","discarded"].includes((body.review??body).state)) break;
      await new Promise(resolve=>setTimeout(resolve,250));
    } while (performance.now()<deadline);
    await page.waitForLoadState("networkidle");
    result.applied=await nodes(main);
    phase="reload";
    await page.reload();
    await page.waitForLoadState("networkidle");
    await main.waitFor({timeout:6000}).catch(e=>{if(e.name!=="TimeoutError")throw e;});
    assert.equal(page.url(),location.href);
    result.reopened=await main.isVisible()?await nodes(main):null;
    result.screen=await page.locator("body").innerText();
    result.final=await owners();
    return result;
  };
  return result;
}
module.exports={exercise};
