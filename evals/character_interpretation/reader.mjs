// Run only inside admission.py. Use the existing pure functions, avoiding UI imports.
import {readFileSync} from "node:fs";
import {stripTypeScriptTypes} from "node:module";
import {runInNewContext} from "node:vm";

function source(name) {
  return readFileSync(new URL("../../apps/live-control-ui/src/players/" + name, import.meta.url), "utf8");
}
const actions = source("SheetActions.tsx");
const start = actions.indexOf("type Column=");
const end = actions.indexOf("// Read the exact saved revision");
if (start < 0 || end <= start) throw Error("Action reader boundary changed");
const code = stripTypeScriptTypes(source("importSheet.ts") + "\n" + actions.slice(start, end));
const {readWidgets, actionSections} = runInNewContext(
  code.replace(/^export /gm, "") + "\n;({readWidgets, actionSections})"
);
const pages = JSON.parse(readFileSync(0, "utf8"));
const sheet = await readWidgets({
  numPages: pages.length,
  getPage: async n => ({getAnnotations: async () => pages[n - 1]}),
});
process.stdout.write(JSON.stringify({sheet, ...actionSections(pages)}));
