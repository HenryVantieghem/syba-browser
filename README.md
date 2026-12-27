# SYBA Browser

Built to be the safest agentic desktop browser, for Mac and Windows. It is the open-source
[Ardia browser](https://github.com/ardia-browser/ardia) with SYBA's name and these additions:

- **Phishing protection**, on from the first page and free in this browser: known scam sites are stopped before they open,
  and every page is checked for fake sign-ins and lookalike addresses. The warning page gives the reasons.
- **Fewer ads and trackers**: uBlock Origin with extra privacy and scam lists, third-party cookies refused, and Global Privacy
  Control sent to every site.
- **Bring your own AI**: paste an OpenRouter key in SYBA's settings, or let Claude Code, Codex or your scripts use the
  browser through the `syba` command (Settings › Plugins › Command Line, Mac only for now). Nothing can until you
  install it. While a bank, payment, password, health or government site is open, no program can control your tabs.
- **Private windows** stay protected, and the protection keeps nothing about them on disk.
- **A warning before sites without encryption**, with a way back and a way through.
- **Two commands of its own**: `syba check <address>` says whether a link is safe without opening it or sending it anywhere,
  and `syba safety` shows how the browser is set up. Add `--json` for scripts.
- **A whole-Mac watcher** you can turn on in Settings. It is off until you do.
- **One sign-in** with your sybainsurance.com account. The browser works without one.

Download it at [sybainsurance.com/browser](https://sybainsurance.com/browser). Found a problem?
[Tell us](https://sybainsurance.com/contact).

## How this repository works

There is no copied browser source here. `upstream.env` names one Ardia commit, `brand/apply.py` turns a checkout of that
commit into SYBA Browser, and `overlay/` holds the files we add. Every edit checks the text it expects and stops if Ardia
has changed it.

| Folder | What it does |
|---|---|
| `brand/` | Name, icons, links, safer defaults, extra blocklists |
| `DESIGN.md` | The design system: Ardia's, and the few things that are SYBA's |
| `overlay/` | New source files: the protection, the watcher, the sign-in step |
| `shield/` | Builds the protection into the app |
| `phone/` | Turns a checkout of Ardia into SYBA's iPhone browser, with SYBA's scam check on every address |
| `agent/` | Packs Ardia's agent command for this browser and adds `syba check` and `syba safety` |
| `scripts/` | Compiles, packages, signs and releases the Mac app; `release-when-compiled.sh` does it from a cloud compile |
| `.github/workflows/windows.yml` | Builds and tests the Windows installer |

## Build it on a Mac

You need Xcode, Rust, Python 3 and Node 22.

```sh
. ./upstream.env
git clone "$ARDIA_REPO" ardia && git -C ardia checkout --detach "$ARDIA_COMMIT"
python3 brand/apply.py ardia
gh release download shield --pattern syba-shield.zip && unzip -q syba-shield.zip -d protection-source
scripts/build-mac-binary.sh ardia
scripts/package-mac.sh ardia protection-source out
```

The result is a test copy, signed for your Mac only.

## Build the iPhone browser

It needs iOS 26 and SYBA's private check rules, so only SYBA can build it as it is. It isn't in the App Store yet.

```sh
rustup target add aarch64-apple-ios-sim
python3 phone/apply.py ardia-phone <syba-ios checkout> <syba-chrome-extension checkout>  # a second clean checkout of Ardia
ARDIA_MOBILE_SIM_ONLY=1 ardia-phone/scripts/mobile/build-core.sh
xcodebuild -project ardia-phone/apps/iphone/Ardia.xcodeproj -scheme Ardia -configuration Debug \
  -destination "generic/platform=iOS Simulator" -packageAuthorizationProvider netrc -skipMacroValidation \
  -skipPackagePluginValidation ARCHS=arm64 ARDIA_MOBILE_SIM_ONLY=1 build
```

## Licence

The application is distributed under the GNU General Public License, version 3 (`LICENSE`), like Ardia's. `NOTICE` lists
where each part comes from. The protection and the whole-Mac watcher are separate programs that ship next to the
browser and stay under SYBA's own terms. The SYBA name and logo are not licensed for other products. SYBA Browser is not made or
endorsed by the Ardia project.
