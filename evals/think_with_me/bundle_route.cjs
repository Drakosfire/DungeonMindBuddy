// The isolated host's immutable assets. All product operations stay on loopback.
const fs = require("node:fs");
const path = require("node:path");
const {createHash} = require("node:crypto");

function snapshot(folder, inventory) {
  const files = new Map();
  for (const [name, expected] of Object.entries(inventory)) {
    if (!/^assets\/[a-zA-Z0-9_. -]+\.(js|mjs|css|woff2|webp|png)$/.test(name)) continue;
    const file = path.resolve(folder, name);
    if (fs.realpathSync(file) !== file) throw Error("Unexpected asset link");
    const body = fs.readFileSync(file);
    if (createHash("sha256").update(body).digest("hex") !== expected)
      throw Error("Changed static asset");
    const contentType = {js:"text/javascript",mjs:"text/javascript",css:"text/css",
      woff2:"font/woff2",webp:"image/webp",png:"image/png"}[path.extname(name).slice(1)];
    files.set("/"+encodeURI(name), {body,contentType});
  }
  if (!files.size) throw Error("No pinned assets");
  return request => request.method() === "GET" && files.get(new URL(request.url()).pathname);
}
module.exports={snapshot};
