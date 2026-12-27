#!/usr/bin/env python3
"""Make the protection that is part of this browser from SYBA Shield. Usage: bundle.py <syba-chrome-extension> <destination>

Same detectors as the Chrome Web Store build. The store key keeps the extension's ID, so
sybainsurance.com's sign-in recognises it. What Chrome asks for one prompt at a time is granted up
front, because the person chose a browser that comes with Shield, and protection is free here for good.
"""
import base64
import hashlib
import json
import pathlib
import re
import shutil
import sys
import urllib.parse

import names

ROOT = pathlib.Path(__file__).resolve().parent
BRAND = json.loads((ROOT.parent / "brand" / "brand.json").read_text())
SHIP = ("_locales", "background", "blocked", "content", "icons", "lib", "offscreen", "options", "rules",
        "sidepanel", "welcome", "managed-schema.json")
DATA_RULES = "rules/iok-rules.json"
BLOCKLIST = "rules/static-blocklist.json"
SAFE_LIST = "rules/safe-allowlist.json"
LISTS = "rules/built-in.json"
FIRST_RULE = 2_000_000  # above every id Shield gives its own dynamic rules
WHY = json.dumps(["This address is on SYBA's list of known phishing sites."])


def die(message):
    sys.exit(f"bundle.py: {message}")


def extension_id(key):
    digest = hashlib.sha256(base64.b64decode(key)).hexdigest()[:32]
    return "".join(chr(ord("a") + int(c, 16)) for c in digest)


GPC_SCRIPT = "content/global-privacy-control.js"


def ask_not_to_sell(manifest, target):
    """Global Privacy Control, as Brave and DuckDuckGo send it: a header and the matching page property."""
    (target / GPC_SCRIPT).write_text(
        "Object.defineProperty(Navigator.prototype, 'globalPrivacyControl', "
        "{ get: () => true, configurable: true, enumerable: true });\n"
    )
    manifest["content_scripts"].append({
        "matches": ["http://*/*", "https://*/*"], "js": [GPC_SCRIPT], "world": "MAIN",
        "run_at": "document_start", "all_frames": True, "match_about_blank": True,
    })
    every = ["main_frame", "sub_frame", "stylesheet", "script", "image", "font", "object", "xmlhttprequest",
             "ping", "media", "websocket", "other"]
    header = {"header": "Sec-GPC", "operation": "set", "value": "1"}
    return {"priority": 1, "action": {"type": "modifyHeaders", "requestHeaders": [header]},
            "condition": {"resourceTypes": every}}


def hosts_of(rules, action):
    """The addresses of a list whose rules all say the same thing, and the few rules with an exception in them."""
    hosts, rest = [], []
    for rule in rules:
        condition = dict(rule["condition"])
        found = re.fullmatch(r"\|\|([^/^*|]+)\^", condition.pop("urlFilter", ""))
        if rule["action"] != {"type": action} or not found or condition.pop("resourceTypes") != ["main_frame", "sub_frame"]:
            die(f"list rule {rule['id']} has a shape this doesn't know")
        if condition:
            rest.append(condition | {"requestDomains": [found[1]]})
        else:
            hosts.append(found[1])
    return sorted(set(hosts)), rest


def built_in_lists(source, target, manifest, privacy):
    """Shield's lists as a few dynamic rules; built-in-lists.js says why. A listed site opens Shield's own warning page
    instead of the engine's bare error page."""
    manifest["declarative_net_request"]["rule_resources"] = []
    safe, exceptions = hosts_of(json.loads((source / SAFE_LIST).read_text()), "allowAllRequests")
    scams, odd = hosts_of(json.loads((source / BLOCKLIST).read_text()), "block")
    if odd:
        die("the blocklist has a rule with an exception")
    frames = ["main_frame", "sub_frame"]
    why = urllib.parse.quote(WHY, safe="")
    page = f"chrome-extension://{BRAND['shield_id']}/blocked/blocked.html"
    always = [privacy, *(
        {"priority": 2, "action": {"type": "allowAllRequests"}, "condition": condition | {"resourceTypes": frames}}
        for condition in [{"requestDomains": safe}, *exceptions]
    )]
    stop = [
        {"priority": 1, "action": {"type": "redirect", "redirect": {
            "regexSubstitution": f"{page}?c=confirmed&h=\\2&u=\\1%3A%2F%2F\\2%2F&r={why}"}},
         "condition": {"regexFilter": r"^(https?)://(?:[^/?#@]*@)?([^/?#:@]+).*", "requestDomains": scams,
                       "resourceTypes": ["main_frame"]}},
        {"priority": 1, "action": {"type": "block"},
         "condition": {"requestDomains": scams, "resourceTypes": ["sub_frame"]}},
    ]
    for number, rule in enumerate([*always, *stop]):
        rule["id"] = FIRST_RULE + number
    lists = {"always": always, "stop": stop}
    stamp = hashlib.sha256(json.dumps(lists, sort_keys=True).encode()).hexdigest()[:16]
    (target / LISTS).write_text(json.dumps({"stamp": stamp, **lists}, separators=(",", ":")) + "\n")
    (target / SAFE_LIST).unlink()  # the blocklist file stays: Shield's verdicts read it
    shutil.copy(ROOT / "built-in-lists.js", target / "background" / "built-in-lists.js")

    path = target / "background" / "background.js"
    code = path.read_text()
    switch = re.compile(r"async function setBlocklistEnabled\(wanted\) \{\n.*?\n\}\n", re.S)
    ours = """async function setBlocklistEnabled(wanted) {
  const enabled = wanted && !isPausedNow(await readGate());
  await settleBuiltInLists(enabled);
  await setSettings({ dnrEnabled: enabled }).catch(() => {});
}
settleBuiltInLists().catch((error) => console.error('[syba] the built-in lists are not in place', error));
"""
    code, changed = switch.subn(lambda _: ours, code)
    if changed != 1 or "import " not in code:
        die("Shield's list switch moved; check built_in_lists")
    path.write_text("import { settleBuiltInLists } from './built-in-lists.js';\n" + code)
    return len(scams)


