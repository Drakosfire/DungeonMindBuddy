// Run with node tests/traceDirectHistory.mjs. Uses only the local explorer.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {chromium} from '@playwright/test'
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined})
try {
  const page=await browser.newPage()
  await page.setContent(readFileSync(new URL('../src/planSurface/components/TraceExplorer.html',import.meta.url),'utf8'))
  const prior=[{role:'user',content:'Earlier'},{role:'assistant',content:'Answer'}]
  const calls=[prior,[]].map((rows,index)=>({provider_attempt_id:String(index),model:'Test',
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
} finally {
  await browser.close()
}
