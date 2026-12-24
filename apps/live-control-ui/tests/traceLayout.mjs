// Run from apps/live-control-ui with node tests/traceLayout.mjs.
import { chromium } from 'playwright'
import assert from 'node:assert/strict'

const browser = await chromium.launch()
try {
  const page = await browser.newPage()
  await page.setContent(`<section class="buddy-context-trace" style="overflow-wrap:anywhere">
    <div class="buddy-context-trace__summary">
      <ol><li><span>17.0s</span><div>Reply stopped</div></li></ol>
      <ul><li>Read Session 31 – A Day at the Spa · campaign: example</li></ul>
    </div></section>`)
  await page.addStyleTag({ path: 'src/planSurface/components/BuddyContextTrace.css' })
  for (const width of [390, 831, 1280]) {
    await page.setViewportSize({ width, height: 800 })
    const line = await page.locator('ul li').evaluate(item => {
      const range = document.createRange()
      range.selectNodeContents(item)
      return range.getBoundingClientRect().width
    })
    assert.ok(line > 200, `Read description only uses ${line}px at ${width}px`)
    assert.equal((await page.locator('ol span').boundingBox()).width, 48)
  }
} finally {
  await browser.close()
}
