// syba check: SYBA's own link check, on this Mac only. pack.py puts the protection's rules above this file and the command
// runs it with osascript, which every Mac has. Nothing is sent anywhere and the site is never opened.
// Exit code: 0 no warning signs, 10 be careful, 20 stop, 2 not a web address.
ObjC.import("Foundation");
ObjC.import("stdlib");

/** The parts of the web's URL that the rules read. */
class URL {
  constructor(text) {
    const parts = $.NSURLComponents.componentsWithString(text);
    const scheme = parts.isNil() ? undefined : parts.scheme.js;
    const host = parts.isNil() ? undefined : parts.encodedHost.js;
    if (!scheme || !host) throw new TypeError("not a web address");
    this.protocol = `${scheme.toLowerCase()}:`;
    this.hostname = host.toLowerCase().replace(/\.+$/, "");
    this.pathname = parts.percentEncodedPath.js || "/";
    this.search = parts.percentEncodedQuery.js ? `?${parts.percentEncodedQuery.js}` : "";
    this.hash = parts.percentEncodedFragment.js ? `#${parts.percentEncodedFragment.js}` : "";
    this.username = parts.percentEncodedUser.js || "";
    this.password = parts.percentEncodedPassword.js || "";
  }
}

const ANSWERS = {
  safe: { word: "No warning signs", code: 0 },
  suspicious: { word: "Be careful", code: 10 },
  phishing: { word: "Stop", code: 20 },
};

const environment = (name) => {
  const value = $.NSProcessInfo.processInfo.environment.objectForKey(name);
  return value.isNil() ? "" : value.js;
};
const APP = environment("SYBA_APP") || "/Applications/SYBA Browser.app";

/** The scam sites SYBA Browser carries. Empty when the browser isn't in Applications; the other checks still run. */
function knownScams() {
  const file = `${APP}/Contents/Resources/Extensions/syba-shield/rules/built-in.json`;
  const text = $.NSString.stringWithContentsOfFileEncodingError(file, $.NSUTF8StringEncoding, null);
  if (text.isNil()) return new Set();
  return new Set(JSON.parse(text.js).stop.flatMap((rule) => rule.condition.requestDomains));
}

function isListed(host, scams) {
  const labels = host.split(".");
  return labels.some((_, from) => scams.has(labels.slice(from).join(".")));
}

function checkLink(given, scams) {
  const link = /^[a-z][a-z0-9+.-]*:\/\//i.test(given) ? given : `https://${given}`;
  let host;
  try {
    const url = new URL(link);
    if (!/^https?:$/.test(url.protocol)) throw new TypeError("not a web address");
    host = url.hostname;
  } catch {
    return { link: given, answer: "Not a web address", code: 2, reasons: [] };
  }
  if (isListed(host, scams)) {
    return { link: given, site: host, answer: "Stop", code: 20, reasons: ["This site is on SYBA's list of known scam sites."] };
  }
  const { score, findings } = urlHeuristics(link);
  const { word, code } = ANSWERS[verdictFromScore(score)];
  return { link: given, site: host, answer: word, code, reasons: findings.map((finding) => finding.message) };
}

function run([command, ...args]) {
  const json = args.includes("--json");
  const links = args.filter((arg) => arg !== "--json");
  const say = (text) => $.NSFileHandle.fileHandleWithStandardOutput.writeData($(`${text}\n`).dataUsingEncoding($.NSUTF8StringEncoding));
  if (command === "safety") {
    const state = safety();
    say(json ? JSON.stringify(state, null, 2) : safetyLines(state).join("\n"));
    $.exit(state.installed ? 0 : 1);
  }
  if (!links.length) {
    say("Usage: syba check <link> [more links] [--json]");
    $.exit(2);
  }
  const scams = knownScams();
  const results = links.map((link) => checkLink(link, scams));
  if (json) say(JSON.stringify(results, null, 2));
  else for (const { link, answer, reasons } of results) say([`${answer}: ${link}`, ...reasons.map((reason) => `  - ${reason}`)].join("\n"));
  $.exit(Math.max(...results.map((result) => result.code)));
}
