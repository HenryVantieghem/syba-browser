#!/usr/bin/env python3
"""Turn a clean Ardia checkout into the SYBA iPhone browser. Usage: phone/apply.py <ardia checkout> <syba-ios checkout> <syba-chrome-extension checkout>

The app is Ardia's own iPhone app (Apache 2.0) with SYBA's name, icon and blue, and SYBA's scam check on every page. The
check's rules and the scam list are copied in from SYBA's private repositories and are never part of this one.
"""
import json
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "brand"))
from apply import BRAND, C_TOKEN, NAME, RUST_TOKEN, UPSTREAM, Tree, die, rename, rename_literals  # noqa: E402

APP = "apps/iphone"
UI = f"{APP}/ArdiaUI/Sources"
WEB = f"{UI}/ArdiaWeb"
SETTINGS = f"{UI}/ArdiaSettings"
CATALOG = f"{APP}/App/Assets.xcassets"
BUNDLE = "io.syba.browser.ios"
MAC_FOLDER = f"{BRAND['app_name']} Sync"
SITE = "sybainsurance.com"


def names(tree):
    """Every text a person reads, and the folder the Mac browser syncs through."""
    changed = 0
    for folder in ("App", "Extensions", "ArdiaUI/Sources", "ArdiaRuntime/Sources"):
        for path in sorted((tree.root / APP / folder).rglob("*.swift")):
            before = path.read_text()
            after = rename_literals(before.replace("Ardia Sync", MAC_FOLDER), C_TOKEN)
            if after != before:
                path.write_text(after)
                changed += 1
    if changed < 40:
        die(f"only {changed} phone files named the browser; the string pass is broken")
    for path in (tree.root / APP / "Config").glob("*.plist"):
        path.write_text(re.sub(r"(?<=<string>)[^<$]+(?=</string>)", lambda m: rename(m.group(0)), path.read_text()))
    for rel in ("crates/ardia-browsing-core/src/features.rs", "crates/ardia-content-rules/src/compile_guard.rs"):
        path = tree.path(rel)
        path.write_text(rename_literals(path.read_text().replace("Ardia Sync", MAC_FOLDER), RUST_TOKEN))


def identity(tree):
    generator, swift = f"{APP}/scripts/generate-project.mjs", f"{UI}/ArdiaDesign/Identity/AppIdentity.swift"
    old = 'bundleRoot: "com.shivamhwp.ardiarust", appGroup: "group.com.shivamhwp.ardiarust", urlScheme: "ardiarust"'
    new = f'bundleRoot: "{BUNDLE}", appGroup: "group.{BUNDLE}", urlScheme: "syba"'
    tree.replace(swift, old, new)
    tree.replace(generator, f'{old}, displayName: "Ardia Rust"', f'{new}, displayName: "{NAME}"')
    # The project's team is Ardia's. SYBA's is chosen when the app is signed.
    tree.replace(generator, 'const TEAM = "U5L5T3NGVV";', 'const TEAM = "";')


def icons(tree):
    ours, catalog = ROOT / "brand/icons", tree.root / CATALOG
    layered = tree.root / APP / "App/AppIcon.icon"
    shutil.rmtree(layered)
    shutil.copytree(ours / "AppIcon.icon", layered)
    document = json.loads((layered / "icon.json").read_text())
    document["supported-platforms"] = {"squares": "shared"}
    (layered / "icon.json").write_text(json.dumps(document, indent=2) + "\n")
    # Ardia no longer offers its tinted icons; they stay in its app for people who picked one there.
    generator = tree.path(f"{APP}/scripts/generate-project.mjs")
    text = generator.read_text()
    generator.write_text(re.sub(r" AppIcon-tinted-[a-z-]+", "", text))
    for old in (*catalog.glob("AppIcon-tinted-*"), *catalog.glob("AppIconPreview-tinted-*")):
        shutil.rmtree(old)
    for old in sorted(catalog.glob("AppIcon-*.appiconset")):
        shutil.copy(ours / "phone" / f"{old.stem.removeprefix('AppIcon-')}.png", old / "icon.png")
    smaller = [(old / f"{old.stem}.png", old.stem.removeprefix("AppIconPreview-"), 240) for old in catalog.glob("AppIconPreview-*.imageset")]
    smaller.append((catalog / "StartAppIcon.imageset/StartAppIcon.png", "default", 360))
    smaller.append((tree.root / UI / "ArdiaOnboarding/Resources/Onboarding.xcassets/AppIconPreview.imageset/AppIconPreview.png", "default", 360))
    for target, look, size in smaller:
        if not target.is_file():
            die(f"{target.name} is gone upstream")
        subprocess.run(["sips", "-z", str(size), str(size), ours / "phone" / f"{look}.png", "--out", target],
                       check=True, stdout=subprocess.DEVNULL)


