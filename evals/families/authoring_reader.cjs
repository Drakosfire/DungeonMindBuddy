// Run from the pinned UI with its locked dependencies, never against a site.
const {createRequire} = require("node:module");
const fs = require("node:fs");
const path = require("node:path");
const ui = createRequire(path.join(process.cwd(),"package.json"));
const {chromium} = ui("@playwright/test");
const {build} = ui("esbuild");

const source = `
  import React from "react";
  import {createRoot} from "react-dom/client";
  import {flushSync} from "react-dom";
  import {ReadOnlyBodyContent} from "./src/markdownReader/ReadOnlyBodyContent";
  import {markdownToTiptapDoc} from "./src/tiptap/markdown/markdownToTiptap";
  import {tiptapJsonToSemanticMarkdown} from "./src/tiptap/markdown/calloutMarkdown";
  const root = createRoot(document.getElementById("reader"));
  window.show = markdown => {
    const {doc,diagnostics} = markdownToTiptapDoc(markdown);
    flushSync(()=>root.render(React.createElement(ReadOnlyBodyContent,{content:doc.content})));
    return {doc,diagnostics,canonical:tiptapJsonToSemanticMarkdown(doc)};
  };
`;

async function inspect(page, markdown, js) {
  await page.setContent('<main id="reader"></main>');
  await page.addScriptTag({content:js});
  const parsed = await page.evaluate(text=>window.show(text),markdown);
  const rows = [];
  for (const detail of await page.locator("#reader details[data-md-callout]").all()) {
    const summary = detail.locator(":scope > summary");
    const body = detail.locator(":scope > .md-callout-body");
    const observe = async()=>({
      open:await detail.evaluate(el=>el.open),
      visible:await body.isVisible(),
      text:await body.textContent(),
      paragraphs:await body.locator(":scope > p").allTextContents(),
      shown:await Promise.all((await body.locator(":scope > p").all()).map(async p=>
        await p.isVisible()?await p.innerText():null))
    });
    const row = {
      kind:await detail.getAttribute("data-md-callout"),
      label:await detail.getAttribute("data-md-callout-label"),
      summary:await summary.innerText(), initial:await observe()
    };
    await summary.click({timeout:3000});
    row.folded=await observe();
    await summary.click({timeout:3000});
    row.expanded=await observe();
    rows.push(row);
  }
  return {...parsed,rows};
}

async function main(){
  const inputs=JSON.parse(fs.readFileSync(0,"utf8"));
  const bundle=await build({stdin:{contents:source,resolveDir:process.cwd()},platform:"browser",
    bundle:true,write:false,outdir:"unused",loader:{".webp":"dataurl",".svg":"dataurl",".woff2":"dataurl",".png":"dataurl"},jsx:"automatic",define:{"process.env.NODE_ENV":'"production"',"import.meta.env":"{}","import.meta.hot":"undefined"}});
  const browser=await chromium.launch({executablePath:process.env.DMB_BENCHMARK_CHROMIUM,headless:true});
  try {
    const results=[];
    for (const markdown of inputs) {
      const page=await browser.newPage({serviceWorkers:"block",offline:true});
      await page.route("**/*",route=>route.abort());
      const errors=[];
      page.on("pageerror",e=>errors.push(e.message));
      const observation=await inspect(page,markdown,bundle.outputFiles.find(f=>f.path.endsWith(".js")).text);
      await page.close();
      results.push({markdown,errors,...observation});
    }
    process.stdout.write(JSON.stringify(results));
  } finally {await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
