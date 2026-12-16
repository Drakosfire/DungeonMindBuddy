const { chromium } = require(process.env.DMB_BENCHMARK_PLAYWRIGHT);
const { writeFileSync } = require("node:fs");
const { setTimeout: delay } = require("node:timers/promises");

async function pollBrowserRead(read, timeout, interval, description) {
  const deadline = performance.now() + timeout;
  while (performance.now() < deadline) {
    const value = await read();
    if (value) return value;
    await delay(interval);
  }
  throw new Error("Timed out waiting for " + description);
}

async function readLorePages(page, world) {
  const records = await page.evaluate(async world => {
    const query = new URLSearchParams({world_id: world, kind: "worldbuilding_source"});
    const response = await fetch("/api/live/workspace-documents?" + query, {cache: "no-store"});
    if (!response.ok) throw new Error("Could not read the World page inventory");
    return (await response.json()).records;
  }, world);
  return records.sort((a, b) => a.document_id.localeCompare(b.document_id));
}

async function captureLongChatPage(page, world, spec, before) {
  const path = "/api/live/agent/worlds/" + encodeURIComponent(world) + "/conversation/lore-pages/";
  const entries = [];
  const record = request => {
    const pathname = new URL(request.url()).pathname;
    if (request.method() === "POST" && pathname.startsWith(path)) entries.push(pathname);
  };
  page.on("request", record);
  const assertUnchanged = async () => {
    if (JSON.stringify(await readLorePages(page, world)) !== JSON.stringify(before))
      throw new Error("Page inventory changed before confirmation");
  };
  const click = async (action, label) => {
    const pending = page.waitForResponse(response => response.request().method() === "POST"
      && new URL(response.url()).pathname === path + action, {timeout: 20000});
    pending.catch(() => {});
    await page.getByRole("button", {name: label + spec.title, exact: true}).click({timeout: 20000});
    const response = await pending;
    if (!response.ok()) throw new Error("Lore " + action + " returned HTTP " + response.status());
    return {command: response.request().postDataJSON(), body: await response.json()};
  };
  await assertUnchanged();
  const review = await click("review", "Review save of ");
  await assertUnchanged();
  const confirm = await click("confirm", "Confirm save of ");
  if (JSON.stringify(review.command) !== JSON.stringify(confirm.command)
      || review.body.review_sha256 !== confirm.command.review_sha256
      || confirm.body.review_sha256 !== confirm.command.review_sha256)
    throw new Error("Confirmed lore page differs from the presented review");
  const document = confirm.body.document_id;
  const pages = await readLorePages(page, world);
  const created = pages.find(row => row.document_id === document);
  if (!created || created.title !== spec.title || created.world_id !== world
      || JSON.stringify(pages.filter(row => row.document_id !== document)) !== JSON.stringify(before))
    throw new Error("Confirmation did not create exactly one page with the expected title");
  const link = page.getByRole("link", {name: "Open saved page", exact: true});
  const url = new URL(await link.getAttribute("href"), page.url());
  if (url.pathname !== "/build" || url.searchParams.get("world") !== world
      || url.searchParams.get("documentId") !== document)
    throw new Error("Saved page link differs from the confirmation receipt");
  await link.click();
  await page.waitForURL(url.href);
  const editor = page.locator(".build-surface-shell .ProseMirror[contenteditable=true]:visible");
  const verifyEditor = async () => {
    await pollBrowserRead(async () => {
      if (await editor.count() !== 1) return false;
      const text = await editor.innerText();
      return spec.required_text.every(fragment => text.toLowerCase().includes(fragment.toLowerCase()));
    }, 15000, 150, "saved long-chat text in the editor");
  };
  await verifyEditor();
  await page.reload();
  await verifyEditor();
  if (JSON.stringify(await readLorePages(page, world)) !== JSON.stringify(pages)
      || JSON.stringify(entries) !== JSON.stringify([path + "review", path + "confirm"]))
    throw new Error("Reload changed the page inventory or repeated a confirmation");
  return {review, confirm, reloaded_document_id: document};
}

async function captureIngestNameReview(page, origin, pin) {
  const result = { review_posts: 0, extraction_posts: 0 };
  const reviewPath = "/api/live/recap-name-review";
  const extractionPath = "/api/live/recap-ingest";
  const matches = (request, path) => request.method() === "POST" && new URL(request.url()).pathname === path;
  page.on("request", request => {
    if (matches(request, reviewPath)) result.review_posts++;
    if (matches(request, extractionPath)) result.extraction_posts++;
  });
  const draft = page.getByRole("textbox", { name: "Write or paste a recap", exact: true });
  const processRecap = page.getByRole("button", { name: "Process recap", exact: true });
  const apply = page.getByRole("button", { name: "Apply decisions and extract", exact: true });
  async function review() {
    const response = page.waitForResponse(res => matches(res.request(), reviewPath), { timeout: 15000 });
    response.catch(() => {});
    await processRecap.click({ timeout: 15000 });
    const received = await response;
    if (!received.ok()) throw new Error("Name review returned HTTP " + received.status());
    await apply.waitFor({ timeout: 15000 });
    return (await received.json()).review_id;
  }
  try {
    await page.goto(origin + "/ingest?" + new URLSearchParams({
      world: process.env.DMB_BENCHMARK_WORLD, campaign: pin.campaign_id, session: "session-" + pin.session,
    }));
    await draft.fill(pin.original, { timeout: 15000 });
    const started = performance.now();
    result.initial_review_id = await review();
    if (pin.edited_original !== undefined) {
      await draft.fill(pin.edited_original);
      await apply.waitFor({ state: "hidden", timeout: 15000 });
      result.stale_controls_hidden = true;
      result.extractions_before_fresh_review = result.extraction_posts;
      result.fresh_review_id = await review();
    }
    const reviewPanel = page.getByRole("region", { name: "Review character names" });
    for (const select of await reviewPanel.getByRole("combobox").all()) {
      await select.selectOption("keep");
    }
    result.displayed_context = [];
    for (const correction of pin.corrections) {
      const choice = reviewPanel.getByRole("combobox", { name: correction.correction_label, exact: true });
      const source = reviewPanel.getByLabel(correction.context_label, { exact: true });
      result.displayed_context.push(await source.textContent({ timeout: 15000 }));
      await choice.selectOption({ value: "apply:" + correction.replacement }, { timeout: 15000 });
    }
    const extraction = page.waitForResponse(res => matches(res.request(), extractionPath), { timeout: 15000 });
    extraction.catch(() => {});
    await apply.click();
    const received = await extraction;
    result.extraction_status = received.status();
    result.extraction_detail = (await received.json()).detail;
    result.elapsed_ms = performance.now() - started;
  } catch (error) {
    result.error = String(error);
  }
  return result;
}

