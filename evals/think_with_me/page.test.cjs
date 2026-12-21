const test = require("node:test");
const assert = require("node:assert/strict");
const {chromium} = require("../../apps/live-control-ui/node_modules/playwright");
const {measureReply} = require("./page.cjs");

test("only a visible completed reply at the requested sequence can be timed", async t => {
  const browser = await chromium.launch({executablePath:process.env.DMB_BENCHMARK_CHROMIUM});
  t.after(() => browser.close());
  const page = await browser.newPage();
  const article = (state, id, sequence) =>
    `<article class="world-plan-agent-conversation__turn--${state}" data-turn-id="${id}" data-sequence="${sequence}">
      <div class="world-plan-agent-conversation__message--assistant">Reply</div>
    </article>`;
  await page.setContent(article("complete","old",1) + article("pending","preview",2) +
    '<section hidden>' + article("complete","saved",2) + '</section>' +
    '<button hidden onclick="document.querySelector(\'section\').hidden=false;this.hidden=true">Open</button>');
  const launcher = page.getByRole("button");
  const probe = timeout => measureReply(page,launcher,2,performance.now(),timeout);
  assert.equal((await probe(100)).visible_ms,null);
  await page.locator("button").evaluate(button => button.hidden=false);
  const result = await probe(2000);
  assert.equal(result.visibleTurn,"saved");
  assert.equal(result.reopenedForReply,true);
  assert.ok(result.visible_ms>0);
  assert.equal((await probe(2000)).reopenedForReply,false);
  await page.locator("section").evaluate(node => node.style.opacity="0");
  assert.equal((await probe(500)).visible_ms,null);
  await page.locator("section").evaluate(node => {
    setTimeout(() => node.style.opacity="1",100);
  });
  assert.equal((await probe(2000)).visibleTurn,"saved");
  await page.locator("section").evaluate(node => {
    node.style.cssText="height:40px;overflow:auto";
    node.firstElementChild.style.marginTop="200px";
  });
  assert.equal((await probe(250)).visible_ms,null);
  await page.locator("section").evaluate(node => node.scrollTop=200);
  assert.equal((await probe(2000)).visibleTurn,"saved");
});

test("observe transient changes without collecting draft text",async t=>{
  const {buildSync} = require("../../apps/live-control-ui/node_modules/esbuild");
  const {outputFiles} = buildSync({bundle:true,write:false,stdin:{
    resolveDir:require("node:path").resolve(__dirname,"../../apps/live-control-ui"),
    contents:`import {Editor} from "@tiptap/core";
      import StarterKit from "@tiptap/starter-kit";
      window.editor=new Editor({element:document.querySelector("main"),extensions:[StarterKit]});`
  }});
  const browser = await chromium.launch({executablePath:process.env.DMB_BENCHMARK_CHROMIUM});
  t.after(()=>browser.close());
  const page = await browser.newPage();
  await page.addInitScript(require("./effects.cjs").installEffects);
  await page.route("**/*",route=>route.fulfill({contentType:"text/html",body:'<main class="world-plan-visual-editor"></main>'}));
  await page.goto("http://localhost/");
  await page.addScriptTag({content:outputFiles[0].text});
  const result=await page.evaluate(()=>{
    const journal=window.__twmEffects;
    journal.watch();
    const before=editor.getHTML();
    editor.commands.insertContent("private draft");
    editor.commands.undo();
    const key="dmb:plan-proposal-review:v1:world:action:command";
    sessionStorage.setItem(key,JSON.stringify({command:{operation:"prepare",markdown:"private draft"}}));
    sessionStorage.removeItem(key);
    const evidence=journal.drain();
    const restored=before===editor.getHTML();
    editor.destroy();
    return {evidence,restored,detached:journal.drain()};
  });
  assert.equal(result.restored,true);
  assert.deepEqual(result.evidence,{complete:true,events:[
    {kind:"document"},{kind:"document"},{kind:"review",operation:"prepare",action:"action"}
  ]});
  assert.equal(result.detached.complete,false);
});

test("planned and assisted reloads preserve dirty or detached evidence before navigation",async ()=>{
  const {guardedReload}=require("./page.cjs");
  let count=0;
  for (const evidence of [{complete:true,events:[{kind:"document"}]},{complete:false,events:[]}]) {
    const page={evaluate:async()=>evidence,reload:async()=>count++};
    await assert.rejects(guardedReload(page),error=>error.message.includes(JSON.stringify(evidence)));
  }
  assert.equal(count,0);
  await guardedReload({evaluate:async()=>({complete:true,events:[]}),reload:async()=>count++});
  assert.equal(count,1);
});

test("a proposal waits for its own acknowledged open, even after reply timing", async t => {
  const browser = await chromium.launch({executablePath:process.env.DMB_BENCHMARK_CHROMIUM});
  t.after(() => browser.close());
  const page = await browser.newPage();
  const wait = require("./page.cjs").reviewBarrier(page);
  await page.route("http://test/**", route => {
    const req = route.request();
    if (req.method() === "GET") return route.fulfill({body:"ready"});
    const action = req.url().split("/").at(-2);
    return route.fulfill({json:{schema:"dmb_plan_authoring_review_v1",world_id:"w",
      action_id:action,origin_sha256:"hash",last_command_id:action==="wrong"?"other":"id"}});
  });
  await page.goto("http://test/");
  const open = action => page.evaluate(async name => {
    await fetch("/api/live/agent/worlds/w/plan-proposals/"+name+"/review", {
      method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({operation:"open",command_id:"id",origin_sha256:"hash"})});
  },action);
  const pending = wait({world:"w",action:"later"});
  await open("early");
  await assert.rejects(wait({world:"w",action:"missing"},100),{name:"TimeoutError"});
  await open("later");
  assert.deepEqual(await pending,{action:"later",command:"id"});
  assert.equal((await wait({world:"w",action:"early"})).action,"early");
  await open("wrong");
  await assert.rejects(wait({world:"w",action:"wrong"}),/Mismatched/);
});

