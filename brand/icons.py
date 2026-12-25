#!/usr/bin/env python3
"""Put the committed SYBA icons (brand/icons) into an Ardia checkout. Called by apply.py."""
import pathlib
import re
import shutil
import sys

ICONS = pathlib.Path(__file__).resolve().parent / "icons"
root = pathlib.Path(sys.argv[1])
app, ui = root / "crates/ardia-app", root / "crates/ardia-ui/assets"


def put(source, target):
    if not target.exists():
        sys.exit(f"icons.py: {target.relative_to(root)} is gone upstream")
    shutil.copyfile(ICONS / source, target)


for name in ("AppIcon.icon", "AppIcon-Dev.icon"):
    target = app / "resources" / name
    if not (target / "icon.json").is_file():
        sys.exit(f"icons.py: {name} is gone upstream")
    shutil.rmtree(target)
    shutil.copytree(ICONS / name, target)
for source in sorted((ICONS / "appiconset").glob("*.png")):
    put(source.relative_to(ICONS), app / "resources/AppIcon.appiconset" / source.name)
for target in sorted((app / "resources/app-icons").glob("*.png")):
    put(f"app-icons/{target.name}", target)
put("app-icon.png", ui / "app-icon.png")
put("app-icon.png", ui / "onboarding/app-icon.png")
put("new-tab-mark.png", ui / "new-tab-mark.png")
put("syba-mark.svg", ui / "ardia-mark.svg")
put("SYBA.ico", root / "scripts/windows/engine/inputs/Ardia.ico")
shutil.copyfile(ICONS / "syba_shield_icon.b64", app / "src/syba_shield_icon.b64")

mark = root / "crates/ardia-theme/src/winter_icon.rs"
text = mark.read_text()
front = (ICONS / "front-path.txt").read_text().strip()
for name, path in (("FRONT_PATH", front), ("BACK_PATH", "M0 0Z"), ("SUN_PATH", "M0 0Z")):
    text, found = re.subn(rf'pub const {name}: &str = "[^"]*";', f'pub const {name}: &str = "{path}";', text)
    if found != 1:
        sys.exit(f"icons.py: winter_icon.rs has no {name}")
dark = """                front: [
                    hsl_hex(front_hue, s_dark_front, 0.34),
                    hsl_hex(front_hue, s_dark_front * 0.96, 0.24),
                    hsl_hex(hue, s_dark_plate * 0.90, 0.17),
                    hsl_hex(hue, s_dark_plate * 0.85, 0.14),
                ],"""
light = dark.replace("0.34)", "0.86)").replace("0.24)", "0.80)").replace("0.17)", "0.74)").replace("0.14)", "0.68)")
if text.count(dark) != 1:
    sys.exit("icons.py: the dark mark's colors moved in winter_icon.rs")
text = text.replace(dark, light)
# The white profile has no color of its own, so its New Tab wordmark is SYBA blue. Other profiles keep their tint.
call = "WinterMarkLayer::Front => (self.front_defs(), self.front_elements()),"
if text.count(call) != 1:
    sys.exit("icons.py: the New Tab mark moved in winter_icon.rs")
mark.write_text(text.replace(call, """WinterMarkLayer::Front if self.neutral => {
                let (front, deep) = if self.dark {
                    (["#81A8FD", "#81A8FD", "#9BBAFD", "#9BBAFD"], "#6B96F5")
                } else {
                    (["#0066FF", "#0066FF", "#1A75FF", "#3385FF"], "#0052CC")
                };
                let blue = Self {
                    front: front.map(str::to_owned),
                    front_deep: deep.to_owned(),
                    front_rim_mid: front[0].to_owned(),
                    ..self.clone()
                };
                (blue.front_defs(), blue.front_elements())
            }
            WinterMarkLayer::Front => (self.front_defs(), self.front_elements()),"""))
