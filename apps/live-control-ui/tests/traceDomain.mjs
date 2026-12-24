import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {chromium} from '@playwright/test'

const browser=await chromium.launch()
try {
 const page=await browser.newPage()
 await page.setContent(readFileSync('src/planSurface/components/TraceExplorer.html','utf8'))
 const state={surface:'world',user_utterance:'And what happened next?',
  completed_exchanges:[{earlier_request:'Remind me of the crossing.',earlier_reply:'The bridge fell.'}]}
 function call(key,options){
  const criteria=Object.fromEntries(options.map(k=>[k,'Help me '+k]))
  const probabilities=Object.fromEntries(options.map((k,i)=>[k,i===0 ? 0.85 : i===1 ? 0.15 : 0]))
  return {model:'jev-1.14.0',provider_attempt_id:key,application:[],
   request:JSON.stringify({state,questions:{[key]:{type:'choice',criteria}}}),
   response:JSON.stringify({answers:{[key]:{choice:options[0],probabilities}}})}
 }
 const calls=[call('domain',['remember','understand','imagine','decide','make','change','run']),
  call('requested_work',['read_source','discuss'])]
 const request=JSON.parse(calls[1].request),response=JSON.parse(calls[1].response)
 request.questions.source_scope={criteria:{include:'Use sources',exclude:'Skip sources'}}
 response.answers.source_scope={choice:'include',probabilities:{include:1,exclude:0}}
 calls[1].request=JSON.stringify(request)
 calls[1].response=JSON.stringify(response)
 await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_export_v1',calls,
  trace:{schema:'dmb_turn_context_trace_v1',observations:[]},gaps:[]}))
 await page.locator('#parse').click()
 const display=page.locator('#display')
 assert.equal(await page.locator('#flow button').count(),4)
 await page.locator('#next').click()
 assert.match(await display.innerText(),/Domain · jev/)
 for(const width of [390,831,1280]){
  await page.setViewportSize({width,height:850})
  assert.equal(await display.locator('meter:visible').count(),7)
  assert.match(await display.innerText(),/85.0%/)
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  if(process.env.TRACE_PREVIEW)await page.screenshot({path:process.env.TRACE_PREVIEW+width+'.png'})
 }
 await display.getByText('Conversation supplied to this call').click()
 await display.getByText('The bridge fell.',{exact:true}).waitFor({timeout:2000})
 await page.locator('#next').click()
 assert.match(await display.innerText(),/Action · jev/)
 assert.match(await display.innerText(),/Read source/)
 await page.selectOption('#view',{label:'Decisions'})
 assert.equal(await display.locator('article').count(),2)
 assert.equal(await display.getByText('Source scope',{exact:true}).count(),1)
}finally{await browser.close()}
