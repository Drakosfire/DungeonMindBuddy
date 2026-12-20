// Build the application unchanged in a private directory for browser verification.
import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "vite";

const root = fileURLToPath(new URL("../", import.meta.url));
const outDir = await mkdtemp(join(tmpdir(), "buddy-conversation-"));
await build({
  root,
  logLevel: "error",
  build: { outDir, emptyOutDir: false },
});
console.log(outDir);
