#!/usr/bin/env python3
"""Turn a clean Ardia checkout into SYBA Browser. Usage: apply.py <ardia checkout>

Every edit names the text it expects. When upstream moves that text, this stops and names the
file, so a version bump never ships half branded.
"""
import base64
import json
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
BRAND = json.loads((HERE / "brand.json").read_text())
NAME, APP = BRAND["name"], BRAND["app_name"]
UPSTREAM = dict(
    line.split("=", 1) for line in (ROOT / "upstream.env").read_text().splitlines() if "=" in line
)
WORD = r"(?<![A-Za-z0-9_]){}(?![A-Za-z0-9_])"

RUST_TOKEN = re.compile(
    r"//[^\n]*|/\*.*?\*/|r(#*)\".*?\"\1|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])'", re.S
)
C_TOKEN = re.compile(r"//[^\n]*|/\*.*?\*/|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])'", re.S)

KEEP = {
    '"X-Ardia-Key"',
    '"Ardia.build.json"',
    '"Ardia.DockedDevToolsFocused"',
    '"Ardia.transportLoss"',
}
KEEP_IN = {
    ("crates/ardia-app/src/control_protocol.rs", '"Ardia"'),
    ("crates/ardia-engine/src/engine_api.rs", '"Ardia"'),
}
EXACT = {
    '"Ardia.Browser"': f'"{BRAND["windows_app_id"]}"',
    '"Ardia.lnk"': f'"{APP}.lnk"',
    '"Ardia-Setup-"': '"SYBA-Browser-Setup-"',
    '"Ardia GPUI"': f'"{APP} Dev"',
    '"Library/Application Support/Ardia/CLI"': f'"Library/Application Support/{APP}/CLI"',
    '"Library/Application Support/Ardia/Programs"': f'"Library/Application Support/{APP}/Programs"',
    '"Library/Mobile Documents/com~apple~CloudDocs/Ardia Sync"': f'"Library/Mobile Documents/com~apple~CloudDocs/{APP} Sync"',
}


def die(message):
    sys.exit(f"apply.py: {message}")


def rename(text):
    text = re.sub(r"\b([Aa])n (Little )?" + WORD.format("Ardia"), r"\1 \2" + NAME, text)
    return re.sub(WORD.format("Ardia"), NAME, text)


def rename_literals(text, token, rel=""):
    def swap(match):
        literal = match.group(0)
        if literal.startswith(("//", "/*", "'")) or "Ardia" not in literal:
            return literal
        if literal in KEEP or (rel, literal) in KEEP_IN:
            return literal
        return EXACT.get(literal) or rename(literal)

    return token.sub(swap, text)


class Tree:
    def __init__(self, root):
        self.root = root
        self.edits = 0

    def path(self, rel):
        path = self.root / rel
        if not path.is_file():
            die(f"{rel} is gone upstream")
        return path

    def replace(self, rel, old, new, count=1):
        path = self.path(rel)
        text = path.read_text()
        found = text.count(old)
        if found != count:
            die(f"{rel}: expected {count} of {old[:70]!r}, found {found}")
        path.write_text(text.replace(old, new))
        self.edits += count

    def drop(self, rel, start, end):
        path = self.path(rel)
        text = path.read_text()
        if text.count(start) != 1 or end not in text[text.index(start):]:
            die(f"{rel}: expected one block starting {start[:70]!r}")
        first = text.index(start)
        path.write_text(text[:first] + text[text.index(end, first) + len(end):])
        self.edits += 1

    def literals(self):
        changed = 0
        for path in sorted((self.root / "crates").rglob("*")):
            rel = str(path.relative_to(self.root))
            if "/ardia-web-demo/" in rel or "/ardia-mobile" in rel or not path.is_file():
                continue
            token = {".rs": RUST_TOKEN, ".mm": C_TOKEN, ".swift": C_TOKEN}.get(path.suffix)
            if token is None:
                continue
            before = path.read_text()
            after = rename_literals(before, token, rel)
            if after != before:
                path.write_text(after)
                changed += 1
        if changed < 100:
            die(f"only {changed} source files named the browser; the string pass is broken")
        for rel in (
            "crates/ardia-ui/src/i18n/zh_hans.json",
            "crates/ardia-ui/src/settings/whats_sent.json",
            "crates/ardia-app/src/control_ops/setting_schemas.json",
            "crates/ardia-app/resources/Ardia.sdef",
        ):
            path = self.path(rel)
            path.write_text(rename(path.read_text()))


def identity(tree):
    plist = "crates/ardia-app/resources/Info.plist"
    tree.replace(plist, "<string>dev.ardia.browser</string>", f"<string>{BRAND['bundle_id']}</string>")
    path = tree.path(plist)
    text = path.read_text()
    text = text.replace(
        "<key>CFBundleDisplayName</key>\n\t<string>Ardia</string>",
        f"<key>CFBundleDisplayName</key>\n\t<string>{APP}</string>",
    ).replace(
        "<key>CFBundleName</key>\n\t<string>Ardia</string>",
        f"<key>CFBundleName</key>\n\t<string>{APP}</string>",
    )
    text = re.sub(WORD.format("Ardia") + r"(?!\.sdef)", NAME, text)
    if text.count(f"<string>{APP}</string>") != 2 or "Ardia.sdef" not in text:
        die("Info.plist no longer has the names this expects")
    path.write_text(text)
    cli = "crates/ardia-app/src/cli/mod.rs"
    tree.replace(cli, 'DEV_BUNDLE_ID: &str = "dev.ardia.browser"', f'DEV_BUNDLE_ID: &str = "{BRAND["bundle_id"]}.dev"')
    tree.replace(cli, 'RELEASE_BUNDLE_ID: &str = "com.ardia.browser"', f'RELEASE_BUNDLE_ID: &str = "{BRAND["bundle_id"]}"')
    tree.replace(
        "crates/ardia-app/src/cli/windows.rs",
        '.unwrap_or_else(|| home.join("AppData/Local"))\n        .join("SYBA")',
        f'.unwrap_or_else(|| home.join("AppData/Local"))\n        .join("{APP}")',
    )


