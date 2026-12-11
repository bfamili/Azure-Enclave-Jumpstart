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
      expression: 'document.getElementById("documentation-layout-validation")?.textContent || ""',
      returnByValue: true,
    });
    if (!evaluation.result.value) throw new Error("Missing browser validation marker");
    process.stdout.write(evaluation.result.value + "\n");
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
