// Run with node tests/traceDirectHistory.mjs. Uses only the local explorer.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {chromium} from '@playwright/test'
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined})
try {
  const page=await browser.newPage()
  await page.setContent(readFileSync(new URL('../src/planSurface/components/TraceExplorer.html',import.meta.url),'utf8'))
  const prior=[{role:'user',content:'Earlier'},{role:'assistant',content:'Answer'}]
  const calls=[prior,[]].map((rows,index)=>({provider_attempt_id:String(index),model:'Test',start_ms:index*200,elapsed_ms:125,
    phase:index?'interrupted':'complete',
    application:index?[]:[{operation:'lookup_rules',outcome:'done',dispatch_ms:150}],
    response_format:index?'native_provider_reply':'http',request:JSON.stringify({input:[
      ...rows,{role:'user',content:'<img src=x> question'},{type:'function_call_output',output:'tool only'}
    ]})}))
  await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_export_v1',calls,
    trace:{schema:'dmb_turn_context_trace_v1',observations:[]},gaps:[]}))
  await page.locator('#parse').click()
  await page.selectOption('#view',{label:'History'})
  const history=await page.locator('#display').innerText()
  for(const text of ['Earlier','Answer','<img src=x> question','different at 1'])assert.ok(history.includes(text))
  assert.ok(!history.includes('tool only'))
  assert.equal(await page.locator('#display img').count(),0)
  await page.selectOption('#view',{label:'Timeline'})
  const timeline=await page.locator('#display').innerText()
  assert.equal(timeline.match(/125 ms/g)?.length,2)
  assert.ok(timeline.indexOf('complete')>=0 && timeline.indexOf('complete')<timeline.indexOf('lookup_rules'))
  assert.ok(timeline.indexOf('lookup_rules')<timeline.indexOf('interrupted'))
  assert.ok(timeline.includes('0.150 s'))
  await page.locator('#load').click()
  await page.locator('#paste').fill(JSON.stringify({schema:'dmb_turn_context_trace_v1',
    observations:[{kind:'failure',elapsed_ms:320}]}))
  await page.locator('#parse').click()
  await page.selectOption('#view',{label:'Timeline'})
  assert.ok((await page.locator('#display').innerText()).includes('0.320 s · failure'))
  assert.ok(!(await page.locator('#display').innerText()).includes('lookup_rules'))
} finally {
  await browser.close()
}

const batchBrowser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined})
try {
  const page = await batchBrowser.newPage()
  await page.setContent(readFileSync(new URL('../src/planSurface/components/TraceExplorer.html',import.meta.url),'utf8'))
  const calls = ['first','second'].map(provider_attempt_id => ({
    provider_attempt_id, model:'Jev', application:[], request:JSON.stringify({state:{candidates:[
     {},{label:'Hidden source'},{label:'Roster '+provider_attempt_id,kind:'Prepared encounters'}]}}),
    response:JSON.stringify({answers:{
      candidate_1:{selected:'exclude'},
      candidate_2:{selected:'include',probabilities:{include:0.892,exclude:0.108}},
      operation:{selected:'finish'}
    }})
  }))
  await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_export_v1',calls,
    trace:{schema:'dmb_turn_context_trace_v1',observations:[]},gaps:[]}))
  await page.locator('#parse').click()
  assert.equal(await page.locator('#flow button').count(),3)
  await page.locator('#next').click()
  const panel=page.locator('#display')
  assert.equal(await panel.getByText('Source candidates · 1 of 2').count(),2)
  for(const name of ['Roster first','Roster second','89.2%'])assert.ok((await panel.innerText()).includes(name))
  assert.doesNotMatch(await panel.innerText(),/Hidden source/)
  await panel.getByText('Other options · 1').first().click()
  await panel.getByText('Hidden source').waitFor({timeout:2000})
  await panel.getByText(/Retrieval steps/).click()
  await panel.getByText('Provider attempt · second').waitFor({timeout:2000})
  await page.selectOption('#view',{label:'Models'})
  assert.equal(await panel.locator('article').count(),2)
  calls[0].application=[{operation:'read',outcome:'ok'}]
  await page.locator('#load').click()
  await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_export_v1',calls,
    trace:{schema:'dmb_turn_context_trace_v1',observations:[],effective_retrieval_selections:[
      {controller_attempt_id:'second',operation:'select_candidates',selected_count:1}
    ]},gaps:[]}))
  await page.locator('#parse').click()
  await page.locator('#next').click()
  assert.match(await panel.innerText(),/Jev/)
  await page.locator('#flow button').filter({hasText:'Retrieval'}).last().click()
  await panel.getByText(/Retrieval steps/).click()
  await panel.getByText('Recorded controller decision').waitFor({timeout:2000})
} finally {
  await batchBrowser.close()
}

const directionBrowser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined})
try {
  const page = await directionBrowser.newPage()
  await page.setContent(readFileSync(new URL('../src/planSurface/components/TraceExplorer.html',import.meta.url),'utf8'))
  const instructions = 'Identity 🌍\n\n<em>Never HTML</em>'
  const request = JSON.stringify({instructions,input:[{role:'user',content:'Use another voice today'}]})
  const prompt = {kind:'prompt_reference',provider_attempt_id:'author',direction_document_id:'brief',
    direction_revision_id:'retained-revision',instruction_layers:[
      {name:'agent_identity',version:'1',start:0,end:11},
      {name:'world_creative_direction',version:'1',start:13,end:instructions.length}]}
  await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_export_v1',gaps:[],
    calls:[{provider_attempt_id:'author',model:'writer',request,phase:'complete',application:[]}],
    trace:{schema:'dmb_turn_context_trace_v1',observations:[prompt]}}))
  await page.locator('#parse').click()
  await page.selectOption('#view',{label:'Models'})
  const panel=page.locator('#display')
  await panel.getByText(/world creative direction/i).first().click({timeout:3000})
  await panel.getByText(/retained-revision/).first().waitFor({timeout:3000})
  assert.match(await panel.innerText(),/<em>Never HTML<\/em>/)
  assert.equal(await panel.locator('em').count(),0)
  assert.doesNotMatch(await panel.innerText(),/could still choose to read a source/)
  for(const marked of [true,false]){
    await page.locator('#load').click()
    const reference=marked?prompt:{kind:'prompt_reference',provider_attempt_id:'author',
      instruction_layers:prompt.instruction_layers.slice(0,1)}
    const body={...JSON.parse(request),instructions:marked?instructions:'Identity 🌍',
      tools:[{type:'function',name:'read_source'}]}
    await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_export_v1',gaps:[],
      calls:[{provider_attempt_id:'author',model:'writer',request:JSON.stringify(body),phase:'complete',application:[]}],
      trace:{schema:'dmb_turn_context_trace_v1',observations:[reference]}}))
    await page.locator('#parse').click()
    await page.selectOption('#view',{label:'Models'})
    assert.match(await panel.innerText(),marked?/included Creative Direction while/:/had no Creative Direction layer/)
    if(!marked)assert.doesNotMatch(await panel.innerText(),/retained-revision|Never HTML/)
  }
} finally { await directionBrowser.close() }