def lines_only(path):
    """Ardia's path reader knows M, L, C and Z, so level and upright lines are written out as L."""
    x = y = 0.0
    out = []
    for command, body in re.findall(r"([A-Za-z])([^A-Za-z]*)", path):
        numbers = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", body)]
        if command == "H":
            command, numbers = "L", [numbers[-1], y]
        elif command == "V":
            command, numbers = "L", [x, numbers[-1]]
        elif command not in "MLCZ":
            die(f"SYBA's mark uses the path command {command}")
        if numbers:
            x, y = numbers[-2:]
        out.append(command + " ".join(f"{n:g}" for n in numbers))
    return "".join(out)


def mark(tree):
    """The drawn logo in widgets and share screens: one shape, SYBA's word."""
    rel = f"{UI}/ArdiaSystem/Components/LogoGeometry.swift"
    path = tree.path(rel)
    text = path.read_text()
    start, end = text.index("    return [\n"), text.index("  static let sun")
    after = text.index("\n  static ", text.index("  static let frontHill"))
    word = re.search(r' d="([^"]+)"', (ROOT / "brand/icons/syba-mark.svg").read_text()).group(1)
    path.write_text(
        text[:start]
        + "    return [Shape(path: word.applying(transform), top: Color(systemHex: 0x007BFF), bottom: Color(systemHex: 0x007BFF))]\n  }\n\n"
        + f'  static let word = path(svg: "{lines_only(word)}")\n'
        + text[after:]
    )
    if end < start:
        die(f"{rel} changed its order")


def blue(tree):
    tree.replace(
        f"{UI}/ArdiaDesign/Tokens/Spacing.swift",
        "formAccent = SchemeColor(light: RGBA(hex: 0x007AFF), dark: RGBA(hex: 0x0A84FF))",
        "formAccent = SchemeColor(light: RGBA(hex: 0x0066FF), dark: RGBA(hex: 0x81A8FD))",
    )
    path = tree.path(f"{CATALOG}/AccentColor.colorset/Contents.json")
    accent = json.loads(path.read_text())
    for entry, (red, green, blue_) in zip(accent["colors"], ((0, 0x66, 0xFF), (0x81, 0xA8, 0xFD)), strict=True):
        entry["color"]["components"] = {"alpha": "1.000", "red": f"{red / 255:.3f}", "green": f"{green / 255:.3f}", "blue": f"{blue_ / 255:.3f}"}
    path.write_text(json.dumps(accent, indent=2) + "\n")
    # Ardia starts in plum. SYBA starts in blue, and buttons on that look are SYBA's blue; every other color keeps Ardia's tint.
    for file, was in (
        ("ArdiaDesign/Color/SpaceLook.swift", "defaultLook = SpaceLook(preset: .plum)"),
        ("ArdiaOnboarding/Settings/InMemoryOnboardingSettings.swift", "selectedPreset: SpacePreset = .plum"),
        ("ArdiaOnboarding/Settings/OnboardingSettings.swift", "selectedPreset: SpacePreset { .plum }"),
        ("ArdiaOnboarding/Art/PhoneSketch.swift", "SpacePreset.plum.swatch"),
        ("ArdiaOnboarding/Art/LinkBubble.swift", "SpacePreset.plum.swatch"),
        ("ArdiaOnboarding/Steps/AppearanceStep.swift", "[.plum, .blue, "),
        ("ArdiaSettings/Model/ThemeChoice.swift", ".text(SpacePreset.plum.rawValue)"),
        ("ArdiaSettings/Views/SettingsPieces.swift", "SpacePreset.plum.swatch"),
        ("ArdiaSystem/ShareViews/SpaceSwatch.swift", "SpacePreset.plum.swatch"),
    ):
        now = "[.blue, .plum, " if was.startswith("[") else was.replace("plum", "blue")
        tree.replace(f"{UI}/{file}", was, now)
    tree.replace("apps/iphone/ArdiaRuntime/Sources/ArdiaRuntime/LiveOnboardingSettings.swift", ".plum", ".blue", 2)
    tree.replace(
        f"{UI}/ArdiaDesign/Components/ArdiaButtonStyle.swift",
        "    case .primary, .destructive: SemanticPalette.onAccent\n",
        "    case .primary: SchemeColor(light: RGBA(.white), dark: RGBA(.black))\n    case .destructive: SemanticPalette.onAccent\n",
    )
    tree.replace(
        f"{UI}/ArdiaDesign/Color/SpaceInk.swift",
        "    let takesWhite = RGB.white.contrast(with: look.tint) >= Contrast.whiteOnDeepenedFill\n",
        """    if look.preset == .blue {
      let fill = RGB(hex: dark ? 0x81A8FD : 0x0066FF)
      let ink = legible(fill, against: accentBackdrops(for: look, dark: dark), toward: dark ? .white : .black, minimum: Contrast.text)
      return SpaceAccent(fill: fill, ink: ink, glyph: ink, onFill: dark ? .black : .white, wash: RGBA(fill, alpha: dark ? washAlphaDark : washAlphaLight))
    }
    let takesWhite = RGB.white.contrast(with: look.tint) >= Contrast.whiteOnDeepenedFill
""",
    )