async function run() {
  const origin = process.env.DMB_BENCHMARK_BROWSER_ORIGIN;
  const browser = await chromium.launch({
    executablePath: process.env.DMB_BENCHMARK_CHROMIUM, headless: true, args: ["--no-sandbox"],
  });
  try {
    const context = await browser.newContext({ serviceWorkers: "block" });
    await context.route("**/*", route => {
      if (new URL(route.request().url()).origin !== origin) return route.abort();
      return route.continue({ headers: { ...route.request().headers(),
        authorization: "Bearer " + process.env.DMB_BENCHMARK_BROWSER_TOKEN } });
    });
    const page = await context.newPage();
    const apiFailures = [];
    const turnNetworkFailures = [];
    let turnPosts = 0;
    page.on("request", request => {
      if (request.method() === "POST" && new URL(request.url()).pathname === "/api/live/agent/turn") {
        turnPosts += 1;
      }
    });
    page.on("requestfailed", request => {
      if (new URL(request.url()).pathname === "/api/live/agent/turn") {
        turnNetworkFailures.push(request.failure()?.errorText ?? "unknown");
      }
    });
    page.on("response", response => {
      const pathname = new URL(response.url()).pathname;
      if (pathname.startsWith("/api/") && response.status() >= 400) {
        apiFailures.push({ pathname, status: response.status() });
      }
    });
    const documentId = process.env.DMB_BENCHMARK_DOCUMENT_ID;
    const build = process.env.DMB_BENCHMARK_SURFACE === "build";
    const imagePreview = process.env.DMB_BENCHMARK_IMAGE_PREVIEW === "1";
    if (process.env.DMB_BENCHMARK_INGEST_NAME_REVIEW) {
      const pin = JSON.parse(process.env.DMB_BENCHMARK_INGEST_NAME_REVIEW);
      const result = await captureIngestNameReview(page, origin, pin);
      writeFileSync(process.env.DMB_BENCHMARK_BROWSER_RESULT,
        JSON.stringify({ ingest_name_review: { ...result, turn_posts: turnPosts, api_failures: apiFailures } }, null, 2));
      return;
    }
    if (process.env.DMB_BENCHMARK_PLAY_CHOICE) {
      const pin = JSON.parse(process.env.DMB_BENCHMARK_PLAY_CHOICE);
      const world = process.env.DMB_BENCHMARK_WORLD;
      const runRoute = "/api/live/world-play-runs/v2/" + pin.run_id;
      const progressPath = runRoute + "/progress";
      const url = origin + "/play?" + new URLSearchParams({world, run: pin.run_id});
      let progressPuts = 0;
      page.on("request", request => {
        if (request.method() === "PUT" && new URL(request.url()).pathname === progressPath) progressPuts++;
      });
      const option = page.locator(`[data-choice-id="${pin.choice_id}"] button[role="radio"][value="${pin.option_id}"]`);
      const result = {};
      try {
        await page.goto(url);
        await option.waitFor({timeout: 15000});
        if (await option.getAttribute("aria-checked") !== "false") throw new Error("Option must be initially unselected");
        const response = page.waitForResponse(res => res.request().method() === "PUT"
          && new URL(res.url()).pathname === progressPath, {timeout: 15000});
        response.catch(() => {});
        const started = performance.now();
        await option.click();
        result.response_status = (await response).status();
        result.choice_to_response_ms = performance.now() - started;
        await page.reload();
        await option.waitFor({timeout: 15000});
        result.reopened_selected = await option.getAttribute("aria-checked") === "true";
      } catch (error) {
        result.error = String(error);
        result.page = await page.evaluate(() => ({
          route: location.pathname + location.search,
          headings: [...document.querySelectorAll("h1,h2,h3")].slice(0, 12).map(heading => heading.innerText),
          alerts: [...document.querySelectorAll('[role="alert"]')].slice(0, 8).map(alert => alert.innerText),
          choices: [...document.querySelectorAll("[data-choice-id]")].slice(0, 12).map(
            choice => ({id: choice.dataset.choiceId,
              options: [...choice.querySelectorAll('[role="radio"]')].map(option => ({
                tag: option.tagName, value: option.getAttribute("value"),
                selected: option.getAttribute("aria-checked"),
              })),
            })),
        })).catch(() => null);
        result.api_failures = apiFailures;
      } finally {
        result.progress_puts = progressPuts;
        result.turn_posts = turnPosts;
        writeFileSync(process.env.DMB_BENCHMARK_BROWSER_RESULT, JSON.stringify({play_choice: result}, null, 2));
      }
      return;
    }
    const mounted = imagePreview ? page.waitForResponse(response =>
      new URL(response.url()).pathname === "/api/live/workspace-documents/" + documentId + "/snapshot"
      && response.request().method() === "GET" && response.ok()
    ) : null;
    mounted?.catch(() => {});
    await page.goto(origin + (build ? "/build?world=" : "/plan?world=") +
      encodeURIComponent(process.env.DMB_BENCHMARK_WORLD) + "&documentId=" + encodeURIComponent(documentId));
    if (imagePreview) {
      const { generatePrivatePreview, regeneratePrivatePreview, selectLibraryImage, recoverImageSave } = require("./image_studio.cjs");
      const { createHash } = require("node:crypto");
      let generationPosts = 0;
      const writeRequests = [];
      let documentCommitPosts = 0;
      page.on("request", request => {
        const path = new URL(request.url()).pathname;
        const method = request.method();
        if (method === "POST" && path === "/api/live/tiptap/markdown-write/commit") documentCommitPosts++;
        if (method === "POST" && (path === "/api/live/media/images/generate" || path.endsWith("/regenerate"))) generationPosts++;
        if (/\/api\/live\/media\/images\/.*\/(save|place)$/.test(path)
            || (!["GET", "HEAD"].includes(method) && path.startsWith("/api/live/workspace-documents/"))) {
          writeRequests.push({ method, path });
        }
      });
      const result = { preview: null };
      try {
        const snapshot = await (await mounted).json();
        const pin = JSON.parse(process.env.DMB_BENCHMARK_IMAGE_PAGE_PIN);
        const record = snapshot.record;
        if (record?.world_id !== process.env.DMB_BENCHMARK_WORLD ||
            record.document_id !== documentId || record.revision !== pin.expected_revision ||
            snapshot.loaded_revision !== pin.expected_revision ||
            snapshot.committed_content_sha256 !== pin.expected_content_sha256) {
          throw new Error("Mounted Build image preview differs from the pinned page");
        }
        result.mounted_page = {
          record: { world_id: record.world_id, document_id: record.document_id, revision: record.revision },
          loaded_revision: snapshot.loaded_revision,
          committed_content_sha256: snapshot.committed_content_sha256,
        };
        const editor = page.locator(".build-surface-shell .ProseMirror[contenteditable=true]:visible");
        const readDocument = () => editor.evaluate(element => {
          const doc = element.pmViewDesc?.node;
          if (!doc?.type?.isBlock || typeof doc.toJSON !== "function") {
            throw new Error("Mounted Build editor has no readable document model");
          }
          return doc.toJSON();
        });
        const editorBefore = await readDocument();
        await page.getByRole("button", { name: "Open Image Studio", exact: true }).click();
        const parent = JSON.parse(process.env.DMB_BENCHMARK_IMAGE_PARENT || "null");
        const placement = JSON.parse(process.env.DMB_BENCHMARK_IMAGE_PLACEMENT || "null");
        if (placement) {
          const studio = await selectLibraryImage(page, origin, parent);
          const blocks = editorBefore.content;
          const text = node => node.text ?? (node.content ?? []).map(text).join("");
          const matches = blocks.flatMap((node, index) =>
            node.type === "paragraph" && text(node) === placement.anchor ? [index] : []
          );
          if (matches.length !== 1) throw new Error("Expected one exact image-placement paragraph");
          const anchor = editor.locator("p").filter({ hasText: placement.anchor });
          const snapshotPath = "/api/live/workspace-documents/" + documentId + "/snapshot";
          const committed = async () => {
            const response = await page.request.get(origin + snapshotPath + "?view=committed", {
              headers: { authorization: "Bearer " + process.env.DMB_BENCHMARK_BROWSER_TOKEN },
            });
            if (!response.ok()) throw new Error("Committed placement page could not be read");
            const body = await response.json();
            return { revision: body.loaded_revision, sha256: body.committed_content_sha256 };
          };
          const initial = await committed();
          if (initial.revision !== pin.expected_revision || initial.sha256 !== pin.expected_content_sha256)
            throw new Error("Placement page changed before the interaction");
          if (placement.lose_save_ack) {
            result.save_recovery = {};
            await recoverImageSave(page, origin, studio, parent.asset_id, result.save_recovery);
          }
          const started = performance.now();
          await studio.getByRole("button", { name: "Place on page", exact: true }).click();
          await editor.and(page.locator(".is-media-placement-target")).waitFor();
          await anchor.click();
          const index = matches[0] + 1;
          const after = await pollBrowserRead(async () => {
            const doc = await readDocument();
            return doc.content.length === blocks.length + 1 && doc;
          }, 5000, 100, "one mounted image block");
          const inserted = after.content[index];
          const retained = after.content.filter((_, i) => i !== index);
          if (inserted?.content?.length !== 1 || inserted.content[0].type !== "mediaImage"
              || inserted.content[0].attrs?.assetId !== parent.asset_id
              || JSON.stringify(retained) !== JSON.stringify(blocks))
            throw new Error("Mounted image placement differs from the pinned target and neighbors");
          result.placement = { index, asset_id: parent.asset_id, initial };
          result.placement.after_save = await pollBrowserRead(async () => {
            const saved = await committed();
            return saved.revision > initial.revision && saved;
          }, 10000, 100, "committed image placement");
          await page.reload();
          result.placement.reopened = await pollBrowserRead(async () => {
            const doc = await readDocument();
            return doc.content.length === after.content.length && doc;
          }, 10000, 100, "mounted placed image after reload");
          result.placement.mounted_reopened_exact = JSON.stringify(result.placement.reopened) === JSON.stringify(after);
          delete result.placement.reopened;
          result.placement.elapsed_ms = performance.now() - started;
        } else if (parent) {
          result.preview = await regeneratePrivatePreview(page, origin, parent, process.env.DMB_BENCHMARK_QUESTION);
        } else {
          const { asset, model, elapsedMs } = await generatePrivatePreview(
            page, origin, process.env.DMB_BENCHMARK_QUESTION
          );
          const encoded = /^data:image\/(?:png|jpeg|webp);base64,(.+)$/.exec(asset.data_url);
          if (!encoded) throw new Error("Generated preview has no supported image bytes");
          result.preview = {
            asset: { asset_id: asset.asset_id, state: asset.state },
            sha256: createHash("sha256").update(Buffer.from(encoded[1], "base64")).digest("hex"),
            model, elapsedMs,
          };
        }
        if (!placement) result.editor_unchanged = JSON.stringify(editorBefore) === JSON.stringify(await readDocument());
      } finally {
        writeFileSync(process.env.DMB_BENCHMARK_BROWSER_RESULT, JSON.stringify({
          ...result, generation_posts: generationPosts, document_commit_posts: documentCommitPosts,
          write_requests: writeRequests, turn_posts: turnPosts,
        }, null, 2));
      }
      return;
    }
    const composer = build ? page.getByLabel("Message DungeonBuddy") :
      page.getByPlaceholder("Ask Buddy, or tell it what to change…");
    async function openComposer() {
      if (!(await composer.isVisible())) {
        const conversation = page.locator(build ? ".conversation-dock__launcher" : ".plan-conversation-dock__launcher").getByRole("button");
        await conversation.click({ timeout: 15000 });
      }
      await composer.waitFor({ timeout: 20000 });
    }
    await openComposer();
    const reviewedWork = JSON.parse(process.env.DMB_BENCHMARK_REVIEWED_WORK_PLAN || "null");
    const draft = process.env.DMB_BENCHMARK_QUESTION;
    const unsentDraft = process.env.DMB_BENCHMARK_UNSENT_DRAFT === "1";
    if (unsentDraft && await composer.inputValue() !== "") throw new Error("Unsent draft fixture composer is not empty");
    if (!reviewedWork) await composer.fill(draft);
    if (unsentDraft) {
      if (await composer.inputValue() !== draft) throw new Error("Draft entry did not match fixture");
      await page.reload();
      await openComposer();
      await composer.locator("xpath=self::*[not(@disabled)]").waitFor({ timeout: 15000 });
      const restored = await composer.inputValue() === draft;
      writeFileSync(process.env.DMB_BENCHMARK_BROWSER_RESULT, JSON.stringify({
        draft_restore: { restored, attemptedTurnPosts: turnPosts }, apiFailures, turnNetworkFailures,
      }, null, 2));
      return;
    }
    const imageFixture = JSON.parse(process.env.DMB_BENCHMARK_CONVERSATION_IMAGE || "null");
    const imageMove = process.env.DMB_BENCHMARK_IMAGE_MOVE === "1";
    const commitPath = "/api/live/tiptap/markdown-write/commit";
    const imageCounts = {generation: 0, asset_save: 0, page_save: 0};
    const requestMatches = (request, path) =>
      request.method() === "POST" && new URL(request.url()).pathname === path;
    if (imageFixture) {
      page.on("request", request => {
        const path = new URL(request.url()).pathname;
        if (request.method() !== "POST") return;
        if (path === "/api/live/media/images/generate"
            || /^\/api\/live\/media\/images\/[^/]+\/regenerate$/.test(path)) imageCounts.generation++;
        if (/^\/api\/live\/media\/images\/[^/]+\/save$/.test(path)) imageCounts.asset_save++;
        if (path === commitPath) imageCounts.page_save++;
      });
    }

    let commits = 0, generationPosts = 0;
    if (imageMove) {
      page.on("request", request => {
        const pathname = new URL(request.url()).pathname;
        if (request.method() !== "POST") return;
        if (pathname === commitPath) commits += 1;
        if (/^\/api\/live\/media\/images(?:\/.*)?\/(?:generate|regenerate)$/.test(pathname))
          generationPosts += 1;
      });
    }
    const loreSpec = JSON.parse(process.env.DMB_BENCHMARK_LONG_CHAT_PAGE || "null");
    const discussionMode = process.env.DMB_BENCHMARK_DISCUSSION === "1";
    const clarificationMode = process.env.DMB_BENCHMARK_CLARIFICATION === "1";
    const imageFlowEditor = page.getByTestId("build-markdown-editor").locator(":scope > div > .ProseMirror[contenteditable=true]:visible");
    const imageFlowDocument = () => imageFlowEditor.evaluate(element => element.pmViewDesc.node.toJSON());
    const originalImagePage = imageFixture ? await imageFlowDocument() : null;
    const loreWorld = process.env.DMB_BENCHMARK_WORLD;
    const loreBefore = loreSpec ? await readLorePages(page, loreWorld) : null;
    if (!clarificationMode && !discussionMode && !imageFixture && !loreSpec && !reviewedWork && !imageMove && (build || process.env.DMB_BENCHMARK_LIVE_BROWSER === "1")) {
      const selected = process.env.DMB_BENCHMARK_SELECTION;
      const documentStart = process.env.DMB_BENCHMARK_DOCUMENT_START === "1";
      const editor = page.locator((build ? ".build-surface-shell" : ".world-plan-visual-editor") + " .ProseMirror[contenteditable=true]:visible");
      if (await editor.count() !== 1) throw new Error("Placement fixture needs one editable editor");
      await editor.focus();
      if (documentStart) {
        await editor.press("Control+Home");
      } else {
        if (!selected) throw new Error("Placement fixture requires nonempty selected text");
        await editor.evaluate((root, text) => {
          const matches = [];
          const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
          while (walker.nextNode()) {
            const node = walker.currentNode;
            let at = node.data.indexOf(text);
            while (at !== -1) { matches.push([node, at]); at = node.data.indexOf(text, at + 1); }
          }
          if (matches.length !== 1) throw new Error("Selected text must occur exactly once in one editor text node");
          const [node, at] = matches[0], range = document.createRange(), selection = window.getSelection();
          range.setStart(node, at); range.setEnd(node, at + text.length);
          selection.removeAllRanges(); selection.addRange(range);
          document.dispatchEvent(new Event("selectionchange"));
          if (selection.toString() !== text) throw new Error("Browser selection did not match fixture");
        }, selected);
      }
    }
    const live = process.env.DMB_BENCHMARK_LIVE_BROWSER === "1";
    let send = page.getByRole("button", { name: build || live ? /^(Send message|Propose edit)$/ : /^Send message$/ });
    let reviewedPlanPath;
    if (reviewedWork) {
      const path = reviewedPlanPath = "/api/live/agent/worlds/" + encodeURIComponent(process.env.DMB_BENCHMARK_WORLD)
        + "/conversations/" + reviewedWork.conversation_id + "/work-plans/" + reviewedWork.source_turn_id;
      const card = page.getByRole("region", { name: "Work plan", exact: true });
      await card.scrollIntoViewIfNeeded();
      const objective = card.getByRole("textbox", { name: "Expected outcome", exact: true });
      await objective.waitFor();
      const response = await page.request.get(origin + path, {
        headers: { authorization: "Bearer " + process.env.DMB_BENCHMARK_BROWSER_TOKEN },
      });
      if (!response.ok()) throw new Error("Pinned work plan could not be opened");
      const { plan } = await response.json();
      const index = plan.steps.findIndex(step => step.step_id === reviewedWork.step_id && step.kind === "discuss");
      if (plan.revision !== reviewedWork.revision || index < 0
          || plan.dispatches.some(dispatch => dispatch.step_id === reviewedWork.step_id))
        throw new Error("Mounted work plan differs from the pinned review");
      const reservedSteps = new Set(plan.dispatches.map(dispatch => dispatch.step_id));
      for (const [i, step] of plan.steps.entries()) {
        if (reservedSteps.has(step.step_id)) continue;
        const selected = i === index;
        if (step.selected !== selected)
          await card.getByRole("checkbox", { name: "Include step " + (i + 1), exact: true }).setChecked(selected);
      }
      await objective.fill(reviewedWork.objective);
      const [saved] = await Promise.all([
        page.waitForResponse(res => new URL(res.url()).pathname === path && res.request().method() === "PUT"),
        card.getByRole("button", { name: "Save", exact: true }).click(),
      ]);
      if (!saved.ok() || (await saved.json()).revision !== reviewedWork.revision + 1)
        throw new Error("Work plan outcome did not save once");
      const step = card.getByRole("textbox", { name: "Saved step " + (index + 1), exact: true })
        .locator("xpath=ancestor::*[contains(@class, 'surface-work-plan__step')][1]");
      const editor = page.locator(".build-surface-shell .ProseMirror[contenteditable=true]:visible");
      await editor.focus();
      await editor.press("Control+Home");
      await step.scrollIntoViewIfNeeded();
      send = step.getByRole("button", { name: "Continue step", exact: true });
    }
    await send.waitFor({ state: "visible" });
    const keyboardSend = live && !build;
    if (process.env.DMB_BENCHMARK_PANE_SETTLED === "1") {
      await page.waitForLoadState("networkidle", { timeout: 30000 });
    }
    const calibrate = () => page.evaluate(async () => {
      const bounds = [];
      for (let i = 0; i < 20; i += 1) {
        const start = performance.now();
        const value = Number(await (await fetch("/__benchmark/clock", { cache: "no-store" })).text());
        const end = performance.now();
        bounds.push([value - end, value - start]);
      }
      return bounds;
    });
    const before = await calibrate();
    await send.evaluate(button => {
      button.addEventListener("click", () => performance.mark("benchmark-browser-send"), { once: true, capture: true });
    });
    if (process.env.DMB_BENCHMARK_WORK_PLAN_DISCONNECT === "1") {
      const url = page.url();
      await send.click({ timeout: 12000 });
      await pollBrowserRead(() => page.evaluate(async () => {
        const response = await fetch("/__benchmark/work-plan-accepted", { cache: "no-store" });
        return response.ok && (await response.json()).accepted;
      }), 25000, 100, "durable Work Plan acceptance");
      await page.close();
      const reopened = await context.newPage();
      reopened.on("request", request => {
        if (request.method() === "POST" && new URL(request.url()).pathname === "/api/live/agent/turn")
          turnPosts += 1;
      });
      await reopened.goto(url);
      const reopenComposer = reopened.getByLabel("Message DungeonBuddy");
      if (!(await reopenComposer.isVisible())) {
        await reopened.locator(".conversation-dock__launcher").getByRole("button").click({ timeout: 15000 });
      }
      await reopened.getByRole("region", { name: "Work plan", exact: true }).waitFor({ timeout: 20000 });
      const response = await reopened.request.get(origin + reviewedPlanPath, {
        headers: { authorization: "Bearer " + process.env.DMB_BENCHMARK_BROWSER_TOKEN },
      });
      if (!response.ok()) throw new Error("Interrupted Work Plan did not reopen");
      writeFileSync(process.env.DMB_BENCHMARK_BROWSER_RESULT, JSON.stringify({
        work_plan_disconnect: { reopened: (await response.json()).plan, turn_posts: turnPosts },
      }, null, 2));
      return;
    }
    const response = page.waitForResponse(result =>
      new URL(result.url()).pathname === "/api/live/agent/turn" && result.request().method() === "POST",
    { timeout: 60000 });
    response.catch(() => {});
    let delivered;
    try {
      if (keyboardSend) {
        // Plan's passage picker can overlap Send without preventing keyboard activation.
        await pollBrowserRead(() => send.isEnabled(), 12000, 100, "enabled Plan Send button");
        await send.press("Enter", { timeout: 12000 });
      } else {
        await send.click({ timeout: 12000 });
      }
      delivered = await response;
    } catch (error) {
      const alerts = await page.getByRole("alert").allTextContents();
      writeFileSync(process.env.DMB_BENCHMARK_BROWSER_RESULT, JSON.stringify({
        conversation_image: imageFixture ? {
          stage: "direction", passed: false, error: String(error), counts: imageCounts,
        } : undefined,
        alerts, apiFailures, composerHasQuestion: await composer.inputValue() === process.env.DMB_BENCHMARK_QUESTION,
        planTarget: build ? undefined : await page.getByLabel("Actual Plan change target").allTextContents(),
      }, null, 2));
      throw error;
    }
    if (reviewedWork && delivered.status() === 409 &&
        delivered.headers()["x-benchmark-review-rejected"] === "1") {
      throw new Error("Reviewed Work Plan request rejected before dispatch; request retained");
    }
    if (delivered.headers()["x-benchmark-placement-rejected"] === "1") {
      throw new Error("Plan placement failed benchmark preflight; rejected request retained");
    }
    if (delivered.headers()["x-benchmark-build-fixture-rejected"] === "1") {
      throw new Error("Build request rejected before dispatch; request retained");
    }
    let buildCheckpoint;
    if (process.env.DMB_BENCHMARK_LIVE_BROWSER === "1") {
      // Keep the page alive while its ordinary client consumes the terminal event.
      try {
        buildCheckpoint = await pollBrowserRead(() => page.evaluate(async () => {
          const response = await fetch("/__benchmark/browser-response-retained", { cache: "no-store" });
          const checkpoint = await response.json();
          return checkpoint.retained === true ? checkpoint : false;
        }), 75000, 250, "retained response");
      } catch (error) {
        if (!imageFixture) throw error;
        writeFileSync(process.env.DMB_BENCHMARK_BROWSER_RESULT, JSON.stringify({
          conversation_image: {stage: "direction", passed: false, error: String(error), counts: imageCounts},
        }, null, 2));
        return;
      }
    }
    const after = await calibrate();
    let planReview;
    if (keyboardSend && buildCheckpoint?.plan_action_id) {
      const placement = JSON.stringify("plan-proposal:" + buildCheckpoint.plan_action_id);
      const review = page.locator(`[data-proposal-placement=${placement}]`)
        .getByRole("region", { name: "Suggestion review", exact: true });
      const text = review.getByRole("textbox", { name: "Suggestion text", exact: true });
      planReview = { action_id: buildCheckpoint.plan_action_id, visible: false };
      try {
        await text.waitFor({ state: "visible", timeout: 5000 });
        planReview.visible = true;
        planReview.text = await text.innerText();
        planReview.save_enabled = await review.getByRole("button", { name: "Save", exact: true }).isEnabled();
      } catch (error) {
        if (error.name !== "TimeoutError") throw error;
      }
    }
    const browserMarks = await page.evaluate(() => {
      const click = performance.getEntriesByName("benchmark-browser-send").at(-1)?.startTime;
      const resources = performance.getEntriesByType("resource");
      const request = resources.filter(entry => new URL(entry.name).pathname === "/api/live/agent/turn")
        .map(entry => entry.startTime).at(-1);
      const preflight = resources.filter(entry => entry.startTime >= click && entry.startTime < request)
        .map(entry => ({
          phase: new URL(entry.name).pathname.endsWith("/committed-revision") ? "committed_plan_revision" : "other_resource",
          start: entry.startTime, requestStart: entry.requestStart,
          responseStart: entry.responseStart, end: entry.responseEnd,
        }));
      return { click, request, preflight };
    });
    if (imageFixture) {
      const assert = require("node:assert/strict");
      const { generatePreparedConversationImage, verifyConversationImagePlacement } = require("./conversation_image.cjs");
      const result = { stage: "direction", passed: false };
      const world = process.env.DMB_BENCHMARK_WORLD;
      try {
        assert.deepEqual(imageCounts, {generation: 0, asset_save: 0, page_save: 0},
          "Preparing the direction unexpectedly generated or saved");
        const id = buildCheckpoint?.action_id;
        assert.ok(id, "Buddy did not deliver a prepared direction");
        const url = origin + "/api/live/media/images/preparations/" + encodeURIComponent(id)
          + "?" + new URLSearchParams({world_id: world});
        const response = await page.request.get(url, {headers: {
          authorization: "Bearer " + process.env.DMB_BENCHMARK_BROWSER_TOKEN,
        }});
        assert.ok(response.ok(), "Prepared direction could not be reopened");
        const preparation = await response.json();
        assert.equal(preparation.action_id, id, "Prepared direction differs from the turn");
        assert.deepEqual(await imageFlowDocument(), originalImagePage, "Direction changed the page");
        result.stage = "generation";
        result.generation = await generatePreparedConversationImage(page, origin, imageFixture, preparation);
        assert.deepEqual(imageCounts, {generation: 1, asset_save: 1, page_save: 0},
          "Expected exactly one generation and asset Save before placement");
        assert.deepEqual(await imageFlowDocument(), originalImagePage, "Generation or asset save changed the page");

        result.stage = "placement";
        if (!await composer.isVisible()) {
          await page.locator(".conversation-dock__launcher").getByRole("button").click({timeout: 15000});
        }
        const placementStarted = performance.now();
        await composer.fill(imageFixture.placement_request);
        const placementResponse = page.waitForResponse(r =>
          requestMatches(r.request(), "/api/live/agent/turn"), {timeout: 60000});
        placementResponse.catch(() => {});
        await page.getByRole("button", {name: /^(Send message|Propose edit)$/}).click();
        assert.ok((await placementResponse).ok(), "Buddy placement request was refused");
        let placementCheckpoint;
        await pollBrowserRead(async () => {
          placementCheckpoint = await page.evaluate(async () => {
            const response = await fetch("/__benchmark/image-placement-retained", {cache: "no-store"});
            return response.ok ? response.json() : null;
          });
          return placementCheckpoint?.retained;
        }, 75000, 250, "retained Buddy placement response");
        assert.ok(placementCheckpoint?.turn_id, "Placement did not complete on the pinned conversation");

        const review = page.getByRole("region", {name: "Generated image placement", exact: true});
        const apply = review.getByRole("button", {name: "Apply image placement", exact: true});
        await apply.waitFor({timeout: 12000});
        assert.deepEqual(await imageFlowDocument(), originalImagePage, "The placement review changed the page before Apply");
        const validationPath = `/api/live/agent/worlds/${encodeURIComponent(world)}/build-generated-images/${encodeURIComponent(placementCheckpoint.turn_id)}/validate-application`;
        const validation = page.waitForResponse(response => requestMatches(response.request(), validationPath), {timeout: 15000});
        validation.catch(() => {});
        await apply.click();
        const validated = await validation;
        assert.ok(validated.ok(), "Image placement validation returned HTTP " + validated.status());
        await review.getByRole("status").waitFor({timeout: 15000});
        const placed = await imageFlowDocument();
        result.placement_index = verifyConversationImagePlacement(originalImagePage, placed, imageFixture,
          result.generation.asset_id);
        result.placement_ms = performance.now() - placementStarted;
        assert.deepEqual(imageCounts, {generation: 1, asset_save: 1, page_save: 0},
          "Placement unexpectedly generated or saved");
        result.stage = "save_and_reload";
        const commit = page.waitForResponse(r => requestMatches(r.request(), commitPath), {timeout: 20000});
        commit.catch(() => {});
        await page.getByRole("button", {name: "Save", exact: true}).filter({visible: true}).click();
        assert.ok((await commit).ok(), "Page Save was refused");
        await page.reload();
        await imageFlowEditor.waitFor();
        await pollBrowserRead(async () => JSON.stringify(await imageFlowDocument()) === JSON.stringify(placed),
          15000, 150, "exact placed image and page blocks after reload");
        assert.deepEqual(imageCounts, {generation: 1, asset_save: 1, page_save: 1},
          "Expected one generation, one asset Save and one page Save through reload");
        result.passed = true;
      } catch (error) {
        result.error = String(error);
      }
      writeFileSync(process.env.DMB_BENCHMARK_BROWSER_RESULT, JSON.stringify({
        conversation_image: {...result, counts: imageCounts}, status: delivered.status(),
      }, null, 2));
      return;
    }
    const staleImageMove = process.env.DMB_BENCHMARK_STALE_IMAGE_MOVE === "1";
    let imageMoveResult;
    if (imageMove && live) {
      imageMoveResult = { action_id: buildCheckpoint?.action_id };
      if (imageMoveResult.action_id) {
        const selector = page.getByRole("region", { name: "Image move review", exact: true });
        const headers = { authorization: "Bearer " + process.env.DMB_BENCHMARK_BROWSER_TOKEN };
        const snapshot = async () => {
          const r = await page.request.get(origin + "/api/live/workspace-documents/"
            + encodeURIComponent(documentId) + "/snapshot?view=committed", { headers });
          if (!r.ok()) throw new Error("Committed image page unavailable");
          return r.json();
        };
        try {
          const original = await snapshot();
          const apply = selector.getByRole("button", { name: "Apply image move", exact: true });
          if (staleImageMove) {
            await apply.waitFor({ timeout: 15000 });
            const world = encodeURIComponent(process.env.DMB_BENCHMARK_WORLD);
            const action = encodeURIComponent(imageMoveResult.action_id);
            const reviewUrl = origin + "/api/live/agent/worlds/" + world + "/build-image-moves/" + action + "/review";
            const response = await page.request.get(reviewUrl, { headers });
            if (!response.ok()) throw new Error("Image move review unavailable before contrast");
            const { review } = await response.json();
            imageMoveResult.only_destination_occupied = await page.locator(".build-surface-shell .ProseMirror:visible")
              .evaluate((element, destination) => {
                const editor = element.editor;
                const before = editor.state.doc;
                const positions = [];
                before.descendants((node, pos) => {
                  if (node.type.name === "pageSlot" && node.attrs.id === destination && node.childCount === 0)
                    positions.push(pos + 1);
                });
                if (positions.length !== 1) throw new Error("Expected one empty right slot");
                const pos = positions[0];
                const paragraph = editor.schema.nodes.paragraph.create(
                  { pageBlockId: "benchmark-stale-destination" }, editor.schema.text("Destination changed after review."));
                editor.view.dispatch(editor.state.tr.insert(pos, paragraph));
                return editor.state.doc.nodeAt(pos)?.eq(paragraph) === true
                  && editor.state.doc.replace(pos, pos + paragraph.nodeSize, editor.state.doc.slice(pos, pos)).eq(before);
              }, review.placement.destination_slot_id);
            await apply.waitFor({ state: "hidden", timeout: 10000 });
            imageMoveResult.apply_withdrawn = true;
          } else {
            await apply.click();
            await selector.getByText("Use Save to keep the image move.", { exact: true }).waitFor();
            const afterApply = await snapshot();
            imageMoveResult.inert_before_apply = commits === 0
              && original.record.revision === afterApply.record.revision
              && original.committed_content_sha256 === afterApply.committed_content_sha256;
            const commit = page.waitForResponse(r => r.request().method() === "POST"
              && new URL(r.url()).pathname === commitPath, { timeout: 20000 });
            commit.catch(() => {});
            await page.getByRole("button", { name: "Save", exact: true }).filter({ visible: true }).click();
            if (!(await commit).ok()) throw new Error("Image move Save was refused");
            await selector.getByText("Image move saved.", { exact: true }).waitFor();
          }
          await page.reload();
          const reopened = await snapshot();
          imageMoveResult.reopened_revision = reopened.record.revision;
          imageMoveResult.reopened_presentation = reopened.page_presentation;
        } catch (error) {
          imageMoveResult.error = String(error);
        }
        imageMoveResult.commits = commits;
        imageMoveResult.generation_posts = generationPosts;
        imageMoveResult.turn_posts = turnPosts;
      }
    }
    let terminalBuildFailure;
    if (process.env.DMB_BENCHMARK_TERMINAL_BUILD_FAILURE === "1") {
      const checkpoint = buildCheckpoint;
      const world = process.env.DMB_BENCHMARK_WORLD;
      const failed = await pollBrowserRead(() => page.evaluate(async ({ world, checkpoint }) => {
        const path = "/api/live/agent/worlds/" + encodeURIComponent(world)
          + "/conversation?include_turn_correlation=true";
        const response = await fetch(path, { cache: "no-store" });
        if (!response.ok) return false;
        const history = await response.json();
        if (history.active_conversation_id !== checkpoint.conversation_id) return false;
        return history.turns.find(turn => turn.idempotency_key === checkpoint.idempotency_key
          && ["failed", "interrupted"].includes(turn.lifecycle_status)) || false;
      }, { world, checkpoint }), 10000, 250, "bound terminal Build turn");
      await page.reload();
      await openComposer();
      const turn = page.locator(`article[data-turn-id="${failed.turn_id}"]`);
      await turn.waitFor({timeout: 12000});
      const trace = turn.locator("summary").filter({hasText: /^Trace$/});
      if (await trace.count() === 1 && !await trace.evaluate(summary => summary.parentElement.open)) {
        await trace.click();
      }
      const retry = turn.getByRole("button", { name: "Retry question", exact: true });
      const retryVisible = await retry.first().isVisible();
      terminalBuildFailure = {
        turn_id: failed.turn_id,
        retry_visible: retryVisible,
        retry_enabled: retryVisible && await retry.first().isEnabled(),
        check_insertion_visible: await page.getByRole("button", { name: "Check insertion", exact: true }).first().isVisible(),
        turn_posts: turnPosts,
      };
    }
    let confirmation;
    if (process.env.DMB_BENCHMARK_CONFIRM_SAVE === "1") {
      confirmation = { attempted: false };
      try {
        const checkpoint = buildCheckpoint;
        confirmation.checkpoint = { retained: checkpoint.retained === true,
          has_action: Boolean(checkpoint.action_id), has_correlation: Boolean(checkpoint.idempotency_key) };
        let action = checkpoint.action_id;
        const world = process.env.DMB_BENCHMARK_WORLD;
        if (!action && checkpoint.idempotency_key) {
          const recovered = await pollBrowserRead(() => page.evaluate(async ({ world, checkpoint }) => {
            const path = "/api/live/agent/worlds/" + encodeURIComponent(world)
              + "/conversation?include_turn_correlation=true";
            const response = await fetch(path, { cache: "no-store" });
            if (!response.ok) return false;
            const history = await response.json();
            if (history.active_conversation_id !== checkpoint.conversation_id) return false;
            const turns = history.turns.filter(turn => turn.idempotency_key === checkpoint.idempotency_key);
            if (turns.length !== 1 || ["accepted", "running"].includes(turns[0].lifecycle_status)) return false;
            const turn = turns[0];
            const actionId = turn.knowledge_context?.completion?.action_id;
            if (turn.lifecycle_status === "completed" && !actionId) return false;
            return { action_id: actionId ?? null, lifecycle: turn.lifecycle_status };
          }, { world, checkpoint }), 40000, 500, "bound durable proposal");
          confirmation.recovered_lifecycle = recovered.lifecycle;
          action = recovered.action_id;
          if (action) await page.reload();
        }
        if (!action || !/^[a-f0-9-]{36}$/i.test(action)) throw new Error("Turn has no bound proposal to confirm");
        const reviewPath = "/api/live/agent/worlds/" + encodeURIComponent(world)
          + "/build-proposals/" + encodeURIComponent(action) + "/review";
        confirmation.action_id = action;
        const review = page.getByRole("region", { name: "Suggestion review", exact: true });
        await review.waitFor({ timeout: 15000 });
        const readOwners = () => page.evaluate(async ({ id, reviewPath }) => {
          async function read(path) {
            const response = await fetch(path, { cache: "no-store" });
            return { status: response.status, body: await response.json() };
          }
          return { page: await read("/api/live/workspace-documents/" + encodeURIComponent(id) + "/snapshot?view=committed"),
            review: await read(reviewPath) };
        }, { id: documentId, reviewPath });
        const beforeSave = await readOwners();
        confirmation.beforeSave = beforeSave;
        const exactReview = beforeSave.review.body.review ?? beforeSave.review.body;
        if (beforeSave.page.status !== 200 || beforeSave.review.status !== 200
          || exactReview.action_id !== action || exactReview.world_id !== world || exactReview.state !== "editing") {
          throw new Error("The exact editable proposal or committed page could not be read");
        }
        const text = await review.getByRole("textbox", { name: "Suggestion text" }).innerText();
        if (text.trim() !== exactReview.markdown.trim()) throw new Error("Visible suggestion differs from the bound proposal");
        const staleReplacement = process.env.DMB_BENCHMARK_STALE_PAGE_EDIT;
        if (staleReplacement) {
          const stale = confirmation.stale = { owner_commands: [] };
          const save = review.getByRole("button", { name: "Save", exact: true });
          await save.waitFor();
          stale.save_enabled_before = await save.isEnabled();
          if (!stale.save_enabled_before) throw new Error("The staged suggestion did not offer an actionable Save");
          page.on("request", request => {
            if (requestMatches(request, reviewPath)) {
              stale.owner_commands.push({ owner: "review", operation: request.postDataJSON()?.operation ?? null });
            } else if (requestMatches(request, commitPath)) {
              stale.owner_commands.push({ owner: "page", operation: "commit" });
            }
          });
          const readWorkingText = () => imageFlowEditor.evaluate(element => {
            const document = element.editor.state.doc;
            return document.textBetween(0, document.content.size, "\n\n");
          });
          stale.working_before = await readWorkingText();
          await imageFlowEditor.focus();
          await imageFlowEditor.evaluate((element, selection) => {
            const editor = element.editor;
            const matches = [];
            editor.state.doc.descendants((node, position) => {
              if (!node.isText) return;
              for (let index = node.text.indexOf(selection); index !== -1;
                   index = node.text.indexOf(selection, index + 1)) {
                matches.push(position + index);
              }
            });
            if (matches.length !== 1) throw new Error("Expected one exact selected passage in the working page");
            const from = matches[0];
            editor.commands.setTextSelection({from, to: from + selection.length});
          }, process.env.DMB_BENCHMARK_SELECTION);
          await page.keyboard.insertText(staleReplacement);
          const unavailable = page.getByRole("status", { name: "Suggestion placement unavailable" });
          try {
            await unavailable.waitFor({ timeout: 10000 });
          } catch (error) {
            stale.rejection_wait_error = String(error);
          }
          stale.rejection = await unavailable.isVisible() ? await unavailable.innerText() : null;
          stale.save_withdrawn = !await save.isVisible();
          stale.working_after = await readWorkingText();
          await page.reload();
          await openComposer();
          confirmation.afterReopen = await readOwners();
        } else if (process.env.DMB_BENCHMARK_LOSE_CONFIRM_ACK === "1") {
          const exactPath = url => url.origin === origin && url.pathname === reviewPath && !url.search;
          const confirmPosts = [];
          let confirmRequest;
          confirmation.confirm_posts = confirmPosts;
          confirmation.retry_exercised = false;
          page.on("request", request => {
            if (request.method() !== "POST" || !exactPath(new URL(request.url()))) return;
            const command = request.postDataJSON();
            if (command?.operation === "confirm") {
              confirmRequest = request;
              confirmPosts.push({apply_id: command.apply_id, expected_revision: command.expected_revision});
            }
          });
          let held;
          let intercepting = false;
          const intercept = async route => {
            const request = route.request();
            if (intercepting || request.method() !== "POST" || request.postDataJSON()?.operation !== "confirm") {
              return route.fallback();
            }
            // This fixture withholds only the response to the real owner command.
            // Receipt and Save still run through the application exactly once.
            intercepting = true;
            const response = await route.fetch({
              headers: { ...request.headers(), authorization: "Bearer " + process.env.DMB_BENCHMARK_BROWSER_TOKEN },
              maxRedirects: 0,
              maxRetries: 0,
            });
            const receipt = { status: response.status(), body: await response.json(), request: request.postDataJSON() };
            await route.abort("failed");
            held = receipt;
            confirmation.withheld = receipt;
          };
          await page.route(exactPath, intercept);
          let waitFailure;
          try {
            confirmation.attempted = true;
            await review.getByRole("button", { name: "Save", exact: true }).click();
            try {
              await pollBrowserRead(() => held || false, 20000, 200, "confirmation response to withhold");
            } catch (error) {
              waitFailure = error;
            }
            if (!held) {
              if (intercepting || confirmPosts.length !== 0) throw waitFailure;
              const committed = await readOwners();
              const pending = committed.review.body.review ?? committed.review.body;
              const savedPage = committed.page.body;
              if (committed.page.status !== 200 || committed.review.status !== 200
                  || pending.state !== "applying" || pending.world_id !== world || pending.action_id !== action
                  || pending.reservation_sha256 !== exactReview.reservation_sha256 || !pending.apply?.apply_id
                  || savedPage.record?.document_id !== documentId || savedPage.record?.world_id !== world
                  || savedPage.record.revision !== beforeSave.page.body.record.revision + 1
                  || !/^[a-f0-9]{64}$/.test(savedPage.committed_content_sha256 ?? "")) {
                throw waitFailure;
              }
              confirmation.pending_after_save = committed;
              await page.reload();
              await openComposer();
              const check = page.getByRole("region", { name: "Check suggestion insertion", exact: true })
                .getByRole("button", { name: "Check insertion", exact: true });
              await check.waitFor({ timeout: 10000 });
              await check.evaluate((button, binding) => {
                const originalFetch = window.fetch;
                let click = null;
                const requests = [];
                const observeClick = event => {
                  if (event.isTrusted) click = performance.now();
                };
                button.addEventListener("click", observeClick, { capture: true, once: true });
                window.fetch = function(input, init) {
                  if (typeof input === "string" && init?.method === "POST" && typeof init.body === "string") {
                    const url = new URL(input, location.href);
                    if (url.origin === location.origin && url.pathname === binding.path && !url.search) {
                      let command;
                      try { command = JSON.parse(init.body); } catch { /* Preserve the original fetch. */ }
                      if (command?.operation === "confirm" && command.apply_id === binding.applyId
                          && command.expected_revision === binding.revision) {
                        requests.push({ at_ms: performance.now(), after_click: click !== null });
                      }
                    }
                  }
                  return Reflect.apply(originalFetch, this, arguments);
                };
                window.finishBenchmarkCheckInsertion = () => {
                  window.fetch = originalFetch;
                  button.removeEventListener("click", observeClick, true);
                  delete window.finishBenchmarkCheckInsertion;
                  return { click_ms: click, requests };
                };
              }, {path: reviewPath, applyId: pending.apply.apply_id, revision: pending.revision});
              try {
                if (confirmPosts.length !== 0) throw new Error("Confirmation arrived before Check insertion");
                await check.click();
                await pollBrowserRead(() => held || false, 12000, 200, "confirmation response to withhold after Check insertion");
              } finally {
                confirmation.browser_check = await page.evaluate(() => window.finishBenchmarkCheckInsertion());
              }
              const observed = confirmation.browser_check;
              confirmation.retry_exercised = observed.click_ms !== null;
              if (held.request.apply_id !== pending.apply.apply_id
                  || held.request.expected_revision !== pending.revision) {
                throw new Error("Check insertion confirmed a different review");
              }
              const startedAt = confirmRequest?.timing().startTime;
              if (confirmPosts.length === 1) {
                confirmPosts[0].started_at_ms = Number.isFinite(startedAt) && startedAt > 0 ? startedAt : null;
              }
              if (!confirmation.retry_exercised || confirmPosts.length !== 1
                  || observed.requests.length !== 1 || !observed.requests[0].after_click
                  || observed.requests[0].at_ms < observed.click_ms) {
                throw new Error("Confirmation did not follow the explicit Check insertion");
              }
            }
          } finally {
            await page.unroute(exactPath, intercept);
          }
          confirmation.fault_injected = true;
          const saved = held.body.review ?? held.body;
          if (held.status !== 200 || saved.state !== "applied" || saved.action_id !== action
              || saved.world_id !== world || saved.apply?.apply_id !== held.request.apply_id) {
            throw new Error("The withheld response was not a committed confirmation");
          }
          confirmation.afterSave = await readOwners();
          await page.reload();
          await openComposer();
          confirmation.afterReopen = await readOwners();
          const before = confirmation.afterSave;
          const after = confirmation.afterReopen;
          const receiptMatches = observation => {
            const observed = observation.body.review ?? observation.body;
            return observation.status === 200 && observed.state === "applied"
              && observed.action_id === action && observed.world_id === world
              && observed.reservation_sha256 === exactReview.reservation_sha256
              && observed.revision === saved.revision
              && observed.apply?.apply_id === held.request.apply_id;
          };
          const pageMatches = observation => observation.status === 200
            && observation.body.record?.document_id === documentId
            && observation.body.record?.world_id === world
            && /^[a-f0-9]{64}$/.test(observation.body.committed_content_sha256 ?? "");
          const savedRevision = before.page.body.record?.revision;
          const committedBeforeCheck = confirmation.pending_after_save?.page.body;
          confirmation.verified = confirmPosts.length === 1
            && confirmPosts[0].apply_id === held.request.apply_id
            && confirmPosts[0].expected_revision === held.request.expected_revision
            && [beforeSave.page, before.page, after.page].every(pageMatches)
            && receiptMatches(before.review) && receiptMatches(after.review)
            && Number.isInteger(savedRevision)
            && savedRevision === beforeSave.page.body.record.revision + 1
            && savedRevision === after.page.body.record.revision
            && (!committedBeforeCheck || (savedRevision === committedBeforeCheck.record.revision
              && before.page.body.committed_content_sha256 === committedBeforeCheck.committed_content_sha256))
            && before.page.body.committed_content_sha256 === after.page.body.committed_content_sha256;
        } else {
          const confirmed = page.waitForResponse(result => {
            const request = result.request();
            return request.method() === "POST" && new URL(result.url()).pathname === reviewPath
              && request.postDataJSON()?.operation === "confirm";
          }, { timeout: 20000 });
          confirmed.catch(() => {});
          confirmation.attempted = true;
          await review.getByRole("button", { name: "Save", exact: true }).click();
          const receipt = await confirmed;
          confirmation.request = receipt.request().postDataJSON();
          confirmation.status = receipt.status();
          confirmation.body = await receipt.json();
          const saved = confirmation.body.review ?? confirmation.body;
          confirmation.verified = receipt.ok() && saved.state === "applied" && saved.action_id === action
            && saved.world_id === world && saved.apply?.apply_id === confirmation.request.apply_id;
        }
      } catch (error) {
        confirmation.error = String(error);
      }
    }
    const long_chat_page = loreSpec
      ? await captureLongChatPage(page, loreWorld, loreSpec, loreBefore) : undefined;
    const discussion = discussionMode ? await captureDiscussion(page) : undefined;
    let clarification;
    if (clarificationMode) {
      const card = page.getByRole("region", {name: "Clarifying questions", exact: true});
      await card.waitFor({timeout: 5000}).catch(error => {
        if (error.name !== "TimeoutError") throw error;
      });
      const fields = await card.getByRole("textbox", {name: /^Question \d+$/}).all();
      clarification = {
        questions: await Promise.all(fields.map(field => field.inputValue())),
        no_answer_message: await page.getByText("I couldn’t find an answer in the sources I checked.", {exact: true}).first().isVisible(),
      };
    }
    writeFileSync(process.env.DMB_BENCHMARK_BROWSER_RESULT, JSON.stringify({
      before, after, browserMarks, confirmation, clarification, discussion, long_chat_page, image_move: imageMoveResult, terminal_build_failure: terminalBuildFailure, status: delivered.status(), chromiumVersion: browser.version(),
      playwrightVersion: require(require("node:path").join(process.env.DMB_BENCHMARK_PLAYWRIGHT, "package.json")).version,
      request: delivered.request().postDataJSON(), turnNetworkFailures,
      plan_keyboard_send: keyboardSend ? { turn_posts: turnPosts } : undefined,
      plan_review: planReview,
    }, null, 2));
  } finally {
    await browser.close();
  }
}

async function captureDiscussion(page) {
  const sections = page.locator("article[data-turn-id] .world-plan-agent-conversation__message--assistant .world-plan-agent-answer:visible");
  try {
    await sections.first().waitFor({timeout: 5000});
  } catch (error) {
    if (error.name === "TimeoutError") return;
    throw error;
  }
  // Read one DOM snapshot. Never join answers from distinct messages or turns.
  return sections.evaluateAll(nodes => {
    const message = nodes[0]?.closest(".world-plan-agent-conversation__message--assistant");
    const turn = message?.closest("article[data-turn-id]");
    if (!turn || nodes.some(node => node.closest(".world-plan-agent-conversation__message--assistant") !== message
        || node.closest("article[data-turn-id]") !== turn)) return;
    return {turn_id: turn.dataset.turnId, text: nodes.map(node => node.innerText).join("\n")};
  });
}

module.exports = {captureDiscussion};
if (require.main === module) run().catch(error => {
  console.error(error.stack ?? error.message);
  process.exitCode = 1;
});
