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
  return {start_ms:key==='domain'?1:2,model:'jev-1.14.0',provider_attempt_id:key,application:[],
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
 assert.match(await display.innerText(),/Remember/)
 for(const width of [390,831,1280]){
  await page.setViewportSize({width,height:850})
  assert.equal(await display.locator('meter:visible').count(),1)
  const others=display.getByText('Other domains · 6')
  await others.click()
  assert.equal(await display.locator('meter:visible').count(),7)
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await others.click()
  assert.match(await display.innerText(),/85.0%/)
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  if(process.env.TRACE_PREVIEW)await page.screenshot({path:process.env.TRACE_PREVIEW+width+'.png'})
 }
 await display.getByText(/History · 1 earlier/).click()
 await display.getByText('The bridge fell.',{exact:true}).waitFor({timeout:2000})
 await page.locator('#next').click()
 assert.match(await display.innerText(),/Action/)
 for(const width of [390,831,1280]){
  await page.setViewportSize({width,height:850})
  assert.equal(await display.locator('meter:visible').count(),1)
  const others=display.getByText('Other actions · 1')
  await others.click()
  assert.equal(await display.locator('meter:visible').count(),2)
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await others.click()
  if(process.env.TRACE_PREVIEW)await page.screenshot({path:process.env.TRACE_PREVIEW+'action-'+width+'.png'})
 }
 assert.match(await display.innerText(),/Read source/)
 await page.selectOption('#view',{label:'Decisions'})
 assert.equal(await display.locator('article').count(),2)
 await display.getByText('Source scope · Include').click()
 await display.getByText('Use sources',{exact:true}).waitFor({timeout:2000})
 // The collection uses the same reader and never confuses Next with another case.
 const fixture=(user,answer)=>({schema:'buddy_trace_export_v1',calls,trace:{
  schema:'dmb_turn_context_trace_v1',exchange:{user_text:user,assistant_text:answer},
  effective_retrieval_selections:[{controller_attempt_id:'requested_work',operation:'discover_more',selected_count:0}],
  observations:['provider_response','validated_answer'].map((snapshot_kind,i)=>({
   kind:'context_snapshot',snapshot_kind,elapsed_ms:10+i,materials:[{item_id:'input',text:'Context only'},{item_id:i?'validated-answer':'unvalidated-provider-answer',
    text:i?answer:JSON.stringify({answer_segments:[{kind:'discussion',text:answer}]})}]
  }))}})
 const cases=['First','Second'].map(title=>({title,traces:[fixture(title,'New'),fixture(title,'Old')]}))
 await page.locator('#load').click()
 await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_collection_v1',builds:['Candidate','Control'],cases}))
 await page.locator('#parse').click()
 await page.locator('#casePick').selectOption({index:1})
 await page.locator('#armPick').selectOption({index:1})
 assert.match(await display.innerText(),/Second/)
 await page.locator('#next').click()
 assert.equal(await display.locator('meter:visible').count(),1)
 await page.locator('#flow').getByText('Look for sources').click()
 assert.match(await display.innerText(),/source discovery/)
 await page.locator('#next').click()
 assert.match(await display.innerText(),/Writer’s proposed answer/)
 assert.match(await display.innerText(),/Old/)
 await page.locator('#next').click()
 assert.match(await display.innerText(),/Exact match/)
 assert.doesNotMatch(await display.innerText(),/Text differs/)
 assert.equal(await display.locator('pre:visible').count(),0)
 await page.locator('#next').click()
 assert.match(await display.innerText(),/Old/)
 const stopped=fixture('Why?','Draft')
 stopped.trace.observations.pop()
 stopped.trace.terminal_status='interrupted'
 stopped.trace.exchange.assistant_text=null
 await page.locator('#load').click()
 await page.locator('#paste').fill(JSON.stringify(stopped))
 await page.locator('#parse').click()
 await page.locator('#flow').getByText('Writer’s proposed answer').click()
 assert.doesNotMatch(await display.innerText(),/what Buddy accepted/)
 assert.equal(await page.locator('#collection').isVisible(),false)
 const saved=call('requested_work',['read_saved_work','discuss'])
 response.answers.requested_work=JSON.parse(saved.response).answers.requested_work
 request.questions.requested_work=JSON.parse(saved.request).questions.requested_work
 calls[1].request=JSON.stringify(request)
 response.answers.source_scope={choice:'exclude',probabilities:{include:0,exclude:1}}
 calls[1].response=JSON.stringify(response)
 const finish={controller_attempt_id:'requested_work',operation:'finish_retrieval',selected_count:0}
 for(const [routes,folded] of [
  [[finish],true],[[{...finish,controller_attempt_id:'other'}],false],
  [[{...finish,operation:'discover_more'}],false],[[{...finish,selected_count:2}],false],
  [[finish,{...finish,operation:'select_candidates'}],false]
 ]){
  await page.locator('#load').click()
  await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_export_v1',calls,
   trace:{schema:'dmb_turn_context_trace_v1',observations:[],effective_retrieval_selections:routes},gaps:[]}))
  await page.locator('#parse').click()
  assert.equal(await page.locator('#flow').getByText('Retrieval',{exact:true}).count(),folded?0:1)
  await page.locator('#flow').getByText(/Action ·/).click()
  if(folded){
   assert.match(await display.innerText(),/Read saved work/)
   await display.getByText('No additional World search requested').click()
   await display.getByText(/finish_retrieval · Timing/).waitFor({timeout:2000})
  }
 }
 const narrowed=call('requested_work',['propose_build_edit','discuss'])
 const outcome='The result vote selected a chat reply. Continue in chat without an editor suggestion.'
 narrowed.application=[{operation:'Action resolution',outcome,dispatch_ms:3}]
 await page.locator('#load').click()
 await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_export_v1',calls:[calls[0],narrowed],
  trace:{schema:'dmb_turn_context_trace_v1',observations:[]},gaps:[]}))
 await page.locator('#parse').click()
 assert.equal(await page.locator('#flow button').count(),4)
 await page.locator('#flow').getByText(/Action ·/).click()
 assert.match(await display.innerText(),/Propose build edit/i)
 assert.ok((await display.innerText()).includes(outcome))
 await page.selectOption('#view',{label:'Full flow'})
 assert.equal(await display.getByText(outcome,{exact:true}).count(),1)
 for(const phase of ['known_not_sent','outcome_unknown','prepared']){
  const local={...calls[0],phase,response:undefined,elapsed_ms:129}
  await page.locator('#load').click()
  await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_export_v1',calls:[local],
   trace:{schema:'dmb_turn_context_trace_v1',observations:[]},gaps:[]}))
  await page.locator('#parse').click()
  await page.selectOption('#view',{label:'Step through'})
  await page.locator('#flow').getByText(/Domain ·/).click()
  if(phase==='known_not_sent'){
   assert.match(await display.innerText(),/provider never received it/)
   assert.match(await display.innerText(),/129 ms local preparation/)
   assert.doesNotMatch(await display.innerText(),/Response unavailable|Available domains/)
   assert.equal(await display.getByText('Exact serialized request').count(),1)
   for(const label of ['History','Models','Performance','Full flow']){
    await page.selectOption('#view',{label})
    assert.match(await display.innerText(),/Not sent/)
   }
  }else{
   assert.doesNotMatch(await display.innerText(),/Not sent/)
   assert.match(await display.innerText(),/Response unavailable/)
  }
 }
 const privateCall={provider_attempt_id:'prep',model:'luna',phase:'known_not_sent',
  request:JSON.stringify({input:[{content:JSON.stringify({creative_reference:{adopted:'Silver mirror'}})}]})}
 await page.locator('#load').click()
 await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_export_v1',calls:[privateCall],
  trace:{schema:'dmb_turn_context_trace_v1',observations:[],exchange:{creative_recalls:[{
   provider_attempt_id:'prep',selection:'unique_brief_overlap_v1',origins:[{sequence:2}]
  }]}},gaps:[]}))
 await page.locator('#parse').click()
 await page.selectOption('#view',{label:'Step through'})
 await page.locator('#next').click()
 assert.match(await display.innerText(),/Origin · messages 2/)
 assert.match(await display.innerText(),/Prepared only/)
 assert.match(await display.innerText(),/Adopted · Silver mirror/)
 assert.doesNotMatch(await display.innerText(),/Recorded writer input/)
 const doc={title:'Prep',sections:{s:['Encounters','Bridge']},anchors:{1:'River'}}
 let choice={operation:'move_previous_before',section_id:'s'}
 const edit={provider_attempt_id:'write',model:'writer',request:JSON.stringify({
  text:{format:{name:'edit_document'}},input:[{content:JSON.stringify({document:doc,selected_source:'Source only'})}]
 })}
 const editReceipt={title:'Prep',turn_id:'t',work_revision_id:'r'}
 async function inspectEdit(){
  await page.locator('#load').click()
  const response={output:[{type:'message',content:[{type:'output_text',text:JSON.stringify(choice)}]}]}
  edit.response='data: '+JSON.stringify({type:'response.completed',response})+'\n\ndata: [DONE]'
  await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_export_v1',calls:[edit],
   trace:{schema:'dmb_turn_context_trace_v1',turn_id:'t',observations:[]},gaps:[],
   benchmark_saved_document:editReceipt,benchmark_diff:'+ added'}))
  await page.locator('#parse').click()
  await page.locator('#next').click()
  return display.innerText()
 }
 assert.match(await inspectEdit(),/Move previous insertion before heading\s+Encounters › Bridge/)
 assert.doesNotMatch(await display.innerText(),/Saved document/)
 await page.locator('#next').click()
 assert.match(await display.innerText(),/Saved document · Prep[\s\S]*\+ added/)
 editReceipt.turn_id='another'
 choice.section_id='missing'
 assert.match(await inspectEdit(),/Section unavailable/)
 await page.locator('#next').click()
 assert.doesNotMatch(await display.innerText(),/Saved document|added/)
 Object.assign(choice,{operation:'replace',first_id:1,last_id:1})
 assert.match(await inspectEdit(),/Anchor 1 “River”/)
 const frame=JSON.parse(edit.request)
 const adventure={previous_card:null,title:'Adventure prep',cards:{parent:{title:'Encounters',parent:null},
  a:{title:'Bridge',parent:'parent'},b:{title:'Gate',parent:'parent'}}}
 const input=data=>{frame.input[0].content=JSON.stringify(data);edit.request=JSON.stringify(frame)}
 input({document:{...doc,move_paragraphs:{paragraph1:{text:'The ferry waits.',heading_path:['Ford']}}}})
 choice={operation:'move_previous_before',title:'Prep',target:'previous',move_paragraph_id:'paragraph1',replacement:''}
 assert.match(await inspectEdit(),/Move previous insertion before paragraph\s+Ford\s+The ferry waits/)
 choice.section_id='s'
 assert.match(await inspectEdit(),/Paragraph unavailable/)
 input({adventure,document:doc})
 const common={first_id:null,last_id:null,section_id:null,requires_recap:false,campaign:null,session:null,session_literal:null,background_campaigns:[]}
 choice={...common,title:adventure.title,target:'named',operation:'insert_card',destination:'adventure',position:'parent',card_title:'Gate',replacement:'A bell rings.'}
 assert.match(await inspectEdit(),/Adventure · Adventure prep\s+Insert “Gate” at the end of\s+Encounters/)
 const insert=choice
 choice={...insert,operation:'rename_card',position:'b',card_title:'Arch',replacement:''}
 assert.match(await inspectEdit(),/Proposed title change\s+Encounters › Gate\s+New title · Arch/)
 choice=insert
 adventure.previous_card='b'
 input({adventure})
 assert.match(await inspectEdit(),/Card destination unavailable/)
 choice={...common,title:adventure.title,target:'previous',operation:'move_card_before',destination:'adventure',position:'a',card_title:'',replacement:''}
 assert.match(await inspectEdit(),/Move “Gate” before\s+Encounters › Bridge/)
 for(const conflict of [{title:'Other'},{target:'named'},{section_id:'s'},{paragraph_id:'p'}]){
  const prior=choice
  choice={...prior,...conflict}
  assert.match(await inspectEdit(),/Card destination unavailable/)
  choice=prior
 }
 choice.position='b'
 assert.match(await inspectEdit(),/Card destination unavailable/)
 const move=choice
 choice={...move,operation:'replace_card_body',replacement:'New prose.'}
 await page.setViewportSize({width:390,height:844})
 assert.match(await inspectEdit(),/Proposed body replacement\s+Encounters › Gate/)
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 choice.position='a'
 assert.match(await inspectEdit(),/Card destination unavailable/)
 await page.setViewportSize({width:1280,height:720})
 choice=move
 doc.paragraphs={p:{text:'Same words',heading_path:['Prep','Beats']}}
 input({document:doc})
 choice={...common,title:doc.title,target:'named',operation:'after',paragraph_id:'p',replacement:'A bell rings.'}
 assert.match(await inspectEdit(),/Insert after\s+Prep › Beats\s+Same words/)
 for(const conflict of [{title:'Other'},{target:'unresolved'}]){
  const prior=choice
  choice={...prior,...conflict}
  assert.match(await inspectEdit(),/Paragraph unavailable/)
  choice=prior
 }
 choice.first_id=1
 assert.match(await inspectEdit(),/Paragraph unavailable/)
 choice.first_id=null
 doc.paragraphs.other={text:'Same words',heading_path:['prep',' BEATS ']}
 input({document:doc})
 assert.match(await inspectEdit(),/Paragraph unavailable/)
 choice.paragraph_id='constructor'
 assert.match(await inspectEdit(),/Paragraph unavailable/)
 choice={...common,title:doc.title,target:'named',operation:'create_section',section_name:'Scenes',replacement:'Opening scene'}
 assert.match(await inspectEdit(),/Create section\s+Scenes/)
 async function savedEffect(status,turn_id,undo,revision,legacy=false){
  await page.locator('#load').click()
  const saved_document={turn_id,document_id:'page',title:'River',work_revision_id:'r2',
   change:{before:'River · revision 1',after:'River · revision 2',undo}}
  await page.locator('#paste').fill(JSON.stringify({schema:'buddy_trace_export_v1',calls:[],
   trace:{schema:'dmb_turn_context_trace_v1',turn_id:'t',terminal_status:status,observations:[],
    exchange:{user_text:'Edit',assistant_text:'Done',saved_document:legacy?undefined:saved_document}},gaps:[],
   benchmark_saved_document:{...saved_document,work_revision_id:revision},benchmark_diff:'+ exact diff'}))
  await page.locator('#parse').click()
  await page.locator('#next').click()
  return display.innerText()
 }
 assert.match(await savedEffect('completed','t'),/Saved document · River\s+River · revision 1 → River · revision 2/)
 assert.match(await savedEffect('completed','t',{operation_id:'u',receipt:'r3'}),/Undone before this export/)
 await page.locator('#view').selectOption({label:'Tools & effects'})
 assert.match(await display.innerText(),/Saved document · River/)
 assert.doesNotMatch(await savedEffect('completed','other'),/Saved document/)
 assert.doesNotMatch(await savedEffect('interrupted','t'),/Saved document/)
 assert.doesNotMatch(await savedEffect('interrupted','t',null,'r2',true),/Saved document/)
 assert.match(await savedEffect('completed','t',null,'r2'),/exact diff/)
 assert.doesNotMatch(await savedEffect('completed','t',null,'other'),/exact diff/)
}finally{await browser.close()}