def start_on(target):
    """Chrome makes Shield ask to be turned on. Here it came with the browser, so it starts on, quietly."""
    path = target / "background" / "background.js"
    code = path.read_text()
    first_run = re.compile(r"  if \(details\.reason === 'install'\) \{\n    // v1\.0 — sidepanel.*?\n  \}\n(?=  // FIX-5)", re.S)
    on = """  if (details.reason === 'install') {
    await setSettings({ permsRuntimeGranted: true, protectionEnabled: true, hasSeenWelcome: true, onboardingComplete: true });
  }
"""
    code, changed = first_run.subn(on, code)
    if changed != 1:
        die("Shield's first-run code moved; check start_on")
    path.write_text(code)


def never_pause(target):
    """The store build pauses after a free day without a plan. In this browser protection stays on for everyone."""
    path = target / "lib" / "trial.js"
    code = path.read_text()
    member = "  if (signedIn && state === 'active') return { ...base, mode: MODE.MEMBER, paused: false };\n"
    code, changed = re.subn(re.escape(member) + r".*?\n\}\n", lambda _: member + "  return { ...base, mode: 'built_in', paused: false };\n}\n", code, count=1, flags=re.S)
    if changed != 1:
        die("Shield's free-day decision moved; check never_pause")
    path.write_text(code)


def open_once(target):
    """Opening a stopped page anyway has to beat the redirect above, or the page would loop back to the warning.
    The rule holds for that site in that one tab, until the tab or the browser closes, and the button says so."""
    path = target / "background" / "background.js"
    code = path.read_text()
    armed = "            _proceedOnce.set(msg.url, Date.now());\n"
    if code.count(armed) != 1:
        die("Shield's open-once code moved; check open_once")
    path.write_text(code.replace(armed, armed + """            const tabId = sender?.tab?.id;
            if (proceedHost && tabId > 0) {
              await chrome.declarativeNetRequest.updateSessionRules({
                removeRuleIds: [tabId],
                addRules: [{
                  id: tabId, priority: 3, action: { type: 'allowAllRequests' },
                  condition: { urlFilter: `||${proceedHost}^`, resourceTypes: ['main_frame', 'sub_frame'], tabIds: [tabId] },
                }],
              }).catch(() => {});
            }
"""))
    page = target / "blocked" / "blocked.html"
    words, store_label = page.read_text(), "Open this page anyway, for up to 5 minutes"
    if words.count(store_label) != 1:
        die("Shield's open-anyway button moved; check open_once")
    page.write_text(words.replace(store_label, "Open this site anyway, in this tab until I close it"))


def private_windows(manifest, target):
    """A copy of its own in private windows: the warning page can open there, and private.js keeps visits off the disk."""
    manifest["incognito"] = "split"
    shutil.copy(ROOT / "private.js", target / "private.js")
    worker = target / manifest["background"]["service_worker"]
    worker.write_text("import '../private.js';\n" + worker.read_text())
    for page in target.glob("*/*.html"):
        words = page.read_text()
        if words.count("<head>") != 1:
            die(f"{page.name} has no single <head>; check private_windows")
        page.write_text(words.replace("<head>", '<head>\n<script src="/private.js"></script>'))


def main():
    if len(sys.argv) != 3:
        die("usage: bundle.py <syba-chrome-extension> <destination>")
    source, target = map(pathlib.Path, sys.argv[1:])
    key = (ROOT / "store-public-key.txt").read_text().strip()
    if extension_id(key) != BRAND["shield_id"]:
        die("store-public-key.txt isn't the key of the store extension")
    manifest = json.loads((source / "manifest.json").read_text())
    if "syba: ['syba.io', 'sybainsurance.com']" not in (source / "lib" / "kit-signals.js").read_text():
        die("this Shield calls sybainsurance.com's own sign-in page phishing; use commit aef6e4b or later")
    manifest["key"] = key
    manifest["permissions"] += [
        name for name in manifest.pop("optional_permissions") if name != "declarativeNetRequestFeedback"
    ]
    manifest["host_permissions"] += manifest.pop("optional_host_permissions")
    readable = manifest["web_accessible_resources"][0]["resources"]
    if DATA_RULES not in readable:
        readable.append(DATA_RULES)
    readable.append("blocked/*")
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    for name in SHIP:
        path = source / name
        if not path.exists():
            die(f"the extension has no {name}")
        if path.is_dir():
            shutil.copytree(path, target / name, ignore=shutil.ignore_patterns(".*", "*.map", "*.md"))
        else:
            shutil.copy(path, target / name)
    manifest.pop("storage")
    privacy = ask_not_to_sell(manifest, target)
    start_on(target)
    never_pause(target)
    open_once(target)
    scams = built_in_lists(source, target, manifest, privacy)
    private_windows(manifest, target)
    names.rename(target)
    missed = names.left(target)
    if missed:
        die("texts that still say Shield, extension or Chrome:\n  " + "\n  ".join(missed))
    manifest.update(name=BRAND["name"], short_name=BRAND["name"])
    manifest["action"]["default_title"] = f"{BRAND['name']}: open the side panel"
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    files = sum(1 for path in target.rglob("*") if path.is_file())
    print(f"bundle.py: Shield {manifest['version']} ({BRAND['shield_id']}), {files} files, stops {scams} addresses")


if __name__ == "__main__":
    main()