def servers(tree):
    home, support = BRAND["home"], BRAND["support"]
    tree.replace("crates/ardia-app/src/menu_bridge.rs", "https://ardia.dev/release-notes", f"{home}")
    tree.replace("crates/ardia-app/src/menu_bridge.rs", "https://github.com/ardia-browser/ardia/issues/new", support)
    commands = "crates/ardia-app/src/app_commands.rs"
    upstream = f"https://github.com/ardia-browser/ardia/blob/{UPSTREAM['ARDIA_TAG']}"
    tree.replace(
        commands,
        """pub fn about_links(version: &str) -> [(&'static str, String); 3] {
    [
        ("Source code", format!("{REPOSITORY}/tree/v{version}")),
        ("License", format!("{REPOSITORY}/blob/v{version}/LICENSE")),
        ("Credits", format!("{REPOSITORY}/blob/v{version}/NOTICE")),
    ]""",
        f"""pub fn about_links(_: &str) -> [(&'static str, String); 3] {{
    [
        ("Source code", "{BRAND['source']}".to_owned()),
        ("License", "{upstream}/LICENSE".to_owned()),
        ("Credits", "{upstream}/NOTICE".to_owned()),
    ]""",
    )
    tree.replace(
        "crates/ardia-ui/src/settings/panes.rs",
        'format!("https://github.com/ardia-browser/ardia/tree/v{version}")',
        f'"{BRAND["source"]}".to_owned()',
    )
    tree.replace("crates/ardia-app/src/adopt/refusal.rs", "from ardia.dev and", "from sybainsurance.com/browser and")
    release = "crates/ardia-app/resources/release/Info.plist"
    tree.replace(release, "https://ardia.dev/appcast.xml", BRAND["updates"] + "appcast.xml")
    tree.replace(release, "gi1pBCemmSVpHM36dT5BJPPTcKC98QwS19mztCTyd4s=", BRAND["update_key"])
    tree.replace(release, "https://ardia.dev/release-notes", home)
    tree.replace(release, "https://github.com/ardia-browser/ardia/issues/new?body=%s", support)
    path = tree.path(release)
    path.write_text(rename(path.read_text()))
    core = "packages/core-rs/crates/ardia-update-core/src"
    key = ", ".join(f"0x{byte:02x}" for byte in base64.b64decode(BRAND["update_key"]))
    tree.drop(f"{core}/manifest.rs", "pub const LINUX_UPDATE_PUBLIC_KEY: ", "];\n")
    tree.replace(
        f"{core}/manifest.rs",
        'const VERSION_PREFIX: &str = "version ";\n',
        f'pub const LINUX_UPDATE_PUBLIC_KEY: [u8; PUBLIC_KEY_BYTES] = [{key}];\n\nconst VERSION_PREFIX: &str = "version ";\n',
    )
    tree.replace(f"{core}/windows.rs", "https://github.com/ardia-browser/ardia/releases/download/", BRAND["updates"])
    # Ardia's report form uploads to Ardia's own server. Here every "Report a Problem" opens SYBA's contact page.
    tree.replace("crates/ardia-ui/src/report/state.rs", "https://ardia.dev/api/feedback", support)
    tree.replace(
        "crates/ardia-ui/src/msg.rs",
        "            Msg::Report(command) => host.report_command(command),\n",
        "            Msg::Report(crate::report::state::ReportCommand::Open { window, .. }) => {\n"
        '                host.run_app_command(window, "reportProblem")\n'
        "            }\n"
        "            Msg::Report(command) => host.report_command(command),\n",
    )
    tree.replace(
        "crates/ardia-app/src/menu_bridge/commands/content.rs",
        "                if crate::report::hub().is_some() {\n"
        "                    return self.for_ui(window, command, arg);\n"
        "                }\n"
        "                self.open_in_tab(REPORT_PROBLEM_URL)?;\n",
        "                self.open_in_tab(REPORT_PROBLEM_URL)?;\n",
    )
    windows = "crates/ardia-app/src/windows_updates.rs"
    tree.replace(
        windows,
        'pub const RELEASE_FEED: &str = "https://github.com/ardia-browser/ardia/releases/latest/download/";',
        f'pub const RELEASE_FEED: &str = "{BRAND["updates"]}";',
    )
    tree.replace(
        windows,
        'pub const RELEASE_HOSTS: [&str; 3] = [\n    "github.com",',
        'pub const RELEASE_HOSTS: [&str; 4] = [\n    "sybainsurance.com",\n    "github.com",',
    )


