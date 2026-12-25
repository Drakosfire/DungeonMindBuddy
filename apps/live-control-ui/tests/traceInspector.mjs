// From apps/live-control-ui run node tests/traceInspector.mjs
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {chromium} from '@playwright/test'
const browser=await chromium.launch()
try{
 const page=await browser.newPage()
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.setContent(readFileSync('src/planSurface/components/TraceExplorer.html','utf8'))
 const request=JSON.stringify({state:{surface:'world',user_utterance:'Refresh me on last session.'},
  questions:{requested_work:{type:'choice',instructions:'Identify the current request.',criteria:{
   discuss:'Brainstorm ideas.',read_source:'Use saved evidence.'}},candidate_1:{},candidate_2:{}}})
 const response=JSON.stringify({answers:{requested_work:{selected:'read_source',probabilities:{discuss:0.03,read_source:0.97}},
  candidate_1:{selected:'exclude'},candidate_2:{selected:'include'}}})
 const stream='data: '+JSON.stringify({type:'response.completed',response:{output:[{type:'message',content:[
  {type:'output_text',text:JSON.stringify({answer_segments:[{text:'The lock opened. <img src=x>'}]})}]}]}})+'\n\n'
 const partial='data: {"type":"response.in_progress"}\n\n'
 const calls=[{model:'Jev',request,response},{model:'Writer',request:JSON.stringify({input:[
  {role:'system',content:'Use the records.'},{role:'user',content:'{"user_question":"What happened?"}'}],
  tools:[{name:'read_source'}]}),response:stream},{model:'Interrupted',request:'{}',response:partial},{model:'Missing',request,omission:'No retained reply'}]
 await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_export_v1',
  calls:calls.map((c,i)=>({...c,provider_attempt_id:String(i),application:[]})),
  trace:{schema:'dmb_turn_context_trace_v1',observations:[]},gaps:[]}))
 await page.locator('#parse').click()
 await page.locator('#next').click()
 const display=page.locator('#display')
 for(const width of [390,831,1280]){
  await page.setViewportSize({width,height:850})
  assert.match(await display.innerText(),/Use saved evidence/)
  assert.match(await display.innerText(),/97.0%/)
  assert.equal(await display.locator('pre:visible').count(),0)
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 }
 await display.getByText('Other actions · 1').click()
 await display.getByText('Brainstorm ideas.',{exact:true}).waitFor()
 await display.getByText('Decision details & raw trace').click()
 await display.getByText('Exact serialized request').click()
 assert.equal(await display.locator('pre:visible').textContent(),request)
 await page.selectOption('#view',{label:'Models'})
 assert.match(await display.innerText(),/No retained reply/)
 assert.match(await display.innerText(),/The lock opened/)
 assert.equal(await display.locator('img').count(),0)
 await display.getByText('Tools · 1',{exact:true}).click()
 await display.getByText('1 · read source · 1',{exact:true}).waitFor({timeout:1500})
 assert.match(await display.innerText(),/No structured final response identified/)
 for(const [model,text] of [['Writer',stream],['Interrupted',partial]]){
  const card=display.locator('article').filter({has:page.getByRole('heading',{name:model,exact:true})})
  await card.getByText('Exact serialized response',{exact:true}).click()
  assert.equal(await card.locator('pre:visible').textContent(),text)
 }
 const done='event: response.completed\r\ndata: {"type":"response.completed","response":{"status":"completed","output":[]}}\r\n\r\n'
 for(const [response,completed] of [[done,true],[done+'data: [DONE]\n\n',true],[partial,false],
  [stream,false],[done.replace('"completed"','"incomplete"'),false],[done+partial,false]]){
  await page.reload()
  await page.setContent(readFileSync('src/planSurface/components/TraceExplorer.html','utf8'))
  await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_export_v1',
   calls:[{model:'Writer',provider_attempt_id:'w',api_mode:'responses',phase:'interrupted',request:'{}',response}],
   trace:{schema:'dmb_turn_context_trace_v1',terminal_status:'completed',observations:[]},
   gaps:['w · interrupted','other · interrupted']}))
  await page.locator('#parse').click()
  await page.locator('#next').click()
  for(const node of [display,page.locator('#warning')]){
   const text=await node.innerText()
   assert.match(text,/Stream capture interrupted/)
   assert.equal(text.includes('Model response completed'),completed)
   assert.equal(text.includes('Completion unconfirmed'),!completed)
  }
  assert.match(await page.locator('#warning').innerText(),/other · interrupted/)
  await display.getByText('Exact serialized response',{exact:true}).click()
  assert.equal(await display.locator('pre:visible').textContent(),response)
 }
 const proposal={kind:'context_snapshot',snapshot_kind:'provider_response',elapsed_ms:2,
  materials:[{item_id:'unvalidated-provider-answer:w:hash',text:'proposed'}]}
 const failures=['plan_writer_completion_rejected','build_jev_delivery_failure'].map((code,i)=>({kind:'failure',code,phase:'delivery',elapsed_ms:3+i}))
 for(const id of ['w','other']){
  await page.reload()
  await page.setContent(readFileSync('src/planSurface/components/TraceExplorer.html','utf8'))
  await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_export_v1',calls:[
   {...calls[1],provider_attempt_id:id,application:[],start_ms:1}],
   trace:{schema:'dmb_turn_context_trace_v1',observations:[proposal,...failures]},gaps:[]}))
  await page.locator('#parse').click()
  const flow=page.locator('#flow button')
  assert.equal(await flow.count(),id==='w'?4:5)
  assert.doesNotMatch(await page.locator('#flow').innerText(),/tool/i)
  await flow.nth(1).click()
  assert.equal(await display.getByText(/Writer’s proposed answer · before validation/).count(),id==='w'?1:0)
  await flow.filter({hasText:'failure'}).click()
  await display.getByText(/Delivery failure ·/).click()
  await display.getByText("build_jev_delivery_failure",{exact:true}).first().waitFor({timeout:2000})
  assert.match(await display.innerText(),/build_jev_delivery_failure/)
 }
 assert.deepEqual(errors,[])
}finally{await browser.close()}
