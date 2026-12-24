// Does a running SYBA Browser protect? Usage: node tests/protection.mjs <debugging port> <folder for pictures>
// Checks Shield on a listed phishing address, SYBA's own sign-in page, Global Privacy Control and a normal page.
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const [port, out] = [Number(process.argv[2] || 9377), process.argv[3] || "protection"];
const SHIELD = "afdooipifnhilpppfepjfbfkmgfipmph";
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
mkdirSync(out, { recursive: true });

let version;
for (let tries = 0; !version; tries += 1) {
  try { version = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json(); } catch (error) { if (tries > 80) throw error; await sleep(500); }
}
const socket = new WebSocket(version.webSocketDebuggerUrl);
await new Promise((done, fail) => { socket.onopen = done; socket.onerror = fail; });
let last = 0;
const waiting = new Map();
socket.onmessage = ({ data }) => { const reply = JSON.parse(data); waiting.get(reply.id)?.(reply); waiting.delete(reply.id); };
const send = (method, params = {}, sessionId) => new Promise((done, fail) => {
  const id = ++last;
  const timer = setTimeout(() => fail(new Error(`${method} got no answer`)), 30_000);
  waiting.set(id, (reply) => { clearTimeout(timer); reply.error ? fail(new Error(`${method}: ${reply.error.message}`)) : done(reply.result); });
  socket.send(JSON.stringify({ id, method, params, sessionId }));
});

/** Opens a page and repeats `look` in it until `ready` accepts the answer, for at most `seconds`. */
async function open(url, name, look, ready, seconds = 45) {
  const { targetId } = await send("Target.createTarget", { url });
  let seen;
  for (const end = Date.now() + seconds * 1000; Date.now() < end; await sleep(1000)) {
    try {
      const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
      const { result } = await send("Runtime.evaluate", { expression: look, returnByValue: true, awaitPromise: true }, sessionId);
      seen = result.value;
      if (ready(seen)) {
        const picture = await send("Page.captureScreenshot", { format: "png" }, sessionId).catch(() => null);
        if (picture) writeFileSync(join(out, `${name}.png`), Buffer.from(picture.data, "base64"));
        return seen;
      }
      await send("Target.detachFromTarget", { sessionId });
    } catch (error) { seen = String(error); }
  }
  return seen;
}

const PAGE = "({ url: location.href, title: document.title, text: (document.body?.innerText || '').slice(0, 400), gpc: navigator.globalPrivacyControl === true })";
const checks = [];
const check = (name, ok, seen) => { checks.push(ok); console.log(`${ok ? "PASS" : "FAIL"}  ${name}${ok ? "" : `: ${JSON.stringify(seen)}`}`); };

const settings = await open(`chrome-extension://${SHIELD}/options/options.html`, "shield",
  `(async () => ({ version: chrome.runtime.getManifest().version, lists: await chrome.declarativeNetRequest.getEnabledRulesets(),
    learned: (await chrome.declarativeNetRequest.getDynamicRules()).length }))()`, (seen) => seen?.version);
check(`Shield ${settings?.version} is built in (lists: ${settings?.lists?.join(", ")}; ${settings?.learned} learned rules)`, Boolean(settings?.version), settings);

const stopped = (seen) => Boolean(seen?.url?.startsWith(`chrome-extension://${SHIELD}/blocked/`) && seen.text);
const started = Date.now();
let scam;
for (let tries = 0; tries < 6 && !stopped(scam); tries += 1) {
  scam = await open(`https://secure-paypal-login.cf/?try=${tries}`, "phishing", PAGE, stopped, 8);
  if (!stopped(scam)) console.log(`      try ${tries + 1}, ${Math.round((Date.now() - started) / 1000)} s after the first: ${scam?.url}`);
}
check("a phishing address is stopped by SYBA", stopped(scam), scam);

const normal = await open("https://example.com/", "normal", PAGE, (seen) => seen?.title === "Example Domain");
check("a normal page opens", normal?.title === "Example Domain", normal);
check("Global Privacy Control is on", normal?.gpc === true, normal);

const signIn = await open("https://sybainsurance.com/signin", "sign-in", PAGE, (seen) => seen?.url?.startsWith("https://sybainsurance.com/signin") && seen.text.length > 40);
await sleep(4000);
check("SYBA's own sign-in page opens", Boolean(signIn?.url?.startsWith("https://sybainsurance.com/signin")), signIn);

process.exit(checks.every(Boolean) ? 0 : 1);