def windows_installer(tree):
    """Its own program id, folders and file types, so it installs beside Ardia instead of over it."""
    folder = "scripts/windows"
    installer = f"{folder}/installer/Ardia.iss"
    tree.replace(installer, "AppId={{47A92F18-32B0-4548-A1EF-72C217FE1836}", "AppId={{" + BRAND["windows_guid"] + "}")
    tree.replace(installer, "AppPublisherURL=https://ardia.dev", f"AppPublisherURL={BRAND['home']}")
    tree.replace(installer, "AppSupportURL=https://github.com/ardia-browser/ardia/issues", f"AppSupportURL={BRAND['support']}")
    kept = re.compile(r"(Ardia\.build\.json|Ardia\.test-build|Ardia\.iss|inputs\\Ardia\.ico)")
    files = [*sorted((tree.root / folder).glob("*.ps1")), *sorted((tree.root / folder / "installer").glob("*.ps1")), tree.path(installer), tree.path(f"{folder}/release-files.ps1")]
    for path in dict.fromkeys(files):
        parts = kept.split(path.read_text())
        for index in range(0, len(parts), 2):
            part = parts[index].replace("Ardia.Browser", BRAND["windows_app_id"]).replace("ArdiaHTM", "SYBAHTM")
            part = part.replace("Ardia-Setup-", "SYBA-Browser-Setup-").replace('"Ardia-', '"SYBA-Browser-')
            part = re.sub(r"(Programs\\|autoprograms\}\\|autodesktop\}\\|Software\\)Ardia\b", rf"\1{APP}", part)
            parts[index] = rename(part)
        path.write_text("".join(parts))
    tree.replace(installer, "\nAppName=SYBA\n", f"\nAppName={APP}\n")
    tree.replace(installer, "UninstallDisplayName=SYBA\n", f"UninstallDisplayName={APP}\n")
    # The control protocol still answers "Ardia": Ardia's own agent command reads that name.
    for script in ("smoke-gpui.ps1", "peek-clicks-gpui.ps1"):
        tree.replace(f"{folder}/{script}", '$hello.app -ne "SYBA"', '$hello.app -ne "Ardia"')
    tree.replace(f"{folder}/smoke-gpui.ps1", "expected SYBA\"", "expected Ardia\"")
    check = f"{folder}/installer-check.ps1"
    blocked = f"{folder}/installer/blocked.test.ps1"
    for script in (check, blocked):
        tree.replace(script, "{47A92F18-32B0-4548-A1EF-72C217FE1836}", "{" + BRAND["windows_guid"] + "}")
    # That check lists the folder by name, and SYBA.exe sorts after the other files where Ardia.exe came first.
    tree.replace(blocked, '"SYBA.exe, ArdiaApp.dll"', '"ArdiaApp.dll, SYBA.exe"')
    tree.replace(blocked, '"SYBA.exe, ArdiaApp.dll, reopened.txt"', '"ArdiaApp.dll, reopened.txt, SYBA.exe"')
    tree.replace(check, '"SYBA.lnk"', f'"{APP}.lnk"')
    tree.replace(check, '$installed.DisplayName -ne "SYBA"', f'$installed.DisplayName -ne "{APP}"')
    tree.replace("scripts/verify-packaged-features.mjs", '["Ardia.exe"]', '["SYBA.exe"]')
    tree.replace("crates/ardia-app/src/system_setup/mod.rs", '"ArdiaHTM"', '"SYBAHTM"', count=4)
    tree.replace("crates/ardia-app/src/system_setup/mod.rs", '"ardiahtm"', '"sybahtm"')
    key = base64.b64encode(bytes.fromhex("302a300506032b6570032100") + base64.b64decode(BRAND["update_key"])).decode()
    tree.path(f"{folder}/windows-update.pem").write_text(
        f"-----BEGIN PUBLIC KEY-----\n{key}\n-----END PUBLIC KEY-----\n"
    )


def telemetry_off(tree):
    client = "crates/ardia-telemetry/src/client.rs"
    tree.replace(client, "events: url_override.is_some() || shipped,", "events: url_override.is_some(),")
    tree.replace(client, "daily: url_override.is_some() || shipped,", "daily: url_override.is_some(),")
    tree.replace(client, "        let shipped = !info.dev && !info.isolated;\n", "")
    tree.replace(client, "pub fn new(info: &AppInfo, url_override", "pub fn new(_: &AppInfo, url_override")
    tree.replace(client, '"https://ardia.dev/otel/v1/logs"', '"https://telemetry.invalid/"')
    tree.replace(
        "crates/ardia-ui/src/onboarding/mod.rs",
        """            let extras = self.host.ntp_extras();
            let choice = extras.telemetry;
            if !extras.existing_user && !choice.decided && !choice.ask_done && !choice.sharing {
                self.host
                    .set_sharing(true, ardia_telemetry::SharingSource::Onboarding, None);
            }
""",
        "",
    )


    asks = "crates/ardia-state/src/ntp_extras.rs"
    tree.replace(
        asks,
        "pub fn telemetry_ask_due(&self, incognito: bool, onboarding: bool) -> bool {\n        !self.telemetry.decided",
        "pub fn telemetry_ask_due(&self, incognito: bool, onboarding: bool) -> bool {\n"
        "        const COLLECTS: bool = false;\n        COLLECTS && !self.telemetry.decided",
    )
    tree.drop(
        "crates/ardia-ui/src/settings/rows.rs",
        '    row("general.shareDiagnostics",',
        "telemetry data collection analytics usage data what's sent\"),\n",
    )