test("Send timeout evidence distinguishes missing, hidden and blocked controls without opening options", async t => {
  const {sendSnapshot} = require("./page.cjs");
  const browser = await chromium.launch({executablePath:process.env.DMB_BENCHMARK_CHROMIUM});
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.setContent(`<section class="world-plan-agent-conversation__composer">
    <textarea>private draft</textarea></section>
    <details class="buddy-readiness"><summary>Buddy · configured</summary>
    <p role="status">private runtime details</p></details>`);
  assert.deepEqual(await sendSnapshot(page),{buttons:[],waiting:[]});
  await page.locator("section").evaluate(node => node.insertAdjacentHTML("beforeend",
    '<button aria-label="Propose edit" hidden>Send</button>'));
  assert.deepEqual(await sendSnapshot(page),{buttons:[{visible:false,enabled:true}],waiting:[]});
  await page.evaluate(() => {
    const button = document.querySelector("button");
    button.hidden = false;
    button.disabled = true;
    button.setAttribute("aria-label","Send message");
    document.querySelector("summary").textContent = "Buddy · waiting";
    document.querySelector("p").textContent = "A request is running.";
  });
  assert.deepEqual(await sendSnapshot(page),{
    buttons:[{visible:true,enabled:false}],waiting:["A request is running."],
  });
  assert.equal(await page.locator("details").evaluate(node=>node.open),false);
  assert.equal(await page.locator("textarea").inputValue(),"private draft");
});

test("a vanished composer stops recovery and retains the missing Send observation", async t => {
  const {blockedSend} = require("./page.cjs");
  const browser = await chromium.launch({executablePath:process.env.DMB_BENCHMARK_CHROMIUM});
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.setContent('<section class="world-plan-agent-conversation__composer">' +
    '<textarea></textarea><button disabled aria-label="Send message">Send</button></section>');
  const composer = page.locator("textarea");
  await composer.fill("private");
  await assert.rejects(blockedSend(page,composer,"other",false), error => {
    assert.equal(error.message,"Unexpected draft");
    assert.deepEqual(error.sendState.buttons,[{visible:true,enabled:false}]);
    return true;
  });
  await composer.fill("");
  await assert.rejects(blockedSend(page,composer,"private",false),/Unexpected draft/);
  await page.locator("section").evaluate(node=>node.remove());
  await assert.rejects(blockedSend(page,composer,"private",false), error => {
    assert.equal(error.message,"Unknown draft");
    assert.deepEqual(error.sendState,{buttons:[],waiting:[]});
    return true;
  });
});

test("control records visible prose independently of review and trace controls", async t => {
  const browser = await chromium.launch({executablePath:process.env.DMB_BENCHMARK_CHROMIUM});
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.setContent(`<article data-turn-id="a">
    <div class="world-plan-agent-conversation__message--user"><p>Ask</p></div>
    <div class="world-plan-agent-conversation__message--assistant"><div class="world-plan-agent-conversation__reply-heading">Buddy</div><p>Prose<button>1</button></p><span hidden>Hidden</span><button>Trace</button></div>
    </article>`);
  const read = () => page.locator("article").evaluateAll(require("./page.cjs").controlRows);
  const [before] = await read();
  assert.equal(before.message, "Ask");
  assert.equal(before.reply, "Prose");
  await page.getByText("Trace").evaluate(el => el.textContent = "Close trace");
  const [after] = await read();
  assert.notEqual(before.text, after.text);
  assert.equal(before.reply, after.reply);
});

test("journey checks empty pages and observes changes to each mounted editor", async t => {
  const browser=await chromium.launch({executablePath:process.env.DMB_BENCHMARK_CHROMIUM});
  t.after(()=>browser.close());
  const page=await browser.newPage();
  await page.route("http://test.invalid/**",route=>route.fulfill({contentType:"text/html",body:"<body></body>"}));
  await page.goto("http://test.invalid/");
  await page.evaluate(require("./effects.cjs").installEffects);
  const rows=await page.evaluate(()=>{
    const journal=window.__twmEffects;
    journal.watchSurface();
    const empty=journal.drain();
    const create=()=>{
      const node=document.createElement("div");
      node.className="ProseMirror";
      const listeners={};
      node.editor={state:{doc:{eq:other=>other===node.editor.state.doc}},
        on:(key,fn)=>listeners[key]=fn,off:key=>delete listeners[key]};
      document.body.appendChild(node);
      return {node,listeners};
    };
    create();
    const unexpected=journal.drain();
    journal.leaveSurface();
    const second=create();
    const count=journal.watchSurface();
    second.listeners.beforeTransaction({transaction:{docChanged:true},nextState:second.node.editor.state});
    const writes=journal.drain();
    second.node.remove();
    const missing=journal.drain();
    journal.leaveSurface();
    return {empty,unexpected,count,writes,missing,detached:Object.keys(second.listeners)};
  });
  assert.deepEqual(rows.empty,{complete:true,events:[]});
  assert.equal(rows.count,2);
  assert.equal(rows.unexpected.complete,false);
  assert.deepEqual(rows.writes,{complete:true,events:[{kind:"document"}]});
  assert.equal(rows.missing.complete,false);
  assert.deepEqual(rows.detached,[]);
});

test("the distractor must actually be selected in Tracker",async()=>{
  const {checkEncounter}=require("./journey.cjs");
  const page={locator:()=>({waitFor:async()=>{},innerText:async()=>"Locks"})};
  await checkEncounter(page,"Locks");
  await assert.rejects(checkEncounter(page,"Another encounter"));
});
