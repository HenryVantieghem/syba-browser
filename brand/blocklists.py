#!/usr/bin/env python3
"""Turn on uBlock Origin's own phishing, tracking-link and cookie-banner lists, and fit its warning page to this browser.
Usage: blocklists.py <ublock folder>

uBlock downloads and updates the lists itself. Everyone can turn them off in its settings.
"""
import hashlib
import json
import pathlib
import re
import sys

ON = ("curben-phishing", "adguard-spyware-url", "block-lan", "fanboy-cookiemonster", "ublock-cookies-easylist")


def fingerprint(folder):
    """The same digest build-gpui-macos.sh writes: shasum of the sorted shasum lines."""
    names = sorted("./" + str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file())
    lines = "".join(
        f"{hashlib.sha256((folder / name).read_bytes()).hexdigest()}  {name}\n"
        for name in names if not name.startswith("./_metadata/")
    )
    return hashlib.sha256(lines.encode()).hexdigest()


def warning_page(folder):
    """The page that stops a phishing site names this browser, and its blue button leads away instead of into the site."""
    name = json.loads((pathlib.Path(__file__).with_name("brand.json")).read_text())["app_name"]
    for path in sorted((folder / "_locales").glob("*/messages.json")):
        messages = json.loads(path.read_text())
        line = messages.get("docblockedPrompt1")
        if line:
            line["message"] = re.sub(r"uBlock(₀| Origin)?", name, line["message"])
            path.write_text(json.dumps(messages, ensure_ascii=False, indent=2) + "\n")
    page = folder / "document-blocked.html"
    text = page.read_text()
    for old, new in (
        ('<button id="proceed" class="preferred"', '<button id="proceed"'),
        ('<button id="back"', '<button id="back" class="preferred"'),
        ('<button id="bye"', '<button id="bye" class="preferred"'),
    ):
        if text.count(old) != 1:
            sys.exit(f"blocklists.py: uBlock's warning page has no {old}>")
        text = text.replace(old, new)
    page.write_text(text)


def main():
    folder = pathlib.Path(sys.argv[1])
    mark = folder.with_name(folder.name + ".fingerprint")
    if mark.exists() and fingerprint(folder) != mark.read_text().strip():
        sys.exit("blocklists.py: the uBlock folder doesn't match its fingerprint before the change")
    path = folder / "assets" / "assets.json"
    assets = json.loads(path.read_text())
    for name in ON:
        if name not in assets:
            sys.exit(f"blocklists.py: uBlock no longer has {name}")
        assets[name].pop("off", None)
    path.write_text(json.dumps(assets, ensure_ascii=False, indent=2) + "\n")
    warning_page(folder)
    if mark.exists():
        mark.write_text(fingerprint(folder) + "\n")
    print(f"blocklists.py: {len(ON)} more lists on")


if __name__ == "__main__":
    main()