def setup_codes_off(tree):
    """Setup codes come from a demo on ardia.dev, which SYBA doesn't run."""
    tree.replace(
        "crates/ardia-ui/src/onboarding/screens.rs",
        "        if id == QuestionId::Source {\n            out.push(self.setup_code_link(cx));\n        }\n",
        "",
    )
    tree.drop(
        "crates/ardia-ui/src/onboarding/setup_screen.rs",
        "    pub(crate) fn setup_code_link(",
        "\n    }\n\n",
    )
    tree.replace(
        "crates/ardia-ui/src/settings/panes.rs",
        """                                if row.id == "general.importBrowser" {
                                    shown.push(crate::settings::extras::setup_code_row(view));
                                }
""",
        "",
    )


def safer_defaults(tree):
    settings = "crates/ardia-state/src/settings.rs"
    tree.replace(settings, '"searchEngine" => String = "google".to_owned()', '"searchEngine" => String = "duckduckgo".to_owned()')
    tree.replace(settings, '"cliControl" => bool = true', '"cliControl" => bool = false')
    tree.replace(settings, '"webKitFraudWarnings" => bool = false', '"webKitFraudWarnings" => bool = true')


def light_defaults(tree):
    settings = "crates/ardia-state/src/settings.rs"
    tree.replace(settings, 'Dark = "dark" } default Auto);', 'Dark = "dark" } default Light);')
    tree.replace(settings, '"appearance" => Appearance = Appearance::Auto', '"appearance" => Appearance = Appearance::Light')
    tree.replace(settings, '"extendWebsiteColor" => bool = true', '"extendWebsiteColor" => bool = false')
    tree.replace(
        "crates/ardia-state/src/profiles.rs",
        '"Personal",\n            ProfileColor::Plum,',
        '"Personal",\n            ProfileColor::Neutral,',
    )
    # Layout presets must not override the defaults or the user's saved appearance.
    tree.replace(
        "crates/ardia-ui/src/onboarding/flow.rs",
        "        values\n    }\n}\n\nfn object(",
        '        values.remove("appearance");\n'
        '        values.remove("extendWebsiteColor");\n'
        "        values\n    }\n}\n\nfn object(",
    )
    schema = tree.path("crates/ardia-app/src/control_ops/setting_schemas.json")
    entries = json.loads(schema.read_text())
    for key, old, new in (("appearance", "auto", "light"), ("extendWebsiteColor", True, False)):
        entry, = (item for item in entries if item["key"] == key)
        if entry["default"] != old:
            die(f"{schema}: unexpected default for {key}")
        entry["default"] = new
    schema.write_text(json.dumps(entries, ensure_ascii=False, indent=1) + "\n")
    tree.replace(
        "crates/ardia-ui/src/onboarding/tests.rs",
        'values: super::flow::patch(&[("appearance", json!("auto"))]),',
        'values: super::flow::patch(&[("appearance", json!("light"))]),',
    )
    # Tests of OS appearance changes need to opt into matching the system.
    tree.replace(
        "crates/ardia-ui/src/look.rs",
        "        BrowserState::from_session(SessionData::fresh(LoadOptions::default()), 0)\n    }",
        "        let mut session = SessionData::fresh(LoadOptions::default());\n"
        "        session.settings.appearance = Appearance::Auto;\n"
        "        BrowserState::from_session(session, 0)\n    }",
    )


def agents(tree):
    """Bring your own agent: Settings › Plugins › Command Line installs our packing of Ardia's command (agent/pack.py)."""
    pin = tree.path("apps/browser/official-plugins.json")
    catalog = json.loads(pin.read_text())
    command, = catalog["plugins"]
    ours = command["artifacts"]["macos-arm64"]
    if command["name"] != "cli" or ours["sha256"] != BRAND["agent_upstream_sha256"]:
        die("Ardia pinned another agent command; run agent/pack.py on it and update brand.json")
    ours.update(file=BRAND["agent_file"], sha256=BRAND["agent_sha256"])
    command.update(
        blurb="Let Claude Code, Codex or your own scripts use this browser.",
        release=BRAND["agent_release"],
        artifacts={"macos-arm64": ours},
        reservedPrograms=["ardia", "syba"],
        example="syba tabs",
    )
    del command["telemetry"]
    pin.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n")
    # The command reads settings beside the data it is pointed at, so the browser does too, not from ~/.config/ardia.
    tree.replace(
        "crates/ardia-app/src/plugins/folders.rs",
        "    if scratch {\n        return data_dir.join(\"config\");\n    }\n    let config_home",
        "    if scratch || !cfg!(target_os = \"linux\") {\n        return data_dir.join(\"config\");\n    }\n    let config_home",
    )


def shield(tree):
    tree.replace("crates/ardia-app/src/lib.rs", "pub mod sync_status;\n", "pub mod syba_shield;\npub mod sync_status;\n")
    tree.replace(
        "crates/ardia-app/src/reconcile.rs",
        "                self.content_blocker_profile_loaded(profile, id);\n",
        "                self.content_blocker_profile_loaded(profile, id);\n"
        "                self.syba_shield_profile_loaded(profile, id);\n",
        count=2,
    )
    tree.replace(
        "crates/ardia-app/src/extensions.rs",
        "    icons::rows(reply)\n        .iter()\n",
        "    crate::syba_shield::with_row(icons::rows(reply))\n        .iter()\n",
    )


