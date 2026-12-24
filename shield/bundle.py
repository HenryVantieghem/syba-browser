#!/usr/bin/env python3
"""Make the built-in copy of SYBA Shield. Usage: bundle.py <syba-chrome-extension> <destination>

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

ROOT = pathlib.Path(__file__).resolve().parent
BRAND = json.loads((ROOT.parent / "brand" / "brand.json").read_text())
SHIP = ("_locales", "background", "blocked", "content", "icons", "lib", "offscreen", "options", "rules",
        "sidepanel", "welcome", "managed-schema.json")
DATA_RULES = "rules/iok-rules.json"
BLOCKLIST = "rules/static-blocklist.json"
WHY = json.dumps(["This address is on SYBA's list of known phishing sites."])


def die(message):
    sys.exit(f"bundle.py: {message}")


def extension_id(key):
    digest = hashlib.sha256(base64.b64decode(key)).hexdigest()[:32]
    return "".join(chr(ord("a") + int(c, 16)) for c in digest)


GPC_RULES = "rules/global-privacy-control.json"
GPC_SCRIPT = "content/global-privacy-control.js"


def ask_not_to_sell(manifest, target):
    """Global Privacy Control, as Brave and DuckDuckGo send it: a header and the matching page property."""
    every = ["main_frame", "sub_frame", "stylesheet", "script", "image", "font", "object", "xmlhttprequest",
             "ping", "media", "websocket", "other"]
    header = {"header": "Sec-GPC", "operation": "set", "value": "1"}
    (target / GPC_RULES).write_text(json.dumps([{
        "id": 1, "priority": 1, "action": {"type": "modifyHeaders", "requestHeaders": [header]},
        "condition": {"resourceTypes": every},
    }]) + "\n")
    (target / GPC_SCRIPT).write_text(
        "Object.defineProperty(Navigator.prototype, 'globalPrivacyControl', "
        "{ get: () => true, configurable: true, enumerable: true });\n"
    )
    manifest["declarative_net_request"]["rule_resources"].append(
        {"id": "syba_global_privacy_control", "enabled": True, "path": GPC_RULES}
    )
    manifest["content_scripts"].append({
        "matches": ["http://*/*", "https://*/*"], "js": [GPC_SCRIPT], "world": "MAIN",
        "run_at": "document_start", "all_frames": True, "match_about_blank": True,
    })


def explain_blocks(rules):
    """A listed site opens Shield's own warning page instead of the engine's bare error page."""
    hosts, shown = [], []
    for rule in rules:
        found = re.fullmatch(r"\|\|([^/^*|]+)\^", rule["condition"].get("urlFilter", ""))
        if rule["action"] != {"type": "block"} or not found:
            die(f"blocklist rule {rule['id']} has a shape this doesn't know")
        host = found[1]
        hosts.append(host)
        query = urllib.parse.urlencode({"c": "confirmed", "h": host, "u": f"https://{host}/", "r": WHY})
        shown.append({
            "id": rule["id"], "priority": rule["priority"],
            "action": {"type": "redirect", "redirect": {"extensionPath": f"/blocked/blocked.html?{query}"}},
            "condition": {"urlFilter": rule["condition"]["urlFilter"], "resourceTypes": ["main_frame"]},
        })
    frames = {
        "id": max(rule["id"] for rule in rules) + 1, "priority": 1, "action": {"type": "block"},
        "condition": {"requestDomains": sorted(set(hosts)), "resourceTypes": ["sub_frame"]},
    }
    return [*shown, frames]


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
    """"Open it once anyway" has to beat the redirect above, or the page would loop back to the warning.
    The rule holds for that one tab, until the browser closes."""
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
    ask_not_to_sell(manifest, target)
    start_on(target)
    never_pause(target)
    open_once(target)
    rules = explain_blocks(json.loads((source / BLOCKLIST).read_text()))
    (target / BLOCKLIST).write_text(json.dumps(rules, separators=(",", ":")) + "\n")
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    files = sum(1 for path in target.rglob("*") if path.is_file())
    print(f"bundle.py: Shield {manifest['version']} ({BRAND['shield_id']}), {files} files")


if __name__ == "__main__":
    main()
