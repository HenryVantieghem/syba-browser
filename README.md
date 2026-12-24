# SYBA Browser

A desktop browser for Mac and Windows with cybersecurity built in. It is the open-source
[Ardia browser](https://github.com/ardia-browser/ardia) with SYBA's name and these additions:

- **SYBA Shield**, on from the first page and free in this browser: it checks pages, links and sign-in forms for phishing
  and shows a warning page with the reasons.
- **Fewer trackers**: uBlock Origin with extra privacy and scam lists, third-party cookies refused, and Global Privacy
  Control sent to every site.
- **A whole-Mac watcher** you can turn on in Settings. It is off until you do.
- **Bring your own AI**: paste an OpenRouter key in Shield's settings, or let Claude Code, Codex or your scripts use the
  browser through the `syba` command (Settings › Plugins › Command Line).
- **One sign-in** with your sybainsurance.com account. The browser works without one.

Download it at [sybainsurance.com/browser](https://sybainsurance.com/browser). Found a problem?
[Tell us](https://sybainsurance.com/contact).

## How this repository works

There is no copied browser source here. `upstream.env` names one Ardia commit, `brand/apply.py` turns a checkout of that
commit into SYBA Browser, and `overlay/` holds the files we add. Every edit checks the text it expects and stops if Ardia
has changed it.

| Folder | What it does |
|---|---|
| `brand/` | Name, icons, links, safer defaults |
| `overlay/` | New source files: Shield, the watcher, the sign-in step |
| `shield/` | Builds Shield and the extra blocklists into the app |
| `agent/` | Packs Ardia's agent command for this browser |
| `scripts/` | Compiles, packages, signs and releases the Mac app |
| `.github/workflows/windows.yml` | Builds and tests the Windows installer |

## Build it on a Mac

You need Xcode, Rust, Python 3 and Node 22.

```sh
. ./upstream.env
git clone "$ARDIA_REPO" ardia && git -C ardia checkout --detach "$ARDIA_COMMIT"
python3 brand/apply.py ardia
gh release download shield --pattern syba-shield.zip && unzip -q syba-shield.zip -d shield-source
scripts/build-mac-binary.sh ardia
scripts/package-mac.sh ardia shield-source out
```

The result is a test copy, signed for your Mac only.

## Licence

The application is distributed under the GNU General Public License, version 3 (`LICENSE`), like Ardia's. `NOTICE` lists
where each part comes from. SYBA Shield and the whole-Mac watcher are separate programs that ship next to the browser and
stay under SYBA's own terms. The SYBA name and logo are not licensed for other products. SYBA Browser is not made or
endorsed by the Ardia project.