def page_names(tree):
    """The browser's own warning and settings pages show a name in the address field, not 32 letters."""
    host = "pub fn display_host(host: &str) -> String {\n"
    tree.replace(
        "crates/ardia-omnibox/src/host_idn.rs",
        host,
        host + "".join(
            f'    if host == "{page}" {{\n        return "{name}".to_owned();\n    }}\n'
            for page, name in ((BRAND["shield_id"], NAME), ("blockjmkbacgjkknlgpkjjiijinjdanf", "uBlock Origin"))
        ),
    )


def watch(tree):
    state = "crates/ardia-state/src/settings.rs"
    line = '    webkit_fraud_warnings: "webKitFraudWarnings" => bool = true, any, false;\n'
    tree.replace(state, line, line + '    syba_watch: "sybaWatch" => bool = false, any, false;\n')
    tree.replace(state, "const LOCAL_ONLY_KEYS: [&str; 20] = [\n", 'const LOCAL_ONLY_KEYS: [&str; 21] = [\n    "sybaWatch",\n')
    tree.replace("crates/ardia-app/src/config_settings/excluded.rs", "&[&str] = &[\n", '&[&str] = &[\n    "sybaWatch",\n')
    path = tree.path("crates/ardia-app/src/control_ops/setting_schemas.json")
    schemas = path.read_text()
    marker = ' {\n  "key": "launchActions",'
    if schemas.count(marker) != 1:
        die("setting_schemas.json no longer lists launchActions once")
    path.write_text(schemas.replace(marker, """ {
  "key": "sybaWatch",
  "schema": {
   "type": "boolean"
  },
  "default": false,
  "writable": false,
  "why": "sybaWatch can't be set from the ardia command yet",
  "synced": false
 },
""" + marker))
    tree.replace(
        "crates/ardia-ui/src/settings/rows.rs",
        '    row("general.blockAds", General,',
        '    row("general.sybaWatch", General, "Protection", "Watch this whole Mac", Toggle("sybaWatch"))\n'
        '        .says("Checks your screen, email and network for scams, in every app. Keeps watching after you close the browser.")\n'
        '        .keys("syba agent guard phishing scam screen email network always on monitor")\n'
        '        .when(When::MacOnly, ""),\n'
        '    row("general.blockAds", General,',
    )
    tree.replace("crates/ardia-app/src/lib.rs", "pub mod syba_shield;\n", "pub mod syba_shield;\npub mod syba_watch;\n")
    tree.replace(
        "crates/ardia-app/src/reconcile.rs",
        "        if crate::webkit::page::set_fraud_warnings(",
        "        self.reconcile_syba_watch(state.settings.syba_watch);\n"
        "        if crate::webkit::page::set_fraud_warnings(",
    )


def agent_guard(tree):
    """Programs stay out while a bank, payment, password, health or government site is open (syba_agents.rs)."""
    state = "crates/ardia-state/src/settings.rs"
    line = '    syba_watch: "sybaWatch" => bool = false, any, false;\n'
    tree.replace(state, line, line + '    syba_agent_guard: "sybaAgentGuard" => bool = true, any, false;\n')
    tree.replace(state, 'const LOCAL_ONLY_KEYS: [&str; 21] = [\n', 'const LOCAL_ONLY_KEYS: [&str; 22] = [\n    "sybaAgentGuard",\n')
    tree.replace("crates/ardia-app/src/config_settings/excluded.rs", "&[&str] = &[\n", '&[&str] = &[\n    "sybaAgentGuard",\n')
    tree.replace("crates/ardia-app/src/control_ops/setting_schemas.json", ' {\n  "key": "sybaWatch",', """ {
  "key": "sybaAgentGuard",
  "schema": {
   "type": "boolean"
  },
  "default": true,
  "writable": false,
  "why": "sybaAgentGuard keeps programs out of banks and passwords, so no program can turn it off",
  "synced": false
 },
 {
  "key": "sybaWatch",""")
    tree.replace(
        "crates/ardia-ui/src/settings/rows.rs",
        '    row("general.sybaWatch", General, "Protection",',
        '    row("general.sybaAgentGuard", General, "Protection", "Keep AI agents away from sensitive sites", Toggle("sybaAgentGuard"))\n'
        '        .explains("While a bank, payment, password, health or government site is open, no AI agent or other program can control your tabs.")\n'
        '        .keys("syba ai agent program control command line bank banking payment password health government safe block"),\n'
        '    row("general.sybaWatch", General, "Protection",',
    )
    tree.replace("crates/ardia-app/src/lib.rs", "pub mod syba_shield;\n", "pub mod syba_agents;\npub mod syba_shield;\n")
    tree.replace(
        "crates/ardia-app/src/ipc.rs",
        "        if !self.program_control_on() && !answers_while_off {\n"
        '            return Err(ControlError::new("failed", CONTROL_OFF));\n'
        "        }\n"
        "        Ok(())\n",
        "        if !self.program_control_on() && !answers_while_off {\n"
        '            return Err(ControlError::new("failed", CONTROL_OFF));\n'
        "        }\n"
        "        self.syba_admits_program(method)\n",
    )
    tree.replace(
        "crates/ardia-app/src/events_pump.rs",
        "        let update = match event {\n            EngineEvent::TitleChanged { title, .. } => {\n",
        "        if let EngineEvent::UrlChanged { url, .. } = event {\n"
        "            self.syba_guard_agents(Some(url));\n"
        "        }\n"
        "        let update = match event {\n            EngineEvent::TitleChanged { title, .. } => {\n",
    )
    tree.replace(
        "crates/ardia-app/src/program_control.rs",
        "        self.apply_control_status(|book| book.server_changed(&service.payload));\n",
        "        self.apply_control_status(|book| book.server_changed(&service.payload));\n"
        "        self.syba_guard_agents(None);\n",
    )