def pages(tree):
    """SYBA's own links, credit to Ardia, and no usage stats: the phone sends none, so it doesn't ask."""
    tree.replace(f"{UI}/ArdiaOnboarding/Steps/WelcomeStep.swift", "Get what you want twice as fast.", "Every link is checked before it opens.")
    about = f"{SETTINGS}/Pages/InfoPages.swift"
    tree.replace(about, '(title: "ardia.dev", systemImage: "globe") { actions.run(.openInNewTab("https://ardia.dev"))',
                 f'(title: "{SITE}", systemImage: "globe") {{ actions.run(.openInNewTab("{BRAND["home"]}"))')
    tree.replace(about, 'String(localized: "Release Notes"), systemImage: "doc.text.fill") { actions.run(.openInNewTab("https://ardia.dev/release-notes"))',
                 f'String(localized: "Help"), systemImage: "questionmark.circle.fill") {{ actions.run(.openInNewTab("{BRAND["support"]}"))')
    tree.replace(about, "https://github.com/ardia-browser/ardia", BRAND["source"])
    tree.replace(about, '    ("Chromium", "BSD 3-Clause"),', '    ("Ardia", "Apache-2.0"), ("Chromium", "BSD 3-Clause"),')
    tree.replace(f"{SETTINGS}/Pages/PanePages.swift", '''      Section(String(localized: "Usage Stats")) {
        SettingToggle(.anonymousStats, isOn: services.binding(.telemetrySharing))
        SettingsPageLink(page: .whatsSent)
      }
''', "")
    tree.drop(f"{SETTINGS}/Model/SettingsSearchIndex.swift", "      SettingsRootRow(page: .whatsSent,", "\n")
    tree.replace(f"{SETTINGS}/Model/SettingsItem.swift", "    default: true\n", "    case .anonymousStats: false\n    default: true\n")
    tree.replace(f"{SETTINGS}/Pages/AppearancePage.swift", '"ardia.dev"', f'"{SITE}"')
    first = f"{UI}/ArdiaOnboarding/Steps/AppearanceStep.swift"
    tree.replace(first, '"https://ardia.dev"', f'"https://{SITE}"', 2)
    tree.replace(first, '"ardia.dev"', f'"{SITE}"')


