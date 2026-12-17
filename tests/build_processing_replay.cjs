const { chromium } = require(process.cwd() + "/node_modules/playwright");
const assert = require("node:assert/strict");
const { DOC: id, WORLD: world, API, TEST_TOKEN, TMPDIR } = process.env;
const list = {
  schema_version: "dmb_world_container_registry_v1",
  records: [
    {
      schema_version: "dmb_world_container_record_v1",
      world_id: world,
      name: "North",
      source_root_relpath: "corpus/" + world + "-markdown",
      created_at: "2026-01-01T00:00:00Z",
    },
  ],
};
(async () => {
  const vite = await import(
    process.cwd() + "/node_modules/vite/dist/node/index.js"
  );
  const app = await vite.preview({
    build: { outDir: TMPDIR + "/packaged" },
    preview: { port: 5685, strictPort: true, host: "127.0.0.1" },
    logLevel: "error",
  });
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1300, height: 960 } });
  const url =
    "http://127.0.0.1:5685/build?world=" +
    world +
    "&documentId=" +
    id +
    "&campaign=" +
    world;
  const state = async () =>
    await (
      await fetch(API + "/measure", {
        headers: { "x-replay": process.env.REPLAY_KEY },
      })
    ).json();
  const wait = async (f) => {
    for (let n = 0; n < 80; n++) {
      const s = await state();
      if (f(s)) return s;
      await p.waitForTimeout(140);
    }
    throw Error("No server acknowledgement");
  };
  const requests = [];
  let lose = process.env.LOSE === "1",
    receipts = [],
    calls = [];
  const confirmed = new Map();
  const wire = async (page) => {
    page.setDefaultTimeout(8500);
    page.on("pageerror", (e) => console.log("pageerror", e.message));
    await page.route("**/*", async (r) => {
      const req = r.request(),
        u = new URL(req.url()),
        path = u.pathname;
      if (u.hostname !== "127.0.0.1") return r.abort();
      if (!path.startsWith("/api/")) return r.continue();
      if (path === "/api/auth/session")
        return r.fulfill({ json: { status: "local_operator" } });
      if (path.endsWith("world-containers")) return r.fulfill({ json: list });
      if (path.endsWith("local-session"))
        return r.fulfill({
          json: { status: "active", csrf_token: "synthetic" },
        });
      if (
        !/workspace-documents|tiptap|document-processing|receipt/.test(path) ||
        path.endsWith("native-world-source")
      )
        return r.fulfill({ status: 404, json: {} });
      const options = {
        method: req.method(),
        headers: {
          "x-replay": process.env.REPLAY_KEY,
          ...(req.headers()["x-build-receipt"]
            ? { "x-build-receipt": req.headers()["x-build-receipt"] }
            : {}),
          "Content-Type": "application/json",
          Authorization: "Bearer " + TEST_TOKEN,
        },
        body: req.postData() || undefined,
      };
      const at = Date.now();
      const res = await fetch(API + path + u.search, options),
        body = await res.text();
      calls.push([
        path
          .split("/")
          .pop()
          .replace(/^[a-f0-9-]{36}$/, "document"),
        at,
        Date.now(),
      ]);
      if (!res.ok) console.log("error", res.status);
      if (options.method !== "GET")
        requests.push([path, res.status, req.postDataJSON()]);
      if (path.endsWith("document-receipts") && res.ok) {
        const response = JSON.parse(body);
        receipts.push(response);
        const op = response.current?.operation_id;
        if (op && !confirmed.has(op)) confirmed.set(op, Date.now());
      }
      if (
        path.endsWith("document-processing") &&
        req.method() === "POST" &&
        res.ok &&
        lose
      ) {
        lose = false;
        console.log("lost response after reservation");
        return r.fulfill({
          status: 502,
          contentType: "text/html",
          body: "<html>synthetic lost response</html>",
        });
      }
      return r.fulfill({
        status: res.status,
        contentType: "application/json",
        body,
      });
    });
  };
  try {
    await wire(p);
    await p.goto(url);
    const editor = p.locator(".ProseMirror[contenteditable=true]").first();
    await editor.click();
    let body =
      "Pippa is inside the towér. Pippa saw the Bridge. Pippa saw the Market." +
      " The river crossed the town.".repeat(Number(process.env.WORDS || 240));
    await p.keyboard.insertText(body);
    let s = await wait((s) => s.rev === 2);
    for (let i = 1; i < Number(process.env.EDITS || 1); i++) {
      const word = " lantern" + i;
      body += word;
      await p.keyboard.insertText(word);
      s = await wait((s) => s.rev === 2 + i);
      assert.equal(s.body.trim(), body);
      assert.equal(s.work + s.calls + s.runs, 0);
    }
    assert.equal(s.work + s.calls + s.runs, 0);
    await p.reload();
    await editor.waitFor();
    assert.equal((await editor.innerText()).trim(), body);
    console.log("reopened");
    const api = async (path, method = "GET", data) => {
      const result = await fetch(API + path, {
        method,
        headers: {
          "x-replay": process.env.REPLAY_KEY,
          Authorization: "Bearer " + TEST_TOKEN,
          "Content-Type": "application/json",
        },
        body: JSON.stringify(data),
      });
      const txt = await result.text();
      assert(result.ok, txt.slice(0, 250));
      return JSON.parse(txt);
    };

    await p.getByRole("button", { name: "Recap", exact: true }).click();
    const campaign = p.getByRole("combobox", { name: "Campaign" });
    await campaign.selectOption("winter");
    await p.getByRole("button", { name: "Use session 31 from title" }).click();

    await p.getByLabel("Session number").blur();
    s = await wait((s) => s.session === 31 && s.campaign === "winter");
    assert.equal(s.work + s.calls + s.runs, 0);
    console.log("metadata acknowledged", s.rev);
    await api("/start", "POST");
    await p.waitForTimeout(Number(process.env.OFFSET || 1000));
    await editor.click();
    await p.keyboard.press("Control+End");
    await p.keyboard.insertText(" finalword");
    calls = [];
    await p.evaluate(() => {
      window.seen = [];
      document.addEventListener(
        "click",
        (e) => {
          if (e.target.closest("button")?.innerText.includes("Process recap"))
            window.intent = performance.now();
        },
        { capture: true },
      );
      function tick() {
        const el = document.querySelector("[data-testid=build-receipt-button]");
        const status = el?.getAttribute("aria-label");
        if (
          window.intent &&
          status &&
          el.offsetWidth &&
          status !== window.seen.at(-1)?.[0]
        )
          window.seen.push([
            status,
            Math.round(performance.now() - window.intent),
          ]);
        requestAnimationFrame(tick);
      }
      tick();
    });
    const button = p.getByTestId("build-receipt-button");
    await p.getByRole("button", { name: "Process recap", exact: true }).click();
    await p.waitForFunction(
      () => window.seen.some(([v]) => /Needs review|Processed/.test(v)),
      null,
      { timeout: 95000 },
    );
    const timeline = await p.evaluate(() => ({
      click: performance.timeOrigin + window.intent,
      seen: window.seen,
    }));
    console.log("timeline", timeline);
    const result = await api("/results");
    assert.deepEqual(result.journal.sort(), [
      "deferred",
      "published",
      "rejected",
    ]);
    assert.equal(result.calls, 7);
    assert.equal(result.runs, 1);
    assert.equal(result.work, 0);
    assert.equal(
      requests.filter((x) => x[0].endsWith("document-processing")).length,
      1,
    );
    assert.equal(lose, false);
    assert(result.body.includes("finalword"));
    const submission = requests.find(([path]) =>
      path.endsWith("document-processing"),
    )[2];
    assert.equal(submission.expected_revision, result.rev);
    assert.equal(submission.expected_content_sha256, result.sha);
    const receipt = receipts.at(-1).current;
    assert.equal(receipt.support, "supported");
    assert.deepEqual(receipt.counts, {
      created: 1,
      changed: 0,
      unchanged: 0,
      rejected: 1,
      held: 1,
      unknown: 0,
    });
    assert.equal(receipt.refresh_pending, false);
    assert.equal(receipt.attempt_state, "finished");
    assert(result.events.length > 0 || process.env.UNTIMED === "1");
    assert(
      result.events.every(
        (e) =>
          e.operation === receipt.operation_id && e.revision === result.rev,
      ),
    );
    const command = calls;
    calls = [];
    assert(confirmed.has(receipt.operation_id));
    receipts.length = 0;
    const fresh = p.waitForResponse(
      (r) => r.url().includes("/document-receipts?") && r.ok(),
    );
    const reload = Date.now();
    await p.reload();
    await p
      .getByRole("button", { name: /Needs review|Processed/ })
      .waitFor({ timeout: 15000 });
    await fresh;
    const reopened = Date.now() - reload;
    assert.equal(receipts.at(-1).current.operation_id, receipt.operation_id);
    assert.equal(receipts.at(-1).current.run_id, receipt.run_id);
    await button.click();
    await p
      .getByText("Confirmed in the current Graph.", { exact: true })
      .waitFor();
    const verified = Date.now() - reload;
    console.log("visible", reopened, "verified", verified);
    assert.equal(receipts.at(-1).current.support, "supported");
    await p.screenshot({ path: TMPDIR + "/" + process.env.SAMPLE + ".png" });
    const after = await api("/results");
    assert.equal(after.calls, 7);
    assert.equal(after.runs, 1);
    assert.equal(after.work, 0);
    assert.equal(
      requests.filter(([path]) => path.endsWith("document-processing")).length,
      1,
    );
    const stats = {
      confirmed: confirmed.get(receipt.operation_id) - timeline.click,
      offset: Number(process.env.OFFSET || 1000),
      ...timeline,
      command,
      reopened,
      verified,
      reload,
      calls,
      events: result.events,
      counts: receipt.counts,
      bytes: Buffer.byteLength(result.body),
      lost: process.env.LOSE === "1",
      edits: Number(process.env.EDITS || 1),
      repetitions: Number(process.env.WORDS || 240),
    };
    require("fs").writeFileSync(
      TMPDIR + "/" + process.env.SAMPLE + ".json",
      JSON.stringify(stats),
      { flag: "wx" },
    );
  } finally {
    await b.close();
    app.httpServer.close();
  }
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