def insecure_page(tree):
    """The engine warns about a site without HTTPS in a dialog Ardia never draws, which left a blank page. Use its page."""
    tree.replace("crates/ardia-engine/src/launch.rs", 'const DISABLED_FEATURES: &str = "', 'const DISABLED_FEATURES: &str = "HttpsFirstDialogUi,')


def account(tree):
    onboarding = "crates/ardia-ui/src/onboarding"
    tree.replace(
        f"{onboarding}/mod.rs",
        "cx.plugins_offered = plugins_step::shown(self.official_plugins.as_deref());",
        "cx.plugins_offered = true;",
    )
    tree.replace(f"{onboarding}/mod.rs", "    pub(crate) official_plugins: Option<Vec<crate::host::OfficialPlugin>>,\n", "")
    tree.replace(f"{onboarding}/mod.rs", "        let official_plugins = host.official_plugins();\n", "")
    tree.replace(f"{onboarding}/mod.rs", "            official_plugins,\n", "")
    tree.replace(
        f"{onboarding}/mod.rs",
        "        if topics.contains(crate::host_data::HostTopics::PLUGINS) {\n"
        "            self.official_plugins = self.host.official_plugins();\n"
        "        }\n",
        "",
    )
    tree.replace(f"{onboarding}/preview.rs", "Overlay::Plugins => self.terminal_preview(),", "Overlay::Plugins => self.system_preview(),")
    tree.replace(
        f"{onboarding}/preview.rs",
        "let terminal = current == Some(QuestionId::Plugins) && overlay.is_none();\n"
        "        let home = (current == Some(QuestionId::Default) || terminal) && overlay.is_none();\n"
        "        let desktop = self.desktop_state(home, terminal, now, window, cx);",
        "let home = matches!(current, Some(QuestionId::Default | QuestionId::Plugins))\n"
        "            && overlay.is_none();\n"
        "        let desktop = self.desktop_state(home, false, now, window, cx);",
    )
    tree.drop(f"{onboarding}/preview.rs", "    fn terminal_preview(&self) -> AnyElement {", "\n    }\n")
    tree.drop(f"{onboarding}/preview.rs", "        let plugins = self.official_plugins();\n", "        terminal_lines(\n")
    tree.replace(
        f"{onboarding}/preview.rs",
        """            linked.first().map(|l| l.program.as_str()),
            subject
                .and_then(|p| p.version.as_deref())
                .or_else(|| linked.first().and_then(|l| l.version.as_deref())),
        )
""",
        "        terminal_lines(None, None)\n",
    )
    tree.replace(
        f"{onboarding}/screens.rs",
        "self.plugins_step.primary_title(&self.official_plugins())",
        "self.plugins_step.primary_title()",
    )
    tree.replace(
        f"{onboarding}/screens.rs",
        """        let disabled = (id == QuestionId::Source && self.flow.source.is_none())
            || (id == QuestionId::Plugins
                && self.plugins_step.phase == plugins_step::Phase::Working);
""",
        "        let disabled = id == QuestionId::Source && self.flow.source.is_none();\n",
    )
    tree.replace(f"{onboarding}/screens.rs", "use super::plugins_step;\n", "")
    windows = "crates/ardia-ui/src/tests/windows.rs"
    tree.replace(windows, "use crate::onboarding::plugins_step::Phase;\n", "")
    tree.drop(windows, "#[gpui::test]\nfn the_plugins_step_installs_the_picked_plugins_then_continues(", "\n}\n\n")
    tree.drop(windows, "#[gpui::test]\nfn onboarding_at_outro_does_not_requery_official_plugins_on_every_redraw(", "\n}\n\n")
    tree.replace(
        "crates/ardia-ui/src/host.rs",
        "    fn onboarding_record(&self) -> Option<OnboardingRecord> {\n",
        "    fn open_syba_account(&self, _url: &str) {}\n\n"
        "    fn onboarding_record(&self) -> Option<OnboardingRecord> {\n",
    )
    tree.replace(
        "crates/ardia-app/src/coordinator/ui_host.rs",
        "    fn onboarding_record(&self) -> Option<ardia_ui::OnboardingRecord> {\n",
        "    fn open_syba_account(&self, url: &str) {\n"
        "        self.open_syba_page(url);\n"
        "    }\n\n"
        "    fn onboarding_record(&self) -> Option<ardia_ui::OnboardingRecord> {\n",
    )


