#!/usr/bin/env python3
"""Turn on uBlock Origin's own phishing, tracking-link and cookie-banner lists. Usage: blocklists.py <ublock folder>

uBlock downloads and updates these itself. Everyone can turn them off in its settings.
"""
import hashlib
import json
import pathlib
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
    if mark.exists():
        mark.write_text(fingerprint(folder) + "\n")
    print(f"blocklists.py: {len(ON)} more lists on")


if __name__ == "__main__":
    main()
