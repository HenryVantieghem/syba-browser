// Does a running SYBA Browser protect? Usage: node tests/protection.mjs <debugging port> <folder for pictures>
// Checks a harmless address that is only on SYBA's own list, three addresses from the phishing list uBlock Origin downloads,
// a normal page, Global Privacy Control, SYBA's sign-in page, and that no page of the protection says Shield, extension or
// Chrome.
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const [port, out] = [Number(process.argv[2] || 9377), process.argv[3] || "protection"];
const SYBA = "chrome-extension://afdooipifnhilpppfepjfbfkmgfipmph";
const FIXTURE = "https://secure-paypal-login.cf/"; // written by SYBA for this test, nobody's site
const LIST = "https://malware-filter.gitlab.io/phishing-filter/phishing-filter.txt";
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

const started = Date.now();
const since = () => `${Math.round((Date.now() - started) / 1000)} s after the start`;
const byUs = (seen) => Boolean(seen?.url?.startsWith(`${SYBA}/blocked/`) && seen.text);
let fixture;
for (let tries = 0; tries < 6 && !byUs(fixture); tries += 1) fixture = await open(`${FIXTURE}?try=${tries}`, "fixture", PAGE, byUs, 8);
check(`the test address is stopped by SYBA's own page (${since()})`, byUs(fixture), fixture);

const listed = (await (await fetch(LIST)).text()).split("\n").filter((line) => /^[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(line));
const picked = [0.2, 0.5, 0.8].map((part) => listed[Math.floor(listed.length * part)]);
// Many addresses are on both lists, so either page is right.
const stopped = (seen) => byUs(seen) || /^chrome-extension:\/\/[a-z]{32}\/document-blocked\.html/.test(seen?.url || "") && seen.text.includes("SYBA Browser");
for (const [index, host] of picked.entries()) {
  let scam;
  for (let tries = 0; tries < 12 && !stopped(scam); tries += 1) {
    scam = await open(`https://${host}/`, `phishing-${index + 1}`, PAGE, stopped, 8);
  }
  check(`phishing address ${index + 1} of 3 is stopped (${listed.length} on the list, ${since()})`, stopped(scam), scam);
}

const normal = await open("https://example.com/", "normal", PAGE, (seen) => seen?.title === "Example Domain");
check("a normal page opens", normal?.title === "Example Domain", normal);

check("Global Privacy Control is on", normal?.gpc === true, normal);

const WORDS = `({ title: document.title, text: [document.title, document.body?.textContent || "", ...[...document.querySelectorAll("[title],[aria-label],[alt],[placeholder]")]
  .flatMap((each) => ["title", "aria-label", "alt", "placeholder"].map((name) => each.getAttribute(name) || ""))].join(" \\n ") })`;
for (const page of ["options/options.html", "sidepanel/sidepanel.html", "welcome/welcome.html", "blocked/blocked.html?c=confirmed&h=example.com&u=https%3A%2F%2Fexample.com%2F"]) {
  const seen = await open(`${SYBA}/${page}`, page.split("/")[0], WORDS, (each) => each?.text?.length > 80);
  const old = [...(seen?.text || "").replaceAll("Chrome Web Store", "").matchAll(/.{0,40}(\bshield\b|\bextension\w*|\bChrome\b).{0,40}/gi)].map((each) => each[0].trim());
  check(`${page.split("?")[0]} says SYBA, not Shield, extension or Chrome`, Boolean(seen?.text?.includes("SYBA")) && !old.length, old.length ? old : seen?.title);
}

const signIn = await open("https://sybainsurance.com/signin", "sign-in", PAGE, (seen) => seen?.url?.startsWith("https://sybainsurance.com/signin") && seen.text.length > 40);
await sleep(4000);
check("SYBA's own sign-in page opens", Boolean(signIn?.url?.startsWith("https://sybainsurance.com/signin")), signIn);

process.exit(checks.every(Boolean) ? 0 : 1);