def setup_screen(tree):
    """One tile can stand for two browsers, so it carries both icons; labels there read at 4.5:1 or better."""
    source = "crates/ardia-ui/src/onboarding/source.rs"
    tree.replace(
        source,
        "pub(crate) fn bundled_browser_icon(",
        """fn shared_icons(tile: &SourceTile) -> Option<[Arc<Image>; 2]> {
    if tile.found {
        return None;
    }
    let group = GROUPS.iter().find(|group| group[0].source == tile.source)?;
    let other = group.iter().find(|c| c.source != tile.source)?;
    Some([bundled_image(tile.source)?, bundled_image(other.source)?])
}

pub(crate) fn bundled_browser_icon(""",
    )
    tree.replace(
        source,
        "pub const PICK_MARK: f32 = FLOW_ICON * 0.64;\n",
        "pub const PICK_MARK: f32 = FLOW_ICON * 0.64;\npub const SHARED_MARK: f32 = 0.6;\n",
    )
    tree.replace(
        source,
        "        let image = source.and_then(|tile| {\n",
        """        if let Some([first, second]) = source.and_then(shared_icons) {
            let icon = |image: Arc<Image>| img(image).absolute().size(px(side * SHARED_MARK));
            return div()
                .relative()
                .flex_none()
                .size(px(side))
                .child(icon(first).top_0().left_0())
                .child(icon(second).bottom_0().right_0())
                .into_any_element();
        }
        let image = source.and_then(|tile| {
""",
    )
    tree.replace(
        source,
        "Option<Arc<Image>> {\n        bundled_image(tile.source)\n",
        "Option<Arc<Image>> {\n        if shared_icons(tile).is_some() {\n            return None;\n        }\n"
        "        bundled_image(tile.source)\n",
    )
    tree.replace(
        source,
        "        let image = tile.and_then(|tile| {\n",
        """        if let Some(icons) = tile.and_then(shared_icons) {
            return div()
                .flex_none()
                .flex()
                .flex_row()
                .gap(px(space::XS))
                .children(icons.map(|icon| img(icon).size(px(SOURCE_TILE_ICON)).flex_none()))
                .into_any_element();
        }
        let image = tile.and_then(|tile| {
""",
    )
    tree.replace(
        source,
        '        let tag = format!("Starts out {}-style", preset.name());\n',
        """        let tag = match tile.as_ref().filter(|t| shared_icons(t).is_some()) {
            Some(shared) => format!("Starts out like {}", shared.name),
            None => format!("Starts out {}-style", preset.name()),
        };
""",
    )
    # Ardia's secondary text (50%) is about 3.8:1 here. Its tab text (68%) is about 7:1.
    parts = "crates/ardia-ui/src/onboarding/parts.rs"
    tree.replace(
        parts,
        "        let actions = Colors::over_backdrop(dark, look.glass);\n        let p = actions.control_palette(&look.p);\n",
        "        let mut actions = Colors::over_backdrop(dark, look.glass);\n        let p = actions.control_palette(&look.p);\n"
        "        actions.no_thanks_text = p.text_tab;\n",
    )
    tree.replace(parts, "subtitle: p.text_secondary,", "subtitle: p.text_tab,", 2)
    tree.replace(
        "crates/ardia-ui/src/onboarding/screens.rs",
        '        Segmented::new("onboarding-setup-mode", selected, &self.look.p)\n',
        """        let p = crate::look::Palette {
            text_secondary: self.look.p.text_tab,
            ..self.look.p
        };
        Segmented::new("onboarding-setup-mode", selected, &p)
""",
    )


def syba_blue(tree):
    """White stays the main color; what Ardia draws in navy, black or pale blue is SYBA's blue."""
    tokens = "crates/ardia-theme/src/tokens.rs"
    tree.replace(tokens, "hex(0x6395FC)", "hex(0x0066FF)", 2)
    tree.replace(tokens, "ring_radio_on: LIGHT_BASE.text,", "ring_radio_on: hex(0x0066FF),")
    tree.replace(tokens, "ring_radio_on: DARK_BASE.text,", "ring_radio_on: hex(0x81A8FD),")
    # White is the first profile's color. Ardia gives it a gray Go button; every other profile keeps its own tint.
    tree.replace(
        "crates/ardia-theme/src/profile_theme.rs",
        "            look_go_button(&mut roles, &[accent]);\n        }\n        Theme {\n",
        """            look_go_button(&mut roles, &[accent]);
        }
        if family == ThemeFamily::Preset(ProfileColor::Neutral) {
            let [rest, hover, pressed] = if dark {
                [0x81A8FD, 0x9BBAFD, 0x6B96F5]
            } else {
                [0x0066FF, 0x0052CC, 0x0047B3]
            };
            roles.go_button = RgbaColor::hex(rest);
            roles.go_button_hover = RgbaColor::hex(hover);
            roles.go_button_pressed = RgbaColor::hex(pressed);
        }
        Theme {
""",
    )
    # Continue, Sign in and Create account match the Go button.
    tree.replace(
        "crates/ardia-ui/src/onboarding/parts.rs",
        "        actions.no_thanks_text = p.text_tab;\n",
        "        actions.no_thanks_text = p.text_tab;\n"
        "        actions.primary = p.go;\n"
        "        actions.primary_hover = p.go_hover;\n"
        "        actions.primary_text = p.on_go;\n",
    )


