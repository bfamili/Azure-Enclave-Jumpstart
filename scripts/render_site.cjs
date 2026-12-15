const { spawn } = require("node:child_process");
const { promises: fs } = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const pairs = process.argv.slice(2);
const args = {};
for (let index = 0; index < pairs.length; index += 2) {
  args[pairs[index].replace(/^--/, "")] = pairs[index + 1];
}
const delay = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));

async function main() {
  const width = Number(args.width);
  if (!args.browser || new URL(args.url).protocol !== "file:" || !Number.isInteger(width) || width < 320) {
    throw new Error("Provide --browser PATH --url file:URL --width PIXELS");
  }
  const profile = await fs.mkdtemp(path.join(os.tmpdir(), "enclave-jumpstart-browser-"));
  const flags = [
    "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
    "--disable-background-networking", "--disable-extensions", "--allow-file-access-from-files",
    "--remote-debugging-address=127.0.0.1", "--remote-debugging-port=0",
    `--user-data-dir=${profile}`, "about:blank",
  ];
  if (process.env.CI) flags.unshift("--no-sandbox");
  const browser = spawn(args.browser, flags, { stdio: "ignore", windowsHide: true });
  let exited = false;
  let spawnError;
  let socket;
  let closed = false;
  let sequence = 0;
  const pending = new Map();
  const pageErrors = [];
  browser.once("error", (error) => { spawnError = error; });
  browser.once("exit", () => { exited = true; });
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    if (closed) return reject(new Error("Browser connection closed"));
    const id = ++sequence;
    const timeout = setTimeout(() => { pending.delete(id); reject(new Error(`Timed out: ${method}`)); }, 20000);
    pending.set(id, { resolve, reject, timeout });
    socket.send(JSON.stringify({ id, method, params }));
  });
  try {
    let port;
    const deadline = Date.now() + 20000;
    while (!port && Date.now() < deadline) {
      if (spawnError) throw spawnError;
      if (exited) throw new Error("Isolated browser exited before readiness");
      try {
        port = (await fs.readFile(path.join(profile, "DevToolsActivePort"), "utf8")).split(/\r?\n/)[0];
      } catch {
        await delay(100);
      }
    }
    if (!port) throw new Error("Isolated browser did not become ready");
    const response = await fetch(`http://127.0.0.1:${port}/json/list`);
    const page = (await response.json()).find((item) => item.type === "page");
    if (!page) throw new Error("No browser page");
    socket = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
      const timeout = setTimeout(() => reject(new Error("Browser WebSocket timed out")), 10000);
      socket.addEventListener("open", () => { clearTimeout(timeout); resolve(); }, { once: true });
      socket.addEventListener("error", () => { clearTimeout(timeout); reject(new Error("Browser WebSocket failed")); }, { once: true });
    });
    socket.addEventListener("message", (event) => {
      const message = JSON.parse(event.data);
      if (message.method === "Runtime.exceptionThrown") pageErrors.push(message.params.exceptionDetails);
      if (!pending.has(message.id)) return;
      const request = pending.get(message.id);
      pending.delete(message.id);
      clearTimeout(request.timeout);
      if (message.error) request.reject(new Error(JSON.stringify(message.error)));
      else request.resolve(message.result);
    });
    socket.addEventListener("close", () => {
      closed = true;
      for (const request of pending.values()) { clearTimeout(request.timeout); request.reject(new Error("Browser closed")); }
      pending.clear();
    });
    await send("Page.enable");
    await send("Runtime.enable");
    await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
    await send("Emulation.setDeviceMetricsOverride", { width, height: 1180, deviceScaleFactor: 1, mobile: width < 760 });
    const navigation = await send("Page.navigate", { url: args.url });
    if (navigation.errorText) throw new Error(navigation.errorText);
    await send("Runtime.evaluate", {
      expression: `new Promise(resolve => {
        const ready = () => document.fonts.ready.then(() => requestAnimationFrame(() => requestAnimationFrame(resolve)));
        if (document.readyState === "complete") ready(); else window.addEventListener("load", ready, { once: true });
      })`,
      awaitPromise: true,
    });
    const evaluation = await send("Runtime.evaluate", {
      expression: `(async () => {
        const frame = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
        const input = (element, value) => {
          element.value = value;
          element.dispatchEvent(new Event("input", { bubbles: true }));
        };
        const search = document.getElementById("site-search");
        const results = document.getElementById("search-results");
        const panel = document.getElementById("search-panel");
        search.focus();
        input(search, "community");
        const hits = [...results.querySelectorAll("a")];
        const hasMatches = hits.length > 0 && hits.every(link => new URL(link.href).hash);
        search.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
        const arrowsWork = document.activeElement === hits[0];
        document.activeElement.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
        const escapeWorks = panel.hidden && document.activeElement === search;
        search.dispatchEvent(new KeyboardEvent("keydown", { key: "k", ctrlKey: true, bubbles: true }));
        const shortcutReopens = !panel.hidden && results.children.length > 0;
        input(search, "__no_matching_jumpstart_content__");
        const noMatches = results.children.length === 0 && !panel.hidden &&
          document.getElementById("search-status").textContent.startsWith("No matching");
        input(search, "");
        search.blur();
        document.body.dispatchEvent(new KeyboardEvent("keydown", { key: "k", ctrlKey: true, bubbles: true }));
        const shortcutWorks = document.activeElement === search;
        search.blur();
        const theme = document.documentElement.dataset.theme;
        const color = getComputedStyle(document.body).backgroundColor;
        const toggle = document.getElementById("theme-toggle");
        toggle.click();
        const themeChanges = document.documentElement.dataset.theme !== theme &&
          getComputedStyle(document.body).backgroundColor !== color;
        const darkWidth = document.documentElement.scrollWidth;
        toggle.click();
        const themeWorks = themeChanges && document.documentElement.dataset.theme === theme;
        const menu = document.querySelector(".chapter-menu");
        const active = document.querySelectorAll('nav[aria-label="All chapters"] a[aria-current="page"]');
        let navigationWorks = active.length === 1 && active[0].closest(".nav-group").open &&
          new URL(active[0].href).pathname === location.pathname &&
          document.querySelectorAll(".nav-group").length === 5;
        if (innerWidth <= 1000) {
          navigationWorks = navigationWorks && !menu.open;
          menu.querySelector(":scope > summary").click();
          navigationWorks = navigationWorks && menu.open && document.documentElement.scrollWidth <= innerWidth;
          menu.querySelector(":scope > summary").click();
        } else navigationWorks = navigationWorks && menu.open;
        let topicFilterWorks = true;
        const topicFilter = document.getElementById("topic-filter");
        if (topicFilter) {
          const visible = () => [...document.querySelectorAll(".topic-card")].filter(card => !card.hidden);
          const all = document.querySelectorAll(".topic-card").length;
          const requested = new URLSearchParams(location.search).get("group");
          const initialGroup = [...document.querySelectorAll("[data-topic-filter]")].some(
            button => button.dataset.topicFilter === requested) ? requested : "all";
          const initialMatches = visible().length === [...document.querySelectorAll(".topic-card")].filter(
            card => initialGroup === "all" || card.dataset.topicGroup === initialGroup).length &&
            visible().every(card => initialGroup === "all" || card.dataset.topicGroup === initialGroup);
          const button = document.querySelector('[data-topic-filter="design"]');
          button.click();
          const grouped = visible().length > 0 && visible().length < all &&
            visible().every(card => card.dataset.topicGroup === "design");
          input(topicFilter, "__no_topic__");
          const empty = visible().length === 0 && !document.getElementById("topic-empty").hidden;
          document.getElementById("clear-topics").click();
          const cleared = visible().length === all &&
            document.querySelector('[data-topic-filter="all"]').getAttribute("aria-pressed") === "true";
          input(topicFilter, "DNS");
          const filtered = visible().length > 0 && visible().length < all;
          input(topicFilter, "");
          topicFilterWorks = all === 23 && initialMatches && grouped && empty && cleared && filtered;
        }
        let outlineWorks = true;
        const outline = innerWidth > 1280 ? document.querySelector(".outline .toc") :
          document.querySelector(".mobile-toc .toc");
        if (outline) {
          const details = outline.closest("details");
          if (details) details.open = true;
          const link = outline.querySelector("a");
          link.click();
          await frame();
          const target = document.getElementById(link.hash.slice(1));
          const top = target.getBoundingClientRect().top;
          outlineWorks = location.hash === link.hash &&
            top >= document.querySelector(".topbar").getBoundingClientRect().bottom - 1 &&
            top < innerHeight;
          if (details) details.open = false;
        }
        window.scrollTo(0, 0);
        await frame();
        return {
          viewportWidth: innerWidth,
          documentWidth: Math.max(document.documentElement.scrollWidth, darkWidth),
          headingCount: document.querySelectorAll("h1").length,
          searchWorks: hasMatches && noMatches && panel.hidden,
          keyboardWorks: arrowsWork && escapeWorks && shortcutWorks && shortcutReopens,
          themeWorks, navigationWorks, topicFilterWorks, outlineWorks,
        };
      })()`,
      returnByValue: true,
      awaitPromise: true,
    });
    if (evaluation.exceptionDetails || !evaluation.result.value) {
      throw new Error(JSON.stringify(evaluation.exceptionDetails || evaluation));
    }
    const originalTheme = await send("Runtime.evaluate", {
      expression: 'document.documentElement.dataset.theme', returnByValue: true,
    });
    await send("Runtime.evaluate", { expression: 'document.documentElement.dataset.theme = "dark"' });
    await send("Emulation.setEmulatedMedia", { media: "print" });
    const print = await send("Runtime.evaluate", {
      expression: `(() => {
        const luminance = color => color.match(/[\\d.]+/g).slice(0, 3).map(Number).map(value => {
          value /= 255;
          return value <= .04045 ? value / 12.92 : ((value + .055) / 1.055) ** 2.4;
        }).reduce((sum, value, index) => sum + value * [.2126, .7152, .0722][index], 0);
        const style = getComputedStyle(document.body);
        const paper = luminance(style.backgroundColor);
        return getComputedStyle(document.documentElement).colorScheme === "light" &&
          paper >= .9 && (paper + .05) / (luminance(style.color) + .05) >= 7;
      })()`,
      returnByValue: true,
    });
    await send("Emulation.setEmulatedMedia", { media: "", features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
    await send("Runtime.evaluate", { expression: `document.documentElement.dataset.theme = ${JSON.stringify(originalTheme.result.value)}` });
    evaluation.result.value.printWorks = print.result.value === true;
    if (pageErrors.length) throw new Error(JSON.stringify(pageErrors));
    if (args.screenshot) {
      const capture = await send("Page.captureScreenshot", { format: "png" });
      await fs.writeFile(args.screenshot, Buffer.from(capture.data, "base64"));
    }
    process.stdout.write(JSON.stringify(evaluation.result.value) + "\n");
  } finally {
    if (socket && !closed) {
      try { await send("Browser.close"); } catch { /* Closing can win the response race. */ }
      socket.close();
    }
    for (let count = 0; !exited && count < 30; count++) await delay(100);
    if (!exited) {
      browser.kill();
      for (let count = 0; !exited && count < 20; count++) await delay(100);
    }
    for (const request of pending.values()) clearTimeout(request.timeout);
    await fs.rm(profile, { recursive: true, force: true, maxRetries: 8, retryDelay: 200 });
  }
}

main().catch((error) => { console.error(error.message); process.exitCode = 1; });