def scam_check(tree, app, protection):
    rules = tree.root / WEB / "Policy"
    for name in ("LinkHeuristics", "IDN", "SafeDomains"):
        source = app / "SybaAgent/Agent" / f"{name}.swift"
        if not source.is_file():
            die(f"{source} is missing; is that the syba-ios checkout?")
        text = re.sub(r"^(enum|struct) ", r"nonisolated \1 ", source.read_text(), flags=re.M)
        (rules / f"Syba{name}.swift").write_text(text)
    shutil.copy(HERE / "SybaLinkGuard.swift", rules / "SybaLinkGuard.swift")
    listed = json.loads((protection / "rules/static-blocklist.json").read_text())
    sites = [re.fullmatch(r"\|\|([a-z0-9.-]+)\^", rule["condition"]["urlFilter"]) for rule in listed]
    if len(sites) < 20000 or not all(sites):
        die("the scam list changed its form")
    (tree.root / APP / "App/ScamSites.txt").write_text("\n".join(match.group(1) for match in sites) + "\n")

    failure = f"{WEB}/Page/PageFailure.swift"
    tree.replace(failure, "    case crashed\n", "    case crashed\n    case scam\n")
    tree.replace(failure, "  public var canVisitAnyway: Bool\n", "  public var canVisitAnyway: Bool\n  public var reasons: [String]\n")
    tree.replace(failure, "canVisitAnyway: Bool = false) {", "canVisitAnyway: Bool = false, reasons: [String] = []) {")
    tree.replace(failure, "    self.canVisitAnyway = canVisitAnyway\n", "    self.canVisitAnyway = canVisitAnyway\n    self.reasons = reasons\n")
    tree.replace(failure, '    case .offline: "wifi.slash"\n', '    case .offline: "wifi.slash"\n    case .scam: "xmark.shield.fill"\n')

    tab = f"{WEB}/Host/WebTab.swift"
    tree.replace(tab, "  private var refusedSite: UntrustedSite?\n",
                 "  private var refusedSite: UntrustedSite?\n  private var openedAnyway: Set<String> = []\n")
    tree.replace(tab, "    case .web:\n      if isMainFrame, let session {\n", """    case .web:
      await SybaLinkGuard.ready()
      guard webView === self.webView else { return (.cancel, preferences) }
      if let host = SybaLinkGuard.host(of: request.url), !openedAnyway.contains(host) {
        if isMainFrame, let warning = SybaLinkGuard.warning(for: request.url) {
          isProvisional = false
          state.isRetrying = false
          endRefresh()
          showFailure(warning, certificate: nil)
          return (.cancel, preferences)
        }
        if !isMainFrame, SybaLinkGuard.isListed(request.url) { return (.cancel, preferences) }
      }
      if isMainFrame, let session {
""")
    tree.replace(tab, "  public func visitDespiteCertificate() {\n", """  /// Leaves SYBA's warning: back to the page that was open, or away with a tab that never had one.
  public func leaveStoppedPage() {
    guard webView?.url != nil else {
      session?.closeRequested(self)
      return
    }
    state.failure = nil
    state.url = webView?.url
    securityChanged()
  }

  public func visitDespiteCertificate() {
    if state.failure?.kind == .scam, let url = state.failure?.failingURL, let host = SybaLinkGuard.host(of: url) {
      openedAnyway.insert(host)
      load(url)
      return
    }
""")

    view = f"{WEB}/Overlays/PageFailureView.swift"
    tree.replace(
        view, "      Text(failure.message)\n", "      Text(failure.message).foregroundStyle(SemanticColor.supporting.scheme.style)\n"
    )
    tree.replace(view, '      Label(failure.title, systemImage: failure.symbol)\n', """      Label {
        Text(failure.title)
      } icon: {
        Image(systemName: failure.symbol)
          .foregroundStyle(failure.kind == .scam ? AnyShapeStyle(SemanticColor.destructive.scheme.style) : AnyShapeStyle(.secondary))
      }
""")
    tree.replace(view, """      Button(String(localized: "Try Again"), action: retry)
        .buttonStyle(.ardia(.secondary))
        .loading(isRetrying)
""", """      if failure.kind == .scam {
        Button(String(localized: "Back to Safety"), action: retry)
          .buttonStyle(.ardia(.primary))
      } else {
        Button(String(localized: "Try Again"), action: retry)
          .buttonStyle(.ardia(.secondary))
          .loading(isRetrying)
      }
""")
    tree.replace(view, "          Text(PageFailure.untrustedDetails)\n",
                 '          Text(failure.kind == .scam ? failure.reasons.joined(separator: "\\n") : PageFailure.untrustedDetails)\n')
    tree.replace(view, '      Text(String(localized: "Its connection isn’t private, so', """      Text(failure.kind == .scam
        ? String(localized: "Fake sites steal passwords and card numbers. SYBA lets this one open in this tab until you close it.")
        : String(localized: "Its connection isn’t private, so""")
    tree.replace(view, "    .onChange(of: failure) { showsDetails = false }\n", "    .onChange(of: failure, initial: true) { showsDetails = failure.kind == .scam }\n")
    for rel, owner in ((f"{UI}/ArdiaBrowsing/BrowsingRoot.swift", "tab"), (f"{UI}/ArdiaDuo/Views/DuoBrowsing.swift", "tab"),
                       (f"{WEB}/Peek/PeekStage.swift", "peek.tab")):
        tree.replace(rel, f"retry: {{ {owner}.reload() }}, visitAnyway",
                     f"retry: {{ failure.kind == .scam ? {owner}.leaveStoppedPage() : {owner}.reload() }}, visitAnyway")


def main():
    if len(sys.argv) != 4:
        die("usage: phone/apply.py <ardia checkout> <syba-ios checkout> <syba-chrome-extension checkout>")
    root, app, protection = (pathlib.Path(argument).resolve() for argument in sys.argv[1:])
    git = lambda *words: subprocess.run(["git", "-C", root, *words], capture_output=True, text=True, check=True).stdout.strip()
    if git("status", "--porcelain", "--untracked-files=no"):
        die(f"{root} has changes; start from a clean checkout")
    if git("rev-parse", "HEAD") != UPSTREAM["ARDIA_COMMIT"]:
        die(f"{root} isn't at the pinned commit")
    tree = Tree(root)
    names(tree)
    identity(tree)
    icons(tree)
    mark(tree)
    blue(tree)
    pages(tree)
    scam_check(tree, app, protection)
    subprocess.run(["node", root / APP / "scripts/generate-project.mjs"], check=True, stdout=subprocess.DEVNULL)
    print(f"phone/apply.py: {NAME} for iPhone applied")


if __name__ == "__main__":
    main()
