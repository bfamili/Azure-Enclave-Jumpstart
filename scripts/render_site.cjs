const { spawn } = require("node:child_process");
const { promises: fs } = require("node:fs");
const http = require("node:http");
const os = require("node:os");
const path = require("node:path");
const { fileURLToPath } = require("node:url");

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
  let fixture;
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
    const waitForLoad = () => new Promise((resolve, reject) => {
      const receive = (event) => {
        if (JSON.parse(event.data).method !== "Page.loadEventFired") return;
        clearTimeout(timeout);
        socket.removeEventListener("message", receive);
        resolve();
      };
      const timeout = setTimeout(() => {
        socket.removeEventListener("message", receive);
        reject(new Error("Page did not finish loading"));
      }, 20000);
      socket.addEventListener("message", receive);
    });
    const navigate = async (url) => {
      const loaded = waitForLoad();
      await send("Page.navigate", { url });
      await loaded;
    };
    let url = args.url;
    if (args["stale-page"]) {
      if (!/^[a-z-]+\.html$/.test(args["stale-page"])) throw new Error("Invalid stale-page fixture");
      const source = fileURLToPath(args.url);
      const version = (await fs.readFile(source, "utf8")).match(/data-site-version="([a-f0-9]+)"/)?.[1];
      if (!version) throw new Error("Missing document build version");
      fixture = http.createServer(async (request, response) => {
        const target = new URL(request.url, "http://127.0.0.1");
        const name = target.pathname.slice(1);
        if (!/^[a-z0-9.-]+\.(html|css|js|svg|json|excalidraw)$/.test(name)) {
          response.writeHead(404).end();
          return;
        }
        try {
          const legacy = name === args["stale-page"] && target.searchParams.get("v") !== version;
          const body = legacy ? '<!doctype html><title>Retired cached layout</title><h1>Retired cached layout</h1>' :
            await fs.readFile(path.join(path.dirname(source), name));
          const types = { ".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml" };
          response.writeHead(200, {
            "Content-Type": `${types[path.extname(name)] || "application/json"}; charset=utf-8`,
            "Cache-Control": "public, max-age=600",
          }).end(body);
        } catch { response.writeHead(404).end(); }
      });
      await new Promise((resolve, reject) => {
        fixture.once("error", reject);
        fixture.listen(0, "127.0.0.1", resolve);
      });
      const origin = `http://127.0.0.1:${fixture.address().port}/`;
      await navigate(origin + args["stale-page"]);
      const primed = await send("Runtime.evaluate", {
        expression: 'document.title === "Retired cached layout"', returnByValue: true,
      });
      if (!primed.result.value) throw new Error("Legacy HTML cache fixture was not primed");
      url = origin + path.basename(source) + new URL(args.url).search;
    }
    await navigate(url);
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
        input(search, "landing zones");
        const comparisonDiscoverable = [...results.querySelectorAll("a")].some(link =>
          new URL(link.href).pathname.endsWith("/qualification.html") && new URL(link.href).hash === "#alz-comparison");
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
        const menu = document.getElementById("course-links");
        const courseToggle = document.getElementById("course-toggle");
        const active = document.querySelectorAll('nav[aria-label="All chapters"] a[aria-current="page"]');
        const documentLinksCurrent = [...document.querySelectorAll("a[href]")].every(link => {
          const target = new URL(link.href);
          return link.getAttribute("href").startsWith("#") || target.origin !== location.origin ||
            !target.pathname.endsWith(".html") || target.searchParams.get("v") === document.documentElement.dataset.siteVersion;
        }) && hits.every(link => new URL(link.href).searchParams.get("v") === document.documentElement.dataset.siteVersion);
        let navigationWorks = active.length === 1 && !menu.querySelector("details") &&
          new URL(active[0].href).pathname === location.pathname &&
          document.querySelectorAll(".nav-group").length === 5;
        const currentVisible = () => {
          const link = active[0].getBoundingClientRect();
          const bounds = menu.getBoundingClientRect();
          return link.height > 0 && link.top >= bounds.top && link.bottom <= bounds.bottom;
        };
        if (innerWidth <= 1000) {
          navigationWorks = navigationWorks && courseToggle.offsetHeight > 0 && !menu.offsetHeight;
          courseToggle.click();
          navigationWorks = navigationWorks && courseToggle.getAttribute("aria-expanded") === "true" &&
            currentVisible() && document.documentElement.scrollWidth <= innerWidth;
          courseToggle.click();
          navigationWorks = navigationWorks && courseToggle.getAttribute("aria-expanded") === "false" && !menu.offsetHeight;
        } else navigationWorks = navigationWorks && !courseToggle.offsetHeight && currentVisible();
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
          topicFilterWorks = all === document.querySelectorAll(".nav-group a").length &&
            initialMatches && grouped && empty && cleared && filtered;
        }
        let outlineWorks = true;
        const outline = document.querySelector(".hero-links") || (innerWidth > 1280
          ? document.querySelector(".outline .toc") : document.querySelector(".mobile-toc .toc"));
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
        const figures = [...document.querySelectorAll(".portal-shot, .workshop-figure")];
        const decoded = await Promise.all(figures.map(async figure => {
          const image = figure.querySelector("img");
          image.loading = "eager";
          try { await image.decode(); } catch { return false; }
          const credits = figure.matches(".workshop-figure")
            ? figure.querySelector('figcaption a[download][href$=".excalidraw"]')
            : figure.querySelector('figcaption a[href^="https://github.com/MicrosoftDocs/azure-docs/"]') &&
              figure.querySelector('figcaption a[href="https://creativecommons.org/licenses/by/4.0/"]');
          return image.naturalWidth > 0 && image.alt.trim() && credits &&
            image.closest("a").href === image.src && figure.getBoundingClientRect().right <= innerWidth;
        }));
        const portalImagesWork = decoded.every(Boolean) && (!location.pathname.endsWith("/portal-tour.html") ||
          (figures.length >= 5 && !!document.querySelector("#verify-portal .portal-illustration")));
        const scenarios = document.querySelector("#network-scenarios table");
        if (scenarios && innerWidth <= 760) {
          const cells = [...scenarios.querySelectorAll("td")];
          if (!cells.length || cells.some(cell => !cell.dataset.label ||
              getComputedStyle(cell).display !== "block" || cell.getBoundingClientRect().right > innerWidth)) {
            throw new Error("Network scenarios must show labelled cards on mobile");
          }
        }
        const tutorialMap = document.querySelector("#tutorial-map table");
        if (tutorialMap) {
          const rows = [...tutorialMap.tBodies[0].rows];
          const mobile = innerWidth <= 760;
          if (!rows.length || !rows.every(row =>
            row.querySelector('a[href^="portal-tour.html"][href*="#"]') &&
            row.querySelector('a[href^="learning-lab.html"][href*="#exercise-"]') &&
            (!mobile || [...row.cells].every(cell => cell.dataset.label &&
              cell.getBoundingClientRect().right <= innerWidth)))) {
            throw new Error("Tutorial map is missing a visible Portal or exercise link");
          }
        }
        window.scrollTo(0, 0);
        await frame();
        return {
          viewportWidth: innerWidth,
          documentWidth: Math.max(document.documentElement.scrollWidth, darkWidth),
          headingCount: document.querySelectorAll("h1").length,
          searchWorks: hasMatches && comparisonDiscoverable && noMatches && panel.hidden,
          keyboardWorks: arrowsWork && escapeWorks && shortcutWorks && shortcutReopens,
          themeWorks, navigationWorks, documentLinksCurrent, topicFilterWorks, outlineWorks, portalImagesWork,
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
    const target = await send("Runtime.evaluate", {
      expression: `(() => {
        const destination = location.pathname.endsWith("/architecture.html") ? "network-design.html" : "architecture.html";
        const route = document.querySelector(".hero-actions a");
        const link = route || [...document.querySelectorAll('nav[aria-label="All chapters"] a')].find(
          item => new URL(item.href).pathname.endsWith("/" + destination));
        if (!route && !link.offsetHeight) document.getElementById("course-toggle").click();
        link.scrollIntoView({ block: "center", behavior: "instant" });
        const box = link.getBoundingClientRect();
        return { url: link.href, version: document.documentElement.dataset.siteVersion,
          route: !!route, x: box.x + box.width / 2, y: box.y + box.height / 2 };
      })()`,
      returnByValue: true,
    });
    const loaded = waitForLoad();
    const { x, y } = target.result.value;
    await send("Input.dispatchMouseEvent", { type: "mousePressed", x, y, button: "left", clickCount: 1 });
    await send("Input.dispatchMouseEvent", { type: "mouseReleased", x, y, button: "left", clickCount: 1 });
    await loaded;
    const arrived = await send("Runtime.evaluate", {
      expression: `location.href === ${JSON.stringify(target.result.value.url)} &&
        document.documentElement.dataset.siteVersion === ${JSON.stringify(target.result.value.version)} &&
        !!document.getElementById("theme-toggle") && Array.isArray(window.SEARCH_INDEX)`,
      returnByValue: true,
    });
    evaluation.result.value.crossPageWorks = arrived.result.value === true;
    evaluation.result.value.learningPathWorks = true;
    if (target.result.value.route) {
      const architect = await send("Runtime.evaluate", {
        expression: `location.pathname.endsWith("/overview.html") &&
          ["managed-boundary", "network-scenarios", "not-a-certification", "example-private-api", "first-lab-expectations"]
            .every(id => !!document.getElementById(id)) &&
          !!document.querySelector('#managed-boundary a[href^="portal-tour.html"][href$="#first-workload"]')`,
        returnByValue: true,
      });
      evaluation.result.value.learningPathWorks = architect.result.value === true;
    }
    if (args["stale-page"]) evaluation.result.value.cachedLegacyPrimed = true;
    if (pageErrors.length) throw new Error(JSON.stringify(pageErrors));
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
    if (fixture) {
      fixture.closeAllConnections();
      await new Promise(resolve => fixture.close(resolve));
    }
    await fs.rm(profile, { recursive: true, force: true, maxRetries: 8, retryDelay: 200 });
  }
}

main().catch((error) => { console.error(error.message); process.exitCode = 1; });