def syba_addresses(tree):
    """Built-in pages read syba:// wherever an address shows, and syba:// works when typed. Inside it stays ardia://,
    so saved tabs, history and plugins keep working."""
    url = "crates/ardia-omnibox/src/url.rs"
    tree.replace(url, "const KNOWN_SCHEMES: [&str; 28] = [", "const KNOWN_SCHEMES: [&str; 29] = [")
    tree.replace(url, '    "ardia",\n    "chrome",\n', '    "ardia",\n    "syba",\n    "chrome",\n')
    tree.replace(
        url,
        "pub fn display_url(url: &str) -> String {\n    let mut shown = url_for_display(url);\n",
        """pub fn shown_address(address: String) -> String {
    let (view_source, rest) = match address.strip_prefix("view-source:") {
        Some(rest) => ("view-source:", rest),
        None => ("", address.as_str()),
    };
    match rest.strip_prefix("ardia://") {
        Some(page) => format!("{view_source}syba://{page}"),
        None => address,
    }
}

pub fn display_url(url: &str) -> String {
    let mut shown = shown_address(url_for_display(url));
""",
    )
    tree.replace(
        url,
        "    if let Some(app) = app_url_origin(url) {\n        return app;\n",
        "    if let Some(app) = app_url_origin(url) {\n        return shown_address(app);\n",
    )
    tree.replace(
        url,
        '    if let Some(app) = split_app(url, APP_SCHEME).or_else(|| split_app(url, "chrome")) {\n',
        '    if let Some(app) = [APP_SCHEME, "chrome", "syba"]\n'
        "        .into_iter()\n"
        "        .find_map(|scheme| split_app(url, scheme))\n    {\n",
    )
    tree.replace(
        url,
        'breadcrumb_host(input), "view-source:ardia://version"',
        'breadcrumb_host(input), "view-source:syba://version"',
    )
    tree.replace(
        url,
        '        assert_eq!(display_url("ardia://settings/"), "ardia://settings");\n',
        '        assert_eq!(display_url("ardia://settings/"), "syba://settings");\n'
        '        assert_eq!(fixup_url("syba://settings"), Some("ardia://settings".into()));\n',
    )
    tree.replace(
        "crates/ardia-ui/src/content/toolbar.rs",
        "let full = ardia_state::omnibox::url::url_for_display(url);",
        "let full = ardia_state::omnibox::url::shown_address(\n"
        "            ardia_state::omnibox::url::url_for_display(url),\n        );",
    )
    tree.replace(
        "crates/ardia-ui/src/window/page_overlays.rs",
        "        to_app_url(url)\n    };\n    decode_uri(&shown)",
        "        ardia_state::omnibox::url::shown_address(to_app_url(url))\n    };\n    decode_uri(&shown)",
    )
    tree.replace(
        "crates/ardia-state/src/tabs.rs",
        "        if let Some(app) = app_url_origin(&self.url) {\n            return app;\n",
        "        if let Some(app) = app_url_origin(&self.url) {\n"
        "            return crate::omnibox::url::shown_address(app);\n",
    )
    tree.replace(
        "crates/ardia-ui/src/pages/history_model.rs",
        "    if let Some(origin) = app_url_origin(url) {\n        return origin;\n",
        "    if let Some(origin) = app_url_origin(url) {\n"
        "        return ardia_state::omnibox::url::shown_address(origin);\n",
    )
    tree.replace("crates/ardia-state/src/tabs.rs", 'app.label(), "ardia://settings"', 'app.label(), "syba://settings"')
    tree.replace(
        "crates/ardia-ui/src/pages/history_model.rs",
        'host_label("ardia://settings/tabs"), "ardia://settings"',
        'host_label("ardia://settings/tabs"), "syba://settings"',
    )
    tree.replace(
        "crates/ardia-app/assets/meadow/index.html",
        '<span class="wordmark">Ardia</span>',
        '<span class="wordmark">SYBA</span>',
    )


def overlay(tree):
    source = ROOT / "overlay"
    for path in sorted(source.rglob("*")):
        if path.is_file():
            target = tree.root / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            text = path.read_text()
            for key, value in BRAND.items():
                text = text.replace(f"@{key.upper()}@", value)
            target.write_text(text)


def main():
    if len(sys.argv) != 2:
        die("usage: apply.py <ardia checkout>")
    root = pathlib.Path(sys.argv[1]).resolve()
    dirty = subprocess.run(
        ["git", "-C", root, "status", "--porcelain", "--untracked-files=no"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    if dirty:
        die(f"{root} has changes; start from a clean checkout")
    pinned = UPSTREAM["ARDIA_COMMIT"]
    head = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    if head != pinned:
        die(f"{root} is at {head[:12]}, not the pinned {pinned[:12]}")
    tree = Tree(root)
    tree.literals()
    identity(tree)
    servers(tree)
    windows_installer(tree)
    telemetry_off(tree)
    setup_codes_off(tree)
    safer_defaults(tree)
    light_defaults(tree)
    agents(tree)
    shield(tree)
    page_names(tree)
    watch(tree)
    agent_guard(tree)
    insecure_page(tree)
    account(tree)
    setup_screen(tree)
    syba_blue(tree)
    syba_addresses(tree)
    overlay(tree)
    subprocess.run([sys.executable, str(HERE / "icons.py"), str(root)], check=True)
    left = subprocess.run(
        ["git", "-C", root, "grep", "-nE", r"https?://[a-z.]*ardia\.dev|dev\.ardia\.browser", "--", "crates/*.rs", "crates/*.plist"],
        capture_output=True, text=True,
    ).stdout.splitlines()
    live = [line for line in left if "test" not in line and "assert" not in line]
    print(f"apply.py: {NAME} applied to {head[:12]}; {len(live)} upstream addresses left to review")
    (ROOT / "build").mkdir(exist_ok=True)
    (ROOT / "build" / "left-to-review.txt").write_text("\n".join(live) + "\n")


if __name__ == "__main__":
    main()
