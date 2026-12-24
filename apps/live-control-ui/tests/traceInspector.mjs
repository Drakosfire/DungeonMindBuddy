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
 assert.deepEqual(errors,[])
}finally{await browser.close()}
