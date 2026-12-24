# SYBA Browser

Built to be the safest agentic desktop browser, for Mac and Windows. It is the open-source
[Ardia browser](https://github.com/ardia-browser/ardia) with SYBA's name and these additions:

- **Known phishing sites are stopped** before they open, with the lists uBlock Origin updates itself.
- **Fewer ads and trackers**: uBlock Origin with extra privacy lists, on from the first page.
- **Bring your own agent**: let Claude Code, Codex or your scripts use the browser through the `syba` command
  (Settings › Plugins › Command Line, Mac only for now). Nothing can until you install it.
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
| `overlay/` | New source files: the watcher, the sign-in step |
| `agent/` | Packs Ardia's agent command for this browser |
| `scripts/` | Compiles, packages, signs and releases the Mac app; `release-when-compiled.sh` does it from a cloud compile |
| `.github/workflows/windows.yml` | Builds and tests the Windows installer |

## Build it on a Mac

You need Xcode, Rust, Python 3 and Node 22.

```sh
. ./upstream.env
git clone "$ARDIA_REPO" ardia && git -C ardia checkout --detach "$ARDIA_COMMIT"
python3 brand/apply.py ardia
scripts/build-mac-binary.sh ardia
scripts/package-mac.sh ardia out
```

The result is a test copy, signed for your Mac only.

## Licence

The application is distributed under the GNU General Public License, version 3 (`LICENSE`), like Ardia's. `NOTICE` lists
where each part comes from. The whole-Mac watcher is a separate program that ships next to the browser and stays under
SYBA's own terms. The SYBA name and logo are not licensed for other products. SYBA Browser is not made or
endorsed by the Ardia project.
