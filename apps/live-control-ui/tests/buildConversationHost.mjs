// Build only the isolated browser fixture. The normal Vite config has no host switch.
import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { build, normalizePath } from "vite";

const root = fileURLToPath(new URL("../", import.meta.url));
const app = normalizePath(join(root, "src/App.tsx"));
const entry = normalizePath(join(root, "tests/ConversationHostEntry.tsx"));
const outDir = await mkdtemp(join(tmpdir(), "buddy-conversation-"));
await build({
  root,
  logLevel: "error",
  build: { outDir, emptyOutDir: false },
  plugins: [{
    name: "conversation-browser-fixture",
    enforce: "pre",
    resolveId(source, importer) {
      if (importer === app && source === "./BuddyApp") return entry;
    },
    generateBundle(_, bundle) {
      const modules = Object.values(bundle).filter(file =>
        file.type === "chunk" && file.modules[entry]?.renderedLength > 0);
      if (modules.length !== 1) this.error("Expected one mounted conversation test entry.");
    },
  }],
});
console.log(outDir);
