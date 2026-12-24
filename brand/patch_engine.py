#!/usr/bin/env python3
"""Put SYBA's name in a copy of Ardia's prebuilt engine.
Usage: patch_engine.py <Chromium Framework.framework | Windows engine folder>

The engine is prebuilt, so text inside the binary keeps its length: SYBA is a letter shorter than
Ardia, and a second space fills the gap. The language files are rebuilt, so menus read normally.
Run it on the copy inside the app, before signing. Never run it on the shared engine cache.
"""
import json
import mmap
import pathlib
import plistlib
import re
import struct
import sys

BRAND = json.loads((pathlib.Path(__file__).resolve().parent / "brand.json").read_text())
SAFE_STORAGE = ("Ardia Safe Storage", "SYBA: Safe Storage")
WHOLE = {
    "Your saved passwords and cookies are locked with a key kept in your login keychain, and Ardia couldn't read it. Quit and open Ardia again later, or start over with a new key. If you start over, your saved passwords and cookies can't be recovered.":
    "Your saved passwords and cookies are locked with a key kept in your login keychain, and SYBA couldn't read it. Quit and open SYBA again later, or start over with a new key. If you start over, your saved passwords and cookies can't be recovered.",
    "Your saved passwords and cookies are locked with a key kept in your login keychain, and Ardia couldn't open it just now. Try again, or quit and open Ardia later.":
    "Your saved passwords and cookies are locked with a key kept in your login keychain, and SYBA couldn't open it just now. Try again, or quit and open SYBA later.",
    "Ardia keeps the key to your saved passwords and cookies in your login keychain, and this copy of Ardia isn't allowed to open it. Reinstall Ardia from ardia.dev, then open it again.":
    "SYBA keeps the key to your saved passwords and cookies in your login keychain, and this copy of SYBA isn't allowed to open it. Download SYBA Browser again, then open it.",
    "This copy of Ardia can't use your keychain.": "This copy of SYBA can't use your keychain.",
}


def die(message):
    sys.exit(f"patch_engine.py: {message}")


def patch_binary(path, pairs):
    with open(path, "r+b") as handle, mmap.mmap(handle.fileno(), 0) as data:
        for old, new in pairs:
            if len(old) != len(new):
                die(f"{new!r} must be {len(old)} letters")
            at = data.find(old.encode())
            if at < 0:
                die(f"the engine no longer says {old[:60]!r}")
            while at >= 0:
                data[at:at + len(old)] = new.encode()
                at = data.find(old.encode(), at + 1)
        swaps = 0
        for encode in (lambda s: s.encode(), lambda s: s.encode("utf-16-le")):
            for old, new in (("Ardia's ", "SYBA's  "), ("Ardia ", "SYBA  ")):
                old, new = encode(old), encode(new)
                at = data.find(old)
                while at >= 0:
                    data[at:at + len(old)] = new
                    swaps += 1
                    at = data.find(old, at + 1)
    return swaps


def patch_pak(path):
    raw = path.read_bytes()
    version, encoding = struct.unpack_from("<I", raw, 0)[0], raw[4]
    if version != 5 or encoding != 1:
        die(f"{path} is pak version {version}, encoding {encoding}")
    count, aliases = struct.unpack_from("<HH", raw, 8)
    entries = [struct.unpack_from("<HI", raw, 12 + 6 * i) for i in range(count + 1)]
    alias_at = 12 + 6 * (count + 1)
    alias_table = raw[alias_at:alias_at + 4 * aliases]
    word = re.compile(rb"(?<![A-Za-z0-9_])Ardia(?![A-Za-z0-9_])")
    body, table, changed = bytearray(), bytearray(), 0
    start = alias_at + len(alias_table)
    for (rid, offset), (_, end) in zip(entries, entries[1:]):
        text, hits = word.subn(BRAND["name"].encode(), raw[offset:end])
        changed += hits
        table += struct.pack("<HI", rid, start + len(body))
        body += text
    table += struct.pack("<HI", entries[-1][0], start + len(body))
    path.write_bytes(raw[:12] + bytes(table) + alias_table + bytes(body))
    return changed


def patch_ids(version_dir):
    changed = 0
    for path in version_dir.rglob("Info.plist"):
        info = plistlib.loads(path.read_bytes())
        bundle = info.get("CFBundleIdentifier", "")
        if bundle.startswith("com.ardia.browser"):
            info["CFBundleIdentifier"] = BRAND["bundle_id"] + bundle[len("com.ardia.browser"):]
            for key in ("CFBundleName", "CFBundleDisplayName"):
                if key in info and path.parent.parent.name.endswith("Alerts).app"):
                    info[key] = BRAND["app_name"]
            path.write_bytes(plistlib.dumps(info))
            changed += 1
    return changed


def patch_windows(engine):
    texts = patch_binary(engine / "chrome.dll", [])
    names = sum(patch_pak(path) for path in sorted((engine / "locales").glob("*.pak")))
    if names < 100:
        die(f"only {names} names in the language files changed")
    print(f"patch_engine.py: {texts} engine texts, {names} names in language files")


def main():
    if len(sys.argv) != 2:
        die("usage: patch_engine.py <Chromium Framework.framework | Windows engine folder>")
    framework = pathlib.Path(sys.argv[1])
    if (framework / "chrome.dll").is_file():
        return patch_windows(framework)
    if "ardia-engines" in str(framework.resolve()):
        die("this is the shared engine cache; patch the copy inside the app")
    version = (framework / "Versions" / "Current").resolve()
    texts = patch_binary(version / "Chromium Framework",
                         [SAFE_STORAGE, *((old, new.ljust(len(old))) for old, new in WHOLE.items())])
    names = sum(patch_pak(path) for path in sorted(version.rglob("locale.pak")))
    ids = patch_ids(version)
    if names < 100 or ids < 9:
        die(f"only {names} names in the language files and {ids} identifiers changed")
    print(f"patch_engine.py: {texts} engine texts, {names} names in language files, {ids} identifiers")


if __name__ == "__main__":
    main()
